import unittest
from unittest.mock import patch
import asyncio

import httpx
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import main


class FakeUpstreamWebSocket:
    def __init__(self):
        self.close_code = 1000
        self.sent = []
        self.finished = asyncio.Event()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def send(self, message):
        self.sent.append(message)
        self.finished.set()

    def __aiter__(self):
        return self

    async def __anext__(self):
        await self.finished.wait()
        raise StopAsyncIteration

    async def close(self):
        self.close_code = 1000


class GatewayTestCase(unittest.TestCase):
    def setUp(self):
        self.core_requests = []
        self.realtime_requests = []

        async def core_handler(request):
            self.core_requests.append(request)
            if request.url.path == "/fail":
                return httpx.Response(
                    409,
                    json={"error": {"code": "conflict", "message": "Conflit amont"}},
                )
            if request.url.path == "/unavailable":
                raise httpx.ConnectError("Core indisponible", request=request)
            return httpx.Response(200, json={"service": "core", "path": request.url.path})

        async def realtime_handler(request):
            self.realtime_requests.append(request)
            if request.url.path == "/presence":
                return httpx.Response(200, json={"online": ["internal-user-id"]})
            raise httpx.ConnectError("Realtime indisponible", request=request)

        self.original_core = main.core
        self.original_realtime = main.realtime
        self.original_verify_token = main.verify_token
        self.original_ws_connect = main.ws_connect
        self.original_install_sigterm_hook = main.health.install_sigterm_hook
        main.core = httpx.AsyncClient(
            base_url="http://core:8000",
            transport=httpx.MockTransport(core_handler),
        )
        main.realtime = httpx.AsyncClient(
            base_url="http://realtime:8000",
            transport=httpx.MockTransport(realtime_handler),
        )
        main.verify_token = lambda token: (
            {"uid": "verified-user"} if token == "valid-token" else None
        )
        main.health.install_sigterm_hook = lambda: None
        self.client = TestClient(main.app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        main.core = self.original_core
        main.realtime = self.original_realtime
        main.verify_token = self.original_verify_token
        main.ws_connect = self.original_ws_connect
        main.health.install_sigterm_hook = self.original_install_sigterm_hook

    def test_http_authentication_and_private_header_filtering(self):
        missing = self.client.get("/servers")
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(missing.json()["error"]["code"], "unauthenticated")

        invalid = self.client.get(
            "/servers",
            headers={"Authorization": "Bearer invalid-token"},
        )
        self.assertEqual(invalid.status_code, 401)

        response = self.client.get(
            "/servers",
            headers={
                "Authorization": "Bearer valid-token",
                "X-User-Id": "forged-user",
                "X-User-Role": "owner",
                "X-Request-Id": "request-123",
            },
        )
        self.assertEqual(response.status_code, 200)
        upstream = self.core_requests[-1]
        self.assertEqual(upstream.headers["x-user-id"], "verified-user")
        self.assertNotIn("x-user-role", upstream.headers)
        self.assertEqual(upstream.headers["x-request-id"], "request-123")

    def test_firebase_token_verification_normalizes_claims_and_failures(self):
        verifier = self.original_verify_token
        with patch.object(
            main.id_token,
            "verify_firebase_token",
            return_value={"sub": "firebase-user", "email": "private@example.test"},
        ):
            claims = verifier("token")
        self.assertEqual(claims["uid"], "firebase-user")
        self.assertEqual(claims["sub"], "firebase-user")

        with patch.object(
            main.id_token,
            "verify_firebase_token",
            return_value=None,
        ):
            self.assertIsNone(verifier("invalid-token"))

        with patch.object(
            main.id_token,
            "verify_firebase_token",
            side_effect=ValueError("le jeton ne doit pas fuiter dans les logs"),
        ):
            self.assertIsNone(verifier("malformed-token"))

    def test_public_route_internal_route_and_service_routing(self):
        public = self.client.get("/usernames/test-user/available")
        self.assertEqual(public.status_code, 200)
        self.assertNotIn("authorization", self.core_requests[-1].headers)
        self.assertNotIn("x-user-id", self.core_requests[-1].headers)

        internal = self.client.get(
            "/internal/channels/channel-id/access",
            headers={"Authorization": "Bearer valid-token"},
        )
        self.assertEqual(internal.status_code, 404)
        self.assertEqual(internal.json()["error"]["code"], "not_found")

        presence = self.client.get(
            "/presence?user_ids=internal-user-id",
            headers={"Authorization": "Bearer valid-token"},
        )
        self.assertEqual(presence.status_code, 200)
        self.assertEqual(presence.json(), {"online": ["internal-user-id"]})
        self.assertTrue(self.realtime_requests)
        self.assertFalse(
            any(request.url.path == "/presence" for request in self.core_requests)
        )

    def test_upstream_errors_are_normalized(self):
        conflict = self.client.get(
            "/fail",
            headers={"Authorization": "Bearer valid-token"},
        )
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(conflict.json()["error"]["code"], "conflict")
        self.assertEqual(conflict.json()["error"]["message"], "Conflit amont")

        unavailable = self.client.get(
            "/unavailable",
            headers={"Authorization": "Bearer valid-token"},
        )
        self.assertEqual(unavailable.status_code, 502)
        self.assertEqual(unavailable.json()["error"]["code"], "core_unavailable")

    def test_cors_and_request_validation_are_handled_by_gateway(self):
        preflight = self.client.options(
            "/servers",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        self.assertEqual(preflight.status_code, 200)
        self.assertEqual(
            preflight.headers["access-control-allow-origin"],
            "http://localhost:5173",
        )

        denied_origin = self.client.options(
            "/servers",
            headers={
                "Origin": "https://malicious.example",
                "Access-Control-Request-Method": "POST",
            },
        )
        self.assertNotIn("access-control-allow-origin", denied_origin.headers)

    def test_websocket_rejects_origin_and_authentication_failures(self):
        with self.assertRaises(WebSocketDisconnect) as denied_origin:
            with self.client.websocket_connect(
                "/ws",
                headers={"Origin": "https://malicious.example"},
            ):
                pass
        self.assertEqual(denied_origin.exception.code, 4403)

        with self.client.websocket_connect(
            "/ws",
            headers={"Origin": "http://localhost:5173"},
        ) as websocket:
            websocket.send_json({"type": "auth", "token": "invalid-token"})
            with self.assertRaises(WebSocketDisconnect) as denied_token:
                websocket.receive_json()
        self.assertEqual(denied_token.exception.code, 4401)

    def test_websocket_relays_authenticated_identity(self):
        upstream = FakeUpstreamWebSocket()
        captured = {}

        def fake_connect(url, *, additional_headers):
            captured["url"] = url
            captured["headers"] = additional_headers
            return upstream

        main.ws_connect = fake_connect
        with self.client.websocket_connect(
            "/ws",
            headers={"Origin": "http://localhost:5173"},
        ) as websocket:
            websocket.send_json({"type": "auth", "token": "valid-token"})
            self.assertEqual(
                websocket.receive_json(),
                {"type": "authenticated"},
            )
            websocket.send_text("client message")

        self.assertEqual(captured["url"], "ws://realtime:8000/ws")
        self.assertEqual(captured["headers"]["X-User-Id"], "verified-user")
        self.assertIn("client message", upstream.sent)


if __name__ == "__main__":
    unittest.main(verbosity=2)

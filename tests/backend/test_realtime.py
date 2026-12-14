import asyncio
import json
import os
import time
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import redis
import httpx
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import main
import presence
import stream_consumer
import subscribers


class RealtimeHttpTests(unittest.TestCase):
    def test_health_and_presence_query_real_redis(self):
        user_id = f"realtime-test-{uuid4()}"
        connection_id = f"connection-{uuid4()}"
        redis_url = os.environ["REDIS_URL"]
        client = redis.Redis.from_url(redis_url)
        client.zadd(
            f"presence:{user_id}",
            {connection_id: time.time() + presence.PRESENCE_TTL},
        )
        client.expire(f"presence:{user_id}", presence.PRESENCE_TTL)
        try:
            with (
                patch.object(main.health, "install_sigterm_hook", lambda callback=None: None),
                patch.object(
                    stream_consumer,
                    "consume_forever",
                    AsyncMock(return_value=None),
                ),
                TestClient(main.app) as test_client,
            ):
                health = test_client.get("/health")
                self.assertEqual(health.status_code, 200)
                self.assertEqual(health.json(), {"status": "ok"})

                ready = test_client.get("/ready")
                self.assertEqual(ready.status_code, 200)
                self.assertEqual(ready.json()["checks"], {"redis": "ok"})

                response = test_client.get(
                    f"/presence?user_ids={user_id},unknown-user"
                )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"online": [user_id]})
        finally:
            client.delete(f"presence:{user_id}")
            client.close()

    def test_presence_handles_redis_failure(self):
        with patch.object(
            presence,
            "online_among",
            AsyncMock(side_effect=redis.RedisError("Redis indisponible")),
        ):
            response = TestClient(main.app).get("/presence?user_ids=user-id")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "presence_unavailable")


class RealtimeWebSocketTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        main.health.state.shutting_down = False
        subscribers._subscribers.clear()

    def tearDown(self):
        subscribers._subscribers.clear()

    def test_websocket_requires_registered_identity(self):
        with self.assertRaises(WebSocketDisconnect) as missing:
            with self.client.websocket_connect("/ws"):
                pass
        self.assertEqual(missing.exception.code, 4401)

        with (
            patch.object(main.core_client, "get_me", AsyncMock(return_value=None)),
            patch.object(main.core_client, "get_my_server_ids", AsyncMock(return_value=[])),
        ):
            with self.assertRaises(WebSocketDisconnect) as unregistered:
                with self.client.websocket_connect(
                    "/ws",
                    headers={"X-User-Id": "firebase-user"},
                ):
                    pass
        self.assertEqual(unregistered.exception.code, 4401)

    def test_ping_subscribe_and_disconnect_flow(self):
        user = {"id": "internal-user"}
        with (
            patch.object(main.core_client, "get_me", AsyncMock(return_value=user)),
            patch.object(main.core_client, "get_my_server_ids", AsyncMock(return_value=["server-1"])),
            patch.object(main.core_client, "can_access_channel", AsyncMock(return_value=True)),
            patch.object(main.presence, "touch", AsyncMock(return_value=False)) as touch,
            patch.object(main.presence, "disconnected", AsyncMock(return_value=False)) as disconnected,
        ):
            with self.client.websocket_connect(
                "/ws",
                headers={"X-User-Id": "firebase-user"},
            ) as websocket:
                websocket.send_json({"type": "ping"})
                pong = websocket.receive_json()
                self.assertEqual(pong["type"], "pong")
                self.assertIn("at", pong)

                channel_id = str(uuid4())
                websocket.send_json({"type": "subscribe", "channel_id": channel_id})
                self.assertEqual(
                    websocket.receive_json(),
                    {"type": "subscribed", "channel_id": channel_id},
                )
                self.assertEqual(len(subscribers._subscribers[channel_id]), 1)

            self.assertEqual(subscribers._subscribers, {})
            self.assertGreaterEqual(touch.await_count, 2)
            disconnected.assert_awaited_once()

    def test_presence_events_are_published_for_each_server(self):
        user = {"id": "internal-user"}
        with (
            patch.object(main.core_client, "get_me", AsyncMock(return_value=user)),
            patch.object(main.core_client, "get_my_server_ids", AsyncMock(return_value=["server-1"])),
            patch.object(main.presence, "touch", AsyncMock(return_value=True)),
            patch.object(main.presence, "disconnected", AsyncMock(return_value=True)),
            patch.object(main.events, "publish", AsyncMock()) as publish,
        ):
            with self.client.websocket_connect(
                "/ws", headers={"X-User-Id": "firebase-user"}
            ) as websocket:
                websocket.send_json({"type": "ping"})
                websocket.receive_json()
                self.assertEqual(len(subscribers._subscribers["server-1"]), 1)

        publish.assert_any_await("server-1", "presence.online", {"user_id": "internal-user"})
        publish.assert_any_await("server-1", "presence.offline", {"user_id": "internal-user"})

    def test_subscribe_reports_validation_authorization_and_core_failures(self):
        user = {"id": "internal-user"}
        with (
            patch.object(main.core_client, "get_me", AsyncMock(return_value=user)),
            patch.object(main.core_client, "get_my_server_ids", AsyncMock(return_value=["server-1"])),
            patch.object(main.presence, "touch", AsyncMock(return_value=False)),
            patch.object(main.presence, "disconnected", AsyncMock(return_value=False)),
        ):
            with self.client.websocket_connect(
                "/ws",
                headers={"X-User-Id": "firebase-user"},
            ) as websocket:
                websocket.send_json({"type": "subscribe", "channel_id": "invalid"})
                self.assertEqual(
                    websocket.receive_json(),
                    {"type": "error", "code": "validation_error"},
                )

                with patch.object(
                    main.core_client,
                    "can_access_channel",
                    AsyncMock(return_value=False),
                ):
                    websocket.send_json({"type": "subscribe", "channel_id": str(uuid4())})
                    self.assertEqual(
                        websocket.receive_json(),
                        {"type": "error", "code": "not_found"},
                    )

                with patch.object(
                    main.core_client,
                    "can_access_channel",
                    AsyncMock(side_effect=httpx.RequestError("Core indisponible")),
                ):
                    websocket.send_json({"type": "subscribe", "channel_id": str(uuid4())})
                    self.assertEqual(
                        websocket.receive_json(),
                        {"type": "error", "code": "core_unavailable"},
                    )

    def test_core_outage_while_opening_socket_uses_retry_close_code(self):
        with patch.object(
            main.core_client,
            "get_me",
            AsyncMock(side_effect=httpx.RequestError("Core indisponible")),
        ):
            with self.assertRaises(WebSocketDisconnect) as unavailable:
                with self.client.websocket_connect(
                    "/ws",
                    headers={"X-User-Id": "firebase-user"},
                ):
                    pass
        self.assertEqual(unavailable.exception.code, 1013)

    def test_typing_is_broadcast_to_other_subscribers_only(self):
        channel_id = str(uuid4())
        users = {"firebase-a": {"id": "user-a", "username": "alice"},
                "firebase-b": {"id": "user-b", "username": "bob"}}

        async def fake_get_me(headers):
            return users[headers["x-user-id"]]

        main._last_typing.clear()
        with (
            patch.object(main.core_client, "get_me", fake_get_me),
            patch.object(main.core_client, "get_my_server_ids", AsyncMock(return_value=[])),
            patch.object(main.core_client, "can_access_channel", AsyncMock(return_value=True)),
            patch.object(main.presence, "touch", AsyncMock(return_value=False)),
            patch.object(main.presence, "disconnected", AsyncMock(return_value=False)),
        ):
            with (
                self.client.websocket_connect("/ws", headers={"X-User-Id": "firebase-a"}) as ws_a,
                self.client.websocket_connect("/ws", headers={"X-User-Id": "firebase-b"}) as ws_b,
            ):
                for ws in (ws_a, ws_b):
                    ws.send_json({"type": "subscribe", "channel_id": channel_id})
                    self.assertEqual(ws.receive_json()["type"], "subscribed")

                ws_a.send_json({"type": "typing", "channel_id": channel_id})

                event = ws_b.receive_json()
                self.assertEqual(event["type"], "typing")
                self.assertIsNone(event["id"])
                self.assertEqual(
                    event["data"],
                    {"channel_id": channel_id, "user_id": "user-a", "username": "alice"},
                )

                ws_a.send_json({"type": "typing", "channel_id": channel_id})

                ws_a.send_json({"type": "ping"})
                self.assertEqual(ws_a.receive_json()["type"], "pong")

                ws_b.send_json({"type": "ping"})
                self.assertEqual(ws_b.receive_json()["type"], "pong")

        main._last_typing.clear()


class FakeWebSocket:
    def __init__(self):
        self.messages = []

    async def send_json(self, payload):
        self.messages.append(payload)


class FakeRedisStream:
    def __init__(self, event):
        self.event = event
        self.read = False

    async def xrevrange(self, stream, count=1):
        return []

    async def xread(self, streams, block, count):
        if self.read:
            raise asyncio.CancelledError
        self.read = True
        return [("discord:events", [("123-0", self.event)])]


class RealtimeDistributionTests(unittest.IsolatedAsyncioTestCase):
    async def test_broadcast_payload_and_failed_subscriber_cleanup(self):
        socket = FakeWebSocket()
        subscriber = subscribers.Subscriber(websocket=socket, user_id="user-id")
        channel_id = str(uuid4())
        subscribers.subscribe(channel_id, subscriber)

        sent = await subscribers.broadcast(
            "1-0",
            channel_id,
            "message.created",
            {"id": 42, "content": "test"},
        )
        self.assertEqual(sent, 1)
        self.assertEqual(
            socket.messages,
            [
                {
                    "v": subscribers.EVENT_VERSION,
                    "id": "1-0",
                    "type": "message.created",
                    "data": {"id": 42, "content": "test"},
                }
            ],
        )

        failing_socket = AsyncMock()
        failing_socket.send_json.side_effect = RuntimeError("socket fermé")
        failing = subscribers.Subscriber(websocket=failing_socket, user_id="failed-user")
        subscribers.subscribe(channel_id, failing)
        await subscribers.broadcast("2-0", channel_id, "message.updated", {"id": 42})
        self.assertNotIn(failing, subscribers._subscribers[channel_id])

    async def test_stream_consumer_broadcasts_and_unsubscribes_departed_member(self):
        channel_id = str(uuid4())
        socket = FakeWebSocket()
        subscriber = subscribers.Subscriber(websocket=socket, user_id="departed-user")
        subscribers.subscribe(channel_id, subscriber)
        event = {
            "channel_id": channel_id,
            "type": "member.left",
            "data": json.dumps(
                {
                    "server_id": str(uuid4()),
                    "member": {"id": "departed-user", "username": "member"},
                }
            ),
        }
        with (
            patch.object(stream_consumer, "client", FakeRedisStream(event)),
            patch.object(stream_consumer, "logger"),
        ):
            with self.assertRaises(asyncio.CancelledError):
                await stream_consumer.consume_forever()

        self.assertEqual(len(socket.messages), 1)
        self.assertNotIn(channel_id, subscribers._subscribers)


if __name__ == "__main__":
    unittest.main(verbosity=2)

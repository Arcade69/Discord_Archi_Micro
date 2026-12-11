import asyncio
import json
import logging
import os
import re

import httpx
from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect, Depends
from fastapi.middleware.cors import CORSMiddleware
from google.auth.transport import requests as g_requests
from google.oauth2 import id_token
from websockets.asyncio.client import connect as ws_connect
from websockets.exceptions import ConnectionClosed
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

CORE_URL = os.getenv("CORE_URL", "http://core:8000")
REALTIME_URL = os.getenv("REALTIME_URL", "http://realtime:8000")
FIREBASE_PROJECT_ID = os.environ["FIREBASE_PROJECT_ID"]
# Origines du front autorisées, séparées par des virgules
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

WS_AUTH_TIMEOUT = 10  # secondes laissées au client pour envoyer son jeton

# Seule route accessible sans token : vérifier qu'un pseudo est libre avant l'inscription.
PUBLIC_ROUTE = re.compile(r"usernames/[^/]+/available")

logger = logging.getLogger("gateway")

app = FastAPI(title="Gateway")
limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
# Le navigateur ne parle qu'à la Gateway : c'est donc ici qu'on gère le CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)
core = httpx.AsyncClient(base_url=CORE_URL, timeout=10.0)
realtime = httpx.AsyncClient(base_url=REALTIME_URL, timeout=10.0)

# Sert à télécharger les certificats publics de Google (mis en cache ensuite).
_google_request = g_requests.Request()


def error(status: int, code: str, message: str) -> Response:
    return Response(status_code=status, media_type="application/json",
                    content=json.dumps({"error": {"code": code, "message": message}}).encode())


def verify_token(token: str) -> dict | None:
    """Vérifie le jeton Firebase (signature, émetteur, audience, expiration).

    Aucune clé secrète n'est nécessaire : seuls les certificats publics de Google servent.
    """
    try:
        claims = id_token.verify_firebase_token(token, _google_request, audience=FIREBASE_PROJECT_ID)
        if not claims:
            return None
        claims["uid"] = claims["sub"]  # le reste du code lit user["uid"]
        return claims
    except Exception as exc:
        logger.warning("token refusé : %s: %s", type(exc).__name__, exc)
        return None


def identity_headers(user: dict) -> dict:
    # Seul l'uid est transmis : aucune donnée personnelle (email, nom) ne circule.
    return {"X-User-Id": user["uid"]}


@app.get("/health")
async def health():
    return {"status": "ok"}


# ---------- WebSocket : relayé vers Realtime ----------

@app.websocket("/ws")
async def ws_relay(ws: WebSocket):
    if ws.headers.get("origin") not in ALLOWED_ORIGINS:
        await ws.close(code=4403)
        return
    await ws.accept()

    # Un navigateur ne peut pas ajouter d'en-tête Authorization à un WebSocket :
    # le premier message doit être {"type": "auth", "token": "<jeton Firebase>"}.
    try:
        first = await asyncio.wait_for(ws.receive_json(), timeout=WS_AUTH_TIMEOUT)
    except (asyncio.TimeoutError, WebSocketDisconnect, ValueError):
        await ws.close(code=4401)
        return
    token = first.get("token") if isinstance(first, dict) and first.get("type") == "auth" else None
    user = await asyncio.to_thread(verify_token, token) if isinstance(token, str) else None
    if user is None:
        await ws.close(code=4401)
        return

    upstream_url = REALTIME_URL.replace("http", "ws", 1) + "/ws"
    try:
        async with ws_connect(upstream_url, additional_headers=identity_headers(user)) as upstream:
            await ws.send_json({"type": "authenticated"})
            await _pipe(ws, upstream)
    except (OSError, ConnectionClosed):
        await _safe_close(ws, 1013)  # Realtime indisponible : réessayer plus tard


async def _pipe(ws: WebSocket, upstream) -> None:
    """Recopie les messages dans les deux sens jusqu'à ce qu'un des deux côtés ferme."""

    async def client_to_upstream():
        while True:
            await upstream.send(await ws.receive_text())

    async def upstream_to_client():
        async for message in upstream:
            await ws.send_text(message)

    tasks = [asyncio.create_task(client_to_upstream()), asyncio.create_task(upstream_to_client())]
    await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    # Si Realtime a fermé avec un code (ex. 4401, 4408), on le transmet au client.
    code = upstream.close_code if upstream.close_code and upstream.close_code >= 4000 else 1000
    await upstream.close()
    await _safe_close(ws, code)


async def _safe_close(ws: WebSocket, code: int) -> None:
    try:
        await ws.close(code=code)
    except (RuntimeError, WebSocketDisconnect):
        pass  # le client est déjà parti

@app.post("/servers", status_code=201)
@limiter.limit("10/minute")
async def create_server_proxy(request: Request):
    return await proxy("servers", request)

@app.post("/servers/{server_id}/channels", status_code=201)
@limiter.limit("30/minute")
async def create_channel_proxy(server_id: str, request: Request):
    return await proxy(f"servers/{server_id}/channels", request)

@app.post("/invitations/join")
@limiter.limit("20/minute")
async def join_invitation_proxy(request: Request):
    return await proxy("invitations/join", request)

@app.post("/channels/{channel_id}/messages", status_code=201)
@limiter.limit("60/minute")
async def send_message_proxy(channel_id: str, request: Request):
    return await proxy(f"channels/{channel_id}/messages", request)
# ---------- HTTP : présence vers Realtime, le reste vers Core ----------

@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(path: str, request: Request):
    # Les routes internes ne sont jamais accessibles depuis l'extérieur.
    first_segment = path.strip("/").split("/", 1)[0].lower()
    if first_segment == "internal":
        return error(404, "not_found", "Ressource introuvable")

    public = request.method == "GET" and PUBLIC_ROUTE.fullmatch(path) is not None

    # Les en-têtes X-User-* envoyés par le client sont supprimés : seule la Gateway
    # a le droit de les définir.
    headers = {k: v for k, v in request.headers.items()
               if k.lower() not in ("host", "authorization") and not k.lower().startswith("x-user-")}

    if not public:
        auth_header = request.headers.get("authorization", "")
        if not auth_header.startswith("Bearer "):
            return error(401, "UNAUTHENTICATED", "Jeton manquant")
        user = await asyncio.to_thread(verify_token, auth_header.removeprefix("Bearer "))
        if user is None:
            return error(401, "UNAUTHENTICATED", "Jeton invalide ou expire")
        headers.update(identity_headers(user))

    target, name = (realtime, "REALTIME") if path == "presence" else (core, "CORE")

    try:
        resp = await target.request(request.method, f"/{path}", params=request.query_params,
                                    headers=headers, content=await request.body())
    except httpx.RequestError:
        return error(502, f"{name}_UNAVAILABLE", "Service indisponible")
    return Response(content=resp.content, status_code=resp.status_code,
                    headers={k: v for k, v in resp.headers.items()
                             if k.lower() not in ("content-length", "transfer-encoding", "connection")})

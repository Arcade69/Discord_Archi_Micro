import asyncio
import contextlib
import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import UUID
import time

import httpx
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from redis.exceptions import RedisError

import core_client
from errors import ERROR_RESPONSES, error_response, register_error_handlers
import health
from observability import RequestContextMiddleware, setup_logging
import presence
import stream_consumer
import subscribers
from redis_client import client as redis
import re
import json
import replay
import events

setup_logging("realtime", os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("realtime")

HEARTBEAT_TIMEOUT = 60  # secondes sans message client avant fermeture
GOING_AWAY = 1001  # code WebSocket standard : « le serveur s'arrête », le client se reconnecte
TYPING_MIN_INTERVAL =2 # secondes entre deux « typing » d'un même utilisateur dans un salon
_last_typing: dict[tuple[str, str], float] = {}

# Tous les WebSockets ouverts sur cette instance, pour les fermer proprement à l'arrêt.
_connections: set[WebSocket] = set()


async def _close_all_websockets() -> None:
    """Appelé dès SIGTERM : on prévient chaque client avec 1001 pour qu'il se reconnecte
    (sur une autre instance) au lieu de subir une coupure brutale."""
    if _connections:
        logger.info("fermeture de %d websocket(s) avant l'arrêt", len(_connections))
    for ws in list(_connections):
        with contextlib.suppress(Exception):
            await ws.close(code=GOING_AWAY)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tâche de fond : lit le stream Redis pendant toute la vie de l'instance.
    consumer = asyncio.create_task(stream_consumer.consume_forever())
    health.install_sigterm_hook(_close_all_websockets)
    try:
        yield
    finally:
        health.state.shutting_down = True
        await _close_all_websockets()
        consumer.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await consumer
        await core_client.close()
        await redis.aclose()


app = FastAPI(title="Realtime", lifespan=lifespan)
app.add_middleware(RequestContextMiddleware)  # request_id (reçu de la Gateway) + logs JSON
register_error_handlers(app)
# /health (liveness) et /ready (readiness : Redis, d'où viennent les événements et la présence)
app.include_router(health.build_router({"redis": redis.ping}))


@app.get("/presence", responses=ERROR_RESPONSES)
async def get_presence(user_ids: str = Query(default="", max_length=4000)):
    """Parmi les ids donnés (séparés par des virgules), renvoie ceux qui sont connectés."""
    ids = [u.strip() for u in user_ids.split(",") if u.strip()]
    try:
        return {"online": await presence.online_among(ids)}
    except RedisError:
        return error_response(503, "presence_unavailable", "Service indisponible")


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    # L'identité a été vérifiée par la Gateway, qui transmet X-User-Id.
    if not ws.headers.get("x-user-id"):
        await ws.close(code=4401)
        return
    try:
        me = await core_client.get_me(ws.headers)
        server_ids = await core_client.get_my_server_ids(ws.headers)
    except httpx.RequestError:
        await ws.close(code=1013)  # Core indisponible : réessayer plus tard
        return
    if me is None:
        await ws.close(code=4401)
        return

    if health.state.shutting_down:
        await ws.close(code=GOING_AWAY)
        return
    await ws.accept()
    _connections.add(ws)
    user_id = me["id"]
    connection_id = uuid.uuid4().hex

    sub = subscribers.Subscriber(websocket=ws, user_id=user_id)
    for server_id in server_ids:
        subscribers.subscribe(server_id, sub)
    if await _renew_presence(user_id, connection_id):
        await _announce_presence(server_ids, user_id, "presence.online")

    try:
        while True:
            try:
                msg = await asyncio.wait_for(ws.receive_json(), timeout=HEARTBEAT_TIMEOUT)
            except asyncio.TimeoutError:
                await ws.close(code=4408)
                return

            # Chaque message du client (ping compris) prolonge sa présence.
            if await _renew_presence(user_id, connection_id):
                await _announce_presence(server_ids, user_id, "presence.online")
            kind = msg.get("type") if isinstance(msg, dict) else None
            if kind == "ping":
                await ws.send_json({"type": "pong", "at": datetime.now(timezone.utc).isoformat()})
            elif kind == "subscribe":
                await _subscribe(ws, sub, msg.get("channel_id"))
            elif kind == "resume":
                await _resume(ws, sub, msg.get("last_id"))
            elif kind == "typing":
                await _typing(sub, me["username"], msg.get("channel_id"))
    except WebSocketDisconnect:
        pass
    except RuntimeError:
        # Le WebSocket a été fermé par _close_all_websockets pendant l'arrêt.
        if not health.state.shutting_down:
            raise
    finally:
        _connections.discard(ws)
        subscribers.unsubscribe_all(sub)
        for key in [k for k in _last_typing if k[0] == user_id]:
            _last_typing.pop(key, None)
        with contextlib.suppress(RedisError):
            if await presence.disconnected(user_id, connection_id):
                await _announce_presence(server_ids, user_id, "presence.offline")

async def _subscribe(ws: WebSocket, sub: subscribers.Subscriber, raw_channel_id) -> None:
    try:
        channel_id = str(UUID(str(raw_channel_id)))
    except ValueError:
        await ws.send_json({"type": "error", "code": "validation_error"})
        return
    # Core est la seule source de vérité sur les membres d'un serveur.
    try:
        allowed = await core_client.can_access_channel(ws.headers, channel_id)
    except httpx.RequestError:
        await ws.send_json({"type": "error", "code": "core_unavailable"})
        return
    if not allowed:
        await ws.send_json({"type": "error", "code": "not_found"})
        return
    subscribers.subscribe(channel_id, sub)
    await ws.send_json({"type": "subscribed", "channel_id": channel_id})

async def _resume(ws: WebSocket, sub: subscribers.Subscriber, last_id) -> None:
    if not isinstance(last_id, str) or not re.fullmatch(r"\d+-\d+", last_id):
        await ws.send_json({"type": "error", "code": "validation_error"})
        return
    try:
        events = await replay.events_since(last_id, subscribers.channels_of(sub))
    except RedisError:
        await ws.send_json({"type": "resume_failed"})
        return
    if events is None:
        await ws.send_json({"type": "resume_failed"})
        return
    for entry_id, fields in events:
        await ws.send_json({"v": 1, "id": entry_id, "type": fields["type"],
                            "data": json.loads(fields["data"])})
    await ws.send_json({"type": "resumed"})

async def _renew_presence(user_id: str, connection_id: str) -> bool:
    """Renouvelle la présence. True si l'utilisateur vient de passer en ligne."""
    try:
        return await presence.touch(user_id, connection_id)
    except RedisError as exc:
        logger.warning("présence non mise à jour : %s", exc)
        return False

async def _announce_presence(server_ids: list[str], user_id: str, event_type: str) -> None:
    """Publie presence.online / presence.offline pour chaque serveur de l'utilisateur."""
    for server_id in server_ids:
        await events.publish(server_id, event_type, {"user_id": user_id})

async def _typing(sub: subscribers.Subscriber, username: str, raw_channel_id) -> None:
    """Prévient les autres abonnés du salon que l'utilisateur est en train d'écrire."""
    try:
        channel_id = str(UUID(str(raw_channel_id)))
    except ValueError:
        return

    if channel_id not in subscribers.channels_of(sub):
        return

    key = (sub.user_id, channel_id)
    now = time.monotonic()
    if now - _last_typing.get(key, 0) < TYPING_MIN_INTERVAL:
        return
    _last_typing[key] = now

    await subscribers.broadcast_except(
        sub,
        channel_id,
        "typing",
        {"channel_id": channel_id, "user_id": sub.user_id, "username": username},
    )
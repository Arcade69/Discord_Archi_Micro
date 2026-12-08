import asyncio
import contextlib
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import UUID

import httpx
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError

import core_client
import presence
import stream_consumer
import subscribers

logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("realtime")

HEARTBEAT_TIMEOUT = 60  # secondes sans message client avant fermeture


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tâche de fond : lit le stream Redis pendant toute la vie de l'instance.
    consumer = asyncio.create_task(stream_consumer.consume_forever())
    try:
        yield
    finally:
        consumer.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await consumer


app = FastAPI(title="Realtime", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/presence")
async def get_presence(user_ids: str = Query(default="", max_length=4000)):
    """Parmi les ids donnés (séparés par des virgules), renvoie ceux qui sont connectés."""
    ids = [u.strip() for u in user_ids.split(",") if u.strip()]
    try:
        return {"online": await presence.online_among(ids)}
    except RedisError:
        return JSONResponse({"error": {"code": "presence_unavailable", "message": "Service indisponible"}},
                            status_code=503)


async def _touch(user_id: str, connection_id: str) -> None:
    # Une panne de Redis ne doit pas couper le WebSocket : la présence sera juste fausse un moment.
    try:
        await presence.touch(user_id, connection_id)
    except RedisError as exc:
        logger.warning("présence non mise à jour : %s", exc)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    # L'identité a été vérifiée par la Gateway, qui transmet X-User-Id.
    if not ws.headers.get("x-user-id"):
        await ws.close(code=4401)
        return
    try:
        me = await core_client.get_me(ws.headers)
    except httpx.RequestError:
        await ws.close(code=1013)  # Core indisponible : réessayer plus tard
        return
    if me is None:
        await ws.close(code=4401)
        return

    await ws.accept()
    user_id = me["id"]
    connection_id = uuid.uuid4().hex
    sub = subscribers.Subscriber(websocket=ws, user_id=user_id)
    await _touch(user_id, connection_id)
    try:
        while True:
            try:
                msg = await asyncio.wait_for(ws.receive_json(), timeout=HEARTBEAT_TIMEOUT)
            except asyncio.TimeoutError:
                await ws.close(code=4408)
                return

            # Chaque message du client (ping compris) prolonge sa présence.
            await _touch(user_id, connection_id)
            kind = msg.get("type") if isinstance(msg, dict) else None
            if kind == "ping":
                await ws.send_json({"type": "pong", "at": datetime.now(timezone.utc).isoformat()})
            elif kind == "subscribe":
                await _subscribe(ws, sub, msg.get("channel_id"))
    except WebSocketDisconnect:
        pass
    finally:
        subscribers.unsubscribe_all(sub)
        with contextlib.suppress(RedisError):
            await presence.disconnected(user_id, connection_id)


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

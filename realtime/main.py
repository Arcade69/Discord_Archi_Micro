import asyncio
import logging
from datetime import datetime, timezone
from uuid import UUID

import httpx
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

import core_client
import presence
import subscribers

logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = FastAPI(title="Realtime")

HEARTBEAT_TIMEOUT = 60  # secondes sans message client avant fermeture


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/presence")
async def get_presence(user_ids: str = Query(default="", max_length=4000)):
    """Parmi les ids donnés (séparés par des virgules), renvoie ceux qui sont connectés."""
    ids = [u.strip() for u in user_ids.split(",") if u.strip()]
    return {"online": presence.online_among(ids)}


class Event(BaseModel):
    channel_id: str
    type: str
    data: dict


@app.post("/internal/events", status_code=202)
async def receive_event(event: Event):
    """Appelé par Core après chaque changement. Jamais exposé par la Gateway."""
    sent = await subscribers.broadcast(event.channel_id, event.type, event.data)
    return {"delivered": sent}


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
    sub = subscribers.Subscriber(websocket=ws, user_id=user_id)
    presence.connected(user_id)
    try:
        while True:
            try:
                msg = await asyncio.wait_for(ws.receive_json(), timeout=HEARTBEAT_TIMEOUT)
            except asyncio.TimeoutError:
                await ws.close(code=4408)
                return

            kind = msg.get("type") if isinstance(msg, dict) else None
            if kind == "ping":
                await ws.send_json({"type": "pong", "at": datetime.now(timezone.utc).isoformat()})
            elif kind == "subscribe":
                await _subscribe(ws, sub, msg.get("channel_id"))
    except WebSocketDisconnect:
        pass
    finally:
        subscribers.unsubscribe_all(sub)
        presence.disconnected(user_id)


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

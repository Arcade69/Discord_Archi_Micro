import asyncio
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.auth.security import origin_allowed
from app.auth.sessions import SESSION_COOKIE, authenticate_token
from app.communities.permissions import get_membership
from app.database.connection import get_pool
from app.realtime import events, presence

router = APIRouter(tags=["realtime"])

HEARTBEAT_TIMEOUT = 60  # secondes sans message client avant fermeture


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    pool = get_pool(ws)
    if not origin_allowed(ws.headers.get("origin")):
        await ws.close(code=4403)
        return
    token = ws.cookies.get(SESSION_COOKIE)
    user = await authenticate_token(pool, token)
    if user is None:
        await ws.close(code=4401)
        return

    await ws.accept()
    sub = events.Subscriber(websocket=ws, user_id=user.id)
    presence.connected(user.id)
    try:
        while True:
            try:
                msg = await asyncio.wait_for(ws.receive_json(), timeout=HEARTBEAT_TIMEOUT)
            except asyncio.TimeoutError:
                await ws.close(code=4408)
                return

            # Session révoquée ou expirée : fermeture.
            if await authenticate_token(pool, token) is None:
                await ws.close(code=4401)
                return

            kind = msg.get("type") if isinstance(msg, dict) else None
            if kind == "ping":
                await ws.send_json({"type": "pong", "at": datetime.now(timezone.utc).isoformat()})
            elif kind == "subscribe":
                await _subscribe(pool, ws, sub, msg.get("channel_id"))
    except WebSocketDisconnect:
        pass
    finally:
        events.unsubscribe_all(sub)
        presence.disconnected(user.id)


async def _subscribe(pool, ws: WebSocket, sub: events.Subscriber, raw_channel_id) -> None:
    try:
        channel_id = UUID(str(raw_channel_id))
    except ValueError:
        await ws.send_json({"type": "error", "code": "validation_error"})
        return
    server_id = await pool.fetchval("SELECT server_id FROM channels WHERE id = $1", channel_id)
    if server_id is None or await get_membership(pool, server_id, sub.user_id) is None:
        await ws.send_json({"type": "error", "code": "not_found"})
        return
    events.subscribe(channel_id, sub)
    await ws.send_json({"type": "subscribed", "channel_id": str(channel_id)})

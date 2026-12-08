import logging
from collections import defaultdict
from dataclasses import dataclass
from uuid import UUID

from fastapi import WebSocket

logger = logging.getLogger("app.realtime")

EVENT_VERSION = 1


@dataclass(eq=False)
class Subscriber:
    websocket: WebSocket
    user_id: UUID


# channel_id -> abonnés (état local à l'instance)
_subscribers: dict[UUID, set[Subscriber]] = defaultdict(set)


def subscribe(channel_id: UUID, sub: Subscriber) -> None:
    _subscribers[channel_id].add(sub)


def unsubscribe_all(sub: Subscriber) -> None:
    for channel_id in list(_subscribers):
        _subscribers[channel_id].discard(sub)
        if not _subscribers[channel_id]:
            del _subscribers[channel_id]


async def publish(pool, channel_id: UUID, event_type: str, data: dict) -> None:
    """Diffuse aux abonnés du salon dont l'appartenance est revérifiée à chaque distribution."""
    subs = list(_subscribers.get(channel_id, ()))
    if not subs:
        return
    payload = {"v": EVENT_VERSION, "type": event_type, "data": data}
    for sub in subs:
        try:
            allowed = await pool.fetchval(
                """
                SELECT 1 FROM channels c
                JOIN server_members m ON m.server_id = c.server_id AND m.user_id = $2
                WHERE c.id = $1
                """,
                channel_id, sub.user_id,
            )
            if not allowed:
                unsubscribe_all(sub)
                continue
            await sub.websocket.send_json(payload)
        except Exception:
            # Les événements peuvent être perdus : le client recharge l'historique à la reconnexion.
            logger.warning("distribution échouée, abonné retiré")
            unsubscribe_all(sub)

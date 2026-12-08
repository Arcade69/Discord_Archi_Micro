import logging
from collections import defaultdict
from dataclasses import dataclass

from fastapi import WebSocket

logger = logging.getLogger("realtime.subscribers")

EVENT_VERSION = 1


@dataclass(eq=False)
class Subscriber:
    websocket: WebSocket
    user_id: str


# channel_id -> abonnés (état local à l'instance)
_subscribers: dict[str, set[Subscriber]] = defaultdict(set)


def subscribe(channel_id: str, sub: Subscriber) -> None:
    _subscribers[channel_id].add(sub)


def unsubscribe_all(sub: Subscriber) -> None:
    for channel_id in list(_subscribers):
        _subscribers[channel_id].discard(sub)
        if not _subscribers[channel_id]:
            del _subscribers[channel_id]


async def broadcast(channel_id: str, event_type: str, data: dict) -> int:
    """Envoie l'événement à tous les abonnés du salon. Les droits ont été vérifiés par Core à l'abonnement."""
    payload = {"v": EVENT_VERSION, "type": event_type, "data": data}
    sent = 0
    for sub in list(_subscribers.get(channel_id, ())):
        try:
            await sub.websocket.send_json(payload)
            sent += 1
        except Exception:
            # Les événements peuvent être perdus : le client recharge l'historique à la reconnexion.
            logger.warning("distribution échouée, abonné retiré")
            unsubscribe_all(sub)
    return sent

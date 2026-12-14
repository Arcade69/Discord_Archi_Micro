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


def unsubscribe_user(channel_id: str, user_id: str) -> None:
    subscribers = _subscribers.get(channel_id)
    if subscribers is None:
        return
    _subscribers[channel_id] = {
        subscriber for subscriber in subscribers if subscriber.user_id != user_id
    }
    if not _subscribers[channel_id]:
        del _subscribers[channel_id]


def unsubscribe_channel(channel_id: str) -> None:
    _subscribers.pop(channel_id, None)


async def broadcast(event_id: str, channel_id: str, event_type: str, data: dict) -> int:
    """Envoie l'événement à tous les abonnés du salon de cette instance.

    Les droits ont été vérifiés par Core à l'abonnement. event_id est l'id de l'entrée
    dans le stream Redis : le client peut le garder pour un futur rattrapage (US-20).
    """
    payload = {"v": EVENT_VERSION, "id": event_id, "type": event_type, "data": data}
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

def channels_of(sub: Subscriber) -> set[str]:
    return {cid for cid, subs in _subscribers.items() if sub in subs}

async def broadcast_except(sender, channel_id, event_type, data):
    payload = {"v": EVENT_VERSION, "id": None, "type": event_type, "data": data}
    for sub in list(_subscribers.get(channel_id, ())):
        if sub is sender:
            continue
        try:
            await sub.websocket.send_json(payload)
        except Exception:
            unsubscribe_all(sub)
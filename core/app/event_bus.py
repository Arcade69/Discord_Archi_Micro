import json
import logging
from uuid import UUID

import redis.asyncio as redis
from redis.exceptions import RedisError

from app.config import get_settings
from app.observability import get_request_id

logger = logging.getLogger("app.event_bus")

# Stream Redis lu par toutes les instances de Realtime.
STREAM = "discord:events"
# On garde environ les 10 000 derniers événements (assez pour un rattrapage court).
STREAM_MAXLEN = 10_000

_client: redis.Redis | None = None


def _redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.from_url(
            get_settings().redis_url, socket_connect_timeout=1, socket_timeout=1
        )
    return _client


async def ping() -> None:
    """Vérification de /ready : lève une exception si Redis ne répond pas."""
    await _redis().ping()


async def close() -> None:
    """Fermé à l'arrêt du service (fin du lifespan)."""
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def publish(channel_id: UUID, event_type: str, data: dict) -> None:
    """Ajoute un événement au stream Redis (XADD). Appelé après le commit en base.

    Si Redis est indisponible, on écrit un warning dans les logs. Le message reste
    enregistré en base : le client le retrouvera en rechargeant l'historique.
    """
    fields = {"channel_id": str(channel_id), "type": event_type, "data": json.dumps(data)}
    # Le request_id voyage avec l'événement : les logs de Realtime pourront le reprendre.
    request_id = get_request_id()
    if request_id:
        fields["request_id"] = request_id
    try:
        await _redis().xadd(STREAM, fields, maxlen=STREAM_MAXLEN, approximate=True)
    except RedisError as exc:
        logger.warning("événement %s non publié dans redis : %s", event_type, exc)

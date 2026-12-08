import logging
from uuid import UUID

import httpx

from app.config import get_settings

logger = logging.getLogger("app.realtime_client")


async def publish(channel_id: UUID, event_type: str, data: dict) -> None:
    """Envoie un événement au service Realtime (POST /internal/events), après le commit.

    En cas d'échec, on écrit un warning dans les logs. Le message reste enregistré en base :
    le client le retrouvera en rechargeant l'historique.
    """
    payload = {"channel_id": str(channel_id), "type": event_type, "data": data}
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.post(f"{get_settings().realtime_url}/internal/events", json=payload)
            resp.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("événement %s non transmis à realtime : %s", event_type, exc)

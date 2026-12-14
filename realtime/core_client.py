import os

import httpx
import logging

from observability import REQUEST_ID_HEADER, get_request_id

CORE_URL = os.getenv("CORE_URL", "http://core:8000")

_client = httpx.AsyncClient(base_url=CORE_URL, timeout=5.0)

logger = logging.getLogger("realtime.core_client")

async def close() -> None:
    await _client.aclose()


def _identity(headers) -> dict:
    """Recopie l'identité transmise par la Gateway pour appeler Core au nom de l'utilisateur."""
    return {"x-user-id": headers.get("x-user-id", ""), REQUEST_ID_HEADER: get_request_id() or ""}

async def get_me(headers) -> dict | None:
    resp = await _client.get("/me", headers=_identity(headers))
    return resp.json() if resp.status_code == 200 else None


async def can_access_channel(headers, channel_id: str) -> bool:
    resp = await _client.get(f"/internal/channels/{channel_id}/access", headers=_identity(headers))
    return resp.status_code == 200

async def get_my_server_ids(headers) -> list[str]:
    resp = await _client.get("/internal/users/me/servers", headers=_identity(headers))
    if resp.status_code != 200:
        logger.warning("liste des serveurs indisponible (statut %s)", resp.status_code)
        return []
    return resp.json()["server_ids"]


async def can_access_server(headers, server_id: str) -> bool:
    resp = await _client.get(f"/internal/servers/{server_id}/access", headers=_identity(headers))
    return resp.status_code == 200
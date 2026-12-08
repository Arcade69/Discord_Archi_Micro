import os

import httpx

CORE_URL = os.getenv("CORE_URL", "http://core:8000")

_client = httpx.AsyncClient(base_url=CORE_URL, timeout=5.0)


def _identity(headers) -> dict:
    """Recopie l'identité transmise par la Gateway pour appeler Core au nom de l'utilisateur."""
    return {k: headers.get(k, "") for k in ("x-user-id", "x-user-email", "x-user-name")}


async def get_me(headers) -> dict | None:
    resp = await _client.get("/me", headers=_identity(headers))
    return resp.json() if resp.status_code == 200 else None


async def can_access_channel(headers, channel_id: str) -> bool:
    resp = await _client.get(f"/internal/channels/{channel_id}/access", headers=_identity(headers))
    return resp.status_code == 200

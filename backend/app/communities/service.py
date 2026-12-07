import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

import asyncpg

from app.communities import permissions, repository
from app.database.connection import transaction
from app.errors import AppError


async def create_server(pool: asyncpg.Pool, owner_id: UUID, name: str, default_channel: str = "general") -> dict:
    async with transaction(pool) as conn:
        server = await repository.insert_server(conn, name, owner_id)
        channel = await repository.insert_channel(conn, server["id"], default_channel)
    return {**dict(server), "channels": [dict(channel)]}


async def create_channel(pool, user_id: UUID, server_id: UUID, name: str) -> dict:
    await permissions.require_owner(pool, server_id, user_id)
    try:
        async with transaction(pool) as conn:
            channel = await repository.insert_channel(conn, server_id, name)
    except asyncpg.UniqueViolationError:
        raise AppError(409, "conflict", "Ce nom de salon existe déjà")
    return dict(channel)


async def create_invitation(
    pool, user_id: UUID, server_id: UUID, expires_in: int | None, max_uses: int | None
) -> dict:
    await permissions.require_owner(pool, server_id, user_id)
    code = secrets.token_urlsafe(9)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in) if expires_in else None
    await repository.insert_invitation(pool, code, server_id, user_id, expires_at, max_uses)
    return {"code": code, "expires_at": expires_at, "max_uses": max_uses}


async def join_server(pool, user_id: UUID, code: str) -> dict:
    async with transaction(pool) as conn:
        server_id = await repository.consume_invitation(conn, code)
        if server_id is None:
            raise AppError(404, "invalid_invitation", "Invitation invalide ou expirée")
        await repository.add_member(conn, server_id, user_id)
    return {"server_id": server_id}


async def list_my_servers(pool, user_id: UUID) -> list[dict]:
    return [dict(r) for r in await repository.list_servers(pool, user_id)]


async def list_server_channels(pool, user_id: UUID, server_id: UUID) -> list[dict]:
    await permissions.require_member(pool, server_id, user_id)
    return [dict(r) for r in await repository.list_channels(pool, server_id)]

from uuid import UUID

import asyncpg

from app.errors import forbidden, not_found


async def get_membership(pool: asyncpg.Pool | asyncpg.Connection, server_id: UUID, user_id: UUID) -> str | None:
    return await pool.fetchval(
        "SELECT role FROM server_members WHERE server_id = $1 AND user_id = $2", server_id, user_id
    )


async def require_member(pool, server_id: UUID, user_id: UUID) -> str:
    role = await get_membership(pool, server_id, user_id)
    if role is None:
        # Même réponse qu'un serveur inexistant pour ne pas révéler son existence.
        raise not_found("Serveur introuvable")
    return role


async def require_owner(pool, server_id: UUID, user_id: UUID) -> None:
    if await require_member(pool, server_id, user_id) != "owner":
        raise forbidden("Réservé au propriétaire")


async def require_channel_access(pool, channel_id: UUID, user_id: UUID) -> UUID:
    """Retourne l'id du serveur si l'utilisateur est membre du serveur du salon."""
    server_id = await pool.fetchval(
        """
        SELECT c.server_id FROM channels c
        JOIN server_members m ON m.server_id = c.server_id AND m.user_id = $2
        WHERE c.id = $1
        """,
        channel_id, user_id,
    )
    if server_id is None:
        raise not_found("Salon introuvable")
    return server_id

from datetime import datetime
from uuid import UUID

import asyncpg


async def insert_server(conn: asyncpg.Connection, name: str, owner_id: UUID) -> asyncpg.Record:
    server = await conn.fetchrow(
        "INSERT INTO servers (name, owner_id) VALUES ($1, $2) RETURNING id, name, owner_id, created_at",
        name, owner_id,
    )
    await conn.execute(
        "INSERT INTO server_members (server_id, user_id, role) VALUES ($1, $2, 'owner')",
        server["id"], owner_id,
    )
    return server


async def insert_channel(conn, server_id: UUID, name: str) -> asyncpg.Record:
    return await conn.fetchrow(
        "INSERT INTO channels (server_id, name) VALUES ($1, $2) RETURNING id, server_id, name, created_at",
        server_id, name,
    )


async def list_servers(pool, user_id: UUID) -> list[asyncpg.Record]:
    return await pool.fetch(
        """
        SELECT s.id, s.name, s.owner_id, m.role FROM servers s
        JOIN server_members m ON m.server_id = s.id WHERE m.user_id = $1 ORDER BY s.created_at
        """,
        user_id,
    )


async def list_channels(pool, server_id: UUID) -> list[asyncpg.Record]:
    return await pool.fetch(
        "SELECT id, server_id, name FROM channels WHERE server_id = $1 ORDER BY created_at", server_id
    )


async def insert_invitation(
    pool, code: str, server_id: UUID, created_by: UUID, expires_at: datetime | None, max_uses: int | None
) -> None:
    await pool.execute(
        "INSERT INTO invitations (code, server_id, created_by, expires_at, max_uses) VALUES ($1,$2,$3,$4,$5)",
        code, server_id, created_by, expires_at, max_uses,
    )


async def consume_invitation(conn: asyncpg.Connection, code: str) -> UUID | None:
    """Incrémente atomiquement l'usage d'une invitation valide ; retourne l'id du serveur."""
    return await conn.fetchval(
        """
        UPDATE invitations SET uses = uses + 1
        WHERE code = $1
          AND (expires_at IS NULL OR expires_at > now())
          AND (max_uses IS NULL OR uses < max_uses)
        RETURNING server_id
        """,
        code,
    )


async def add_member(conn, server_id: UUID, user_id: UUID) -> bool:
    result = await conn.execute(
        "INSERT INTO server_members (server_id, user_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
        server_id, user_id,
    )
    return result.endswith("1")

async def update_channel(conn, channel_id: UUID, name: str) -> asyncpg.Record | None:
    """Renomme un channel. Retourne le record mis à jour ou None si pas trouvé."""
    return await conn.fetchrow(
        "UPDATE channels SET name = $2 WHERE id = $1 RETURNING id, server_id, name, created_at",
        channel_id, name,
    )

async def delete_channel(conn, channel_id: UUID) -> bool:
    """Supprime un channel. Retourne True si supprimé, False si introuvable."""
    result = await conn.execute("DELETE FROM channels WHERE id = $1", channel_id)
    return result.endswith("1")

async def list_members(pool, server_id: UUID) -> list[asyncpg.Record]:
    """Liste les membres d'un serveur avec leur rôle et date d'arrivée."""
    return await pool.fetch(
        """
        SELECT u.id, u.username, m.role, m.joined_at
        FROM server_members m
        JOIN users u ON u.id = m.user_id
        WHERE m.server_id = $1
        ORDER BY 
            CASE m.role WHEN 'owner' THEN 0 ELSE 1 END,
            m.joined_at
        """,
        server_id,
    )

async def remove_member(conn, server_id: UUID, user_id: UUID) -> bool:
    """Supprime un membre du serveur. Retourne True si supprimé, False si introuvable."""
    result = await conn.execute(
        "DELETE FROM server_members WHERE server_id = $1 AND user_id = $2",
        server_id, user_id,
    )
    return result.endswith("1")

async def update_member_role(conn, server_id: UUID, user_id: UUID, role: str) -> bool:
    """Change le rôle d'un membre (owner/member). Retourne True si modifié, False si introuvable."""
    result = await conn.execute(
        "UPDATE server_members SET role = $3 WHERE server_id = $1 AND user_id = $2",
        server_id, user_id, role,
    )
    return result.endswith("1")

async def leave_server(conn, server_id: UUID, user_id: UUID) -> bool:
    """Fait quitter un serveur à un membre. Retourne False si owner (interdit), True si parti."""
    role = await conn.fetchval(
        "SELECT role FROM server_members WHERE server_id = $1 AND user_id = $2",
        server_id, user_id,
    )
    if role == "owner":
        return False  # L'owner ne peut pas partir via leave (doit transférer ou supprimer)
    result = await conn.execute(
        "DELETE FROM server_members WHERE server_id = $1 AND user_id = $2",
        server_id, user_id,
    )
    return result.endswith("1")

async def get_member_role(pool, server_id: UUID, user_id: UUID) -> str | None:
    """Retourne le rôle d'un membre ('owner' ou 'member') ou None si pas membre."""
    return await pool.fetchval(
        "SELECT role FROM server_members WHERE server_id = $1 AND user_id = $2",
        server_id, user_id,
    )
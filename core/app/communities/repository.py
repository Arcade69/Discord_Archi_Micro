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


async def consume_invitation(conn: asyncpg.Connection, code: str, user_id: UUID) -> asyncpg.Record | None:
    """Ajoute l'utilisateur et consomme une invitation valide uniquement au premier ajout."""
    return await conn.fetchrow(
        """
        WITH invitation AS (
            SELECT server_id
            FROM invitations
            WHERE code = $1
            FOR UPDATE
        ),
        existing_member AS (
            SELECT i.server_id
            FROM invitation i
            JOIN server_members m
              ON m.server_id = i.server_id AND m.user_id = $2
        ),
        added_member AS (
            INSERT INTO server_members (server_id, user_id)
            SELECT i.server_id, $2
            FROM invitations i
            WHERE i.code = $1
              AND (i.expires_at IS NULL OR i.expires_at > now())
              AND (i.max_uses IS NULL OR i.uses < i.max_uses)
              AND NOT EXISTS (
                  SELECT 1
                  FROM existing_member e
                  WHERE e.server_id = i.server_id
              )
            ON CONFLICT DO NOTHING
            RETURNING server_id
        ),
        consumed_invitation AS (
            UPDATE invitations i
            SET uses = uses + 1
            FROM added_member
            WHERE i.code = $1
            RETURNING i.server_id
        )
        SELECT
            i.server_id,
            EXISTS (SELECT 1 FROM added_member) AS added
        FROM invitation i
        WHERE EXISTS (SELECT 1 FROM existing_member)
           OR EXISTS (SELECT 1 FROM consumed_invitation)
        """,
        code,
        user_id,
    )


async def get_member(conn, server_id: UUID, user_id: UUID) -> asyncpg.Record | None:
    return await conn.fetchrow(
        """
        SELECT u.id, u.username, m.role, m.joined_at
        FROM server_members m
        JOIN users u ON u.id = m.user_id
        WHERE m.server_id = $1 AND m.user_id = $2
        """,
        server_id,
        user_id,
    )

async def update_channel(
    conn, server_id: UUID, channel_id: UUID, name: str
) -> asyncpg.Record | None:
    return await conn.fetchrow(
        """
        UPDATE channels
        SET name = $3
        WHERE server_id = $1 AND id = $2
        RETURNING id, server_id, name, created_at
        """,
        server_id,
        channel_id,
        name,
    )

async def delete_channel(conn, server_id: UUID, channel_id: UUID) -> bool:
    result = await conn.execute(
        "DELETE FROM channels WHERE server_id = $1 AND id = $2",
        server_id,
        channel_id,
    )
    return result.endswith("1")

async def list_members(pool, server_id: UUID) -> list[asyncpg.Record]:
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
    result = await conn.execute(
        "DELETE FROM server_members WHERE server_id = $1 AND user_id = $2",
        server_id, user_id,
    )
    return result.endswith("1")

async def update_member_role(conn, server_id: UUID, user_id: UUID, role: str) -> bool:
    result = await conn.execute(
        "UPDATE server_members SET role = $3 WHERE server_id = $1 AND user_id = $2",
        server_id, user_id, role,
    )
    return result.endswith("1")

async def leave_server(conn, server_id: UUID, user_id: UUID) -> bool:
    result = await conn.execute(
        "DELETE FROM server_members WHERE server_id = $1 AND user_id = $2",
        server_id, user_id,
    )
    return result.endswith("1")

async def get_member_role(pool, server_id: UUID, user_id: UUID) -> str | None:
    return await pool.fetchval(
        "SELECT role FROM server_members WHERE server_id = $1 AND user_id = $2",
        server_id, user_id,
    )

async def update_server(conn, server_id: UUID, name: str) -> asyncpg.Record | None:
    return await conn.fetchrow(
        "UPDATE servers SET name = $2 WHERE id = $1 RETURNING id, name, owner_id, created_at",
        server_id, name,
    )

async def delete_server(conn, server_id: UUID) -> bool:
    result = await conn.execute("DELETE FROM servers WHERE id = $1", server_id)
    return result.endswith("1")

async def create_friendship(conn, user_id: UUID, friend_id: UUID) -> asyncpg.Record:
    return await conn.fetchrow(
        """
        INSERT INTO friendships (user_id, friend_id, status) 
        VALUES ($1, $2, 'pending') 
        ON CONFLICT (user_id, friend_id) DO NOTHING
        RETURNING id, user_id, friend_id, status, created_at
        """,
        user_id, friend_id,
    )

async def accept_friendship(conn, user_id: UUID, friend_id: UUID) -> asyncpg.Record | None:
    async with conn.transaction():
        await conn.execute(
            "UPDATE friendships SET status = 'accepted' WHERE user_id = $1 AND friend_id = $2",
            friend_id, user_id,
        )
        return await conn.fetchrow(
            """
            INSERT INTO friendships (user_id, friend_id, status) 
            VALUES ($1, $2, 'accepted') 
            ON CONFLICT (user_id, friend_id) DO UPDATE SET status = 'accepted'
            RETURNING id, user_id, friend_id, status, created_at
            """,
            user_id, friend_id,
        )

async def list_friends(pool, user_id: UUID) -> list[asyncpg.Record]:
    return await pool.fetch(
        """
        SELECT u.id, u.username, f.status, f.created_at
        FROM friendships f
        JOIN users u ON u.id = f.friend_id
        WHERE f.user_id = $1 AND f.status = 'accepted'
        ORDER BY u.username
        """,
        user_id,
    )
async def list_pending_requests(pool, user_id: UUID) -> list[asyncpg.Record]:
    return await pool.fetch(
        """
        SELECT u.id, u.username, f.created_at
        FROM friendships f
        JOIN users u ON u.id = f.user_id
        WHERE f.friend_id = $1 AND f.status = 'pending'
        ORDER BY f.created_at DESC
        """,
        user_id,
    )


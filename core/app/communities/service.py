import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

import asyncpg

from app import event_bus as events
from app.communities import permissions, repository
from app.database.connection import transaction
from app.errors import AppError, not_found


async def create_server(pool: asyncpg.Pool, owner_id: UUID, name: str, default_channel: str = "general") -> dict:
    async with transaction(pool) as conn:
        server = await repository.insert_server(conn, name, owner_id)
        channel = await repository.insert_channel(conn, server["id"], default_channel)
    data = {
        "id": str(server["id"]),
        "name": server["name"],
        "owner_id": str(server["owner_id"]),
        "created_at": server["created_at"].isoformat(),
    }
    await events.publish(channel["id"], "server.created", data)
    return {**data, "channels": [{**dict(channel), "id": str(channel["id"]), "server_id": str(channel["server_id"])}]}

async def create_channel(pool, user_id: UUID, server_id: UUID, name: str) -> dict:
    await permissions.require_owner(pool, server_id, user_id)
    try:
        async with transaction(pool) as conn:
            channel = await repository.insert_channel(conn, server_id, name)
            channels = await repository.list_channels(conn, server_id)
    except asyncpg.UniqueViolationError:
        raise AppError(409, "conflict", "Ce nom de salon existe déjà")
    data = {
        "id": str(channel["id"]),
        "server_id": str(channel["server_id"]),
        "name": channel["name"],
        "created_at": channel["created_at"].isoformat(),
    }
    for recipient in channels:
        await events.publish(recipient["id"], "channel.created", data)
    return data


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
        joined = await repository.consume_invitation(conn, code, user_id)
        if joined is None:
            raise AppError(404, "invalid_invitation", "Invitation invalide ou expirée")
        server_id = joined["server_id"]
        member = await repository.get_member(conn, server_id, user_id) if joined["added"] else None
        channels = await repository.list_channels(conn, server_id) if member is not None else []

    if member is not None:
        data = {
            "server_id": str(server_id),
            "member": {
                "id": str(member["id"]),
                "username": member["username"],
                "role": member["role"],
                "joined_at": member["joined_at"].isoformat(),
            },
        }
        for channel in channels:
            await events.publish(channel["id"], "member.joined", data)

    return {"server_id": server_id}


async def list_my_servers(pool, user_id: UUID) -> list[dict]:
    return [dict(r) for r in await repository.list_servers(pool, user_id)]


async def list_server_channels(pool, user_id: UUID, server_id: UUID) -> list[dict]:
    await permissions.require_member(pool, server_id, user_id)
    return [dict(r) for r in await repository.list_channels(pool, server_id)]

async def rename_channel(pool, user_id: UUID, server_id: UUID, channel_id: UUID, name: str) -> dict:
    await permissions.require_owner(pool, server_id, user_id)
    try:
        async with transaction(pool) as conn:
            channel = await repository.update_channel(conn, server_id, channel_id, name)
            channels = await repository.list_channels(conn, server_id)
    except asyncpg.UniqueViolationError:
        raise AppError(409, "conflict", "Ce nom de salon existe déjà")
    if channel is None:
        raise AppError(404, "not_found", "Salon introuvable")
    data = {
        "id": str(channel["id"]),
        "server_id": str(channel["server_id"]),
        "name": channel["name"],
        "created_at": channel["created_at"].isoformat(),
    }
    for recipient in channels:
        await events.publish(recipient["id"], "channel.updated", data)
    return data

async def delete_channel(pool, user_id: UUID, server_id: UUID, channel_id: UUID) -> None:
    await permissions.require_owner(pool, server_id, user_id)
    async with transaction(pool) as conn:
        channels = await repository.list_channels(conn, server_id)
        deleted = await repository.delete_channel(conn, server_id, channel_id)
    if not deleted:
        raise AppError(404, "not_found", "Salon introuvable")
    data = {"id": str(channel_id), "server_id": str(server_id)}
    recipients = {channel["id"] for channel in channels}
    recipients.add(channel_id)
    for recipient_id in recipients:
        await events.publish(recipient_id, "channel.deleted", data)

async def list_members(pool, user_id: UUID, server_id: UUID) -> list[dict]:
    await permissions.require_member(pool, server_id, user_id)
    return [dict(r) for r in await repository.list_members(pool, server_id)]

async def kick_member(pool, actor_id: UUID, server_id: UUID, target_id: UUID) -> None:
    await permissions.require_owner(pool, server_id, actor_id)
    if actor_id == target_id:
        raise AppError(400, "self_kick", "Impossible de s'expulser soi-même")
    async with transaction(pool) as conn:
        member = await repository.get_member(conn, server_id, target_id)
        if member is None:
            raise not_found("Membre introuvable")
        channels = await repository.list_channels(conn, server_id)
        removed = await repository.remove_member(conn, server_id, target_id)
    if not removed:
        raise AppError(404, "not_found", "Membre introuvable")
    data = {
        "server_id": str(server_id),
        "member": {
            "id": str(member["id"]),
            "username": member["username"],
            "role": member["role"],
        },
    }
    for channel in channels:
        await events.publish(channel["id"], "member.kicked", data)

async def change_member_role(pool, actor_id: UUID, server_id: UUID, target_id: UUID, role: str) -> dict:
    await permissions.require_owner(pool, server_id, actor_id)
    
    if actor_id == target_id:
        raise AppError(400, "self_role_change", "Impossible de changer son propre rôle")
    
    current_role = await permissions.get_membership(pool, server_id, target_id)
    if current_role is None:
        raise AppError(404, "not_found", "Membre introuvable")
    
    if current_role == role:
        return {"message": f"Rôle déjà {role}"}
    
    if current_role == "owner" and role == "member":
        owner_count = await pool.fetchval(
            "SELECT COUNT(*) FROM server_members WHERE server_id = $1 AND role = 'owner'",
            server_id,
        )
        if owner_count <= 1:
            raise AppError(400, "last_owner", "Impossible de rétrograder le dernier owner")
    
    async with transaction(pool) as conn:
        await repository.update_member_role(conn, server_id, target_id, role)
    
    return {"message": f"Rôle mis à jour : {role}"}

async def leave_server(pool, user_id: UUID, server_id: UUID) -> None:
    role = await permissions.require_member(pool, server_id, user_id)
    if role == "owner":
        raise AppError(
            400,
            "owner_cannot_leave",
            "Le propriétaire ne peut pas partir. Transférez la propriété ou supprimez le serveur.",
        )

    async with transaction(pool) as conn:
        member = await repository.get_member(conn, server_id, user_id)
        if member is None:
            raise not_found("Serveur introuvable")
        channels = await repository.list_channels(conn, server_id)
        left = await repository.leave_server(conn, server_id, user_id)
        if not left:
            raise not_found("Serveur introuvable")

    data = {
        "server_id": str(server_id),
        "member": {
            "id": str(member["id"]),
            "username": member["username"],
            "role": member["role"],
        },
    }
    for channel in channels:
        await events.publish(channel["id"], "member.left", data)

async def rename_server(pool, user_id: UUID, server_id: UUID, name: str) -> dict:
    await permissions.require_owner(pool, server_id, user_id)
    async with transaction(pool) as conn:
        server = await repository.update_server(conn, server_id, name)
    if not server:
        raise AppError(404, "not_found", "Serveur introuvable")
    return server

async def delete_server(pool, user_id: UUID, server_id: UUID) -> None:
    await permissions.require_owner(pool, server_id, user_id)
    async with transaction(pool) as conn:
        deleted = await repository.delete_server(conn, server_id)
    if not deleted:
        raise AppError(404, "not_found", "Serveur introuvable")

async def send_friend_request(pool, user_id: UUID, friend_id: UUID) -> dict:
    if user_id == friend_id:
        raise AppError(400, "self_friend", "Impossible de s'ajouter soi-même")
    
    async with transaction(pool) as conn:
        target = await conn.fetchrow("SELECT id FROM users WHERE id = $1", friend_id)
        if not target:
            raise AppError(404, "user_not_found", "Utilisateur introuvable")
        
        friendship = await repository.create_friendship(conn, user_id, friend_id)
    
    if friendship is None:
        raise AppError(409, "already_requested", "Demande déjà envoyée ou amis")
    
    return dict(friendship)


async def accept_friend_request(pool, user_id: UUID, friend_id: UUID) -> dict:
    async with transaction(pool) as conn:
        pending = await conn.fetchrow(
            "SELECT 1 FROM friendships WHERE user_id = $1 AND friend_id = $2 AND status = 'pending'",
            friend_id, user_id,
        )
        if not pending:
            raise AppError(404, "no_request", "Aucune demande en attente de cet utilisateur")
        
        friendship = await repository.accept_friendship(conn, user_id, friend_id)
    
    return dict(friendship)


async def list_friends(pool, user_id: UUID) -> list[dict]:
    return [dict(r) for r in await repository.list_friends(pool, user_id)]


async def list_pending_requests(pool, user_id: UUID) -> list[dict]:
    return [dict(r) for r in await repository.list_pending_requests(pool, user_id)]
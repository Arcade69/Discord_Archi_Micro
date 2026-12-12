import json
from uuid import UUID

import asyncpg

from app.communities.permissions import require_channel_access
from app.config import get_settings
from app.database.connection import transaction
from app.errors import AppError, not_found
from app.messages import repository
from app.messages.idempotency import request_fingerprint
from app.messages.pagination import decode_cursor, encode_cursor
from app import event_bus as events


def _serialize(row: asyncpg.Record) -> dict:
    return {
        "id": row["id"],
        "channel_id": str(row["channel_id"]),
        "author_id": str(row["author_id"]),
        "author_name": row["author_name"],
        "content": row["content"],
        "created_at": row["created_at"].isoformat(),
        "edited_at": row["edited_at"].isoformat() if row["edited_at"] else None,
    }


def _check_content(content: str) -> str:
    content = content.strip()
    if not content or len(content) > get_settings().message_max_length:
        raise AppError(422, "validation_error", "Contenu du message invalide")
    return content


async def create_message(
    pool: asyncpg.Pool, user_id: UUID, channel_id: UUID, content: str, idempotency_key: str
) -> tuple[dict, bool]:
    """Retourne (message, créé). Un rejeu avec la même clé renvoie le message initial."""
    content = _check_content(content)
    fingerprint = request_fingerprint(str(channel_id), content)

    async with transaction(pool) as conn:
        await repository.lock_idempotency_key(conn, user_id, idempotency_key)
        await require_channel_access(conn, channel_id, user_id)
        existing = await repository.find_idempotent(conn, user_id, idempotency_key)
        if existing is not None:
            if existing["request_hash"] != fingerprint:
                raise AppError(409, "idempotency_conflict", "Clé déjà utilisée avec une autre requête")
            response = existing["response_json"]
            if isinstance(response, str):
                response = json.loads(response)
            return response, False
        row = await repository.insert_message(conn, channel_id, user_id, content)
        message = _serialize(row)
        await repository.insert_idempotency(
            conn,
            user_id,
            idempotency_key,
            fingerprint,
            row["id"],
            message,
        )

    await events.publish(channel_id, "message.created", message)  # après commit
    return message, True


async def get_history(pool, user_id: UUID, channel_id: UUID, cursor: str | None, limit: int | None) -> dict:
    await require_channel_access(pool, channel_id, user_id)
    settings = get_settings()
    limit = min(limit or settings.history_page_size, settings.history_page_size)
    rows = await repository.fetch_page(pool, channel_id, decode_cursor(cursor) if cursor else None, limit + 1)
    page = rows[:limit]
    next_cursor = encode_cursor(page[-1]["id"]) if len(rows) > limit else None
    return {"messages": [_serialize(r) for r in page], "next_cursor": next_cursor}


async def edit_message(pool, user_id: UUID, message_id: int, content: str) -> dict:
    content = _check_content(content)
    async with transaction(pool) as conn:
        row = await repository.update_message(conn, message_id, user_id, content)
        if row is None:
            raise not_found("Message introuvable")
        await require_channel_access(conn, row["channel_id"], user_id)
    message = _serialize(row)
    await events.publish(row["channel_id"], "message.updated", message)
    return message


async def delete_message(pool, user_id: UUID, message_id: int) -> None:
    async with transaction(pool) as conn:
        channel_id = await repository.soft_delete(conn, message_id, user_id)
        if channel_id is None:
            raise not_found("Message introuvable")
    await events.publish(channel_id, "message.deleted", {"id": message_id, "channel_id": str(channel_id)})

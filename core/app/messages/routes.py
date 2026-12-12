from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from app.auth.dependencies import CurrentUser, require_user
from app.database.connection import get_pool
from app.messages import service
from app.messages.schemas import MessageCreate, MessageUpdate

router = APIRouter(tags=["messages"])


@router.get("/channels/{channel_id}/messages")
async def history(
    channel_id: UUID,
    request: Request,
    cursor: str | None = None,
    limit: int | None = Query(default=None, ge=1, le=200),
    user: CurrentUser = Depends(require_user),
):
    return await service.get_history(get_pool(request), user.id, channel_id, cursor, limit)


@router.post("/channels/{channel_id}/messages", status_code=201)
async def create_message(
    channel_id: UUID,
    body: MessageCreate,
    request: Request,
    response: Response,
    idempotency_key: str = Header(
        min_length=1,
        max_length=128,
        pattern=r"^[!-~]{1,128}$",
        description="Clé opaque unique par utilisateur pour cet envoi.",
    ),
    user: CurrentUser = Depends(require_user),
):
    message, created = await service.create_message(
        get_pool(request), user.id, channel_id, body.content, idempotency_key
    )
    if not created:
        response.status_code = 200
    return message


@router.patch("/messages/{message_id}")
async def edit_message(
    message_id: int, body: MessageUpdate, request: Request, user: CurrentUser = Depends(require_user)
):
    return await service.edit_message(get_pool(request), user.id, message_id, body.content)


@router.delete("/messages/{message_id}", status_code=204)
async def delete_message(message_id: int, request: Request, user: CurrentUser = Depends(require_user)):
    await service.delete_message(get_pool(request), user.id, message_id)

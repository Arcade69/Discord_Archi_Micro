from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.auth.security import require_user_csrf
from app.auth.sessions import CurrentUser, require_user
from app.communities import service
from app.communities.schemas import ChannelCreate, InvitationCreate, JoinRequest, ServerCreate
from app.database.connection import get_pool

router = APIRouter(tags=["communities"])


@router.get("/servers")
async def my_servers(request: Request, user: CurrentUser = Depends(require_user)):
    return await service.list_my_servers(get_pool(request), user.id)


@router.post("/servers", status_code=201)
async def create_server(body: ServerCreate, request: Request, user: CurrentUser = Depends(require_user_csrf)):
    return await service.create_server(get_pool(request), user.id, body.name)


@router.get("/servers/{server_id}/channels")
async def channels(server_id: UUID, request: Request, user: CurrentUser = Depends(require_user)):
    return await service.list_server_channels(get_pool(request), user.id, server_id)


@router.post("/servers/{server_id}/channels", status_code=201)
async def create_channel(
    server_id: UUID, body: ChannelCreate, request: Request, user: CurrentUser = Depends(require_user_csrf)
):
    return await service.create_channel(get_pool(request), user.id, server_id, body.name)


@router.post("/servers/{server_id}/invitations", status_code=201)
async def create_invitation(
    server_id: UUID, body: InvitationCreate, request: Request, user: CurrentUser = Depends(require_user_csrf)
):
    return await service.create_invitation(
        get_pool(request), user.id, server_id, body.expires_in_seconds, body.max_uses
    )


@router.post("/invitations/join")
async def join(body: JoinRequest, request: Request, user: CurrentUser = Depends(require_user_csrf)):
    return await service.join_server(get_pool(request), user.id, body.code)

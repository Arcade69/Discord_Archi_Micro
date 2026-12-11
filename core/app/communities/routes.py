from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.auth.dependencies import CurrentUser, require_user
from app.communities import service
from app.communities.schemas import (
    ChannelCreate,
    ChannelUpdate,
    InvitationCreate,
    JoinRequest,
    MemberRoleUpdate,
    ServerCreate,
    ServerUpdate,
    FriendRequest,
)
from app.database.connection import get_pool

router = APIRouter(tags=["communities"])


@router.get("/servers")
async def my_servers(request: Request, user: CurrentUser = Depends(require_user)):
    return await service.list_my_servers(get_pool(request), user.id)


@router.post("/servers", status_code=201)
async def create_server(body: ServerCreate, request: Request, user: CurrentUser = Depends(require_user)):
    return await service.create_server(get_pool(request), user.id, body.name)


@router.get("/servers/{server_id}/channels")
async def channels(server_id: UUID, request: Request, user: CurrentUser = Depends(require_user)):
    return await service.list_server_channels(get_pool(request), user.id, server_id)


@router.post("/servers/{server_id}/channels", status_code=201)
async def create_channel(
    server_id: UUID, body: ChannelCreate, request: Request, user: CurrentUser = Depends(require_user)
):
    return await service.create_channel(get_pool(request), user.id, server_id, body.name)


@router.post("/servers/{server_id}/invitations", status_code=201)
async def create_invitation(
    server_id: UUID, body: InvitationCreate, request: Request, user: CurrentUser = Depends(require_user)
):
    return await service.create_invitation(
        get_pool(request), user.id, server_id, body.expires_in_seconds, body.max_uses
    )


@router.post("/invitations/join")
async def join(body: JoinRequest, request: Request, user: CurrentUser = Depends(require_user)):
    return await service.join_server(get_pool(request), user.id, body.code)

@router.patch("/servers/{server_id}/channels/{channel_id}")
async def rename_channel(
    server_id: UUID, channel_id: UUID, body: ChannelUpdate,
    request: Request, user: CurrentUser = Depends(require_user)
):
    return await service.rename_channel(get_pool(request), user.id, server_id, channel_id, body.name)


@router.delete("/servers/{server_id}/channels/{channel_id}", status_code=204)
async def delete_channel(
    server_id: UUID, channel_id: UUID,
    request: Request, user: CurrentUser = Depends(require_user)
):
    await service.delete_channel(get_pool(request), user.id, server_id, channel_id)

@router.get("/servers/{server_id}/members")
async def list_members(
    server_id: UUID, request: Request, user: CurrentUser = Depends(require_user)
):
    return await service.list_members(get_pool(request), user.id, server_id)


@router.delete("/servers/{server_id}/members/{user_id}", status_code=204)
async def kick_member(
    server_id: UUID, user_id: UUID,
    request: Request, user: CurrentUser = Depends(require_user)
):
    await service.kick_member(get_pool(request), user.id, server_id, user_id)


@router.patch("/servers/{server_id}/members/{user_id}")
async def change_member_role(
    server_id: UUID, user_id: UUID, body: MemberRoleUpdate,
    request: Request, user: CurrentUser = Depends(require_user)
):
    return await service.change_member_role(get_pool(request), user.id, server_id, user_id, body.role)


@router.post("/servers/{server_id}/leave", status_code=204)
async def leave_server(
    server_id: UUID, request: Request, user: CurrentUser = Depends(require_user)
):
    await service.leave_server(get_pool(request), user.id, server_id)

@router.patch("/servers/{server_id}")
async def rename_server(
    server_id: UUID, body: ServerUpdate,
    request: Request, user: CurrentUser = Depends(require_user)
):
    return await service.rename_server(get_pool(request), user.id, server_id, body.name)


@router.delete("/servers/{server_id}", status_code=204)
async def delete_server(
    server_id: UUID, request: Request, user: CurrentUser = Depends(require_user)
):
    await service.delete_server(get_pool(request), user.id, server_id)

@router.post("/friends/requests", status_code=201)
async def send_friend_request(
    body: FriendRequest, request: Request, user: CurrentUser = Depends(require_user)
):
    return await service.send_friend_request(get_pool(request), user.id, body.friend_id)

@router.post("/friends/requests/{friend_id}/accept")
async def accept_friend_request(
    friend_id: UUID, request: Request, user: CurrentUser = Depends(require_user)
):
    return await service.accept_friend_request(get_pool(request), user.id, friend_id)

@router.get("/friends")
async def list_friends(request: Request, user: CurrentUser = Depends(require_user)):
    return await service.list_friends(get_pool(request), user.id)

@router.get("/friends/requests")
async def list_pending_requests(request: Request, user: CurrentUser = Depends(require_user)):
    return await service.list_pending_requests(get_pool(request), user.id)
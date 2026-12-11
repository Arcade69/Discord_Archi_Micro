from pydantic import BaseModel, Field
from uuid import UUID


class ServerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class ServerUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class ChannelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class InvitationCreate(BaseModel):
    expires_in_seconds: int | None = Field(default=None, gt=0)
    max_uses: int | None = Field(default=None, gt=0)


class JoinRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)

class ChannelUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)

class MemberRoleUpdate(BaseModel):
    role: str = Field(pattern="^(owner|member)$")

class ServerUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)

class FriendRequest(BaseModel):
    friend_id: UUID
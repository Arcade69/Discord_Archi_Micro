import re

import asyncpg
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.auth import repository
from app.auth.dependencies import CurrentUser, firebase_uid, require_user
from app.database.connection import get_pool
from app.errors import conflict, unauthorized

router = APIRouter(tags=["users"])

USERNAME_RE = re.compile(r"[A-Za-z0-9_.-]{3,32}")


class RegisterBody(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_.-]+$")


@router.post("/register", status_code=201)
async def register(body: RegisterBody, request: Request):
    uid = firebase_uid(request)
    if uid is None:
        raise unauthorized()
    row = await repository.create_user(get_pool(request), uid, body.username)
    return {"id": str(row["id"]), "username": row["username"]}


@router.get("/usernames/{username}/available")
async def username_available(username: str, request: Request):
    if not USERNAME_RE.fullmatch(username):
        return {"available": False}
    return {"available": not await repository.username_exists(get_pool(request), username)}

@router.patch("/me/username")
async def update_username(
    body: RegisterBody, request: Request, user: CurrentUser = Depends(require_user)
):
    row = await repository.update_username(get_pool(request), user.id, body.username)
    return {"id": str(row["id"]), "username": row["username"]}
  
@router.get("/me")
async def me(user: CurrentUser = Depends(require_user)):
    return {"id": str(user.id), "username": user.username}
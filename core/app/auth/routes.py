from fastapi import APIRouter, Depends

from app.auth.dependencies import CurrentUser, require_user

router = APIRouter(tags=["users"])


@router.get("/me")
async def me(user: CurrentUser = Depends(require_user)):
    return {"id": str(user.id), "username": user.username}
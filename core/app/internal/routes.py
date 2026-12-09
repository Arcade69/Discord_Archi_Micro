from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.auth.dependencies import CurrentUser, require_user
from app.communities.permissions import require_channel_access
from app.database.connection import get_pool

# Routes appelées par les autres services uniquement. La Gateway refuse /internal/*.
router = APIRouter(prefix="/internal", tags=["internal"])


@router.get("/channels/{channel_id}/access")
async def channel_access(channel_id: UUID, request: Request, user: CurrentUser = Depends(require_user)):
    """200 si l'utilisateur est membre du serveur du salon, 404 sinon."""
    server_id = await require_channel_access(get_pool(request), channel_id, user.id)
    return {"channel_id": str(channel_id), "server_id": str(server_id), "user_id": str(user.id)}

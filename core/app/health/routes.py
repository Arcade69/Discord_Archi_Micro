from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def live():
    return {"status": "ok"}


@router.get("/ready")
async def ready(request: Request):
    try:
        await request.app.state.db.fetchval("SELECT 1")
        media = request.app.state.media_db
        if media is not None:
            await media.fetchval("SELECT 1")
    except Exception:
        # Aucun détail exposé.
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ok"}

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.auth.routes import router as auth_router
from app.communities.routes import router as communities_router
from app.config import get_settings
from app.database.connection import apply_migrations, close_pools, init_pools
from app.errors import register_error_handlers
from app.health.routes import router as health_router
from app.internal.routes import router as internal_router
from app.messages.routes import router as messages_router
from app.observability import register_observability, setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_pools(app, get_settings())
    await apply_migrations(app.state.db)
    try:
        yield
    finally:
        await close_pools(app)


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_level)

    # Pas de CORS ici : le navigateur ne parle qu'à la Gateway.
    app = FastAPI(title="Core", lifespan=lifespan)
    register_observability(app)
    register_error_handlers(app)

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(communities_router)
    app.include_router(messages_router)
    app.include_router(internal_router)  # appelé par Realtime, bloqué par la Gateway
    return app

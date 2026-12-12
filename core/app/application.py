from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import event_bus, health
from app.auth.routes import router as auth_router
from app.communities.routes import router as communities_router
from app.config import get_settings
from app.database.connection import apply_migrations, close_pools, init_pools
from app.errors import ERROR_RESPONSES, register_error_handlers
from app.internal.routes import router as internal_router
from app.messages.routes import router as messages_router
from app.observability import RequestContextMiddleware, setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_pools(app, get_settings())
    await apply_migrations(app.state.db)
    health.install_sigterm_hook()
    try:
        yield
    finally:
        # Les requêtes en cours sont terminées : on ferme proprement les connexions.
        health.state.shutting_down = True
        await close_pools(app)
        await event_bus.close()


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging("core", settings.log_level)

    # Pas de CORS ici : le navigateur ne parle qu'à la Gateway.
    app = FastAPI(title="Core", lifespan=lifespan)
    app.add_middleware(RequestContextMiddleware)  # request_id + une ligne de log JSON par requête
    register_error_handlers(app)

    async def check_postgres() -> None:
        await app.state.db.fetchval("SELECT 1")
        if app.state.media_db is not None:
            await app.state.media_db.fetchval("SELECT 1")

    # /health (liveness) et /ready (readiness : PostgreSQL et Redis)
    app.include_router(health.build_router({"postgres": check_postgres, "redis": event_bus.ping}))
    app.include_router(auth_router, responses=ERROR_RESPONSES)
    app.include_router(communities_router, responses=ERROR_RESPONSES)
    app.include_router(messages_router, responses=ERROR_RESPONSES)
    app.include_router(
        internal_router, responses=ERROR_RESPONSES
    )  # appelé par Realtime, bloqué par la Gateway
    return app

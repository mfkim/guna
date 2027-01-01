"""FastAPI application factory for 구나 v2."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from guna_api.config import Settings, get_settings
from guna_api.db import build_async_engine, build_session_factory
from guna_api.errors import register_exception_handlers
from guna_api.routers import auth, draws, health, ledger, tickets, users


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the slim FastAPI application."""
    cfg = settings if settings is not None else get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        engine = build_async_engine(cfg.database_url)
        app.state.engine = engine
        app.state.session_factory = build_session_factory(engine)
        try:
            yield
        finally:
            await engine.dispose()

    app = FastAPI(
        title=cfg.app_title,
        version=cfg.app_version,
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(draws.router)
    app.include_router(tickets.router)
    app.include_router(ledger.router)
    return app

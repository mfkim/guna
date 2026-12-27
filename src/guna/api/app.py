"""FastAPI application factory with async PostgreSQL lifespan."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from guna.api.config import ApiSettings
from guna.api.errors import register_exception_handlers
from guna.api.routers import (
    analytics,
    auth,
    battle,
    community,
    draws,
    health,
    ledger,
    pots,
    recommendations,
    retailers,
    tickets,
    users,
)
from guna.db.async_engine import build_async_engine, build_session_factory


def create_app(settings: ApiSettings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings if settings is not None else ApiSettings()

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
        title=cfg.title,
        version=cfg.version,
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
    app.include_router(draws.router)
    app.include_router(analytics.router)
    app.include_router(retailers.router)
    app.include_router(recommendations.router)
    app.include_router(tickets.router)
    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(ledger.router)
    app.include_router(community.router)
    app.include_router(battle.router)
    app.include_router(pots.router)
    return app

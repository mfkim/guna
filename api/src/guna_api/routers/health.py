"""Liveness and PostgreSQL 18 readiness health endpoints."""

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncEngine

from guna_api.config import Settings
from guna_api.db import check_database_ready
from guna_api.errors import ApiError

router = APIRouter(prefix="/health", tags=["health"])


class LiveResponse(BaseModel):
    status: Literal["ok"]
    version: str
    env: str


class ReadyResponse(BaseModel):
    status: Literal["ok"]
    database: Literal["connected"]
    postgres_version: str


@router.get("/live", response_model=LiveResponse, operation_id="healthLive")
async def health_live(request: Request) -> LiveResponse:
    """Return process liveness metadata without hitting the database."""
    settings: Settings = request.app.state.settings
    return LiveResponse(
        status="ok",
        version=settings.app_version,
        env=settings.app_env,
    )


@router.get("/ready", response_model=ReadyResponse, operation_id="healthReady")
async def health_ready(request: Request) -> ReadyResponse:
    """Verify live PostgreSQL connectivity and expose server version."""
    engine: AsyncEngine = request.app.state.engine
    try:
        pg_version = await check_database_ready(engine)
    except Exception as exc:
        raise ApiError(
            503,
            "데이터베이스 연결 실패",
            "데이터베이스 준비 상태를 확인하지 못했습니다.",
            error_type="urn:guna:error:db-unavailable",
        ) from exc
    return ReadyResponse(
        status="ok",
        database="connected",
        postgres_version=pg_version,
    )

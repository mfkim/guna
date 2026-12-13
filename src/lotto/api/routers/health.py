"""Liveness and readiness probes."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.deps import get_session
from lotto.api.errors import ApiError
from lotto.api.schemas import HealthResponse
from lotto.db.models import DrawRow

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", response_model=HealthResponse, operation_id="healthLive")
async def health_live() -> HealthResponse:
    """Process liveness check (no external dependencies)."""
    return HealthResponse(status="ok")


@router.get("/ready", response_model=HealthResponse, operation_id="healthReady")
async def health_ready(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> HealthResponse:
    """Database connectivity and latest round readiness probe."""
    try:
        latest_round = await session.scalar(select(func.max(DrawRow.round)))
    except SQLAlchemyError as exc:
        raise ApiError(503, "Database unavailable", str(exc)) from exc
    return HealthResponse(status="ok", database="connected", latest_round=latest_round)

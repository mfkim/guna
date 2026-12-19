"""Randomness test and walk-forward backtest analytics endpoints."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.deps import get_session
from lotto.api.errors import ApiError
from lotto.api.schemas import (
    BacktestAnalyticsResponse,
    OverviewAnalyticsResponse,
    SnapshotRefreshResponse,
    TimeMachineRequest,
    TimeMachineResponse,
)
from lotto.api.services import (
    BACKTEST_SNAPSHOT_KEY,
    OVERVIEW_SNAPSHOT_KEY,
    get_backtest_analytics,
    get_overview_analytics,
)
from lotto.backtest import (
    DEFAULT_GAMES_PER_ROUND,
    DEFAULT_PERMUTATIONS,
    DEFAULT_SEED,
    DEFAULT_WARMUP,
)
from lotto.db.models import DrawRow
from lotto.stats.randomness import DEFAULT_ALPHA
from lotto.stats.timemachine import simulate_time_machine

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get(
    "/overview",
    response_model=OverviewAnalyticsResponse,
    operation_id="getAnalyticsOverview",
)
async def analytics_overview(
    session: Annotated[AsyncSession, Depends(get_session)],
    refresh: Annotated[bool, Query()] = False,
) -> OverviewAnalyticsResponse:
    """Return feature summary and 6 randomness hypothesis tests (snapshot-cached)."""
    return await get_overview_analytics(session, force_refresh=refresh)


@router.get(
    "/backtest",
    response_model=BacktestAnalyticsResponse,
    operation_id="getAnalyticsBacktest",
)
async def analytics_backtest(
    session: Annotated[AsyncSession, Depends(get_session)],
    warmup: Annotated[int, Query(ge=1)] = DEFAULT_WARMUP,
    games_per_round: Annotated[int, Query(ge=1, le=20)] = DEFAULT_GAMES_PER_ROUND,
    permutations: Annotated[int, Query(ge=50, le=5000)] = DEFAULT_PERMUTATIONS,
    seed: Annotated[int, Query(ge=0)] = DEFAULT_SEED,
    alpha: Annotated[float, Query(gt=0.0, lt=1.0)] = DEFAULT_ALPHA,
    refresh: Annotated[bool, Query()] = False,
) -> BacktestAnalyticsResponse:
    """Return walk-forward strategy backtest against uniform random baseline."""
    return await get_backtest_analytics(
        session,
        warmup=warmup,
        games_per_round=games_per_round,
        n_permutations=permutations,
        seed=seed,
        alpha=alpha,
        force_refresh=refresh,
    )


@router.post(
    "/snapshots/refresh",
    response_model=SnapshotRefreshResponse,
    operation_id="refreshAnalyticsSnapshots",
)
async def refresh_snapshots(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SnapshotRefreshResponse:
    """Recompute and persist default overview and backtest snapshots."""
    overview = await get_overview_analytics(session, force_refresh=True)
    await get_backtest_analytics(session, force_refresh=True)
    return SnapshotRefreshResponse(
        as_of_round=overview.as_of_round,
        refreshed_keys=[OVERVIEW_SNAPSHOT_KEY, BACKTEST_SNAPSHOT_KEY],
    )


@router.post(
    "/timemachine",
    response_model=TimeMachineResponse,
    operation_id="simulateTimeMachine",
)
async def simulate_timemachine(
    body: TimeMachineRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TimeMachineResponse:
    """Replay a 6-number ticket across historical draws with crowding diagnostics."""
    if (
        body.start_round is not None
        and body.end_round is not None
        and body.start_round > body.end_round
    ):
        raise ApiError(
            422,
            "Invalid round range",
            f"start_round ({body.start_round}) must be <= end_round ({body.end_round}).",
            error_type="urn:lotto:error:invalid-range",
        )

    draws = list((await session.scalars(select(DrawRow).order_by(DrawRow.round))).all())
    if not draws:
        raise ApiError(404, "No draw data", "No draws exist in the database yet.")

    try:
        result = simulate_time_machine(
            body.numbers,
            draws,
            start_round=body.start_round,
            end_round=body.end_round,
        )
    except ValueError as exc:
        raise ApiError(404, "No draws in range", str(exc)) from exc
    return TimeMachineResponse.model_validate(asdict(result))

"""Winning retailer rankings, geographic map points, and store detail endpoints."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.deps import get_session
from lotto.api.errors import ApiError
from lotto.api.schemas import (
    RetailerDetailResponse,
    RetailerMapResponse,
    RetailerSummaryResponse,
)
from lotto.api.services import get_retailer_detail, get_retailer_map_points
from lotto.db.models import DrawRow, RetailerRow, WinningRetailerRow
from lotto.retailers import analyze_retailer_records

router = APIRouter(prefix="/api/v1/retailers", tags=["retailers"])


@router.get(
    "/summary",
    response_model=RetailerSummaryResponse,
    operation_id="getRetailerSummary",
)
async def retailer_summary(
    session: Annotated[AsyncSession, Depends(get_session)],
    top: Annotated[int, Query(ge=1, le=50)] = 10,
    recent: Annotated[int, Query(ge=1, le=500)] = 52,
    region: Annotated[str | None, Query()] = None,
) -> RetailerSummaryResponse:
    """Return nationwide or regional winning retailer analytics and crowding summary."""
    retailers = {row.retailer_id: row for row in (await session.scalars(select(RetailerRow))).all()}
    events = list((await session.scalars(select(WinningRetailerRow))).all())
    draws = list((await session.scalars(select(DrawRow).order_by(DrawRow.round))).all())
    try:
        report = analyze_retailer_records(
            retailers,
            events,
            draws,
            top_n=top,
            recent_rounds=recent,
            region=region,
        )
    except ValueError as exc:
        raise ApiError(404, "No retailer data", str(exc)) from exc
    return RetailerSummaryResponse.model_validate(asdict(report))


@router.get(
    "/map",
    response_model=RetailerMapResponse,
    operation_id="getRetailerMap",
)
async def retailer_map(
    session: Annotated[AsyncSession, Depends(get_session)],
    region: Annotated[str | None, Query()] = None,
    min_rank1: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=2000)] = 500,
) -> RetailerMapResponse:
    """Return geocoded offline retailers for map clustering."""
    return await get_retailer_map_points(
        session,
        region=region,
        min_rank1=min_rank1,
        limit=limit,
    )


@router.get(
    "/{retailer_id}",
    response_model=RetailerDetailResponse,
    operation_id="getRetailerDetail",
)
async def retailer_detail(
    retailer_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RetailerDetailResponse:
    """Return store profile and complete chronological winning history."""
    return await get_retailer_detail(session, retailer_id)

"""Historical draw query endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.deps import get_session
from lotto.api.errors import ApiError
from lotto.api.schemas import DrawDetail, DrawListResponse
from lotto.api.services import draw_row_to_detail
from lotto.db.models import DrawRow

router = APIRouter(prefix="/api/v1/draws", tags=["draws"])


@router.get("", response_model=DrawListResponse, operation_id="listDraws")
async def list_draws(
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DrawListResponse:
    """List draws ordered from latest to oldest with pagination."""
    total = int(await session.scalar(select(func.count(DrawRow.round))) or 0)
    rows = list(
        (
            await session.scalars(
                select(DrawRow).order_by(DrawRow.round.desc()).limit(limit).offset(offset)
            )
        ).all()
    )
    return DrawListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[draw_row_to_detail(row) for row in rows],
    )


@router.get("/latest", response_model=DrawDetail, operation_id="getLatestDraw")
async def get_latest_draw(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DrawDetail:
    """Return the most recent ingested draw."""
    row = await session.scalar(select(DrawRow).order_by(DrawRow.round.desc()).limit(1))
    if row is None:
        raise ApiError(404, "No draw data", "No draws exist in the database yet.")
    return draw_row_to_detail(row)


@router.get("/{round_no}", response_model=DrawDetail, operation_id="getDrawByRound")
async def get_draw_by_round(
    round_no: int,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DrawDetail:
    """Return draw numbers and prize breakdown for a specific round."""
    row = await session.get(DrawRow, round_no)
    if row is None:
        raise ApiError(404, "Draw not found", f"Round {round_no} was not found.")
    return draw_row_to_detail(row)

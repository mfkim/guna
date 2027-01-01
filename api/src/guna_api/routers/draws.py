"""Official Lotto 6/45 draw history endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path
from sqlalchemy.ext.asyncio import AsyncSession

from guna_api.deps import get_session
from guna_api.schemas_lotto import DrawResponse, LatestDrawResponse
from guna_api.service_lotto import get_draw_by_round, get_latest_draw_payload

router = APIRouter(prefix="/api/v1/draws", tags=["draws"])


@router.get("/latest", response_model=LatestDrawResponse, operation_id="getLatestDraw")
async def read_latest_draw(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LatestDrawResponse:
    """Return the latest official draw alongside next-round countdown metadata."""
    return await get_latest_draw_payload(session)


@router.get("/{round_no}", response_model=DrawResponse, operation_id="getDrawByRound")
async def read_draw_by_round(
    round_no: Annotated[int, Path(ge=1, le=99999)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DrawResponse:
    """Return official draw details for a specific round."""
    return await get_draw_by_round(session, round_no)

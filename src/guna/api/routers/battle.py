"""Weekly prediction battle endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from guna.api.deps import get_current_user, get_optional_current_user, get_session
from guna.api.schemas_battle import (
    BattleEntryResponse,
    BattleEntryUpsertRequest,
    BattleLeaderboardResponse,
    CurrentBattleResponse,
)
from guna.api.service_battle import (
    get_battle_leaderboard,
    get_current_battle,
    upsert_battle_entry,
)
from guna.db.models import UserRow

router = APIRouter(prefix="/api/v1/battle", tags=["battle"])


@router.get(
    "/current",
    response_model=CurrentBattleResponse,
    operation_id="getCurrentBattle",
)
async def get_battle_current(
    session: Annotated[AsyncSession, Depends(get_session)],
    viewer: Annotated[UserRow | None, Depends(get_optional_current_user)],
) -> CurrentBattleResponse:
    """Return active battle round entries, caller pick, and last round's top 10."""
    return await get_current_battle(session, viewer_id=viewer.id if viewer is not None else None)


@router.post(
    "/entries",
    response_model=BattleEntryResponse,
    operation_id="upsertBattleEntry",
)
async def post_battle_entry(
    body: BattleEntryUpsertRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> BattleEntryResponse:
    """Register or update the caller's single prediction for an undrawn round."""
    return await upsert_battle_entry(session, user_id=current_user.id, body=body)


@router.get(
    "/leaderboard",
    response_model=BattleLeaderboardResponse,
    operation_id="getBattleLeaderboard",
)
async def get_leaderboard(
    session: Annotated[AsyncSession, Depends(get_session)],
    round_no: Annotated[int | None, Query(alias="round", ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 30,
) -> BattleLeaderboardResponse:
    """Return scored prediction battle leaderboard overall or for a single round."""
    return await get_battle_leaderboard(session, round_no=round_no, limit=limit)

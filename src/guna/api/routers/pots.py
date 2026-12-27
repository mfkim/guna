"""Shareable group lotto pot endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from guna.api.deps import get_current_user, get_optional_current_user, get_session
from guna.api.schemas_pots import (
    PotCreateRequest,
    PotDetailResponse,
    PotEntryCreateRequest,
    PotListResponse,
)
from guna.api.service_pots import (
    add_lotto_pot_entry,
    create_lotto_pot,
    get_lotto_pot,
    list_my_lotto_pots,
)
from guna.db.models import UserRow

router = APIRouter(prefix="/api/v1/pots", tags=["pots"])


@router.post(
    "",
    response_model=PotDetailResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="createLottoPot",
)
async def post_create_pot(
    body: PotCreateRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    viewer: Annotated[UserRow | None, Depends(get_optional_current_user)],
) -> PotDetailResponse:
    """Create a shareable group lotto pot room (login optional)."""
    return await create_lotto_pot(session, body=body, viewer=viewer)


@router.get(
    "/mine",
    response_model=PotListResponse,
    operation_id="listMyLottoPots",
)
async def get_my_pots(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> PotListResponse:
    """List lotto pots hosted by or joined by the authenticated user."""
    return await list_my_lotto_pots(session, user_id=current_user.id)


@router.get(
    "/{invite_code}",
    response_model=PotDetailResponse,
    operation_id="getLottoPot",
)
async def get_pot(
    invite_code: Annotated[str, Path(min_length=1, max_length=32)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PotDetailResponse:
    """Fetch a group lotto pot room by invite code with live scoring and split math."""
    return await get_lotto_pot(session, invite_code=invite_code)


@router.post(
    "/{invite_code}/entries",
    response_model=PotDetailResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="addLottoPotEntry",
)
async def post_pot_entry(
    invite_code: Annotated[str, Path(min_length=1, max_length=32)],
    body: PotEntryCreateRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    viewer: Annotated[UserRow | None, Depends(get_optional_current_user)],
) -> PotDetailResponse:
    """Add a participant game entry to a group lotto pot (login optional)."""
    return await add_lotto_pot_entry(session, invite_code=invite_code, body=body, viewer=viewer)

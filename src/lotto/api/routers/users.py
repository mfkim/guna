"""Authenticated account profile and public badge mini-profile endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.deps import get_current_user, get_session
from lotto.api.schemas_auth import (
    PublicUserProfileResponse,
    UserProfileResponse,
    UserProfileUpdateRequest,
)
from lotto.api.service_auth import build_user_profile, get_public_profile, update_my_profile
from lotto.db.models import UserRow

router = APIRouter(prefix="/api/v1/users", tags=["users"])


@router.get(
    "/me",
    response_model=UserProfileResponse,
    operation_id="getMyProfile",
)
async def read_me(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> UserProfileResponse:
    """Return the authenticated user's profile, linked providers, and badges."""
    return await build_user_profile(session, current_user)


@router.patch(
    "/me",
    response_model=UserProfileResponse,
    operation_id="updateMyProfile",
)
async def patch_me(
    body: UserProfileUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> UserProfileResponse:
    """Update the authenticated user's nickname or avatar URL."""
    return await update_my_profile(session, user=current_user, body=body)


@router.get(
    "/{user_id}/profile",
    response_model=PublicUserProfileResponse,
    operation_id="getPublicUserProfile",
)
async def read_public_profile(
    user_id: Annotated[int, Path(ge=1)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PublicUserProfileResponse:
    """Return public badge frame, rank counts, and title progress for a user."""
    return await get_public_profile(session, user_id=user_id)

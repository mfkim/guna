"""Authenticated user profile endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from guna_api.deps import get_current_user, get_session
from guna_api.models import UserRow
from guna_api.schemas_auth import UpdateProfileRequest, UserProfileResponse
from guna_api.service_auth import to_user_profile, update_user_nickname

router = APIRouter(prefix="/api/v1/users", tags=["users"])


@router.get("/me", response_model=UserProfileResponse, operation_id="getMyProfile")
async def get_me(
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> UserProfileResponse:
    """Return the signed-in user's profile."""
    return to_user_profile(current_user)


@router.patch("/me", response_model=UserProfileResponse, operation_id="updateMyProfile")
async def patch_me(
    body: UpdateProfileRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> UserProfileResponse:
    """Update the signed-in user's nickname."""
    return await update_user_nickname(session, user=current_user, nickname=body.nickname)

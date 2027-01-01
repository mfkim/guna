"""FastAPI dependencies for DB sessions and authenticated users."""

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from guna_api.config import Settings
from guna_api.errors import ApiError
from guna_api.models import UserRow
from guna_api.security import decode_access_token


async def get_session(request: Request) -> AsyncGenerator[AsyncSession]:
    """Yield a request-scoped async SQLAlchemy session."""
    factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with factory() as session:
        yield session


async def get_current_user(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    authorization: Annotated[str | None, Header()] = None,
) -> UserRow:
    """Authenticate the caller via Bearer JWT and return their UserRow."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApiError(
            401,
            "로그인이 필요합니다",
            "인증 토큰이 없습니다.",
            error_type="urn:guna:error:unauthorized",
        )
    token = authorization[7:].strip()
    settings: Settings = request.app.state.settings
    user_id = decode_access_token(token, secret=settings.jwt_secret)
    if user_id is None:
        raise ApiError(
            401,
            "로그인이 만료되었습니다",
            "다시 로그인해 주세요.",
            error_type="urn:guna:error:invalid-token",
        )
    user = await session.get(UserRow, user_id)
    if user is None or not user.is_active:
        raise ApiError(
            401,
            "로그인이 필요합니다",
            "유효한 계정을 찾을 수 없습니다.",
            error_type="urn:guna:error:unauthorized",
        )
    return user

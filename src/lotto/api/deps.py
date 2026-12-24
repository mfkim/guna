"""FastAPI dependency providers."""

from collections.abc import AsyncIterator
from typing import Annotated, cast

import httpx
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from lotto.api.config import ApiSettings
from lotto.api.errors import ApiError
from lotto.auth.security import TokenError, decode_access_token
from lotto.db.models import UserRow

bearer_scheme = HTTPBearer(auto_error=False)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield a request-scoped AsyncSession from app state."""
    factory = cast(async_sessionmaker[AsyncSession], request.app.state.session_factory)
    async with factory() as session:
        yield session


def get_settings(request: Request) -> ApiSettings:
    """Return the active ``ApiSettings`` stored on app state."""
    return cast(ApiSettings, request.app.state.settings)


async def get_oauth_http_client() -> AsyncIterator[httpx.AsyncClient]:
    """Yield a short-lived HTTP client for OAuth2 provider calls."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        yield client


async def _resolve_user_from_credentials(
    credentials: HTTPAuthorizationCredentials | None,
    session: AsyncSession,
    settings: ApiSettings,
    *,
    required: bool,
) -> UserRow | None:
    if credentials is None:
        if required:
            raise ApiError(
                401,
                "Authentication required",
                "Missing Bearer access token.",
                error_type="urn:lotto:error:unauthorized",
            )
        return None

    if credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise ApiError(
            401,
            "Invalid authorization header",
            "Expected Authorization: Bearer <token>.",
            error_type="urn:lotto:error:unauthorized",
        )

    try:
        user_id = decode_access_token(
            credentials.credentials,
            secret=settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
    except TokenError as exc:
        raise ApiError(
            401,
            "Invalid access token",
            str(exc),
            error_type="urn:lotto:error:unauthorized",
        ) from exc

    user = await session.get(UserRow, user_id)
    if user is None or not user.is_active:
        raise ApiError(
            401,
            "Inactive or unknown user",
            "Account is no longer active.",
            error_type="urn:lotto:error:unauthorized",
        )
    return user


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[ApiSettings, Depends(get_settings)],
) -> UserRow:
    """Require a valid Bearer JWT and return the active ``UserRow``."""
    user = await _resolve_user_from_credentials(credentials, session, settings, required=True)
    assert user is not None
    return user


async def get_optional_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[ApiSettings, Depends(get_settings)],
) -> UserRow | None:
    """Return the authenticated ``UserRow`` if a Bearer token was provided."""
    return await _resolve_user_from_credentials(credentials, session, settings, required=False)

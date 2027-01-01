"""Authentication endpoints: providers, nickname check, signup, login, refresh, logout."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from guna_api.config import Settings
from guna_api.deps import get_session
from guna_api.schemas_auth import (
    AuthProvidersResponse,
    AuthResponse,
    LoginRequest,
    NicknameCheckResponse,
    RegisterRequest,
)
from guna_api.service_auth import (
    check_nickname_availability,
    login_with_email,
    register_with_email,
    revoke_refresh_session,
    rotate_refresh_session,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _set_refresh_cookie(response: Response, settings: Settings, cookie_value: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=cookie_value,
        max_age=settings.refresh_token_ttl_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
        path="/api/v1/auth",
    )


@router.get("/providers", response_model=AuthProvidersResponse, operation_id="getAuthProviders")
async def get_providers(request: Request) -> AuthProvidersResponse:
    """Expose which social login providers are actually configured on this server."""
    settings: Settings = request.app.state.settings
    return AuthProvidersResponse(
        kakao=bool(settings.kakao_client_id),
        google=bool(settings.google_client_id),
    )


@router.get(
    "/check-nickname",
    response_model=NicknameCheckResponse,
    operation_id="checkNickname",
)
async def get_check_nickname(
    session: Annotated[AsyncSession, Depends(get_session)],
    nickname: Annotated[str, Query(min_length=1, max_length=20)],
) -> NicknameCheckResponse:
    """Check whether a nickname is valid and currently available."""
    return await check_nickname_availability(session, raw_nickname=nickname)


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="register",
)
async def post_register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    user_agent: Annotated[str | None, Header()] = None,
) -> AuthResponse:
    """Create a new email/password account and issue a rotating session."""
    settings: Settings = request.app.state.settings
    issued = await register_with_email(
        session,
        body=body,
        settings=settings,
        user_agent=user_agent,
    )
    _set_refresh_cookie(response, settings, issued.refresh_cookie_value)
    return issued.auth


@router.post("/login", response_model=AuthResponse, operation_id="login")
async def post_login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    user_agent: Annotated[str | None, Header()] = None,
) -> AuthResponse:
    """Sign in with email/password and issue a rotating session."""
    settings: Settings = request.app.state.settings
    issued = await login_with_email(
        session,
        body=body,
        settings=settings,
        user_agent=user_agent,
    )
    _set_refresh_cookie(response, settings, issued.refresh_cookie_value)
    return issued.auth


@router.post("/refresh", response_model=AuthResponse, operation_id="refreshToken")
async def post_refresh(
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    user_agent: Annotated[str | None, Header()] = None,
) -> AuthResponse:
    """Rotate the HttpOnly refresh cookie and return a fresh access token."""
    settings: Settings = request.app.state.settings
    raw_cookie = request.cookies.get(settings.refresh_cookie_name)
    issued = await rotate_refresh_session(
        session,
        raw_refresh=raw_cookie,
        settings=settings,
        user_agent=user_agent,
    )
    _set_refresh_cookie(response, settings, issued.refresh_cookie_value)
    return issued.auth


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, operation_id="logout")
async def post_logout(
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    """Revoke the current refresh session and clear its HttpOnly cookie."""
    settings: Settings = request.app.state.settings
    raw_cookie = request.cookies.get(settings.refresh_cookie_name)
    await revoke_refresh_session(session, raw_refresh=raw_cookie)
    _clear_refresh_cookie(response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response

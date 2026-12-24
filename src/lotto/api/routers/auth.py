"""Authentication endpoints: email signup/login, JWT refresh rotation, and OAuth2."""

from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.config import ApiSettings
from lotto.api.deps import (
    get_oauth_http_client,
    get_optional_current_user,
    get_session,
    get_settings,
)
from lotto.api.schemas_auth import (
    AuthTokenResponse,
    LoginRequest,
    LogoutResponse,
    OAuthAuthorizeResponse,
    OAuthCallbackRequest,
    RegisterRequest,
)
from lotto.api.service_auth import (
    clear_refresh_cookie,
    complete_oauth_callback,
    get_oauth_authorize_url,
    login_with_email,
    logout_session,
    refresh_session,
    register_with_email,
    set_refresh_cookie,
)
from lotto.auth import OAuthProvider
from lotto.db.models import UserRow

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="registerWithEmail",
)
async def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[ApiSettings, Depends(get_settings)],
) -> AuthTokenResponse:
    """Register a new email/password account and set the HttpOnly refresh cookie."""
    token_resp, raw_refresh = await register_with_email(
        session,
        body=body,
        settings=settings,
        user_agent=request.headers.get("user-agent"),
    )
    set_refresh_cookie(response, raw_refresh, settings)
    return token_resp


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    operation_id="loginWithEmail",
)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[ApiSettings, Depends(get_settings)],
) -> AuthTokenResponse:
    """Authenticate with email/password and set the HttpOnly refresh cookie."""
    token_resp, raw_refresh = await login_with_email(
        session,
        body=body,
        settings=settings,
        user_agent=request.headers.get("user-agent"),
    )
    set_refresh_cookie(response, raw_refresh, settings)
    return token_resp


@router.post(
    "/refresh",
    response_model=AuthTokenResponse,
    operation_id="refreshAccessToken",
)
async def refresh(
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[ApiSettings, Depends(get_settings)],
) -> AuthTokenResponse:
    """Rotate the HttpOnly refresh token cookie and issue a new JWT access token."""
    raw_token = request.cookies.get(settings.refresh_cookie_name)
    token_resp, new_refresh = await refresh_session(
        session,
        raw_refresh_token=raw_token,
        settings=settings,
        user_agent=request.headers.get("user-agent"),
    )
    set_refresh_cookie(response, new_refresh, settings)
    return token_resp


@router.post(
    "/logout",
    response_model=LogoutResponse,
    operation_id="logoutSession",
)
async def logout(
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[ApiSettings, Depends(get_settings)],
) -> LogoutResponse:
    """Revoke the current refresh token and clear the HttpOnly cookie."""
    raw_token = request.cookies.get(settings.refresh_cookie_name)
    await logout_session(session, raw_refresh_token=raw_token)
    clear_refresh_cookie(response, settings)
    return LogoutResponse()


@router.get(
    "/oauth/{provider}/authorize",
    response_model=OAuthAuthorizeResponse,
    operation_id="getOAuthAuthorizeUrl",
)
async def oauth_authorize(
    provider: OAuthProvider,
    settings: Annotated[ApiSettings, Depends(get_settings)],
    current_user: Annotated[UserRow | None, Depends(get_optional_current_user)],
) -> OAuthAuthorizeResponse:
    """Generate a Kakao or Google OAuth2 authorization URL with CSRF state."""
    return get_oauth_authorize_url(
        provider,
        settings=settings,
        link_user_id=current_user.id if current_user is not None else None,
    )


@router.post(
    "/oauth/{provider}/callback",
    response_model=AuthTokenResponse,
    operation_id="completeOAuthCallback",
)
async def oauth_callback(
    provider: OAuthProvider,
    body: OAuthCallbackRequest,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[ApiSettings, Depends(get_settings)],
    http_client: Annotated[httpx.AsyncClient, Depends(get_oauth_http_client)],
) -> AuthTokenResponse:
    """Exchange a Kakao/Google authorization code and issue a guna session."""
    token_resp, raw_refresh = await complete_oauth_callback(
        session,
        provider=provider,
        body=body,
        settings=settings,
        http_client=http_client,
        user_agent=request.headers.get("user-agent"),
    )
    set_refresh_cookie(response, raw_refresh, settings)
    return token_resp

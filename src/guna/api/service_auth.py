"""Async services for email/OAuth2 auth, refresh rotation, and user profiles."""

import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import httpx
from fastapi import Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from guna.api.config import ApiSettings
from guna.api.errors import ApiError
from guna.api.schemas_auth import (
    AuthTokenResponse,
    LoginRequest,
    OAuthAuthorizeResponse,
    OAuthCallbackRequest,
    PublicUserProfileResponse,
    RegisterRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
)
from guna.api.service_ledger import badge_profile_to_schema, get_badge_profiles_for_users
from guna.auth import (
    OAuthConfigError,
    OAuthExchangeError,
    OAuthProfile,
    OAuthProvider,
    TokenError,
    build_authorize_url,
    create_access_token,
    create_oauth_state,
    exchange_oauth_code,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    needs_rehash,
    verify_oauth_state,
    verify_password,
)
from guna.db.models import OAuthAccountRow, RefreshTokenRow, UserRow


@dataclass(frozen=True, slots=True)
class IssuedSession:
    """Auth response paired with a newly minted opaque refresh cookie value.

    Only the SHA-256 digest of ``cookie_value`` is stored in ``refresh_tokens``;
    the opaque value itself is delivered exclusively via an HttpOnly cookie
    (``SameSite=Lax``, ``Secure=true`` in production).
    """

    auth: AuthTokenResponse
    cookie_value: str


def set_refresh_cookie(response: Response, cookie_value: str, settings: ApiSettings) -> None:
    """Attach the rotating HttpOnly refresh session cookie."""
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=cookie_value,
        max_age=settings.refresh_token_ttl_days * 86_400,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
        path=settings.refresh_cookie_path,
    )


def clear_refresh_cookie(response: Response, settings: ApiSettings) -> None:
    """Expire the HttpOnly refresh token cookie."""
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
    )


async def _linked_providers(session: AsyncSession, user_id: int) -> list[str]:
    rows = (
        await session.scalars(
            select(OAuthAccountRow.provider)
            .where(OAuthAccountRow.user_id == user_id)
            .order_by(OAuthAccountRow.provider)
        )
    ).all()
    return [str(p) for p in rows]


async def build_user_profile(session: AsyncSession, user: UserRow) -> UserProfileResponse:
    """Build the authenticated user's profile including linked providers and badges."""
    providers = await _linked_providers(session, user.id)
    badge = (await get_badge_profiles_for_users(session, [user.id]))[user.id]
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        nickname=user.nickname,
        avatar_url=user.avatar_url,
        linked_providers=providers,
        has_password=user.password_hash is not None,
        created_at=user.created_at,
        badge=badge_profile_to_schema(badge),
    )


async def _issue_session_tokens(
    session: AsyncSession,
    *,
    user: UserRow,
    settings: ApiSettings,
    user_agent: str | None = None,
    family_id: str | None = None,
) -> tuple[AuthTokenResponse, str, RefreshTokenRow]:
    raw_refresh, token_hash = generate_refresh_token()
    now = datetime.now(UTC)
    rt_row = RefreshTokenRow(
        user_id=user.id,
        token_hash=token_hash,
        family_id=family_id or str(uuid.uuid4()),
        expires_at=now + timedelta(days=settings.refresh_token_ttl_days),
        user_agent=user_agent[:255] if user_agent else None,
    )
    session.add(rt_row)
    await session.flush()

    access_token = create_access_token(
        user.id,
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
        ttl_seconds=settings.access_token_ttl_seconds,
    )
    profile = await build_user_profile(session, user)
    resp = AuthTokenResponse(
        access_token=access_token,
        expires_in=settings.access_token_ttl_seconds,
        user=profile,
    )
    return resp, raw_refresh, rt_row


async def _generate_unique_nickname(session: AsyncSession, preferred: str) -> str:
    base = preferred.strip()[:20]
    if len(base) < 2:
        base = "구나유저"

    exists = await session.scalar(select(UserRow.id).where(UserRow.nickname == base))
    if exists is None:
        return base

    for _ in range(10):
        suffix = f"_{secrets.token_hex(2)}"
        candidate = f"{base[: 20 - len(suffix)]}{suffix}"
        taken = await session.scalar(select(UserRow.id).where(UserRow.nickname == candidate))
        if taken is None:
            return candidate
    return f"구나_{secrets.token_hex(4)}"


async def register_with_email(
    session: AsyncSession,
    *,
    body: RegisterRequest,
    settings: ApiSettings,
    user_agent: str | None = None,
) -> IssuedSession:
    """Create a new email/password account and issue initial tokens."""
    existing_email = await session.scalar(select(UserRow.id).where(UserRow.email == body.email))
    if existing_email is not None:
        raise ApiError(
            409,
            "Email already registered",
            "An account with this email already exists.",
            error_type="urn:guna:error:duplicate-email",
        )

    existing_nick = await session.scalar(
        select(UserRow.id).where(UserRow.nickname == body.nickname)
    )
    if existing_nick is not None:
        raise ApiError(
            409,
            "Nickname already taken",
            "Please choose a different nickname.",
            error_type="urn:guna:error:duplicate-nickname",
        )

    user = UserRow(
        email=body.email,
        password_hash=hash_password(body.password),
        nickname=body.nickname,
    )
    session.add(user)
    await session.flush()

    resp, raw_refresh, _rt = await _issue_session_tokens(
        session,
        user=user,
        settings=settings,
        user_agent=user_agent,
    )
    await session.commit()
    return IssuedSession(auth=resp, cookie_value=raw_refresh)


async def login_with_email(
    session: AsyncSession,
    *,
    body: LoginRequest,
    settings: ApiSettings,
    user_agent: str | None = None,
) -> IssuedSession:
    """Authenticate an email/password user and issue fresh access/refresh tokens."""
    user = await session.scalar(select(UserRow).where(UserRow.email == body.email))
    if (
        user is None
        or user.password_hash is None
        or not verify_password(user.password_hash, body.password)
    ):
        raise ApiError(
            401,
            "Invalid credentials",
            "Email or password is incorrect.",
            error_type="urn:guna:error:invalid-credentials",
        )
    if not user.is_active:
        raise ApiError(
            401,
            "Account disabled",
            "This account is inactive.",
            error_type="urn:guna:error:account-disabled",
        )

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)

    resp, raw_refresh, _rt = await _issue_session_tokens(
        session,
        user=user,
        settings=settings,
        user_agent=user_agent,
    )
    await session.commit()
    return IssuedSession(auth=resp, cookie_value=raw_refresh)


async def refresh_session(
    session: AsyncSession,
    *,
    raw_refresh_token: str | None,
    settings: ApiSettings,
    user_agent: str | None = None,
) -> IssuedSession:
    """Rotate a valid refresh token, revoking the entire family if reuse is detected."""
    if not raw_refresh_token:
        raise ApiError(
            401,
            "Missing refresh token",
            "No refresh token cookie was provided.",
            error_type="urn:guna:error:invalid-refresh",
        )

    token_hash = hash_refresh_token(raw_refresh_token)
    stored = await session.scalar(
        select(RefreshTokenRow).where(RefreshTokenRow.token_hash == token_hash)
    )
    if stored is None:
        raise ApiError(
            401,
            "Invalid refresh token",
            "Refresh token was not recognized.",
            error_type="urn:guna:error:invalid-refresh",
        )

    now = datetime.now(UTC)
    if stored.revoked_at is not None:
        # Reuse detected: revoke every active token in this session family.
        await session.execute(
            update(RefreshTokenRow)
            .where(
                RefreshTokenRow.family_id == stored.family_id,
                RefreshTokenRow.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await session.commit()
        raise ApiError(
            401,
            "Refresh token reused",
            "Session was revoked due to refresh token reuse.",
            error_type="urn:guna:error:refresh-reused",
        )

    if stored.expires_at <= now:
        stored.revoked_at = now
        await session.commit()
        raise ApiError(
            401,
            "Refresh token expired",
            "Please sign in again.",
            error_type="urn:guna:error:invalid-refresh",
        )

    user = await session.get(UserRow, stored.user_id)
    if user is None or not user.is_active:
        stored.revoked_at = now
        await session.commit()
        raise ApiError(
            401,
            "Account disabled",
            "Account is no longer active.",
            error_type="urn:guna:error:account-disabled",
        )

    resp, new_raw, new_rt = await _issue_session_tokens(
        session,
        user=user,
        settings=settings,
        user_agent=user_agent,
        family_id=stored.family_id,
    )
    stored.revoked_at = now
    stored.replaced_by_id = new_rt.id
    await session.commit()
    return IssuedSession(auth=resp, cookie_value=new_raw)


async def logout_session(
    session: AsyncSession,
    *,
    raw_refresh_token: str | None,
) -> None:
    """Revoke the refresh token presented in the logout cookie if present."""
    if not raw_refresh_token:
        return
    token_hash = hash_refresh_token(raw_refresh_token)
    stored = await session.scalar(
        select(RefreshTokenRow).where(RefreshTokenRow.token_hash == token_hash)
    )
    if stored is not None and stored.revoked_at is None:
        stored.revoked_at = datetime.now(UTC)
        await session.commit()


def get_oauth_authorize_url(
    provider: OAuthProvider,
    *,
    settings: ApiSettings,
    link_user_id: int | None = None,
) -> OAuthAuthorizeResponse:
    """Build the OAuth2 redirect URL with a signed CSRF state token."""
    state = create_oauth_state(
        provider,
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
        ttl_seconds=settings.oauth_state_ttl_seconds,
        link_user_id=link_user_id,
    )
    try:
        authorize_url = build_authorize_url(provider, settings, state)
    except OAuthConfigError as exc:
        raise ApiError(
            503,
            "OAuth provider unavailable",
            str(exc),
            error_type="urn:guna:error:oauth-not-configured",
        ) from exc
    return OAuthAuthorizeResponse(provider=provider, authorize_url=authorize_url, state=state)


async def _resolve_oauth_user(
    session: AsyncSession,
    *,
    profile: OAuthProfile,
    link_user_id: int | None,
) -> UserRow:
    existing_link = await session.scalar(
        select(OAuthAccountRow).where(
            OAuthAccountRow.provider == profile.provider,
            OAuthAccountRow.provider_user_id == profile.provider_user_id,
        )
    )

    if link_user_id is not None:
        target = await session.get(UserRow, link_user_id)
        if target is None or not target.is_active:
            raise ApiError(401, "Account disabled", "Target account is not active.")
        if existing_link is not None:
            if existing_link.user_id != link_user_id:
                raise ApiError(
                    409,
                    "Social account already linked",
                    "This social account is already linked to another user.",
                    error_type="urn:guna:error:oauth-already-linked",
                )
            return target
        same_provider = await session.scalar(
            select(OAuthAccountRow).where(
                OAuthAccountRow.user_id == link_user_id,
                OAuthAccountRow.provider == profile.provider,
            )
        )
        if same_provider is not None:
            raise ApiError(
                409,
                "Provider already linked",
                f"Your account is already linked to a {profile.provider} account.",
                error_type="urn:guna:error:oauth-provider-linked",
            )
        session.add(
            OAuthAccountRow(
                user_id=link_user_id,
                provider=profile.provider,
                provider_user_id=profile.provider_user_id,
                provider_email=profile.email,
            )
        )
        await session.flush()
        return target

    if existing_link is not None:
        user = await session.get(UserRow, existing_link.user_id)
        if user is None or not user.is_active:
            raise ApiError(401, "Account disabled", "Linked account is inactive.")
        return user

    # Auto-link when provider supplies a matching verified email
    if profile.email is not None:
        matched_user = await session.scalar(select(UserRow).where(UserRow.email == profile.email))
        if matched_user is not None:
            if not matched_user.is_active:
                raise ApiError(401, "Account disabled", "Account is inactive.")
            session.add(
                OAuthAccountRow(
                    user_id=matched_user.id,
                    provider=profile.provider,
                    provider_user_id=profile.provider_user_id,
                    provider_email=profile.email,
                )
            )
            await session.flush()
            return matched_user

    nickname = await _generate_unique_nickname(session, profile.nickname)
    user = UserRow(
        email=profile.email,
        password_hash=None,
        nickname=nickname,
        avatar_url=profile.avatar_url,
    )
    session.add(user)
    await session.flush()
    session.add(
        OAuthAccountRow(
            user_id=user.id,
            provider=profile.provider,
            provider_user_id=profile.provider_user_id,
            provider_email=profile.email,
        )
    )
    await session.flush()
    return user


async def complete_social_login(
    session: AsyncSession,
    *,
    provider: OAuthProvider,
    body: OAuthCallbackRequest,
    settings: ApiSettings,
    http_client: httpx.AsyncClient,
    user_agent: str | None = None,
) -> IssuedSession:
    """Verify state, exchange OAuth2 code, link/create user, and issue tokens."""
    try:
        link_user_id = verify_oauth_state(
            body.state,
            expected_provider=provider,
            secret=settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
    except TokenError as exc:
        raise ApiError(
            401,
            "Invalid OAuth state",
            str(exc),
            error_type="urn:guna:error:invalid-oauth-state",
        ) from exc

    try:
        profile = await exchange_oauth_code(provider, body.code, settings, http_client)
    except OAuthConfigError as exc:
        raise ApiError(
            503,
            "OAuth provider unavailable",
            str(exc),
            error_type="urn:guna:error:oauth-not-configured",
        ) from exc
    except OAuthExchangeError as exc:
        raise ApiError(
            502,
            "OAuth exchange failed",
            str(exc),
            error_type="urn:guna:error:oauth-exchange-failed",
        ) from exc

    user = await _resolve_oauth_user(session, profile=profile, link_user_id=link_user_id)
    resp, raw_refresh, _rt = await _issue_session_tokens(
        session,
        user=user,
        settings=settings,
        user_agent=user_agent,
    )
    await session.commit()
    return IssuedSession(auth=resp, cookie_value=raw_refresh)


async def update_my_profile(
    session: AsyncSession,
    *,
    user: UserRow,
    body: UserProfileUpdateRequest,
) -> UserProfileResponse:
    """Update the authenticated user's nickname or avatar URL."""
    if body.nickname is not None and body.nickname != user.nickname:
        taken = await session.scalar(
            select(UserRow.id).where(
                UserRow.nickname == body.nickname,
                UserRow.id != user.id,
            )
        )
        if taken is not None:
            raise ApiError(
                409,
                "Nickname already taken",
                "Please choose a different nickname.",
                error_type="urn:guna:error:duplicate-nickname",
            )
        user.nickname = body.nickname

    if "avatar_url" in body.model_fields_set:
        user.avatar_url = body.avatar_url

    user.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(user)
    return await build_user_profile(session, user)


async def get_public_profile(
    session: AsyncSession,
    *,
    user_id: int,
) -> PublicUserProfileResponse:
    """Return a user's public mini-profile (no email/credentials exposed)."""
    user = await session.get(UserRow, user_id)
    if user is None or not user.is_active:
        raise ApiError(404, "User not found", f"User {user_id} was not found.")
    badge = (await get_badge_profiles_for_users(session, [user.id]))[user.id]
    return PublicUserProfileResponse(
        id=user.id,
        nickname=user.nickname,
        avatar_url=user.avatar_url,
        created_at=user.created_at,
        badge=badge_profile_to_schema(badge),
    )

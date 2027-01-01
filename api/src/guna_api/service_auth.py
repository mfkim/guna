"""Async auth services: signup, login, rotating refresh sessions, and profile updates."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from guna_api.config import Settings
from guna_api.errors import ApiError
from guna_api.models import RefreshTokenRow, UserRow
from guna_api.schemas_auth import (
    NICKNAME_RE,
    AuthResponse,
    LoginRequest,
    NicknameCheckResponse,
    RegisterRequest,
    UserProfileResponse,
)
from guna_api.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


@dataclass(frozen=True, slots=True)
class IssuedSession:
    """Typed session payload pairing the API response with the HttpOnly refresh value."""

    auth: AuthResponse
    refresh_cookie_value: str


def to_user_profile(user: UserRow) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        nickname=user.nickname,
        created_at=user.created_at,
    )


async def _issue_session(
    session: AsyncSession,
    *,
    user: UserRow,
    settings: Settings,
    family_id: str | None = None,
    user_agent: str | None = None,
    replaced_token: RefreshTokenRow | None = None,
) -> IssuedSession:
    raw_refresh = generate_refresh_token()
    now = datetime.now(UTC)
    row = RefreshTokenRow(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh),
        family_id=family_id if family_id is not None else str(uuid.uuid4()),
        expires_at=now + timedelta(days=settings.refresh_token_ttl_days),
        user_agent=user_agent[:255] if user_agent else None,
    )
    session.add(row)
    await session.flush()

    if replaced_token is not None:
        replaced_token.revoked_at = now
        replaced_token.replaced_by_id = row.id

    await session.commit()

    access_token = create_access_token(
        user_id=user.id,
        secret=settings.jwt_secret,
        ttl_seconds=settings.access_token_ttl_seconds,
    )
    return IssuedSession(
        auth=AuthResponse(
            access_token=access_token,
            expires_in=settings.access_token_ttl_seconds,
            user=to_user_profile(user),
        ),
        refresh_cookie_value=raw_refresh,
    )


async def check_nickname_availability(
    session: AsyncSession,
    *,
    raw_nickname: str,
    exclude_user_id: int | None = None,
) -> NicknameCheckResponse:
    """Validate nickname format and check uniqueness in PostgreSQL."""
    cleaned = raw_nickname.strip()
    if not NICKNAME_RE.match(cleaned):
        return NicknameCheckResponse(
            nickname=cleaned,
            available=False,
            reason="2~12자의 한글, 영문, 숫자, 밑줄(_)만 가능합니다.",
        )

    stmt = select(UserRow.id).where(UserRow.nickname == cleaned)
    if exclude_user_id is not None:
        stmt = stmt.where(UserRow.id != exclude_user_id)
    existing = await session.scalar(stmt)
    if existing is not None:
        return NicknameCheckResponse(
            nickname=cleaned,
            available=False,
            reason="이미 사용 중인 닉네임입니다.",
        )
    return NicknameCheckResponse(nickname=cleaned, available=True)


async def register_with_email(
    session: AsyncSession,
    *,
    body: RegisterRequest,
    settings: Settings,
    user_agent: str | None = None,
) -> IssuedSession:
    """Register a new email/password account and issue a session."""
    if await session.scalar(select(UserRow.id).where(UserRow.email == body.email)) is not None:
        raise ApiError(
            409,
            "이미 가입된 이메일입니다",
            "다른 이메일을 사용하거나 로그인해 주세요.",
            error_type="urn:guna:error:email-exists",
        )
    if (
        await session.scalar(select(UserRow.id).where(UserRow.nickname == body.nickname))
        is not None
    ):
        raise ApiError(
            409,
            "이미 사용 중인 닉네임입니다",
            "다른 닉네임을 선택해 주세요.",
            error_type="urn:guna:error:nickname-exists",
        )

    user = UserRow(
        email=body.email,
        password_hash=hash_password(body.password),
        nickname=body.nickname,
    )
    session.add(user)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise ApiError(
            409,
            "중복된 계정 정보입니다",
            "이메일 또는 닉네임을 다시 확인해 주세요.",
            error_type="urn:guna:error:conflict",
        ) from exc

    return await _issue_session(session, user=user, settings=settings, user_agent=user_agent)


async def login_with_email(
    session: AsyncSession,
    *,
    body: LoginRequest,
    settings: Settings,
    user_agent: str | None = None,
) -> IssuedSession:
    """Authenticate an email/password account and issue a session."""
    user = await session.scalar(select(UserRow).where(UserRow.email == body.email))
    if (
        user is None
        or user.password_hash is None
        or not verify_password(body.password, user.password_hash)
    ):
        raise ApiError(
            401,
            "로그인 정보가 맞지 않습니다",
            "이메일 또는 비밀번호를 다시 확인해 주세요.",
            error_type="urn:guna:error:invalid-credentials",
        )
    if not user.is_active:
        raise ApiError(
            403,
            "비활성화된 계정입니다",
            "관리자에게 문의해 주세요.",
            error_type="urn:guna:error:account-disabled",
        )
    return await _issue_session(session, user=user, settings=settings, user_agent=user_agent)


async def rotate_refresh_session(
    session: AsyncSession,
    *,
    raw_refresh: str | None,
    settings: Settings,
    user_agent: str | None = None,
) -> IssuedSession:
    """Rotate a refresh token cookie; revoke entire family on reuse detection."""
    if not raw_refresh:
        raise ApiError(
            401,
            "로그인이 필요합니다",
            "세션 정보가 없습니다.",
            error_type="urn:guna:error:no-refresh-token",
        )

    token_row = await session.scalar(
        select(RefreshTokenRow).where(RefreshTokenRow.token_hash == hash_refresh_token(raw_refresh))
    )
    now = datetime.now(UTC)
    if token_row is None:
        raise ApiError(
            401,
            "세션이 만료되었습니다",
            "다시 로그인해 주세요.",
            error_type="urn:guna:error:invalid-refresh-token",
        )
    if token_row.revoked_at is not None:
        await session.execute(
            update(RefreshTokenRow)
            .where(
                RefreshTokenRow.family_id == token_row.family_id,
                RefreshTokenRow.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await session.commit()
        raise ApiError(
            401,
            "보안을 위해 로그아웃되었습니다",
            "다시 로그인해 주세요.",
            error_type="urn:guna:error:refresh-reused",
        )
    if token_row.expires_at <= now:
        token_row.revoked_at = now
        await session.commit()
        raise ApiError(
            401,
            "세션이 만료되었습니다",
            "다시 로그인해 주세요.",
            error_type="urn:guna:error:refresh-expired",
        )

    user = await session.get(UserRow, token_row.user_id)
    if user is None or not user.is_active:
        raise ApiError(
            401,
            "로그인이 필요합니다",
            "유효한 계정을 찾을 수 없습니다.",
            error_type="urn:guna:error:unauthorized",
        )

    return await _issue_session(
        session,
        user=user,
        settings=settings,
        family_id=token_row.family_id,
        user_agent=user_agent,
        replaced_token=token_row,
    )


async def revoke_refresh_session(session: AsyncSession, *, raw_refresh: str | None) -> None:
    """Revoke the provided refresh token if present."""
    if not raw_refresh:
        return
    token_row = await session.scalar(
        select(RefreshTokenRow).where(RefreshTokenRow.token_hash == hash_refresh_token(raw_refresh))
    )
    if token_row is not None and token_row.revoked_at is None:
        token_row.revoked_at = datetime.now(UTC)
        await session.commit()


async def update_user_nickname(
    session: AsyncSession,
    *,
    user: UserRow,
    nickname: str,
) -> UserProfileResponse:
    """Update a user's nickname after ensuring uniqueness."""
    if nickname == user.nickname:
        return to_user_profile(user)
    existing = await session.scalar(
        select(UserRow.id).where(UserRow.nickname == nickname, UserRow.id != user.id)
    )
    if existing is not None:
        raise ApiError(
            409,
            "이미 사용 중인 닉네임입니다",
            "다른 닉네임을 입력해 주세요.",
            error_type="urn:guna:error:nickname-exists",
        )
    user.nickname = nickname
    user.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(user)
    return to_user_profile(user)

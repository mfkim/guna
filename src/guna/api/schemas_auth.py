"""Pydantic v2 contract schemas for authentication, users, and badge profiles."""

import re
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_email(value: str) -> str:
    cleaned = value.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        msg = "Invalid email address format."
        raise ValueError(msg)
    return cleaned


def _normalize_nickname(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) < 2 or len(cleaned) > 20:
        msg = "Nickname must be between 2 and 20 characters."
        raise ValueError(msg)
    return cleaned


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    nickname: str = Field(min_length=2, max_length=20)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("nickname")
    @classmethod
    def validate_nickname(cls, value: str) -> str:
        return _normalize_nickname(value)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class OAuthAuthorizeResponse(BaseModel):
    provider: str
    authorize_url: str
    state: str


class OAuthCallbackRequest(BaseModel):
    code: str = Field(min_length=1, max_length=512)
    state: str = Field(min_length=1, max_length=2048)


class BadgeProfileSchema(BaseModel):
    best_rank: int | None = None
    best_rank_wins: int
    frame_code: str
    frame_label: str
    representative_badge: str | None = None
    compact_rank_tag: str | None = None
    compact_total_tag: str | None = None
    total_verified_wins: int
    total_verified_net_prize_krw: int
    rank_counts: dict[int, int]
    current_title_code: str
    current_title_label: str
    current_title_threshold: int
    next_title_label: str | None = None
    next_title_threshold: int | None = None
    wins_to_next_title: int
    progress_pct: float


class UserProfileResponse(BaseModel):
    id: int
    email: str | None = None
    nickname: str
    avatar_url: str | None = None
    linked_providers: list[str]
    has_password: bool
    created_at: datetime
    badge: BadgeProfileSchema


class UserProfileUpdateRequest(BaseModel):
    nickname: str | None = Field(default=None, min_length=2, max_length=20)
    avatar_url: str | None = Field(default=None, max_length=500)

    @field_validator("nickname")
    @classmethod
    def validate_nickname(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_nickname(value)

    @field_validator("avatar_url")
    @classmethod
    def validate_avatar_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            msg = "avatar_url must start with http:// or https://."
            raise ValueError(msg)
        return cleaned


class PublicUserProfileResponse(BaseModel):
    id: int
    nickname: str
    avatar_url: str | None = None
    created_at: datetime
    badge: BadgeProfileSchema


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int
    user: UserProfileResponse


class LogoutResponse(BaseModel):
    status: str = "ok"

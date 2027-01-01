"""Pydantic v2 contract schemas for authentication and user profile."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
NICKNAME_RE = re.compile(r"^[가-힣a-zA-Z0-9_]{2,12}$")


def validate_nickname_format(raw: str) -> str:
    cleaned = raw.strip()
    if not NICKNAME_RE.match(cleaned):
        msg = "닉네임은 2~12자의 한글, 영문, 숫자, 밑줄(_)만 사용할 수 있습니다."
        raise ValueError(msg)
    return cleaned


class AuthProvidersResponse(BaseModel):
    kakao: bool
    google: bool


class NicknameCheckResponse(BaseModel):
    nickname: str
    available: bool
    reason: str | None = None


class RegisterRequest(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    nickname: str = Field(min_length=2, max_length=12)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not EMAIL_RE.match(cleaned):
            msg = "올바른 이메일 주소를 입력해 주세요."
            raise ValueError(msg)
        return cleaned

    @field_validator("nickname")
    @classmethod
    def check_nickname(cls, value: str) -> str:
        return validate_nickname_format(value)


class LoginRequest(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not EMAIL_RE.match(cleaned):
            msg = "올바른 이메일 주소를 입력해 주세요."
            raise ValueError(msg)
        return cleaned


class UpdateProfileRequest(BaseModel):
    nickname: str = Field(min_length=2, max_length=12)

    @field_validator("nickname")
    @classmethod
    def check_nickname(cls, value: str) -> str:
        return validate_nickname_format(value)


class UserProfileResponse(BaseModel):
    id: int
    email: str | None = None
    nickname: str
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    user: UserProfileResponse

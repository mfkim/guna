"""Pydantic v2 contract schemas for community posts, comments, and likes."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from lotto.api.schemas import _validate_six_unique_numbers


class AuthorBadgeSummarySchema(BaseModel):
    user_id: int
    nickname: str
    avatar_url: str | None = None
    best_rank: int | None = None
    best_rank_wins: int
    frame_code: str
    representative_badge: str | None = None
    compact_rank_tag: str | None = None
    compact_total_tag: str | None = None
    current_title_label: str


class PostCreateRequest(BaseModel):
    category: Literal["win_cert", "number_share", "free"]
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=3000)
    round: int | None = Field(default=None, ge=1)
    shared_numbers: list[list[int]] | None = Field(default=None, max_length=5)
    ticket_ledger_id: int | None = Field(default=None, ge=1)

    @field_validator("title", "content")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            msg = "Field must not be blank."
            raise ValueError(msg)
        return cleaned

    @field_validator("shared_numbers")
    @classmethod
    def validate_shared_numbers(cls, games: list[list[int]] | None) -> list[list[int]] | None:
        if games is None:
            return None
        if not games:
            msg = "shared_numbers must contain at least 1 game when provided."
            raise ValueError(msg)
        return [
            _validate_six_unique_numbers(game, context=f"shared game {idx + 1}")
            for idx, game in enumerate(games)
        ]


class PostUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    content: str | None = Field(default=None, min_length=1, max_length=3000)

    @field_validator("title", "content")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            msg = "Field must not be blank."
            raise ValueError(msg)
        return cleaned


class CommentCreateRequest(BaseModel):
    content: str = Field(min_length=1, max_length=1000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            msg = "Comment must not be blank."
            raise ValueError(msg)
        return cleaned


class CommentResponse(BaseModel):
    id: int
    post_id: int
    author: AuthorBadgeSummarySchema
    content: str
    created_at: datetime
    updated_at: datetime


class PostSummaryResponse(BaseModel):
    id: int
    category: str
    title: str
    content: str
    round: int | None = None
    shared_numbers: list[list[int]] | None = None
    ticket_ledger_id: int | None = None
    verified_rank: int | None = None
    verified_net_prize_krw: int | None = None
    like_count: int
    comment_count: int
    liked_by_me: bool
    author: AuthorBadgeSummarySchema
    created_at: datetime
    updated_at: datetime


class PostDetailResponse(PostSummaryResponse):
    comments: list[CommentResponse]


class PostListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[PostSummaryResponse]


class PostLikeToggleResponse(BaseModel):
    post_id: int
    liked: bool
    like_count: int

"""Pydantic v2 contract schemas for weekly prediction battles and leaderboard."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from guna.api.schemas import _validate_six_unique_numbers
from guna.api.schemas_community import AuthorBadgeSummarySchema


class BattleEntryUpsertRequest(BaseModel):
    round: int | None = Field(default=None, ge=1)
    numbers: list[int]
    motto: str | None = Field(default=None, max_length=60)

    @field_validator("numbers")
    @classmethod
    def validate_numbers(cls, value: list[int]) -> list[int]:
        return _validate_six_unique_numbers(value, context="battle entry")

    @field_validator("motto")
    @classmethod
    def strip_motto(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class BattleEntryResponse(BaseModel):
    id: int
    round: int
    numbers: list[int]
    motto: str | None = None
    matches: int | None = None
    bonus_matched: bool
    rank: int | None = None
    points: int | None = None
    scored_at: datetime | None = None
    author: AuthorBadgeSummarySchema
    created_at: datetime
    updated_at: datetime


class CurrentBattleResponse(BaseModel):
    latest_drawn_round: int
    target_round: int
    latest_scored_round: int | None = None
    participant_count: int
    my_entry: BattleEntryResponse | None = None
    entries: list[BattleEntryResponse]
    last_round_top: list[BattleEntryResponse]


class BattleLeaderboardRowSchema(BaseModel):
    position: int
    author: AuthorBadgeSummarySchema
    total_points: int
    rounds_participated: int
    hit_count: int
    best_rank: int | None = None
    total_matches: int


class BattleLeaderboardResponse(BaseModel):
    round_filter: int | None = None
    total: int
    items: list[BattleLeaderboardRowSchema]

"""Pydantic v2 contract schemas for shareable group lotto pots."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from guna.api.schemas import _validate_six_unique_numbers


class PotCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    round: int | None = Field(default=None, ge=1)
    host_nickname: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=200)
    initial_numbers: list[int] | None = None

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            msg = "Title must not be blank."
            raise ValueError(msg)
        return cleaned

    @field_validator("host_nickname", "note")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("initial_numbers")
    @classmethod
    def validate_initial(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        return _validate_six_unique_numbers(value, context="initial pot entry")


class PotEntryCreateRequest(BaseModel):
    participant_name: str | None = Field(default=None, max_length=40)
    numbers: list[int]

    @field_validator("participant_name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("numbers")
    @classmethod
    def validate_numbers(cls, value: list[int]) -> list[int]:
        return _validate_six_unique_numbers(value, context="pot entry")


class PotEntryResponse(BaseModel):
    id: int
    participant_name: str
    user_id: int | None = None
    numbers: list[int]
    matched_numbers: list[int]
    bonus_matched: bool
    rank: int | None = None
    result_label: str
    gross_prize_krw: int
    tax_krw: int
    net_prize_krw: int
    created_at: datetime


class PotSummaryResponse(BaseModel):
    invite_code: str
    title: str
    round: int
    host_nickname: str
    note: str | None = None
    entry_count: int
    participant_count: int
    status: Literal["pending", "won", "lost"]
    total_cost_krw: int
    total_net_prize_krw: int
    created_at: datetime


class PotDetailResponse(PotSummaryResponse):
    entry_cost_krw: int
    max_entries: int
    drawn_on: date | None = None
    winning_numbers: list[int] | None = None
    bonus_number: int | None = None
    total_gross_prize_krw: int
    total_tax_krw: int
    per_person_net_prize_krw: int
    entries: list[PotEntryResponse]


class PotListResponse(BaseModel):
    total: int
    items: list[PotSummaryResponse]

"""Pydantic v2 contract schemas for server-side lottery ledger and sync."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from lotto.api.schemas import _validate_six_unique_numbers
from lotto.api.schemas_auth import BadgeProfileSchema


class LedgerGameSchema(BaseModel):
    game_label: str
    purchase_type: str
    numbers: list[int]


class LedgerQrCreateRequest(BaseModel):
    qr_payload: str = Field(min_length=1, max_length=500)
    memo: str | None = Field(default=None, max_length=200)
    client_entry_id: str | None = Field(default=None, max_length=64)
    purchased_at: datetime | None = None


class LedgerManualCreateRequest(BaseModel):
    round: int = Field(ge=1)
    games: list[list[int]] = Field(min_length=1, max_length=5)
    memo: str | None = Field(default=None, max_length=200)
    client_entry_id: str | None = Field(default=None, max_length=64)
    purchased_at: datetime | None = None

    @field_validator("games")
    @classmethod
    def validate_games(cls, games: list[list[int]]) -> list[list[int]]:
        return [
            _validate_six_unique_numbers(game, context=f"game {idx + 1}")
            for idx, game in enumerate(games)
        ]


class LedgerTicketUpdateRequest(BaseModel):
    is_claimed: bool | None = None
    memo: str | None = Field(default=None, max_length=200)


class LedgerTicketResponse(BaseModel):
    id: int
    round: int
    source: str
    ticket_fingerprint: str | None = None
    client_entry_id: str | None = None
    has_tr_code: bool
    is_qr_verified: bool
    games: list[LedgerGameSchema]
    game_count: int
    total_cost_krw: int
    status: str
    best_rank: int | None = None
    win_count: int
    rank_counts: dict[int, int]
    total_gross_prize_krw: int
    total_tax_krw: int
    total_net_prize_krw: int
    claim_deadline: date | None = None
    claim_d_day: int | None = None
    is_claimed: bool
    claimed_at: datetime | None = None
    memo: str | None = None
    purchased_at: datetime
    created_at: datetime


class LedgerTicketSaveResponse(BaseModel):
    ticket: LedgerTicketResponse
    badge: BadgeProfileSchema


class LedgerTicketListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[LedgerTicketResponse]


class LedgerSummaryResponse(BaseModel):
    total_tickets: int
    pending_tickets: int
    won_tickets: int
    lost_tickets: int
    total_spent_krw: int
    total_gross_prize_krw: int
    total_tax_krw: int
    total_net_prize_krw: int
    net_profit_krw: int
    roi_pct: float
    unclaimed_won_count: int
    unclaimed_net_prize_krw: int
    nearest_claim_deadline: date | None = None
    nearest_claim_d_day: int | None = None
    badge: BadgeProfileSchema


class LedgerSyncEntry(BaseModel):
    client_entry_id: str = Field(min_length=1, max_length=64)
    source: Literal["qr", "manual"]
    qr_payload: str | None = Field(default=None, max_length=500)
    round: int | None = Field(default=None, ge=1)
    games: list[list[int]] | None = Field(default=None, max_length=5)
    memo: str | None = Field(default=None, max_length=200)
    is_claimed: bool = False
    purchased_at: datetime | None = None


class LedgerSyncRequest(BaseModel):
    entries: list[LedgerSyncEntry] = Field(min_length=1, max_length=200)


class LedgerSyncItemResult(BaseModel):
    client_entry_id: str
    status: Literal["imported", "skipped_duplicate", "conflict_other_user", "invalid"]
    ticket_id: int | None = None
    detail: str | None = None


class LedgerSyncResponse(BaseModel):
    imported_count: int
    skipped_duplicate_count: int
    conflict_count: int
    invalid_count: int
    results: list[LedgerSyncItemResult]
    summary: LedgerSummaryResponse

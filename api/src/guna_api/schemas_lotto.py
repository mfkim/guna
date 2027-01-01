"""Pydantic v2 request and response schemas for draws, QR/checks, picks, and ledger."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from guna_api.lotto_core import MAX_NUMBER, MIN_NUMBER, NUMBERS_PER_GAME

PurchaseType = Literal["auto", "manual", "semi_auto"]
TicketStatus = Literal["pending", "won", "lost"]
PickStyle = Literal["balanced", "high", "random"]
LedgerSource = Literal["qr", "pick", "manual"]
LedgerFilter = Literal["all", "won", "pending", "watch"]


class DrawResponse(BaseModel):
    round: int
    drawn_on: date
    numbers: list[int]
    bonus: int
    first_prize_amount: int | None
    first_prize_net_amount: int | None
    first_winners: int | None
    second_prize_amount: int | None
    third_prize_amount: int | None
    total_sales: int | None


class LatestDrawResponse(BaseModel):
    latest: DrawResponse | None
    total_rounds: int
    next_round: int
    next_draw_at: datetime


class QrScanRequest(BaseModel):
    payload: str = Field(min_length=1, max_length=512)


class ManualGameInput(BaseModel):
    numbers: list[int] = Field(min_length=NUMBERS_PER_GAME, max_length=NUMBERS_PER_GAME)
    purchase_type: PurchaseType = "manual"

    @field_validator("numbers")
    @classmethod
    def validate_numbers(cls, values: list[int]) -> list[int]:
        if any(n < MIN_NUMBER or n > MAX_NUMBER for n in values):
            raise ValueError("번호는 1부터 45 사이여야 합니다.")
        if len(set(values)) != NUMBERS_PER_GAME:
            raise ValueError("중복되지 않은 6개 번호를 입력해 주세요.")
        return sorted(values)


class TicketCheckRequest(BaseModel):
    round: int = Field(ge=1, le=99999)
    games: list[ManualGameInput] = Field(min_length=1, max_length=5)


class ScoredGameResponse(BaseModel):
    game_label: str
    purchase_type: PurchaseType
    numbers: list[int]
    matched_numbers: list[int]
    bonus_matched: bool
    rank: int | None
    result_label: str
    gross_prize_krw: int
    tax_krw: int
    net_prize_krw: int
    prize_is_estimated: bool


class TicketCheckResponse(BaseModel):
    round: int
    status: TicketStatus
    drawn_on: date | None
    scheduled_draw_date: date
    claim_deadline: date | None
    winning_numbers: list[int] | None
    bonus_number: int | None
    ticket_fingerprint: str | None
    has_tr_code: bool
    total_cost_krw: int
    total_gross_prize_krw: int
    total_tax_krw: int
    total_net_prize_krw: int
    best_rank: int | None
    win_count: int
    games: list[ScoredGameResponse]


class PickGenerateRequest(BaseModel):
    style: PickStyle = "balanced"
    count: int = Field(default=5, ge=1, le=5)


class PickGameResponse(BaseModel):
    game_label: str
    numbers: list[int]
    high_count: int
    sum_value: int
    odd_count: int
    summary: str


class PickGenerateResponse(BaseModel):
    style: PickStyle
    next_round: int
    games: list[PickGameResponse]


class LedgerCreateRequest(BaseModel):
    source: LedgerSource
    qr_payload: str | None = Field(default=None, max_length=512)
    round: int | None = Field(default=None, ge=1, le=99999)
    games: list[ManualGameInput] | None = Field(default=None, min_length=1, max_length=5)
    is_purchased: bool = True
    memo: str | None = Field(default=None, max_length=120)
    client_entry_id: str | None = Field(default=None, max_length=64)


class LedgerPatchRequest(BaseModel):
    is_purchased: bool | None = None
    is_claimed: bool | None = None
    memo: str | None = Field(default=None, max_length=120)


class LedgerEntryResponse(BaseModel):
    id: int
    round: int
    source: LedgerSource
    is_qr_verified: bool
    is_purchased: bool
    status: TicketStatus
    drawn_on: date | None
    scheduled_draw_date: date
    claim_deadline: date | None
    is_claimed: bool
    memo: str | None
    game_count: int
    total_cost_krw: int
    total_gross_prize_krw: int
    total_tax_krw: int
    total_net_prize_krw: int
    best_rank: int | None
    win_count: int
    winning_numbers: list[int] | None
    bonus_number: int | None
    games: list[ScoredGameResponse]
    created_at: datetime


class LedgerSummaryResponse(BaseModel):
    purchased_entries: int
    watch_entries: int
    total_games: int
    total_cost_krw: int
    total_gross_prize_krw: int
    total_tax_krw: int
    total_net_prize_krw: int
    net_profit_krw: int
    roi_percent: float
    win_entries: int
    pending_entries: int
    best_rank: int | None


class LedgerSyncRequest(BaseModel):
    entries: list[LedgerCreateRequest] = Field(min_length=1, max_length=50)


class LedgerSyncResponse(BaseModel):
    imported: int
    skipped: int
    entries: list[LedgerEntryResponse]

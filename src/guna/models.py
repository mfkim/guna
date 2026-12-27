"""Core domain types and constants for Korean Lotto 6/45."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

NUMBERS_PER_DRAW = 6
MIN_NUMBER = 1
MAX_NUMBER = 45
FIRST_ROUND = 1
RETAILER_START_ROUND = 262
ONLINE_RETAILER_ID = "51100000"
FIRST_DRAW_DATE = date(2002, 12, 7)
DRAW_INTERVAL = timedelta(days=7)

type PurchaseType = Literal["auto", "manual", "semi_auto", "unknown"]


@dataclass(frozen=True, slots=True, order=True)
class Draw:
    """One weekly draw: six main numbers (ascending) plus the bonus number."""

    round: int
    drawn_on: date
    numbers: tuple[int, ...]
    bonus: int


@dataclass(frozen=True, slots=True)
class DrawPrize:
    """Prize pool, total sales, and winner counts for one draw."""

    round: int
    total_sales_amount: int
    first_winners: int
    first_prize_amount: int
    first_auto_winners: int | None
    first_manual_winners: int | None
    first_semi_auto_winners: int | None
    second_winners: int
    second_prize_amount: int
    third_winners: int
    third_prize_amount: int
    fourth_winners: int
    fifth_winners: int


@dataclass(frozen=True, slots=True)
class Retailer:
    """Master record for an official dhlottery retail store (or online portal)."""

    retailer_id: str
    name: str
    address: str
    road_address: str | None
    region: str
    district: str | None
    phone: str | None
    status: str
    is_online: bool
    latitude: float | None
    longitude: float | None


@dataclass(frozen=True, slots=True)
class WinningRetailerEvent:
    """Aggregated winning ticket count for one (round, rank, retailer, purchase_type)."""

    round: int
    rank: int
    retailer_id: str
    purchase_type: PurchaseType
    win_count: int


def scheduled_date(round_no: int) -> date:
    """Saturday on which ``round_no`` is scheduled (weekly cadence since round 1)."""
    return FIRST_DRAW_DATE + DRAW_INTERVAL * (round_no - FIRST_ROUND)

"""Core domain types and constants for Korean Lotto 6/45."""

from dataclasses import dataclass
from datetime import date, timedelta

NUMBERS_PER_DRAW = 6
MIN_NUMBER = 1
MAX_NUMBER = 45
FIRST_ROUND = 1
FIRST_DRAW_DATE = date(2002, 12, 7)
DRAW_INTERVAL = timedelta(days=7)


@dataclass(frozen=True, slots=True, order=True)
class Draw:
    """One weekly draw: six main numbers (ascending) plus the bonus number."""

    round: int
    drawn_on: date
    numbers: tuple[int, ...]
    bonus: int


def scheduled_date(round_no: int) -> date:
    """Saturday on which ``round_no`` is scheduled (weekly cadence since round 1)."""
    return FIRST_DRAW_DATE + DRAW_INTERVAL * (round_no - FIRST_ROUND)

from datetime import date

from lotto.models import scheduled_date


def test_first_round_is_2002_12_07() -> None:
    assert scheduled_date(1) == date(2002, 12, 7)


def test_known_recent_round_matches_official_date() -> None:
    assert scheduled_date(1253) == date(2026, 12, 5)


def test_schedule_is_always_saturday() -> None:
    assert all(scheduled_date(r).weekday() == 5 for r in range(1, 1300))

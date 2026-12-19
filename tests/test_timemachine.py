"""Unit tests for the historical Time-Machine simulator."""

from datetime import date, timedelta

import pytest

from lotto.db.models import DrawRow
from lotto.stats.timemachine import crowding_tier_label, explain_crowding, simulate_time_machine


def _make_row(
    round_no: int,
    numbers: tuple[int, int, int, int, int, int],
    bonus: int,
    *,
    first_prize: int | None = 1_500_000_000,
    second_prize: int | None = 50_000_000,
    third_prize: int | None = 1_400_000,
) -> DrawRow:
    return DrawRow(
        round=round_no,
        drawn_on=date(2002, 12, 7) + timedelta(days=7 * (round_no - 1)),
        n1=numbers[0],
        n2=numbers[1],
        n3=numbers[2],
        n4=numbers[3],
        n5=numbers[4],
        n6=numbers[5],
        bonus=bonus,
        first_prize_amount=first_prize,
        second_prize_amount=second_prize,
        third_prize_amount=third_prize,
    )


def test_crowding_tier_labels_and_explanations() -> None:
    assert crowding_tier_label(0.80) == "독식 유리"
    assert crowding_tier_label(1.00) == "보통"
    assert crowding_tier_label(1.25) == "인기 집중"

    # High numbers + consecutive + low month <= 1
    high_reasons = explain_crowding((20, 32, 33, 38, 41, 45), 0.82)
    assert any("고번호" in r for r in high_reasons)
    assert any("억제" in r for r in high_reasons)
    assert any("연속번호" in r for r in high_reasons)

    # Low month cluster + same OMR vertical column (1, 8, 15, 22 -> col 0)
    crowded_reasons = explain_crowding((1, 8, 10, 12, 15, 22), 1.35)
    assert any("쏠림" in r for r in crowded_reasons)
    assert any("세로줄" in r for r in crowded_reasons)

    # Balanced neutral ticket triggers fallback reason (cols: 2,2,1,3,1,4; low_month=2; high=1)
    neutral = explain_crowding((3, 10, 16, 25, 30, 40), 1.02)
    assert any("예상 혼잡도" in r for r in neutral)


def test_simulate_time_machine_hits_legacy_price_and_estimated_fallback() -> None:
    draws = [
        _make_row(87, (1, 2, 3, 4, 5, 6), 7, first_prize=None),  # legacy 2,000 KRW, 1st est
        _make_row(88, (1, 2, 3, 4, 5, 40), 7),  # 1,000 KRW, 3rd
        _make_row(89, (1, 2, 3, 40, 41, 42), 7),  # 1,000 KRW, 5th
        _make_row(90, (30, 31, 32, 33, 34, 35), 44),  # miss
    ]
    res = simulate_time_machine([6, 2, 4, 1, 5, 3], draws)
    assert res.numbers == (1, 2, 3, 4, 5, 6)
    assert res.rounds_simulated == 4
    assert res.total_spent_krw == 5_000  # 2000 + 1000 + 1000 + 1000
    assert res.rank_counts == {1: 1, 2: 0, 3: 1, 4: 0, 5: 1}
    assert res.best_rank == 1
    assert res.total_hits == 3
    assert res.used_estimated_prizes is True
    assert res.top_hits[0].round == 87
    assert res.net_profit_krw > 0
    assert res.roi_pct > 0
    assert "최고 1등" in res.share_headline

    # Range filter yielding zero hits
    miss_only = simulate_time_machine([1, 2, 3, 4, 5, 6], draws, start_round=90, end_round=90)
    assert miss_only.best_rank is None
    assert miss_only.total_hits == 0
    assert miss_only.net_profit_krw == -1_000
    assert "전패" in miss_only.share_headline


@pytest.mark.parametrize(
    ("numbers", "start_round", "end_round", "pattern"),
    [
        ([1, 2, 3, 4, 5], None, None, "exactly 6"),
        ([1, 2, 3, 4, 5, 46], None, None, "between 1 and 45"),
        ([1, 1, 3, 4, 5, 6], None, None, "distinct"),
        ([1, 2, 3, 4, 5, 6], 10, 5, "start_round"),
        ([1, 2, 3, 4, 5, 6], 500, 600, "No draws"),
    ],
)
def test_simulate_time_machine_validation_errors(
    numbers: list[int],
    start_round: int | None,
    end_round: int | None,
    pattern: str,
) -> None:
    draws = [_make_row(1, (1, 2, 3, 4, 5, 6), 7)]
    with pytest.raises(ValueError, match=pattern):
        simulate_time_machine(numbers, draws, start_round=start_round, end_round=end_round)

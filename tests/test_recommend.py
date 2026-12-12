"""Unit tests for the sales-normalized anti-crowding recommendation model."""

from collections.abc import Sequence
from datetime import date, timedelta

import numpy as np
import pytest

from lotto.db.models import DrawRow
from lotto.recommend import anticrowding
from lotto.recommend.anticrowding import (
    _explain_game,
    combination_features,
    crowding_ratio,
    fit_crowding_model,
    generate_anti_crowding_games,
    ticket_price_krw,
)


def _draw_row(
    round_no: int,
    numbers: Sequence[int],
    *,
    sales: int | None = 100_000_000_000,
    first_winners: int | None = 12,
) -> DrawRow:
    n1, n2, n3, n4, n5, n6 = numbers
    bonus = next(n for n in range(45, 0, -1) if n not in numbers)
    return DrawRow(
        round=round_no,
        drawn_on=date(2002, 12, 7) + timedelta(days=7 * (round_no - 1)),
        n1=n1,
        n2=n2,
        n3=n3,
        n4=n4,
        n5=n5,
        n6=n6,
        bonus=bonus,
        total_sales_amount=sales,
        first_winners=first_winners,
    )


def test_ticket_price_and_crowding_ratio() -> None:
    assert ticket_price_krw(87) == 2_000
    assert ticket_price_krw(88) == 1_000

    # Round 87: 2,000 KRW -> 8,145,060 tickets => expected 1.0 winner
    assert crowding_ratio(87, 8_145_060 * 2_000, 2) == pytest.approx(2.0)
    # Round 88: 1,000 KRW -> 8,145,060 tickets => expected 1.0 winner
    assert crowding_ratio(88, 8_145_060 * 1_000, 3) == pytest.approx(3.0)

    with pytest.raises(ValueError, match="total_sales_amount must be > 0"):
        crowding_ratio(100, 0, 1)


def test_combination_features_and_explain_branches() -> None:
    feats = combination_features((1, 2, 11, 21, 35, 45))
    # birthday=4, low_month=3, consec=1 (1-2), same_last_digit=(1,11,21)->3 + (35,45)->1 = 4
    assert feats[0] == 4.0
    assert feats[1] == 3.0
    assert feats[2] == 1.0
    assert feats[3] == 4.0
    assert feats[5] == 44.0

    # All positive reasons triggered
    rich = _explain_game((13, 32, 33, 38, 41, 45), 0.75)
    assert len(rich) == 4

    # Fallback reason: high_cnt=0, low_month=3, consec=0, max_col=4 (1,8,15,22 all col 0)
    fallback = _explain_game((1, 3, 8, 10, 15, 22), 0.91)
    assert len(fallback) == 1
    assert "0.91x" in fallback[0]


def test_fit_crowding_model_heuristic_ridge_and_zero_variance() -> None:
    with pytest.raises(ValueError, match="ridge_alpha must be > 0"):
        fit_crowding_model([], ridge_alpha=0.0)

    # Fewer than MIN_TRAINING_ROUNDS -> heuristic fallback
    small = [_draw_row(1, (1, 5, 10, 15, 20, 25))]
    heuristic = fit_crowding_model(small)
    assert heuristic.strategy == "anti_crowding_heuristic_v1"
    assert heuristic.r2 is None
    assert len(heuristic.feature_weight_map()) == 7

    # Constant target & identical features -> ss_tot == 0 and std == 0 handled safely
    const_rows = [_draw_row(100 + i, (1, 5, 10, 15, 20, 25), first_winners=10) for i in range(35)]
    const_model = fit_crowding_model(const_rows)
    assert const_model.strategy == "anti_crowding_ridge_v1"
    assert const_model.r2 == 0.0

    # Realistic varied data -> positive R2
    rng = np.random.default_rng(7)
    varied: list[DrawRow] = []
    for i in range(60):
        nums = tuple(int(x) for x in np.sort(rng.choice(45, size=6, replace=False) + 1))
        low_cnt = sum(1 for n in nums if n <= 12)
        varied.append(_draw_row(200 + i, nums, first_winners=8 + 3 * low_cnt))
    fitted = fit_crowding_model(varied)
    assert fitted.strategy == "anti_crowding_ridge_v1"
    assert fitted.r2 is not None
    assert fitted.r2 > 0.0


def test_generate_anti_crowding_games_validation_and_fallbacks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValueError, match="n_games must be between 1 and 10"):
        generate_anti_crowding_games([], n_games=0)
    with pytest.raises(ValueError, match="pool_size must be >="):
        generate_anti_crowding_games([], n_games=5, pool_size=20)

    # Trigger duplicate-candidate skip in sampling loop via deterministic fake RNG
    real_rng = np.random.default_rng(123)
    calls = 0

    class _DupFirstRng:
        def choice(self, a: int, size: int, replace: bool) -> np.ndarray:
            nonlocal calls
            calls += 1
            if calls <= 2:
                return np.array([0, 1, 2, 3, 4, 5])
            return real_rng.choice(a, size=size, replace=replace)

    monkeypatch.setattr(anticrowding.np.random, "default_rng", lambda _seed: _DupFirstRng())
    # max_overlap=0 with n_games=8 forces diversity fallback (8*6=48 > 45)
    res = generate_anti_crowding_games([], n_games=8, pool_size=80, seed=1, max_overlap=0)
    assert len(res.games) == 8
    assert res.strategy == "anti_crowding_heuristic_v1"

"""Unit and full-history tests for feature extraction and summary statistics."""

from datetime import date, timedelta
from pathlib import Path

import pytest

from lotto.features import extract_features, summarize_features
from lotto.ingest.store import read_csv
from lotto.models import Draw


def _draw(round_no: int, numbers: tuple[int, ...], bonus: int = 45) -> Draw:
    return Draw(
        round=round_no,
        drawn_on=date(2002, 12, 7) + timedelta(days=7 * (round_no - 1)),
        numbers=numbers,
        bonus=bonus,
    )


def test_extract_features_sorts_rounds_and_computes_metrics() -> None:
    d1 = _draw(1, (1, 2, 11, 22, 33, 44), bonus=7)
    d2 = _draw(2, (2, 11, 23, 24, 25, 40), bonus=8)
    d4 = _draw(4, (5, 15, 25, 35, 41, 42), bonus=9)

    features = extract_features([d4, d2, d1])
    assert [f.round for f in features] == [1, 2, 4]

    f1, f2, f4 = features
    assert f1.total_sum == 113
    assert f1.odd_count == 3
    assert f1.even_count == 3
    assert f1.decades == (2, 1, 1, 1, 1)
    assert f1.consecutive_pairs == 1
    assert f1.above_31_count == 2
    assert f1.unique_last_digits == 4
    assert f1.span == 43
    assert f1.repeat_from_prev is None

    assert f2.consecutive_pairs == 2
    assert f2.repeat_from_prev == 2

    # Round 3 is missing, so round 4 has no direct predecessor.
    assert f4.repeat_from_prev is None


def test_summarize_features_single_draw_and_explicit_features() -> None:
    draws = [_draw(1, (3, 14, 21, 28, 35, 42), bonus=9)]
    feats = extract_features(draws)
    summary = summarize_features(draws, feats)

    assert summary.rounds == 1
    assert summary.sum_mean == 143.0
    assert summary.sum_std == 0.0
    assert summary.repeat_mean == 0.0
    assert summary.sum_in_100_175_pct == 100.0
    assert summary.above_31_ge_2_pct == 100.0
    assert summary.number_counts[3] == 1
    assert summary.bonus_counts[9] == 1


def test_summarize_features_validation_errors() -> None:
    with pytest.raises(ValueError, match="draws must not be empty"):
        summarize_features([])

    draws = [_draw(1, (1, 2, 3, 4, 5, 6), bonus=7)]
    with pytest.raises(ValueError, match="features length must match"):
        summarize_features(draws, [])


def test_summarize_features_full_history_csv() -> None:
    draws = read_csv(Path("data/processed/draws.csv"))
    summary = summarize_features(draws)

    assert summary.rounds == len(draws)
    assert summary.first_round == 1
    assert summary.last_round == draws[-1].round
    assert sum(summary.number_counts.values()) == len(draws) * 6
    assert sum(summary.bonus_counts.values()) == len(draws)
    assert sum(summary.decade_totals.values()) == len(draws) * 6
    assert 130.0 < summary.sum_mean < 146.0

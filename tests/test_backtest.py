"""Unit, statistical, reproducibility, and CLI tests for walk-forward backtesting."""

import json
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from lotto.backtest import (
    cold_strategy,
    hot_strategy,
    paired_permutation_test,
    passes_structural_filter,
    random_strategy,
    recent_hot_strategy,
    run_backtest,
    structural_strategy,
)
from lotto.cli import main
from lotto.ingest.store import read_csv
from lotto.models import Draw


def _draw(round_no: int, numbers: tuple[int, ...], bonus: int = 45) -> Draw:
    return Draw(
        round=round_no,
        drawn_on=date(2002, 12, 7) + timedelta(days=7 * (round_no - 1)),
        numbers=numbers,
        bonus=bonus,
    )


def test_passes_structural_filter_all_branches() -> None:
    assert passes_structural_filter((7, 14, 23, 28, 36, 42)) is True
    assert passes_structural_filter((1, 2, 3, 4, 5, 6)) is False  # sum < 100
    assert passes_structural_filter((35, 38, 40, 42, 43, 45)) is False  # sum > 175
    assert passes_structural_filter((10, 12, 14, 24, 34, 42)) is False  # 0 odd
    assert passes_structural_filter((11, 12, 13, 24, 34, 42)) is False  # 2 consecutive pairs
    assert passes_structural_filter((15, 20, 22, 25, 27, 30)) is False  # 0 numbers > 31


def test_all_strategies_output_valid_sorted_tickets() -> None:
    history = [_draw(r, (1, 2, 3, 4, 5, 6), bonus=7) for r in range(1, 25)]
    rng = np.random.default_rng(123)

    for fn in (
        random_strategy,
        hot_strategy,
        cold_strategy,
        recent_hot_strategy,
        structural_strategy,
    ):
        tickets = fn(history, 5, rng)
        assert len(tickets) == 5
        for ticket in tickets:
            assert len(ticket) == 6
            assert list(ticket) == sorted(set(ticket))
            assert all(1 <= n <= 45 for n in ticket)

    for ticket in structural_strategy(history, 10, rng):
        assert passes_structural_filter(ticket)


def test_paired_permutation_test_validation_and_signal() -> None:
    rng = np.random.default_rng(7)
    with pytest.raises(ValueError, match="diffs must not be empty"):
        paired_permutation_test(np.asarray([], dtype=np.float64), n_permutations=10, rng=rng)
    with pytest.raises(ValueError, match="n_permutations must be >= 1"):
        paired_permutation_test(np.asarray([1.0], dtype=np.float64), n_permutations=0, rng=rng)

    mean_zero, p_zero = paired_permutation_test(
        np.zeros(20, dtype=np.float64),
        n_permutations=100,
        rng=rng,
    )
    assert mean_zero == 0.0
    assert p_zero == 1.0

    mean_pos, p_pos = paired_permutation_test(
        np.full(30, 5.0, dtype=np.float64),
        n_permutations=200,
        rng=rng,
    )
    assert mean_pos == pytest.approx(5.0)
    assert p_pos < 0.01


def test_run_backtest_validation_errors() -> None:
    draws = [_draw(r, (1, 10, 20, 30, 35, 42), bonus=7) for r in range(1, 11)]

    with pytest.raises(ValueError, match="warmup must be >= 1"):
        run_backtest(draws, warmup=0)
    with pytest.raises(ValueError, match="games_per_round must be >= 1"):
        run_backtest(draws, warmup=2, games_per_round=0)
    with pytest.raises(ValueError, match="n_permutations must be >= 1"):
        run_backtest(draws, warmup=2, n_permutations=0)
    with pytest.raises(ValueError, match="alpha must be between 0 and 1"):
        run_backtest(draws, warmup=2, alpha=1.0)
    with pytest.raises(ValueError, match="need more than warmup"):
        run_backtest(draws, warmup=10)
    with pytest.raises(ValueError, match="strategies must not be empty"):
        run_backtest(draws, warmup=2, strategies={})


def test_run_backtest_detects_oracle_and_is_reproducible() -> None:
    draws = [_draw(r, (1, 2, 3, 4, 5, 6), bonus=7) for r in range(1, 26)]

    def oracle(
        history: Sequence[Draw],
        games: int,
        rng: np.random.Generator,
    ) -> list[tuple[int, ...]]:
        _ = (history, rng)
        return [(1, 2, 3, 4, 5, 6) for _ in range(games)]

    r1 = run_backtest(
        draws,
        warmup=5,
        games_per_round=2,
        n_permutations=200,
        seed=99,
        strategies={"oracle": oracle},
    )
    r2 = run_backtest(
        draws,
        warmup=5,
        games_per_round=2,
        n_permutations=200,
        seed=99,
        strategies={"oracle": oracle},
    )

    assert r1 == r2
    assert r1.any_beats_random is True
    assert "outperformed uniform random" in r1.conclusion
    oracle_res = next(res for res in r1.results if res.name == "oracle")
    assert oracle_res.significant_diff is True
    assert oracle_res.mean_matches_per_game == pytest.approx(6.0)
    assert oracle_res.rank_counts[1] == 40


def test_run_backtest_real_history_shows_zero_edge() -> None:
    draws = read_csv(Path("data/processed/draws.csv"))
    report = run_backtest(draws, warmup=100, games_per_round=5, n_permutations=300, seed=42)

    assert report.rounds_evaluated == len(draws) - 100
    assert report.first_eval_round == 101
    assert report.last_eval_round == draws[-1].round
    assert report.any_beats_random is False
    assert "observed edge is zero" in report.conclusion


def test_cli_backtest_csv_text_json_and_errors(
    capsys: pytest.CaptureFixture[str],
) -> None:
    draws = read_csv(Path("data/processed/draws.csv"))
    total = len(draws)
    last_round = draws[-1].round
    warmup_text = total - 50
    warmup_json = total - 10

    assert (
        main(
            [
                "backtest",
                "--source",
                "csv",
                "--warmup",
                str(warmup_text),
                "--games",
                "2",
                "--permutations",
                "100",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    first_eval = draws[warmup_text].round
    expected_header = (
        f"=== Walk-Forward Backtest (csv: rounds {first_eval}..{last_round}, n=50) ==="
    )
    assert expected_header in out
    assert "[BASE]" in out
    assert "[ZERO]" in out

    assert (
        main(
            [
                "backtest",
                "--source",
                "csv",
                "--warmup",
                str(warmup_json),
                "--games",
                "2",
                "--permutations",
                "50",
                "--format",
                "json",
            ]
        )
        == 0
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["source"] == "csv"
    assert payload["backtest"]["rounds_evaluated"] == 10

    assert main(["backtest", "--source", "csv", "--warmup", "0"]) == 1
    assert "backtest failed" in capsys.readouterr().err

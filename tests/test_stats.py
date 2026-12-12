"""Unit and full-history tests for randomness hypothesis tests and CLI analyze."""

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from lotto.cli import main
from lotto.ingest.store import read_csv
from lotto.models import Draw
from lotto.stats import holm_bonferroni, run_randomness_tests


def _draw(round_no: int, numbers: tuple[int, ...], bonus: int = 45) -> Draw:
    return Draw(
        round=round_no,
        drawn_on=date(2002, 12, 7) + timedelta(days=7 * (round_no - 1)),
        numbers=numbers,
        bonus=bonus,
    )


def test_holm_bonferroni_step_down_and_cap() -> None:
    adjusted = holm_bonferroni([0.01, 0.04, 0.03, 0.50])
    assert adjusted == pytest.approx([0.04, 0.09, 0.09, 0.50])
    assert holm_bonferroni([0.4, 0.8]) == pytest.approx([0.8, 0.8])
    assert holm_bonferroni([0.6, 0.8]) == pytest.approx([1.0, 1.0])


def test_randomness_validation_errors() -> None:
    sample = [_draw(1, (1, 2, 3, 4, 5, 6), bonus=7)]
    with pytest.raises(ValueError, match="draws must not be empty"):
        run_randomness_tests([])
    with pytest.raises(ValueError, match="alpha must be between 0 and 1"):
        run_randomness_tests(sample, alpha=0.0)
    with pytest.raises(ValueError, match="alpha must be between 0 and 1"):
        run_randomness_tests(sample, alpha=1.0)


def test_randomness_degenerate_edge_cases() -> None:
    # 1) Single draw with sum == 138: empty signs, 0 lag pairs, 0 repeat pairs.
    single = run_randomness_tests([_draw(1, (1, 10, 20, 30, 35, 42), bonus=7)])
    by_name = {t.name: t for t in single.tests}
    assert by_name["sum_runs_test"].p_value == 1.0
    assert by_name["sum_lag1_autocorrelation"].p_value == 1.0
    assert by_name["consecutive_repeat_gof"].p_value == 1.0

    # 2) Two draws (one below median, one above): runs variance == 0.
    two = run_randomness_tests(
        [
            _draw(1, (1, 10, 15, 20, 25, 29), bonus=7),
            _draw(2, (10, 20, 30, 35, 40, 45), bonus=8),
        ]
    )
    assert {t.name: t for t in two.tests}["sum_runs_test"].p_value == 1.0

    # 3) Constant sums: zero variance in both x and y + all below median.
    const_x = run_randomness_tests(
        [_draw(r, (1, 10, 15, 20, 25, 29), bonus=7) for r in range(1, 5)]
    )
    assert {t.name: t for t in const_x.tests}["sum_lag1_autocorrelation"].p_value == 1.0

    # 4) Constant trailing sums: std(x) > 0, std(y) == 0.
    const_y = run_randomness_tests(
        [
            _draw(1, (5, 15, 25, 30, 35, 40), bonus=7),
            _draw(2, (1, 10, 15, 20, 25, 29), bonus=7),
            _draw(3, (1, 10, 15, 20, 25, 29), bonus=7),
            _draw(4, (1, 10, 15, 20, 25, 29), bonus=7),
        ]
    )
    assert {t.name: t for t in const_y.tests}["sum_lag1_autocorrelation"].p_value == 1.0

    # 5) Perfectly linear sums [100, 102, 104, 106]: exact lag-1 correlation == 1.0.
    linear = run_randomness_tests(
        [
            _draw(1, (1, 10, 15, 20, 25, 29), bonus=7),
            _draw(2, (1, 10, 15, 20, 25, 31), bonus=7),
            _draw(3, (1, 10, 15, 20, 25, 33), bonus=7),
            _draw(4, (1, 10, 15, 20, 25, 35), bonus=7),
        ]
    )
    lag1 = {t.name: t for t in linear.tests}["sum_lag1_autocorrelation"]
    assert lag1.statistic == pytest.approx(1.0)
    assert lag1.p_value == 0.0


def test_randomness_rejects_biased_synthetic_draws() -> None:
    biased = [_draw(r, (1, 2, 3, 4, 5, 6), bonus=7) for r in range(1, 21)]
    report = run_randomness_tests(biased)

    assert report.any_rejected is True
    assert "At least one test rejected H0" in report.conclusion
    by_name = {t.name: t for t in report.tests}
    assert by_name["main_number_uniformity"].reject_h0 is True


def test_randomness_passes_full_history_csv() -> None:
    draws = read_csv(Path("data/processed/draws.csv"))
    report = run_randomness_tests(draws)

    assert report.rounds == len(draws)
    assert len(report.tests) == 6
    assert report.any_rejected is False
    assert all(not t.reject_h0 for t in report.tests)


def test_cli_analyze_csv_text_json_and_invalid_alpha(
    capsys: pytest.CaptureFixture[str],
) -> None:
    draws = read_csv(Path("data/processed/draws.csv"))
    total = len(draws)
    last_round = draws[-1].round

    assert main(["analyze", "--source", "csv"]) == 0
    text_out = capsys.readouterr().out
    assert f"=== Lotto 6/45 Analysis (csv: rounds 1..{last_round}) ===" in text_out
    assert "[PASS  ]" in text_out

    assert main(["analyze", "--source", "csv", "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["source"] == "csv"
    assert payload["summary"]["rounds"] == total
    assert payload["randomness"]["any_rejected"] is False

    assert main(["analyze", "--source", "csv", "--alpha", "1.5"]) == 1
    assert "analyze failed" in capsys.readouterr().err

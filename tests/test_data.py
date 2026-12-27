"""Checks against the real committed data (baseline snapshot, CSV and prediction logs)."""

import json
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from guna.ingest.pipeline import DRAWS_CSV
from guna.ingest.store import read_csv
from guna.models import MAX_NUMBER, MIN_NUMBER, NUMBERS_PER_DRAW, Draw
from guna.validate import check_history
from tests.conftest import ROOT, TODAY

PREDICTIONS = sorted((ROOT / "predictions").glob("*.json"))


def test_baseline_is_complete_and_valid(baseline_draws: list[Draw]) -> None:
    assert len(baseline_draws) == 1253
    assert baseline_draws[0].round == 1
    assert check_history(baseline_draws, today=TODAY) == []


def test_round_1253_matches_known_result(baseline_draws: list[Draw]) -> None:
    last = baseline_draws[-1]
    assert last.round == 1253
    assert last.drawn_on == date(2026, 12, 5)
    assert last.numbers == (6, 12, 16, 20, 32, 41)
    assert last.bonus == 18


def test_committed_csv_is_consistent_with_baseline(baseline_draws: list[Draw]) -> None:
    stored = read_csv(ROOT / "data" / DRAWS_CSV)
    assert stored[: len(baseline_draws)] == baseline_draws
    assert check_history(stored, today=datetime.now(ZoneInfo("Asia/Seoul")).date()) == []


@pytest.mark.parametrize("path", PREDICTIONS, ids=lambda p: p.name)
def test_prediction_logs_are_well_formed(path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    assert path.stem == str(data["round"])
    assert data["games"], "at least one game"
    for game in data["games"]:
        assert len(game) == NUMBERS_PER_DRAW
        assert len(set(game)) == NUMBERS_PER_DRAW
        assert all(MIN_NUMBER <= n <= MAX_NUMBER for n in game)

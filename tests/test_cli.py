import json
import runpy
import sys
from pathlib import Path

import httpx
import pytest

from lotto import cli
from lotto.cli import main
from lotto.ingest.pipeline import DRAWS_CSV
from lotto.ingest.store import write_csv
from tests.conftest import ROOT, json_response, make_history, mirror_json, routed_client

REAL_DATA = ROOT / "data"


def test_verify_committed_csv_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["verify", "--data-dir", str(REAL_DATA)]) == 0
    assert capsys.readouterr().out.startswith("OK: ")


def test_verify_reports_problems(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    history = [d for d in make_history(10) if d.round != 5]
    write_csv(history, tmp_path / DRAWS_CSV)
    assert main(["verify", "--data-dir", str(tmp_path)]) == 1
    assert "missing rounds: 5" in capsys.readouterr().err


def test_ingest_command_success_and_up_to_date(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    history = make_history(12)
    monkeypatch.setattr(
        cli,
        "build_client",
        lambda: routed_client(
            lambda: httpx.Response(500), lambda: json_response(mirror_json(history))
        ),
    )

    assert main(["ingest", "--data-dir", str(tmp_path)]) == 0
    assert "added rounds 1..12 (total 12)" in capsys.readouterr().out
    assert main(["ingest", "--data-dir", str(tmp_path), "--source", "mirror"]) == 0
    assert "already up to date" in capsys.readouterr().out


def test_ingest_command_failure_exit_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        cli,
        "build_client",
        lambda: routed_client(lambda: httpx.Response(500), lambda: httpx.Response(500)),
    )
    assert main(["ingest", "--data-dir", str(tmp_path)]) == 1
    assert "ingest failed" in capsys.readouterr().err


def test_score_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    history = make_history(5)
    write_csv(history, tmp_path / DRAWS_CSV)
    draw = history[-1]
    losing = [n for n in range(1, 46) if n not in {*draw.numbers, draw.bonus}][:6]
    prediction = tmp_path / "p.json"
    prediction.write_text(
        json.dumps({"round": 5, "games": [list(draw.numbers), losing]}), encoding="utf-8"
    )

    assert main(["score", str(prediction), "--data-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "game A" in out
    assert "6 match, 1등" in out
    assert "0 match, 낙첨" in out


def test_score_command_requires_ingested_round(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_csv(make_history(3), tmp_path / DRAWS_CSV)
    prediction = tmp_path / "p.json"
    prediction.write_text(json.dumps({"round": 99, "games": []}), encoding="utf-8")
    assert main(["score", str(prediction), "--data-dir", str(tmp_path)]) == 1
    assert "not ingested yet" in capsys.readouterr().err


def test_module_entry_point(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["lotto", "verify", "--data-dir", str(REAL_DATA)])
    with pytest.raises(SystemExit) as info:
        runpy.run_module("lotto", run_name="__main__")
    assert info.value.code == 0

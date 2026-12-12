import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from lotto.ingest.sources import FetchResult
from lotto.ingest.store import CSV_HEADER, read_csv, snapshot_raw, write_csv
from tests.conftest import make_history


def test_csv_roundtrip_is_exact_and_sorted(tmp_path: Path) -> None:
    history = make_history(25)
    path = tmp_path / "nested" / "draws.csv"
    write_csv(list(reversed(history)), path)
    assert read_csv(path) == history
    assert path.read_text(encoding="utf-8").splitlines()[0] == ",".join(CSV_HEADER)


def test_csv_output_is_deterministic(tmp_path: Path) -> None:
    history = make_history(10)
    write_csv(history, tmp_path / "a.csv")
    write_csv(list(reversed(history)), tmp_path / "b.csv")
    assert (tmp_path / "a.csv").read_bytes() == (tmp_path / "b.csv").read_bytes()


def test_read_csv_rejects_unexpected_header(tmp_path: Path) -> None:
    path = tmp_path / "bad.csv"
    path.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unexpected header"):
        read_csv(path)


def test_failed_write_keeps_old_file_and_leaves_no_temp_files(tmp_path: Path) -> None:
    path = tmp_path / "draws.csv"
    write_csv(make_history(3), path)
    before = path.read_bytes()
    broken = replace(make_history(3)[0], drawn_on=None)  # type: ignore[arg-type]
    with pytest.raises(AttributeError):
        write_csv([broken], path)
    assert path.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == ["draws.csv"]


def test_snapshot_saves_raw_bytes_and_manifest(tmp_path: Path) -> None:
    history = make_history(4)
    raw = b'{"hello": "raw"}'
    result = FetchResult(
        "mirror", "https://x/y", datetime(2026, 12, 12, 3, 4, 5, tzinfo=UTC), raw, history
    )
    path = snapshot_raw(result, tmp_path / "snap")
    assert path.name == "20261212T030405Z_mirror.json"
    assert path.read_bytes() == raw

    snapshot_raw(result, tmp_path / "snap")  # appends, does not overwrite the manifest
    lines = (tmp_path / "snap" / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[0])
    assert len(lines) == 2
    assert entry["rounds"] == 4
    assert entry["latest_round"] == 4
    assert len(entry["sha256"]) == 64

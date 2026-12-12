"""Persistence: deterministic CSV (git-friendly) and raw snapshots with a manifest."""

import csv
import hashlib
import json
import os
import tempfile
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from lotto.ingest.sources import FetchResult
from lotto.models import NUMBERS_PER_DRAW, Draw

CSV_HEADER = ["round", "drawn_on", *(f"n{i}" for i in range(1, NUMBERS_PER_DRAW + 1)), "bonus"]


def write_csv(draws: Sequence[Draw], path: Path) -> None:
    """Atomically write draws sorted by round (temp file + rename, never a half-written CSV)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(CSV_HEADER)
            for d in sorted(draws, key=lambda x: x.round):
                writer.writerow([d.round, d.drawn_on.isoformat(), *d.numbers, d.bonus])
        Path(tmp_name).replace(path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def read_csv(path: Path) -> list[Draw]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != CSV_HEADER:
            raise ValueError(f"{path}: unexpected header {reader.fieldnames}")
        return [
            Draw(
                round=int(row["round"]),
                drawn_on=date.fromisoformat(row["drawn_on"]),
                numbers=tuple(int(row[f"n{i}"]) for i in range(1, NUMBERS_PER_DRAW + 1)),
                bonus=int(row["bonus"]),
            )
            for row in reader
        ]


def snapshot_raw(result: FetchResult, snapshot_dir: Path) -> Path:
    """Save the untouched response body and append an entry to ``manifest.jsonl``."""
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    stamp = result.fetched_at.strftime("%Y%m%dT%H%M%SZ")
    path = snapshot_dir / f"{stamp}_{result.source}.json"
    path.write_bytes(result.raw)
    entry = {
        "file": path.name,
        "source": result.source,
        "url": result.url,
        "fetched_at": result.fetched_at.isoformat(),
        "sha256": hashlib.sha256(result.raw).hexdigest(),
        "rounds": len(result.draws),
        "latest_round": max(d.round for d in result.draws),
    }
    with (snapshot_dir / "manifest.jsonl").open("a", encoding="utf-8", newline="") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return path

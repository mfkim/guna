"""End-to-end ingest: fetch -> validate -> reconcile with stored history -> persist."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import httpx

from lotto.ingest.sources import IngestError, fetch_history
from lotto.ingest.store import read_csv, snapshot_raw, write_csv
from lotto.validate import reconcile

DRAWS_CSV = Path("processed") / "draws.csv"
SNAPSHOT_DIR = Path("raw") / "snapshots"


@dataclass(frozen=True, slots=True)
class IngestReport:
    source: str
    total_rounds: int
    new_rounds: tuple[int, ...]
    csv_path: Path
    snapshot: Path | None


def run_ingest(
    client: httpx.Client,
    *,
    data_dir: Path,
    today: date,
    now: datetime,
    sources: Sequence[str] = ("official", "mirror"),
) -> IngestReport:
    """Persist new draws. Any failure leaves the existing CSV byte-for-byte untouched."""
    csv_path = data_dir / DRAWS_CSV
    result = fetch_history(client, today=today, now=now, sources=sources)

    existing = read_csv(csv_path) if csv_path.exists() else []
    conflicts = reconcile(existing, result.draws)
    if conflicts:
        raise IngestError(f"{result.source} contradicts stored history: {'; '.join(conflicts[:3])}")

    known = {d.round for d in existing}
    new_rounds = tuple(d.round for d in result.draws if d.round not in known)
    if not new_rounds:
        return IngestReport(result.source, len(existing), (), csv_path, None)

    snapshot = snapshot_raw(result, data_dir / SNAPSHOT_DIR)
    write_csv(result.draws, csv_path)
    return IngestReport(result.source, len(result.draws), new_rounds, csv_path, snapshot)

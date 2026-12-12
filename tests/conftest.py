import json
import random
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import pytest

from lotto.ingest.sources import parse_mirror
from lotto.models import Draw, scheduled_date

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "data" / "raw" / "baseline_mirror_1-1253.json"
TODAY = date(2026, 12, 12)
NOW = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)


def make_history(count: int, seed: int = 7) -> list[Draw]:
    """Deterministic, rule-abiding synthetic history of ``count`` rounds."""
    rng = random.Random(seed)
    draws = []
    for round_no in range(1, count + 1):
        picked = rng.sample(range(1, 46), 7)
        draws.append(Draw(round_no, scheduled_date(round_no), tuple(sorted(picked[:6])), picked[6]))
    return draws


def mirror_json(draws: Sequence[Draw]) -> bytes:
    payload = {
        "schema": 1,
        "fields": ["round", "date", "numbers", "bonus", "winners", "amounts"],
        "draws": [
            [d.round, d.drawn_on.isoformat(), list(d.numbers), d.bonus, [], []] for d in draws
        ],
    }
    return json.dumps(payload).encode()


def official_json(draws: Sequence[Draw]) -> bytes:
    rows = []
    for d in draws:
        row = {"ltEpsd": d.round, "ltRflYmd": d.drawn_on.strftime("%Y%m%d"), "bnsWnNo": d.bonus}
        row.update({f"tm{i}WnNo": n for i, n in enumerate(d.numbers, start=1)})
        rows.append(row)
    return json.dumps({"data": {"list": rows}}).encode()


def json_response(body: bytes) -> httpx.Response:
    return httpx.Response(200, content=body, headers={"content-type": "application/json"})


def routed_client(
    official: Callable[[], httpx.Response], mirror: Callable[[], httpx.Response]
) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        return official() if request.url.host == "www.dhlottery.co.kr" else mirror()

    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture(scope="session")
def baseline_draws() -> list[Draw]:
    return parse_mirror(json.loads(BASELINE.read_text(encoding="utf-8")))

"""Integration tests for FastAPI v1 endpoints, RFC 9457 errors, CLI API, and OpenAPI contract."""

import json
import os
import sys
import types
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
import uvicorn
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

from lotto.api import ApiSettings, create_app
from lotto.api.deps import get_session
from lotto.api.errors import PROBLEM_MEDIA_TYPE
from lotto.cli import main
from lotto.db import build_engine, get_database_url, load_draws, load_prizes, load_retailers
from lotto.models import ONLINE_RETAILER_ID, Draw, DrawPrize, Retailer, WinningRetailerEvent


def _make_draws(count: int, *, start_round: int = 1) -> list[Draw]:
    rng = np.random.default_rng(2026)
    draws: list[Draw] = []
    for offset in range(count):
        rno = start_round + offset
        picks = rng.choice(45, size=7, replace=False) + 1
        nums = tuple(int(v) for v in sorted(picks[:6]))
        draws.append(
            Draw(
                round=rno,
                drawn_on=date(2002, 12, 7) + timedelta(days=7 * (rno - 1)),
                numbers=nums,
                bonus=int(picks[6]),
            )
        )
    return draws


@pytest.fixture
def api_db_url() -> str:
    base_url = get_database_url()
    parsed = make_url(base_url)
    test_url = parsed.set(database="lotto_test").render_as_string(hide_password=False)

    admin_engine = build_engine(base_url)
    try:
        with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = 'lotto_test'")
            ).scalar()
            if not exists:
                conn.execute(text("CREATE DATABASE lotto_test"))
    finally:
        admin_engine.dispose()

    prev = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = test_url
    try:
        cfg = Config("alembic.ini")
        cfg.set_main_option("sqlalchemy.url", test_url)
        command.upgrade(cfg, "head")
    finally:
        if prev is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = prev
    return test_url


@pytest.fixture
def api_engine(api_db_url: str) -> Iterator[Engine]:
    engine = build_engine(api_db_url)
    trunc = text(
        "TRUNCATE TABLE post_likes, comments, posts, ticket_ledger, refresh_tokens, "
        "oauth_accounts, users, winning_retailers, retailers, draws, predictions, "
        "analysis_snapshots RESTART IDENTITY CASCADE"
    )
    with engine.begin() as conn:
        conn.execute(trunc)
    try:
        yield engine
    finally:
        with engine.begin() as conn:
            conn.execute(trunc)
        engine.dispose()


@pytest.fixture
def client(api_db_url: str, api_engine: Engine) -> Iterator[TestClient]:
    app = create_app(ApiSettings(database_url=api_db_url))
    with TestClient(app) as test_client:
        yield test_client


def test_committed_openapi_matches_app() -> None:
    committed = json.loads(Path("openapi.json").read_text(encoding="utf-8"))
    assert committed == create_app().openapi()


def test_health_and_rfc9457_errors(api_db_url: str, client: TestClient) -> None:
    live = client.get("/health/live")
    assert live.status_code == 200
    assert live.json()["status"] == "ok"

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ok", "database": "connected", "latest_round": None}

    # Unknown route -> StarletteHTTPException as RFC 9457
    not_found = client.get("/api/v1/does-not-exist")
    assert not_found.status_code == 404
    assert not_found.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    assert not_found.json()["title"] == "HTTP Error"

    # Validation error -> RFC 9457
    bad_query = client.get("/api/v1/draws?limit=0")
    assert bad_query.status_code == 422
    assert bad_query.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    assert bad_query.json()["title"] == "Validation Error"

    # Readiness 503 when DB raises SQLAlchemyError
    broken_app = create_app(ApiSettings(database_url=api_db_url))

    class _BrokenSession:
        async def scalar(self, *_args, **_kwargs):
            raise SQLAlchemyError("connection lost")

    async def _override_broken():
        yield _BrokenSession()

    broken_app.dependency_overrides[get_session] = _override_broken
    with TestClient(broken_app) as broken_client:
        resp = broken_client.get("/health/ready")
        assert resp.status_code == 503
        assert resp.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
        assert resp.json()["title"] == "Database unavailable"


def test_draws_and_analytics_endpoints_with_snapshots(
    api_engine: Engine,
    client: TestClient,
) -> None:
    # Empty database responses
    assert client.get("/api/v1/draws").json() == {"total": 0, "limit": 20, "offset": 0, "items": []}
    assert client.get("/api/v1/draws/latest").status_code == 404
    assert client.get("/api/v1/draws/1").status_code == 404
    assert client.get("/api/v1/analytics/overview").status_code == 404
    assert client.get("/api/v1/analytics/backtest").status_code == 404

    # Single draw caches snapshot at round 1; adding draws 2..205 invalidates it
    load_draws(api_engine, _make_draws(1))
    ov_one = client.get("/api/v1/analytics/overview")
    assert ov_one.status_code == 200
    assert ov_one.json()["as_of_round"] == 1
    assert ov_one.json()["cached"] is False

    # Seed 205 draws so default backtest (warmup=200) runs in milliseconds
    draws = _make_draws(205)
    load_draws(api_engine, draws[1:])

    ready = client.get("/health/ready")
    assert ready.json()["latest_round"] == 205

    latest = client.get("/api/v1/draws/latest")
    assert latest.status_code == 200
    assert latest.json()["round"] == 205

    single = client.get("/api/v1/draws/1")
    assert single.status_code == 200
    assert single.json()["round"] == 1

    paged = client.get("/api/v1/draws?limit=5&offset=2")
    assert paged.status_code == 200
    assert paged.json()["total"] == 205
    assert [item["round"] for item in paged.json()["items"]] == [203, 202, 201, 200, 199]

    # Overview: fresh -> cached -> force refresh (upsert update branch)
    ov1 = client.get("/api/v1/analytics/overview")
    assert ov1.status_code == 200
    assert ov1.json()["cached"] is False
    assert ov1.json()["as_of_round"] == 205

    ov2 = client.get("/api/v1/analytics/overview")
    assert ov2.status_code == 200
    assert ov2.json()["cached"] is True

    ov3 = client.get("/api/v1/analytics/overview?refresh=true")
    assert ov3.status_code == 200
    assert ov3.json()["cached"] is False

    # Backtest: invalid warmup (422), custom params (uncached), default (fresh -> cached), refresh
    assert client.get("/api/v1/analytics/backtest?warmup=300").status_code == 422

    bt_custom = client.get(
        "/api/v1/analytics/backtest?warmup=195&games_per_round=2&permutations=50"
    )
    assert bt_custom.status_code == 200
    assert bt_custom.json()["cached"] is False
    assert bt_custom.json()["backtest"]["rounds_evaluated"] == 10

    bt_def1 = client.get("/api/v1/analytics/backtest")
    assert bt_def1.status_code == 200
    assert bt_def1.json()["cached"] is False
    assert bt_def1.json()["backtest"]["rounds_evaluated"] == 105

    bt_def2 = client.get("/api/v1/analytics/backtest")
    assert bt_def2.status_code == 200
    assert bt_def2.json()["cached"] is True

    refreshed = client.post("/api/v1/analytics/snapshots/refresh")
    assert refreshed.status_code == 200
    assert refreshed.json() == {
        "as_of_round": 205,
        "refreshed_keys": ["overview", "backtest_default"],
    }


def test_retailer_endpoints(api_engine: Engine, client: TestClient) -> None:
    assert client.get("/api/v1/retailers/summary").status_code == 404
    assert client.get("/api/v1/retailers/9999").status_code == 404

    load_draws(api_engine, _make_draws(2, start_round=262))
    load_prizes(
        api_engine,
        [
            DrawPrize(
                262,
                100_000_000_000,
                10,
                2_000_000_000,
                7,
                2,
                1,
                50,
                50_000_000,
                2000,
                1_500_000,
                100_000,
                1_000_000,
            )
        ],
    )
    shops = [
        Retailer(
            "1001",
            "서울명당",
            "서울 노원구 동일로 1",
            "서울 노원구 동일로 1",
            "서울",
            "노원구",
            "02-111-2222",
            "정상",
            False,
            37.65,
            127.06,
        ),
        Retailer(
            "1002",
            "부산복권",
            "부산 동구 중앙대로 1",
            "부산 동구 중앙대로 1",
            "부산",
            "동구",
            None,
            "정상",
            False,
            35.12,
            129.04,
        ),
        Retailer(
            "1003",
            "무기록점",
            "서울 강남구 테헤란로 1",
            None,
            "서울",
            "강남구",
            None,
            "정상",
            False,
            37.50,
            127.03,
        ),
        Retailer(
            "1004",
            "무좌표점",
            "서울 서초구 반포대로 1",
            None,
            "서울",
            "서초구",
            None,
            "정상",
            False,
            None,
            None,
        ),
        Retailer(
            ONLINE_RETAILER_ID,
            "인터넷 복권판매사이트",
            "동행복권",
            None,
            "서울",
            None,
            None,
            "정상",
            True,
            37.48,
            127.01,
        ),
    ]
    events = [
        WinningRetailerEvent(262, 1, "1001", "auto", 2),
        WinningRetailerEvent(262, 2, "1001", "manual", 1),
        WinningRetailerEvent(263, 2, "1002", "auto", 3),
        WinningRetailerEvent(262, 1, ONLINE_RETAILER_ID, "auto", 1),
    ]
    load_retailers(api_engine, shops, events)

    summary = client.get("/api/v1/retailers/summary?top=5&recent=10")
    assert summary.status_code == 200
    assert summary.json()["top_offline_all"][0]["retailer_id"] == "1001"

    seoul_summary = client.get("/api/v1/retailers/summary?region=서울")
    assert seoul_summary.status_code == 200
    assert seoul_summary.json()["region_filter"] == "서울"

    map_all = client.get("/api/v1/retailers/map")
    assert map_all.status_code == 200
    # Excludes online (51100000), zero-event shop (1003), null-coord shop (1004)
    assert [p["retailer_id"] for p in map_all.json()["points"]] == ["1001", "1002"]

    map_filtered = client.get("/api/v1/retailers/map?region=서울&min_rank1=1")
    assert map_filtered.status_code == 200
    assert [p["retailer_id"] for p in map_filtered.json()["points"]] == ["1001"]

    detail = client.get("/api/v1/retailers/1001")
    assert detail.status_code == 200
    assert detail.json()["rank1_wins"] == 2
    assert detail.json()["rank2_wins"] == 1
    assert len(detail.json()["events"]) == 2


def test_recommendations_and_predictions_ledger(api_engine: Engine, client: TestClient) -> None:
    # Empty predictions list
    assert client.get("/api/v1/predictions").json() == {"total": 0, "items": []}

    draws = _make_draws(35, start_round=100)
    load_draws(api_engine, draws)
    load_prizes(
        api_engine,
        [
            DrawPrize(
                d.round,
                100_000_000_000,
                10 + (d.round % 5),
                2_000_000_000,
                None,
                None,
                None,
                50,
                50_000_000,
                2000,
                1_500_000,
                100_000,
                1_000_000,
            )
            for d in draws
        ],
    )

    gen = client.post(
        "/api/v1/recommendations/generate",
        json={"n_games": 5, "pool_size": 200, "seed": 42},
    )
    assert gen.status_code == 200
    assert gen.json()["strategy"] == "anti_crowding_ridge_v1"
    assert len(gen.json()["games"]) == 5

    # Validation errors on prediction payload
    for bad_games in (
        [[1, 2, 3, 4, 5]],
        [[1, 1, 2, 3, 4, 5]],
        [[0, 2, 3, 4, 5, 6]],
        [[1, 2, 3, 4, 5, 46]],
    ):
        resp = client.post(
            "/api/v1/predictions",
            json={"round": 200, "label": "bad", "games": bad_games},
        )
        assert resp.status_code == 422

    # Unscored future round prediction (unsorted numbers are normalized)
    future = client.post(
        "/api/v1/predictions",
        json={
            "round": 999,
            "label": "pre-reg-999",
            "games": [[45, 32, 21, 14, 7, 3]],
            "metadata": {"note": "future"},
        },
    )
    assert future.status_code == 201
    assert future.json()["scored"] is False
    assert future.json()["games"][0]["numbers"] == [3, 7, 14, 21, 32, 45]
    assert future.json()["games"][0]["result_label"] == "추첨 대기"

    # Duplicate (round, label) -> 409 Conflict
    dup = client.post(
        "/api/v1/predictions",
        json={"round": 999, "label": "pre-reg-999", "games": [[1, 2, 3, 4, 5, 6]]},
    )
    assert dup.status_code == 409
    assert dup.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)

    # Scored existing round (1st prize + losing game)
    target = draws[0]
    losing = [n for n in range(1, 46) if n not in {*target.numbers, target.bonus}][:6]
    scored = client.post(
        "/api/v1/predictions",
        json={
            "round": target.round,
            "label": "retro-check",
            "games": [list(target.numbers), losing],
        },
    )
    assert scored.status_code == 201
    assert scored.json()["scored"] is True
    assert scored.json()["games"][0]["result_label"] == "1등"
    assert scored.json()["games"][1]["result_label"] == "낙첨"

    # List all & filter by round
    all_preds = client.get("/api/v1/predictions")
    assert all_preds.json()["total"] == 2

    only_999 = client.get("/api/v1/predictions?round=999")
    assert only_999.json()["total"] == 1
    assert only_999.json()["items"][0]["label"] == "pre-reg-999"


def test_cli_recommend_and_api_commands(
    api_engine: Engine,
    api_db_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Heuristic text output (0 draws -> R2=n/a)
    assert (
        main(["recommend", "--games", "2", "--pool-size", "100", "--database-url", api_db_url]) == 0
    )
    out_heur = capsys.readouterr().out
    assert "R2=n/a" in out_heur

    # Error path
    assert main(["recommend", "--games", "99", "--database-url", api_db_url]) == 1
    assert "recommend failed" in capsys.readouterr().err

    # Trained Ridge text & JSON output
    draws = _make_draws(35, start_round=100)
    load_draws(api_engine, draws)
    load_prizes(
        api_engine,
        [
            DrawPrize(
                d.round,
                100_000_000_000,
                10 + (d.round % 4),
                2_000_000_000,
                None,
                None,
                None,
                50,
                50_000_000,
                2000,
                1_500_000,
                100_000,
                1_000_000,
            )
            for d in draws
        ],
    )

    assert (
        main(["recommend", "--games", "2", "--pool-size", "100", "--database-url", api_db_url]) == 0
    )
    assert "anti_crowding_ridge_v1" in capsys.readouterr().out

    assert (
        main(
            [
                "recommend",
                "--games",
                "2",
                "--pool-size",
                "100",
                "--format",
                "json",
                "--database-url",
                api_db_url,
            ]
        )
        == 0
    )
    rec_json = json.loads(capsys.readouterr().out)
    assert len(rec_json["games"]) == 2

    # Export OpenAPI CLI
    out_spec = tmp_path / "spec" / "openapi.json"
    assert main(["api", "export-openapi", "--output", str(out_spec)]) == 0
    assert "exported OpenAPI 3.1" in capsys.readouterr().out
    assert json.loads(out_spec.read_text(encoding="utf-8"))["openapi"].startswith("3.1")

    # Serve CLI (mock uvicorn.run)
    captured: dict[str, object] = {}

    def _fake_run(app, *, host: str, port: int) -> None:
        captured["app"] = app
        captured["host"] = host
        captured["port"] = port

    fake_uvicorn = types.SimpleNamespace(run=_fake_run)
    monkeypatch.setattr(uvicorn, "run", _fake_run)
    monkeypatch.setitem(sys.modules, "uvicorn", fake_uvicorn)
    assert (
        main(["api", "serve", "--host", "0.0.0.0", "--port", "18001", "--database-url", api_db_url])
        == 0
    )
    assert captured["host"] == "0.0.0.0"
    assert captured["port"] == 18001


def test_tickets_timemachine_and_lucky_endpoints(api_engine: Engine, client: TestClient) -> None:
    # Empty DB: timemachine returns 404
    tm_empty = client.post("/api/v1/analytics/timemachine", json={"numbers": [1, 2, 3, 4, 5, 6]})
    assert tm_empty.status_code == 404

    draws = _make_draws(35, start_round=100)
    load_draws(api_engine, draws)
    load_prizes(
        api_engine,
        [
            DrawPrize(
                d.round,
                100_000_000_000,
                10 + (d.round % 4),
                2_000_000_000,
                None,
                None,
                None,
                50,
                50_000_000,
                2000,
                1_500_000,
                100_000,
                1_000_000,
            )
            for d in draws
        ],
    )

    sample = draws[0]
    nums_str = "".join(f"{n:02d}" for n in sample.numbers)
    qr_url = f"https://m.dhlottery.co.kr/?v={sample.round:04d}q{nums_str}00112233"

    # QR scan (won 1st)
    scan_ok = client.post("/api/v1/tickets/scan-qr", json={"qr_payload": qr_url})
    assert scan_ok.status_code == 200
    scan_data = scan_ok.json()
    assert scan_data["status"] == "won"
    assert scan_data["best_rank"] == 1
    assert scan_data["has_tr_code"] is True
    assert scan_data["total_tax_krw"] > 0

    # QR scan (pending round)
    scan_pending = client.post(
        "/api/v1/tickets/scan-qr",
        json={"qr_payload": "9999m010203040506"},
    )
    assert scan_pending.status_code == 200
    assert scan_pending.json()["status"] == "pending"

    # QR scan (invalid host -> RFC 9457 422)
    scan_bad = client.post(
        "/api/v1/tickets/scan-qr",
        json={"qr_payload": "https://evil.example/?v=1254q010203040506"},
    )
    assert scan_bad.status_code == 422
    assert scan_bad.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)

    # Manual check endpoint
    manual = client.post(
        "/api/v1/tickets/check",
        json={"round": sample.round, "games": [list(sample.numbers)]},
    )
    assert manual.status_code == 200
    assert manual.json()["win_count"] == 1

    # Time-Machine success & range validation errors
    tm_ok = client.post(
        "/api/v1/analytics/timemachine",
        json={"numbers": list(sample.numbers)},
    )
    assert tm_ok.status_code == 200
    tm_data = tm_ok.json()
    assert tm_data["rounds_simulated"] == 35
    assert tm_data["best_rank"] == 1

    assert (
        client.post(
            "/api/v1/analytics/timemachine",
            json={"numbers": [1, 2, 3, 4, 5, 6], "start_round": 200, "end_round": 150},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/analytics/timemachine",
            json={"numbers": [1, 2, 3, 4, 5, 6], "start_round": 500, "end_round": 600},
        ).status_code
        == 404
    )
    # Schema validation errors (duplicate/out-of-range/length)
    assert (
        client.post(
            "/api/v1/analytics/timemachine",
            json={"numbers": [1, 1, 3, 4, 5, 6]},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/tickets/check",
            json={"round": sample.round, "games": [[1, 2, 3, 4, 5]]},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/tickets/check",
            json={"round": sample.round, "games": [[1, 2, 3, 4, 5, 46]]},
        ).status_code
        == 422
    )

    # Lucky Studio presets & generate endpoints
    presets = client.get("/api/v1/recommendations/lucky/presets")
    assert presets.status_code == 200
    assert len(presets.json()["dreams"]) == 12
    assert len(presets.json()["moods"]) == 8

    lucky_saju = client.post(
        "/api/v1/recommendations/lucky",
        json={"mode": "saju", "birth_date": "1995-07-14", "birth_time": "14:35", "n_games": 3},
    )
    assert lucky_saju.status_code == 200
    assert len(lucky_saju.json()["games"]) == 3
    assert lucky_saju.json()["saju_profile"]["hour_pillar"] is not None

    lucky_bad = client.post("/api/v1/recommendations/lucky", json={"mode": "saju"})
    assert lucky_bad.status_code == 422
    assert lucky_bad.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)

"""Unit and PostgreSQL 18 integration tests for draws, QR, picks, and unified ledger."""

import asyncio
import json
import os
from collections.abc import Iterator
from datetime import date, datetime
from unittest.mock import patch

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from guna_api.config import Settings, get_settings
from guna_api.db import build_async_engine, build_session_factory
from guna_api.lotto_core import (
    KST,
    ParsedTicketGame,
    QrParseError,
    calculate_prize_tax,
    claim_deadline_for_draw,
    generate_picks,
    next_draw_info,
    parse_dhlottery_qr,
    score_rank,
    score_ticket_games,
    ticket_price_krw,
)
from guna_api.lotto_ingest import (
    IngestError,
    fetch_official_draws,
    parse_official_draws,
    upsert_draws,
)
from guna_api.main import create_app
from guna_api.models import DrawRow


def _make_sample_official_payload() -> dict[str, object]:
    return {
        "data": {
            "list": [
                {
                    "ltEpsd": 1,
                    "ltRflYmd": "20021207",
                    "tm1WnNo": 10,
                    "tm2WnNo": 23,
                    "tm3WnNo": 29,
                    "tm4WnNo": 33,
                    "tm5WnNo": 37,
                    "tm6WnNo": 40,
                    "bnsWnNo": 16,
                    "rnk1WnAmt": None,
                    "rnk1WnNope": 0,
                    "rnk2WnAmt": "",
                    "rnk3WnAmt": 1_500_000,
                    "wholEpsdSumNtslAmt": 3_681_782_000,
                },
                {
                    "ltEpsd": 2,
                    "ltRflYmd": "2002-12-14",
                    "tm1WnNo": 9,
                    "tm2WnNo": 13,
                    "tm3WnNo": 21,
                    "tm4WnNo": 25,
                    "tm5WnNo": 32,
                    "tm6WnNo": 42,
                    "bnsWnNo": 2,
                    "rnk1WnAmt": 2_002_006_800,
                    "rnk1WnNope": 1,
                    "rnk2WnAmt": 94_866_800,
                    "rnk3WnAmt": 1_842_000,
                    "wholEpsdSumNtslAmt": 4_904_274_000,
                },
            ]
        }
    }


def test_lotto_core_unit_rules() -> None:
    assert ticket_price_krw(87) == 2_000
    assert ticket_price_krw(88) == 1_000

    # Next draw info before and after Saturday 20:35 KST
    r1, dt1 = next_draw_info(datetime(2027, 1, 1, 12, 0, tzinfo=KST))
    assert dt1.weekday() == 5
    r2, dt2 = next_draw_info(dt1)
    assert r2 == r1 + 1
    assert dt2 > dt1

    # QR parsing (URL, raw, multiple modes, tr_code)
    url = "https://m.dhlottery.co.kr/?v=0002q091321253242m010203040506s091321253202123456"
    parsed = parse_dhlottery_qr(url)
    assert parsed.round == 2
    assert len(parsed.games) == 3
    assert parsed.games[0].purchase_type == "auto"
    assert parsed.games[1].purchase_type == "manual"
    assert parsed.games[2].purchase_type == "semi_auto"
    assert parsed.has_tr_code is True
    assert parsed.tr_code == "123456"

    raw_no_tr = parse_dhlottery_qr("0002q091321253242")
    assert raw_no_tr.has_tr_code is False

    # QR error branches
    for bad in [
        "   ",
        "https://evil.example.com/?v=0002q091321253242",
        "https://m.dhlottery.co.kr/?foo=bar",
        "not-valid",
        "0000q091321253242",
        "0002q010203",
        "0002q010203040546",
        "0002q010203040505",
        "0002q010203040506" * 6,
        "0002q010203040506xyz",
    ]:
        with pytest.raises(QrParseError):
            parse_dhlottery_qr(bad)

    # Ranking & Korean tax brackets
    win = (9, 13, 21, 25, 32, 42)
    assert score_rank((9, 13, 21, 25, 32, 42), win, 2) == 1
    assert score_rank((9, 13, 21, 25, 32, 2), win, 2) == 2
    assert score_rank((9, 13, 21, 25, 32, 40), win, 2) == 3
    assert score_rank((9, 13, 21, 25, 39, 40), win, 2) == 4
    assert score_rank((9, 13, 21, 38, 39, 40), win, 2) == 5
    assert score_rank((1, 2, 3, 4, 5, 6), win, 2) is None

    assert calculate_prize_tax(0) == (0, 0)
    assert calculate_prize_tax(50_000) == (0, 50_000)
    tax22, net22 = calculate_prize_tax(100_000_000)
    assert tax22 == (99_999_000 * 22) // 100
    assert net22 == 100_000_000 - tax22
    tax33, net33 = calculate_prize_tax(2_000_000_000)
    assert tax33 > 0
    assert net33 == 2_000_000_000 - tax33

    # Claim deadline including leap year Feb 29
    assert claim_deadline_for_draw(date(2026, 12, 26)) == date(2027, 12, 27)
    assert claim_deadline_for_draw(date(2024, 2, 29)) == date(2025, 3, 1)

    # Estimated fallback when draw_row has null first_prize_amount
    null_draw = DrawRow(
        round=1,
        drawn_on=date(2002, 12, 7),
        n1=10,
        n2=23,
        n3=29,
        n4=33,
        n5=37,
        n6=40,
        bonus=16,
        first_prize_amount=None,
    )
    est = score_ticket_games(
        1,
        [ParsedTicketGame("A", "manual", (10, 23, 29, 33, 37, 40))],
        null_draw,
    )
    assert est.best_rank == 1
    assert est.games[0].prize_is_estimated is True

    # Slim CSPRNG number picker
    for style in ("balanced", "high", "random"):
        picks = generate_picks(style=style, count=5)
        assert len(picks) == 5
        for p in picks:
            assert len(p.numbers) == 6
            assert len(set(p.numbers)) == 6
            assert all(1 <= n <= 45 for n in p.numbers)


def test_parse_and_fetch_official_draws() -> None:
    draws = parse_official_draws(_make_sample_official_payload())
    assert len(draws) == 2
    assert draws[0].round == 1
    assert draws[0].first_prize_amount is None
    assert draws[0].second_prize_amount is None
    assert draws[1].numbers == (9, 13, 21, 25, 32, 42)

    # Validation error branches
    for bad in [
        [],
        {"data": {}},
        {"data": {"list": ["not-a-dict"]}},
        {"data": {"list": [{"ltEpsd": True}]}},
        {"data": {"list": [{"ltEpsd": "abc"}]}},
        {"data": {"list": [{"ltEpsd": 1, "ltRflYmd": "bad-date"}]}},
        {
            "data": {
                "list": [
                    {
                        "ltEpsd": 1,
                        "ltRflYmd": "20021207",
                        "tm1WnNo": 1,
                        "tm2WnNo": 1,
                        "tm3WnNo": 3,
                        "tm4WnNo": 4,
                        "tm5WnNo": 5,
                        "tm6WnNo": 6,
                        "bnsWnNo": 7,
                    }
                ]
            }
        },
        {
            "data": {
                "list": [
                    {
                        "ltEpsd": 1,
                        "ltRflYmd": "20021207",
                        "tm1WnNo": 1,
                        "tm2WnNo": 2,
                        "tm3WnNo": 3,
                        "tm4WnNo": 4,
                        "tm5WnNo": 5,
                        "tm6WnNo": 6,
                        "bnsWnNo": 6,
                    }
                ]
            }
        },
        {
            "data": {
                "list": [
                    {
                        "ltEpsd": 2,
                        "ltRflYmd": "20021214",
                        "tm1WnNo": 1,
                        "tm2WnNo": 2,
                        "tm3WnNo": 3,
                        "tm4WnNo": 4,
                        "tm5WnNo": 5,
                        "tm6WnNo": 6,
                        "bnsWnNo": 7,
                    }
                ]
            }
        },
    ]:
        with pytest.raises(IngestError):
            parse_official_draws(bad)

    # Mocked HTTP fetch success and failure
    payload_bytes = json.dumps(_make_sample_official_payload()).encode("utf-8")
    ok_transport = httpx.MockTransport(lambda req: httpx.Response(200, content=payload_bytes))
    with httpx.Client(transport=ok_transport) as http:
        fetched = fetch_official_draws(client=http)
    assert len(fetched) == 2

    bad_transport = httpx.MockTransport(lambda req: httpx.Response(503))
    with httpx.Client(transport=bad_transport) as http, pytest.raises(IngestError):
        fetch_official_draws(client=http)


@pytest.fixture
def lotto_settings() -> Settings:
    base = get_settings()
    test_url = base.test_database_url
    prev = os.environ.get("GUNA_DATABASE_URL")
    os.environ["GUNA_DATABASE_URL"] = test_url
    get_settings.cache_clear()
    try:
        cfg = Config("alembic.ini")
        command.upgrade(cfg, "head")
    finally:
        if prev is None:
            os.environ.pop("GUNA_DATABASE_URL", None)
        else:
            os.environ["GUNA_DATABASE_URL"] = prev
        get_settings.cache_clear()

    engine = create_engine(test_url)
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "TRUNCATE TABLE ledger_entries, refresh_tokens, users, draws "
                    "RESTART IDENTITY CASCADE"
                )
            )
    finally:
        engine.dispose()

    return Settings(
        database_url=test_url,
        test_database_url=test_url,
        app_env="test",
        jwt_secret="test-secret-v2-lotto-at-least-32-bytes-long",
        refresh_cookie_secure=False,
    )


@pytest.fixture
def client(lotto_settings: Settings) -> Iterator[TestClient]:
    app = create_app(lotto_settings)
    with TestClient(app) as tc:
        yield tc


def _register_and_auth(client: TestClient, email: str, nickname: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123", "nickname": nickname},
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_draws_tickets_picks_and_ledger_end_to_end(
    client: TestClient,
    lotto_settings: Settings,
) -> None:
    # Empty DB latest draw
    empty = client.get("/api/v1/draws/latest")
    assert empty.status_code == 200
    assert empty.json()["latest"] is None
    assert client.get("/api/v1/draws/2").status_code == 404

    # Upsert official draws twice (idempotent) + empty no-op
    sample_draws = parse_official_draws(_make_sample_official_payload())

    async def _seed() -> None:
        engine = build_async_engine(lotto_settings.database_url)
        factory = build_session_factory(engine)
        try:
            async with factory() as session:
                assert await upsert_draws(session, []) == 0
                assert await upsert_draws(session, sample_draws) == 2
                assert await upsert_draws(session, sample_draws) == 2
        finally:
            await engine.dispose()

    asyncio.run(_seed())

    latest = client.get("/api/v1/draws/latest")
    assert latest.status_code == 200
    assert latest.json()["latest"]["round"] == 2
    assert latest.json()["total_rounds"] == 2
    assert latest.json()["latest"]["first_prize_net_amount"] < 2_002_006_800

    d2 = client.get("/api/v1/draws/2")
    assert d2.status_code == 200
    assert d2.json()["numbers"] == [9, 13, 21, 25, 32, 42]

    # Public QR scan & manual check
    qr_win = "https://m.dhlottery.co.kr/?v=0002q091321253242m010203040506"
    scan_ok = client.post("/api/v1/tickets/scan-qr", json={"payload": qr_win})
    assert scan_ok.status_code == 200
    assert scan_ok.json()["status"] == "won"
    assert scan_ok.json()["best_rank"] == 1

    assert client.post("/api/v1/tickets/scan-qr", json={"payload": "bad-qr"}).status_code == 400

    # Validation error branches for manual check
    assert (
        client.post(
            "/api/v1/tickets/check",
            json={"round": 2, "games": [{"numbers": [1, 2, 3, 4, 5, 50]}]},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/tickets/check",
            json={"round": 2, "games": [{"numbers": [1, 2, 3, 4, 5, 5]}]},
        ).status_code
        == 422
    )

    check_ok = client.post(
        "/api/v1/tickets/check",
        json={"round": 2, "games": [{"numbers": [9, 13, 21, 38, 39, 40]}]},
    )
    assert check_ok.status_code == 200
    assert check_ok.json()["best_rank"] == 5

    # Generate picks
    picks_res = client.post("/api/v1/picks/generate", json={"style": "high", "count": 3})
    assert picks_res.status_code == 200
    assert len(picks_res.json()["games"]) == 3

    # Auth required for ledger
    assert client.get("/api/v1/ledger/summary").status_code == 401
    hdr1 = _register_and_auth(client, "alice@example.com", "행운앨리스")
    hdr2 = _register_and_auth(client, "bob@example.com", "행운밥")

    # Save recommended pick as watch-only (is_purchased=False)
    watch = client.post(
        "/api/v1/ledger/entries",
        headers=hdr1,
        json={
            "source": "pick",
            "round": 2,
            "games": [{"numbers": [9, 13, 21, 38, 39, 40], "purchase_type": "auto"}],
            "is_purchased": False,
            "memo": "  출근길 관심번호  ",
            "client_entry_id": "client-watch-1",
        },
    )
    assert watch.status_code == 201, watch.text
    watch_id = watch.json()["id"]
    assert watch.json()["is_purchased"] is False
    assert watch.json()["memo"] == "출근길 관심번호"

    # Idempotent replay with same client_entry_id returns existing row
    replay = client.post(
        "/api/v1/ledger/entries",
        headers=hdr1,
        json={
            "source": "pick",
            "round": 2,
            "games": [{"numbers": [9, 13, 21, 38, 39, 40], "purchase_type": "auto"}],
            "client_entry_id": "client-watch-1",
        },
    )
    assert replay.status_code == 201
    assert replay.json()["id"] == watch_id

    # Watch-only does NOT count toward spend/ROI
    sum1 = client.get("/api/v1/ledger/summary", headers=hdr1).json()
    assert sum1["purchased_entries"] == 0
    assert sum1["watch_entries"] == 1
    assert sum1["total_cost_krw"] == 0

    # Filter list = watch
    assert len(client.get("/api/v1/ledger/entries?filter=watch", headers=hdr1).json()) == 1
    assert len(client.get("/api/v1/ledger/entries?filter=won", headers=hdr1).json()) == 1
    assert len(client.get("/api/v1/ledger/entries?filter=pending", headers=hdr1).json()) == 0

    # Promote watch-only -> purchased & mark claimed & clear memo
    patched = client.patch(
        f"/api/v1/ledger/entries/{watch_id}",
        headers=hdr1,
        json={"is_purchased": True, "is_claimed": True, "memo": "   "},
    )
    assert patched.status_code == 200
    assert patched.json()["is_purchased"] is True
    assert patched.json()["is_claimed"] is True
    assert patched.json()["memo"] is None

    sum2 = client.get("/api/v1/ledger/summary", headers=hdr1).json()
    assert sum2["purchased_entries"] == 1
    assert sum2["total_cost_krw"] == 2_000
    assert sum2["total_net_prize_krw"] == 5_000

    # Save QR ticket & duplicate detection (409)
    qr_saved = client.post(
        "/api/v1/ledger/entries",
        headers=hdr1,
        json={"source": "qr", "qr_payload": qr_win},
    )
    assert qr_saved.status_code == 201
    assert qr_saved.json()["is_qr_verified"] is True

    qr_dup = client.post(
        "/api/v1/ledger/entries",
        headers=hdr1,
        json={"source": "qr", "qr_payload": qr_win},
    )
    assert qr_dup.status_code == 409

    # Missing inputs -> 400
    assert (
        client.post(
            "/api/v1/ledger/entries",
            headers=hdr1,
            json={"source": "qr"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/ledger/entries",
            headers=hdr1,
            json={"source": "qr", "qr_payload": "invalid"},
        ).status_code
        == 400
    )
    assert (
        client.post("/api/v1/ledger/entries", headers=hdr1, json={"source": "manual"}).status_code
        == 400
    )

    # Save pending future entry (round 3), then insert round 3 draw -> lazy auto-scoring!
    pending = client.post(
        "/api/v1/ledger/entries",
        headers=hdr1,
        json={
            "source": "manual",
            "round": 3,
            "games": [{"numbers": [1, 2, 3, 4, 5, 6], "purchase_type": "manual"}],
        },
    )
    assert pending.status_code == 201
    assert pending.json()["status"] == "pending"
    assert len(client.get("/api/v1/ledger/entries?filter=pending", headers=hdr1).json()) == 1

    engine = create_engine(lotto_settings.test_database_url)
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO draws (round, drawn_on, n1, n2, n3, n4, n5, n6, bonus) "
                    "VALUES (3, :d, 1, 2, 3, 10, 11, 12, 13)"
                ),
                {"d": date(2002, 12, 21)},
            )
    finally:
        engine.dispose()

    refreshed = client.get("/api/v1/ledger/entries?filter=all", headers=hdr1).json()
    round3_item = next(item for item in refreshed if item["round"] == 3)
    assert round3_item["status"] == "won"
    assert round3_item["best_rank"] == 5

    # Sync localStorage batch (1 new, 1 duplicate client_entry_id, 1 invalid QR skipped)
    sync_res = client.post(
        "/api/v1/ledger/sync",
        headers=hdr1,
        json={
            "entries": [
                {
                    "source": "pick",
                    "round": 2,
                    "games": [{"numbers": [1, 2, 3, 4, 5, 6]}],
                    "client_entry_id": "sync-new-1",
                },
                {
                    "source": "pick",
                    "round": 2,
                    "games": [{"numbers": [9, 13, 21, 38, 39, 40]}],
                    "client_entry_id": "client-watch-1",
                },
                {
                    "source": "qr",
                    "qr_payload": "invalid-qr",
                },
            ]
        },
    )
    assert sync_res.status_code == 200
    assert sync_res.json()["imported"] == 1
    assert sync_res.json()["skipped"] == 2

    # Cross-user access denied (404) & delete
    assert (
        client.patch(
            f"/api/v1/ledger/entries/{watch_id}",
            headers=hdr2,
            json={"is_claimed": False},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/ledger/entries/{watch_id}", headers=hdr2).status_code == 404
    assert client.delete(f"/api/v1/ledger/entries/{watch_id}", headers=hdr1).status_code == 204
    assert client.delete(f"/api/v1/ledger/entries/{watch_id}", headers=hdr1).status_code == 404


def test_cli_sync_draws_mocked(lotto_settings: Settings) -> None:
    from guna_api import cli

    sample_draws = parse_official_draws(_make_sample_official_payload())
    with (
        patch("guna_api.cli.fetch_official_draws", return_value=sample_draws),
        patch("guna_api.cli.get_settings", return_value=lotto_settings),
    ):
        assert cli.main(["sync-draws"]) == 0

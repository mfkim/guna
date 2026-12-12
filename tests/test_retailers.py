"""Unit, database, analytics, and CLI tests for prizes and winning retailers."""

import json
import os
from collections.abc import Iterator
from datetime import date, timedelta

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import Engine, make_url

from lotto import cli
from lotto.cli import main
from lotto.db import (
    DatabaseConflictError,
    build_engine,
    get_database_url,
    load_draws,
    load_prizes,
    load_retailers,
    read_loaded_retailer_rounds,
)
from lotto.db.models import RetailerRow, WinningRetailerRow
from lotto.ingest.retailers import (
    fetch_official_prizes,
    fetch_retailers_range,
    fetch_round_retailers,
    parse_official_prizes,
    parse_round_retailers,
)
from lotto.ingest.sources import FetchError, ParseError
from lotto.models import (
    ONLINE_RETAILER_ID,
    Draw,
    DrawPrize,
    Retailer,
    WinningRetailerEvent,
)
from lotto.retailers import analyze_retailers


def _make_draw(round_no: int, numbers: tuple[int, ...], bonus: int = 45) -> Draw:
    return Draw(
        round=round_no,
        drawn_on=date(2002, 12, 7) + timedelta(days=7 * (round_no - 1)),
        numbers=numbers,
        bonus=bonus,
    )


def _sample_official_prize_row(round_no: int, *, first_winners: int = 10) -> dict[str, object]:
    return {
        "ltEpsd": round_no,
        "wholEpsdSumNtslAmt": 100_000_000_000,
        "rnk1WnNope": first_winners,
        "rnk1WnAmt": 2_000_000_000,
        "winType1": 7,
        "winType2": 2,
        "winType3": 1,
        "rnk2WnNope": 60,
        "rnk2WnAmt": 55_000_000,
        "rnk3WnNope": 2500,
        "rnk3WnAmt": 1_500_000,
        "rnk4WnNope": 120_000,
        "rnk5WnNope": 2_000_000,
    }


def _sample_shop_row(
    *,
    shop_id: str = "11140398",
    name: str = "마션",
    rank: int = 1,
    code: str | None = "Q",
    text_val: str | None = "자동",
    region: str | None = "서울",
    rdnm: str | None = "서울 중랑구 봉화산로56길 69",
    addr: str | None = "서울 중랑구 봉화산로56길 69 ,1층",
    lat: object = 37.605689,
    lon: object = 127.09811,
) -> dict[str, object]:
    return {
        "ltShpId": shop_id,
        "shpNm": name,
        "shpAddr": addr,
        "rdnm": rdnm,
        "region": region,
        "shpTelno": "02-123-4567",
        "status": "정상",
        "wnShpRnk": rank,
        "atmtPsvYn": code,
        "atmtPsvYnTxt": text_val,
        "shpLat": lat,
        "shpLot": lon,
    }


@pytest.fixture
def retailer_db_url() -> str:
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
def retailer_engine(retailer_db_url: str) -> Iterator[Engine]:
    engine = build_engine(retailer_db_url)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE winning_retailers, retailers, draws CASCADE"))
    try:
        yield engine
    finally:
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE TABLE winning_retailers, retailers, draws CASCADE"))
        engine.dispose()


def _mock_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_parse_official_prizes_and_errors() -> None:
    payload = {
        "data": {
            "list": [
                _sample_official_prize_row(262),
                _sample_official_prize_row(1, first_winners=0),
            ]
        }
    }
    prizes = parse_official_prizes(payload)
    assert [p.round for p in prizes] == [1, 262]
    assert prizes[0].first_auto_winners is None
    assert prizes[1].first_auto_winners == 7
    assert prizes[1].first_manual_winners == 2
    assert prizes[1].first_semi_auto_winners == 1

    with pytest.raises(ParseError, match="not a JSON object"):
        parse_official_prizes([])
    with pytest.raises(ParseError, match="missing or empty"):
        parse_official_prizes({"data": {"list": []}})
    with pytest.raises(ParseError, match="not an object"):
        parse_official_prizes({"data": {"list": ["bad"]}})


def test_fetch_official_prizes_success_and_errors() -> None:
    ok_payload = {"data": {"list": [_sample_official_prize_row(1254)]}}
    with _mock_client(lambda _req: httpx.Response(200, json=ok_payload)) as client:
        assert len(fetch_official_prizes(client)) == 1

    with (
        _mock_client(lambda _req: httpx.Response(500)) as client,
        pytest.raises(FetchError, match="request failed"),
    ):
        fetch_official_prizes(client)

    with (
        _mock_client(lambda _req: httpx.Response(200, text="<html>err</html>")) as client,
        pytest.raises(FetchError, match="not JSON"),
    ):
        fetch_official_prizes(client)


def test_parse_round_retailers_edge_cases_and_errors() -> None:
    assert parse_round_retailers(1, {"data": None}) == ([], [])
    assert parse_round_retailers(1, {"data": {"list": []}}) == ([], [])

    payload = {
        "data": {
            "list": [
                _sample_shop_row(
                    shop_id="1001",
                    name="화성명당",
                    rdnm="경기 화성시 만세구 향남로 1",
                    addr="경기 화성시 만세구 향남로 1",
                    region="경기",
                    code="M",
                    text_val="수동",
                    lat="37.12",
                    lon=126.91,
                ),
                _sample_shop_row(
                    shop_id="1001",
                    name="화성명당",
                    rdnm="경기 화성시 만세구 향남로 1",
                    addr="경기 화성시 만세구 향남로 1",
                    region="경기",
                    code=None,
                    text_val="수동",
                    lat="",
                    lon=None,
                ),
                _sample_shop_row(
                    shop_id="1002",
                    name="세종점",
                    rdnm="세종 한누리대로 100",
                    addr="세종 한누리대로 100",
                    region="세종",
                    code=None,
                    text_val="반자동",
                    rank=2,
                ),
                _sample_shop_row(
                    shop_id="1003",
                    name="단일토큰점",
                    rdnm="제주",
                    addr="제주",
                    region=None,
                    code="X",
                    text_val="기타",
                    rank=2,
                ),
                _sample_shop_row(
                    shop_id=ONLINE_RETAILER_ID,
                    name="인터넷 복권판매사이트",
                    rdnm="동행복권(dhlottery.co.kr)",
                    addr="동행복권(dhlottery.co.kr)",
                    region="서울",
                    code="Q",
                    text_val="자동",
                    rank=2,
                ),
            ]
        }
    }
    retailers, events = parse_round_retailers(1254, payload)
    by_id = {r.retailer_id: r for r in retailers}
    assert by_id["1001"].district == "화성시 만세구"
    assert by_id["1002"].district is None
    assert by_id["1003"].district is None
    assert by_id["1003"].region == "기타"
    assert by_id[ONLINE_RETAILER_ID].is_online is True
    assert by_id[ONLINE_RETAILER_ID].district is None

    ev_map = {(e.rank, e.retailer_id, e.purchase_type): e.win_count for e in events}
    assert ev_map[(1, "1001", "manual")] == 2
    assert ev_map[(2, "1002", "semi_auto")] == 1
    assert ev_map[(2, "1003", "unknown")] == 1

    for bad_payload, pattern in [
        ([], "not a JSON object"),
        ({"data": "bad"}, "data is not an object"),
        ({"data": {"list": "bad"}}, "data.list is not a list"),
        ({"data": {"list": ["bad"]}}, "not an object"),
        ({"data": {"list": [_sample_shop_row(shop_id="   ")]}}, "empty ltShpId"),
        ({"data": {"list": [_sample_shop_row(name="")]}}, "empty shpNm"),
        ({"data": {"list": [_sample_shop_row(rank=3)]}}, "unexpected rank"),
        ({"data": {"list": [_sample_shop_row(lat=True)]}}, "expected float"),
        ({"data": {"list": [_sample_shop_row(lat="nan-x")]}}, "expected float"),
    ]:
        with pytest.raises(ParseError, match=pattern):
            parse_round_retailers(1254, bad_payload)


def test_fetch_retailers_single_and_range() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        epsd = request.url.params.get("srchLtEpsd")
        if epsd == "500":
            return httpx.Response(500)
        if epsd == "501":
            return httpx.Response(200, text="not-json")
        name = "구상호" if epsd == "1253" else "신상호"
        return httpx.Response(
            200,
            json={"data": {"list": [_sample_shop_row(shop_id="1001", name=name)]}},
        )

    with _mock_client(handler) as client:
        with pytest.raises(FetchError, match="request failed"):
            fetch_round_retailers(client, 500)
        with pytest.raises(FetchError, match="not JSON"):
            fetch_round_retailers(client, 501)
        with pytest.raises(ValueError, match="max_workers must be >= 1"):
            fetch_retailers_range(client, [1254], max_workers=0)

        assert fetch_retailers_range(client, []) == ([], [])

        r_single, e_single = fetch_retailers_range(client, [1254], max_workers=1)
        assert len(r_single) == 1
        assert len(e_single) == 1

        r_multi, e_multi = fetch_retailers_range(client, [1254, 1253, 1254], max_workers=2)
        assert len(r_multi) == 1
        assert r_multi[0].name == "신상호"
        assert [e.round for e in e_multi] == [1253, 1254]


def test_db_load_prizes_retailers_and_analytics(retailer_engine: Engine) -> None:
    draws = [
        _make_draw(1250, (1, 5, 10, 15, 20, 35), bonus=40),  # birthday-heavy (>=5 <=31)
        _make_draw(1251, (5, 12, 22, 33, 38, 44), bonus=1),  # high-number (>=3 >31)
        _make_draw(1252, (2, 8, 19, 25, 34, 41), bonus=3),  # neutral (4 <=31, 2 >31)
    ]
    load_draws(retailer_engine, draws)

    p1250 = DrawPrize(
        1250,
        100_000,
        12,
        2_000_000_000,
        8,
        3,
        1,
        50,
        50_000_000,
        2000,
        1_500_000,
        100_000,
        1_000_000,
    )
    p1251 = DrawPrize(
        1251, 100_000, 6, 4_000_000_000, 5, 1, 0, 40, 60_000_000, 1800, 1_600_000, 90_000, 900_000
    )
    p9999 = DrawPrize(9999, 100_000, 1, 1_000_000_000, 1, 0, 0, 1, 1, 1, 1, 1, 1)

    pr1 = load_prizes(retailer_engine, [p1250, p1251, p9999])
    assert (pr1.updated, pr1.unchanged, pr1.missing_rounds) == (2, 0, 1)
    pr2 = load_prizes(retailer_engine, [p1250, p1251])
    assert (pr2.updated, pr2.unchanged, pr2.missing_rounds) == (0, 2, 0)

    shop_seoul = Retailer(
        "1001",
        "서울명당",
        "서울 노원구 동일로 1",
        "서울 노원구 동일로 1",
        "서울",
        "노원구",
        None,
        "정상",
        False,
        37.6,
        127.0,
    )
    shop_jeju = Retailer(
        "1002", "제주복권", "제주", None, "제주", None, None, "정상", False, 33.5, 126.5
    )
    shop_online = Retailer(
        ONLINE_RETAILER_ID,
        "인터넷 복권판매사이트",
        "동행복권",
        None,
        "서울",
        None,
        None,
        "정상",
        True,
        37.4,
        127.0,
    )

    # Roundtrip ORM helpers
    assert RetailerRow.from_domain(shop_seoul).to_domain() == shop_seoul
    ev_sample = WinningRetailerEvent(1250, 1, "1001", "auto", 2)
    assert WinningRetailerRow.from_domain(ev_sample).to_domain() == ev_sample

    # Empty load
    empty_rep = load_retailers(retailer_engine, [], [])
    assert empty_rep.rounds_covered == 0

    # Missing draw round raises conflict
    with pytest.raises(DatabaseConflictError, match="missing draw rounds"):
        load_retailers(
            retailer_engine,
            [shop_seoul],
            [WinningRetailerEvent(9999, 1, "1001", "auto", 1)],
        )

    events = [
        WinningRetailerEvent(1250, 1, "1001", "auto", 2),
        WinningRetailerEvent(1250, 1, "1001", "manual", 3),
        WinningRetailerEvent(1250, 1, "1001", "semi_auto", 1),
        WinningRetailerEvent(1250, 1, "1001", "unknown", 1),
        WinningRetailerEvent(1250, 2, "1001", "auto", 4),
        WinningRetailerEvent(1251, 2, "1002", "auto", 2),
        WinningRetailerEvent(1251, 1, ONLINE_RETAILER_ID, "auto", 1),
        WinningRetailerEvent(1251, 2, ONLINE_RETAILER_ID, "auto", 2),
    ]
    rep1 = load_retailers(retailer_engine, [shop_seoul, shop_jeju, shop_online], events)
    assert (rep1.retailers_inserted, rep1.events_inserted, rep1.rounds_covered) == (3, 8, 2)
    assert read_loaded_retailer_rounds(retailer_engine) == {1250, 1251}

    # Upsert update + unchanged paths
    shop_seoul_v2 = Retailer(
        "1001",
        "서울명당(신)",
        "서울 노원구 동일로 1",
        "서울 노원구 동일로 1",
        "서울",
        "노원구",
        "02-000-0000",
        "정상",
        False,
        37.6,
        127.0,
    )
    rep2 = load_retailers(
        retailer_engine,
        [shop_seoul_v2, shop_jeju],
        [
            WinningRetailerEvent(1250, 1, "1001", "auto", 3),
            WinningRetailerEvent(1250, 2, "1001", "auto", 4),
        ],
    )
    assert (rep2.retailers_updated, rep2.events_updated, rep2.events_unchanged) == (1, 1, 1)

    with pytest.raises(ValueError, match="top_n must be >= 1"):
        analyze_retailers(retailer_engine, top_n=0)
    with pytest.raises(ValueError, match="recent_rounds must be >= 1"):
        analyze_retailers(retailer_engine, recent_rounds=0)
    with pytest.raises(ValueError, match="for region='부산'"):
        analyze_retailers(retailer_engine, region="부산")

    report = analyze_retailers(retailer_engine, top_n=5, recent_rounds=2)
    assert report.total_rank1_wins == 9
    assert report.online_rank1_wins == 1
    assert report.online_rank2_wins == 2
    assert report.top_offline_all[0].name == "서울명당(신)"
    assert report.multi_manual_alerts[0].win_count == 3
    assert report.prize_crowding is not None
    assert report.prize_crowding.birthday_heavy_rounds == 1
    assert report.prize_crowding.high_number_rounds == 1

    # Region with only rank-2 wins covers zero-rank1 share branches
    jeju_rep = analyze_retailers(retailer_engine, region="제주")
    assert jeju_rep.total_rank1_wins == 0
    assert jeju_rep.auto_rank1_share_pct == 0.0
    assert jeju_rep.regions[0].auto_rank1_share_pct == 0.0


def test_analyze_retailers_empty_crowding_and_online_only(
    retailer_engine: Engine,
    retailer_db_url: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # No events -> error
    assert main(["retailers", "analyze", "--database-url", retailer_db_url]) == 1
    assert "no winning retailer records available" in capsys.readouterr().err

    # Neutral draw with prize (neither birthday-heavy nor high-number) + online-only event
    load_draws(retailer_engine, [_make_draw(1252, (2, 8, 19, 25, 34, 41), bonus=3)])
    load_prizes(
        retailer_engine,
        [
            DrawPrize(
                1252,
                100_000,
                5,
                3_000_000_000,
                5,
                0,
                0,
                20,
                50_000_000,
                1000,
                1_500_000,
                50_000,
                500_000,
            )
        ],
    )
    online = Retailer(
        ONLINE_RETAILER_ID,
        "인터넷 복권판매사이트",
        "동행복권",
        None,
        "서울",
        None,
        None,
        "정상",
        True,
        None,
        None,
    )
    load_retailers(
        retailer_engine,
        [online],
        [WinningRetailerEvent(1252, 1, ONLINE_RETAILER_ID, "auto", 1)],
    )

    rep = analyze_retailers(retailer_engine)
    assert rep.prize_crowding is not None
    assert rep.prize_crowding.birthday_heavy_mean_winners == 0.0
    assert rep.prize_crowding.high_number_mean_prize_krw == 0.0
    assert rep.top_offline_recent == ()
    assert rep.regions == ()

    # Text output with empty offline sections & empty alerts
    assert main(["retailers", "analyze", "--database-url", retailer_db_url]) == 0
    out = capsys.readouterr().out
    assert "=== Winning Retailers (nationwide:" in out
    assert "=== Prize Crowding Check" in out


def test_cli_prizes_and_retailers_commands(
    retailer_engine: Engine,
    retailer_db_url: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # 1) Empty DB -> retailers sync fails
    assert main(["retailers", "sync", "--database-url", retailer_db_url]) == 1
    assert "no draws in database" in capsys.readouterr().err

    # Seed draws (no prizes yet -> prize_crowding is None)
    load_draws(
        retailer_engine,
        [
            _make_draw(262, (1, 10, 20, 30, 35, 42), bonus=7),
            _make_draw(263, (2, 11, 21, 31, 36, 43), bonus=8),
        ],
    )

    # 2) prizes sync error then success
    monkeypatch.setattr(cli, "build_client", lambda: _mock_client(lambda _r: httpx.Response(500)))
    assert main(["prizes", "sync", "--database-url", retailer_db_url]) == 1
    assert "prizes sync failed" in capsys.readouterr().err

    prize_payload = {"data": {"list": [_sample_official_prize_row(262)]}}
    monkeypatch.setattr(
        cli,
        "build_client",
        lambda: _mock_client(lambda _r: httpx.Response(200, json=prize_payload)),
    )
    assert main(["prizes", "sync", "--database-url", retailer_db_url]) == 0
    assert "prizes synced: updated=1" in capsys.readouterr().out

    # 3) retailers sync invalid range & worker error
    assert (
        main(
            [
                "retailers",
                "sync",
                "--from-round",
                "300",
                "--to-round",
                "262",
                "--database-url",
                retailer_db_url,
            ]
        )
        == 1
    )
    assert "invalid range" in capsys.readouterr().err

    # 4) retailers sync success (--recent 2) + up-to-date + --force
    shop_payload = {
        "data": {
            "list": [
                _sample_shop_row(
                    shop_id="1001", name="강남명당", rank=1, code="M", text_val="수동"
                ),
                _sample_shop_row(
                    shop_id="1001", name="강남명당", rank=1, code="M", text_val="수동"
                ),
                _sample_shop_row(
                    shop_id="1002",
                    name="무구점",
                    rdnm="제주",
                    addr="제주",
                    region="제주",
                    rank=2,
                    code="Q",
                    text_val="자동",
                ),
            ]
        }
    }
    monkeypatch.setattr(
        cli,
        "build_client",
        lambda: _mock_client(lambda _r: httpx.Response(200, json=shop_payload)),
    )
    assert main(["retailers", "sync", "--recent", "2", "--database-url", retailer_db_url]) == 0
    assert "retailers synced (262..263):" in capsys.readouterr().out

    assert main(["retailers", "sync", "--recent", "2", "--database-url", retailer_db_url]) == 0
    assert "already up to date" in capsys.readouterr().out

    assert (
        main(
            [
                "retailers",
                "sync",
                "--from-round",
                "262",
                "--to-round",
                "262",
                "--force",
                "--workers",
                "1",
                "--database-url",
                retailer_db_url,
            ]
        )
        == 0
    )
    assert "retailers synced (262..262):" in capsys.readouterr().out

    # Fetch error & DB conflict error branches in retailers sync
    assert (
        main(
            [
                "retailers",
                "sync",
                "--force",
                "--workers",
                "0",
                "--database-url",
                retailer_db_url,
            ]
        )
        == 1
    )
    assert "retailers sync failed" in capsys.readouterr().err

    def _boom(*_args, **_kwargs):
        raise DatabaseConflictError("boom")

    monkeypatch.setattr(cli, "load_retailers", _boom)
    assert main(["retailers", "sync", "--force", "--database-url", retailer_db_url]) == 1
    assert "boom" in capsys.readouterr().err

    # 5) retailers analyze text (with alerts, regions, district & non-district) & json
    assert main(["retailers", "analyze", "--database-url", retailer_db_url]) == 0
    text_out = capsys.readouterr().out
    assert "=== Top Offline Retailers" in text_out
    assert "=== Recent 52 Rounds Hotspots ===" in text_out
    assert "=== Regional Distribution (Offline) ===" in text_out
    assert "=== Same-Round Multi-Manual 1st Wins" in text_out

    assert (
        main(
            [
                "retailers",
                "analyze",
                "--region",
                "서울",
                "--format",
                "json",
                "--database-url",
                retailer_db_url,
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data["region_filter"] == "서울"
    assert data["top_offline_all"][0]["name"] == "강남명당"


def test_cli_retailers_analyze_without_prizes(
    retailer_engine: Engine,
    retailer_db_url: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    load_draws(retailer_engine, [_make_draw(262, (1, 10, 20, 30, 35, 42), bonus=7)])
    shop = Retailer("1001", "단독점", "제주", None, "제주", None, None, "정상", False, None, None)
    load_retailers(retailer_engine, [shop], [WinningRetailerEvent(262, 1, "1001", "auto", 1)])
    assert main(["retailers", "analyze", "--database-url", retailer_db_url]) == 0
    out = capsys.readouterr().out
    assert "=== Prize Crowding Check" not in out

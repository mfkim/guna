"""PostgreSQL integration tests for Phase 6 weekly prediction battle and group lotto pots."""

import os
from collections.abc import Iterator
from datetime import date, timedelta

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

from guna.api import ApiSettings, create_app
from guna.api.service_pots import MAX_POT_ENTRIES
from guna.db import build_engine, get_database_url, load_draws, load_prizes
from guna.models import Draw, DrawPrize


def _make_draws(start_round: int = 100, count: int = 2) -> list[Draw]:
    base_date = date(2002, 12, 7) + timedelta(days=7 * (start_round - 1))
    rows: list[Draw] = []
    for i in range(count):
        rno = start_round + i
        nums = (1, 2, 3, 4, 5, 6) if i == 0 else (10, 11, 12, 13, 14, 15)
        bonus = 7 if i == 0 else 16
        rows.append(
            Draw(round=rno, drawn_on=base_date + timedelta(days=7 * i), numbers=nums, bonus=bonus)
        )
    return rows


@pytest.fixture
def phase6_db_url() -> str:
    base_url = get_database_url()
    parsed = make_url(base_url)
    test_url = parsed.set(database="guna_test").render_as_string(hide_password=False)

    admin_engine = build_engine(base_url)
    try:
        with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = 'guna_test'")
            ).scalar()
            if not exists:
                conn.execute(text("CREATE DATABASE guna_test"))
    finally:
        admin_engine.dispose()

    prev = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = test_url
    try:
        cfg = Config("alembic.ini")
        command.upgrade(cfg, "head")
    finally:
        if prev is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = prev

    engine = build_engine(test_url)
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "TRUNCATE TABLE lotto_pot_entries, lotto_pots, weekly_battle_entries, "
                    "post_likes, comments, posts, ticket_ledger, refresh_tokens, oauth_accounts, "
                    "users, winning_retailers, retailers, draws, predictions, analysis_snapshots "
                    "RESTART IDENTITY CASCADE"
                )
            )
    finally:
        engine.dispose()
    return test_url


@pytest.fixture
def client(phase6_db_url: str) -> Iterator[TestClient]:
    settings = ApiSettings(
        database_url=phase6_db_url,
        jwt_secret="test-secret-phase6-key-at-least-32-bytes",
    )
    app = create_app(settings)
    with TestClient(app) as tc:
        yield tc


def _register(client: TestClient, email: str, nickname: str) -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "nickname": nickname},
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["access_token"])


def _seed_draw_and_prize(db_url: str, draw: Draw) -> None:
    engine = build_engine(db_url)
    try:
        load_draws(engine, [draw])
        load_prizes(
            engine,
            [
                DrawPrize(
                    round=draw.round,
                    total_sales_amount=100_000_000_000,
                    first_prize_amount=2_000_000_000,
                    first_winners=10,
                    first_auto_winners=7,
                    first_manual_winners=3,
                    first_semi_auto_winners=0,
                    second_prize_amount=60_000_000,
                    second_winners=80,
                    third_prize_amount=1_500_000,
                    third_winners=3000,
                    fourth_winners=150_000,
                    fifth_winners=2_500_000,
                )
            ],
        )
    finally:
        engine.dispose()


def test_weekly_battle_upsert_closed_scoring_and_leaderboard(
    client: TestClient, phase6_db_url: str
) -> None:
    draws = _make_draws(start_round=100, count=2)
    _seed_draw_and_prize(phase6_db_url, draws[0])

    # Anonymous empty current battle & leaderboard
    empty_cur = client.get("/api/v1/battle/current")
    assert empty_cur.status_code == 200
    assert empty_cur.json()["target_round"] == 101
    assert empty_cur.json()["participant_count"] == 0
    assert empty_cur.json()["my_entry"] is None

    empty_lb = client.get("/api/v1/battle/leaderboard")
    assert empty_lb.status_code == 200
    assert empty_lb.json()["total"] == 0

    tok_a = _register(client, "alice@example.com", "앨리스")
    tok_b = _register(client, "bob@example.com", "밥배틀")
    tok_c = _register(client, "carol@example.com", "캐롤")
    hdr_a = {"Authorization": f"Bearer {tok_a}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}
    hdr_c = {"Authorization": f"Bearer {tok_c}"}

    # Already-drawn round rejected with 409
    closed = client.post(
        "/api/v1/battle/entries",
        headers=hdr_a,
        json={"round": 100, "numbers": [1, 2, 3, 4, 5, 6]},
    )
    assert closed.status_code == 409

    # Insert then update Alice's pick for round 101 (target winning numbers: 10..15, bonus 16)
    r1 = client.post(
        "/api/v1/battle/entries",
        headers=hdr_a,
        json={"numbers": [1, 2, 3, 4, 5, 6], "motto": "  첫 출사표  "},
    )
    assert r1.status_code == 200
    assert r1.json()["motto"] == "첫 출사표"

    r1_upd = client.post(
        "/api/v1/battle/entries",
        headers=hdr_a,
        json={"round": 101, "numbers": [10, 11, 12, 13, 14, 15], "motto": "   "},
    )
    assert r1_upd.status_code == 200
    assert r1_upd.json()["numbers"] == [10, 11, 12, 13, 14, 15]
    assert r1_upd.json()["motto"] is None

    # Bob: 2nd place (5 matches + bonus 16)
    assert (
        client.post(
            "/api/v1/battle/entries",
            headers=hdr_b,
            json={"numbers": [10, 11, 12, 13, 14, 16]},
        ).status_code
        == 200
    )
    # Carol: 2 matches (no prize -> 3 points)
    assert (
        client.post(
            "/api/v1/battle/entries",
            headers=hdr_c,
            json={"numbers": [10, 11, 31, 32, 33, 34]},
        ).status_code
        == 200
    )

    # Current before draw shows participant_count=3 and my_entry for Alice
    cur_before = client.get("/api/v1/battle/current", headers=hdr_a)
    assert cur_before.status_code == 200
    assert cur_before.json()["participant_count"] == 3
    assert cur_before.json()["my_entry"]["numbers"] == [10, 11, 12, 13, 14, 15]

    # Trigger draw 101 -> lazy scoring runs on next read
    _seed_draw_and_prize(phase6_db_url, draws[1])

    cur_after = client.get("/api/v1/battle/current")
    assert cur_after.status_code == 200
    body = cur_after.json()
    assert body["target_round"] == 102
    assert body["latest_scored_round"] == 101
    assert [row["points"] for row in body["last_round_top"]] == [1000, 300, 3]
    assert body["last_round_top"][0]["rank"] == 1
    assert body["last_round_top"][1]["rank"] == 2
    assert body["last_round_top"][1]["bonus_matched"] is True
    assert body["last_round_top"][2]["rank"] is None
    assert body["last_round_top"][2]["matches"] == 2

    # Overall and per-round leaderboard
    lb_all = client.get("/api/v1/battle/leaderboard")
    assert lb_all.status_code == 200
    assert lb_all.json()["total"] == 3
    assert [row["total_points"] for row in lb_all.json()["items"]] == [1000, 300, 3]

    lb_round = client.get("/api/v1/battle/leaderboard?round=101&limit=2")
    assert lb_round.status_code == 200
    assert lb_round.json()["round_filter"] == 101
    assert len(lb_round.json()["items"]) == 2
    assert lb_round.json()["total"] == 3


def test_group_lotto_pots_lifecycle_and_split_math(client: TestClient, phase6_db_url: str) -> None:
    draws = _make_draws(start_round=100, count=2)
    _seed_draw_and_prize(phase6_db_url, draws[0])

    # Invalid / unknown invite codes -> 404
    assert client.get("/api/v1/pots/!bad!").status_code == 404
    assert client.get("/api/v1/pots/ZZZZ9999").status_code == 404

    # Anonymous creation without host_nickname -> 422
    assert client.post("/api/v1/pots", json={"title": "  "}).status_code == 422
    assert (
        client.post("/api/v1/pots", json={"title": "팀 팟", "host_nickname": "  "}).status_code
        == 422
    )

    tok = _register(client, "host@example.com", "방장킴")
    hdr = {"Authorization": f"Bearer {tok}"}

    # Empty my pots before creating any
    assert client.get("/api/v1/pots/mine", headers=hdr).json()["total"] == 0

    # Create empty pot without initial_numbers (anonymous)
    empty_pot = client.post(
        "/api/v1/pots",
        json={"title": "빈 팟 테스트", "host_nickname": "게스트", "note": "메모"},
    )
    assert empty_pot.status_code == 201
    empty_code = empty_pot.json()["invite_code"]
    assert empty_pot.json()["status"] == "pending"
    assert empty_pot.json()["entry_count"] == 0

    # Logged-in host creates pot for round 101 with 5th-place numbers (3 matches with 10..15)
    created = client.post(
        "/api/v1/pots",
        headers=hdr,
        json={
            "title": "마케팅팀 신년 팟",
            "initial_numbers": [10, 11, 12, 31, 32, 33],
            "note": "당첨되면 회식!",
        },
    )
    assert created.status_code == 201
    pot_data = created.json()
    code = pot_data["invite_code"]
    assert pot_data["round"] == 101
    assert pot_data["host_nickname"] == "방장킴"
    assert pot_data["entry_count"] == 1
    assert pot_data["status"] == "pending"

    # Anonymous join without nickname -> 422; nonexistent code -> 404
    assert (
        client.post(
            f"/api/v1/pots/{code}/entries", json={"numbers": [1, 2, 3, 4, 5, 6]}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/pots/ABCD2345/entries",
            json={"participant_name": "익명", "numbers": [1, 2, 3, 4, 5, 6]},
        ).status_code
        == 404
    )

    # Guest adds 4th-place entry (4 matches with 10..15 -> 50,000 KRW)
    joined = client.post(
        f"/api/v1/pots/{code.lower()}/entries",
        json={"participant_name": "동료이", "numbers": [10, 11, 12, 13, 40, 41]},
    )
    assert joined.status_code == 201
    assert joined.json()["participant_count"] == 2
    assert joined.json()["entry_count"] == 2
    assert joined.json()["total_cost_krw"] == 2_000

    # List my pots returns the hosted pot
    mine = client.get("/api/v1/pots/mine", headers=hdr)
    assert mine.status_code == 200
    assert mine.json()["total"] == 1
    assert mine.json()["items"][0]["invite_code"] == code

    # Draw 101 occurs -> dynamic scoring and even split (50,000 + 5,000 = 55,000 / 2 = 27,500)
    _seed_draw_and_prize(phase6_db_url, draws[1])

    scored = client.get(f"/api/v1/pots/{code}")
    assert scored.status_code == 200
    sbody = scored.json()
    assert sbody["status"] == "won"
    assert sbody["total_net_prize_krw"] == 55_000
    assert sbody["per_person_net_prize_krw"] == 27_500
    assert sbody["winning_numbers"] == [10, 11, 12, 13, 14, 15]
    assert sbody["bonus_number"] == 16

    # Drawn empty pot reports lost status
    empty_after = client.get(f"/api/v1/pots/{empty_code}")
    assert empty_after.status_code == 200
    assert empty_after.json()["status"] == "lost"

    # Fill empty pot to MAX_POT_ENTRIES and verify 409 on overflow
    for idx in range(MAX_POT_ENTRIES):
        r = client.post(
            f"/api/v1/pots/{empty_code}/entries",
            json={"participant_name": f"멤버{idx}", "numbers": [1, 2, 3, 4, 5, 6]},
        )
        assert r.status_code == 201
    overflow = client.post(
        f"/api/v1/pots/{empty_code}/entries",
        json={"participant_name": "초과자", "numbers": [1, 2, 3, 4, 5, 6]},
    )
    assert overflow.status_code == 409


def test_community_posts_sort_popular_orders_by_engagement(client: TestClient) -> None:
    tok_a = _register(client, "pop_a@example.com", "인기작성자")
    tok_b = _register(client, "pop_b@example.com", "최신작성자")
    hdr_a = {"Authorization": f"Bearer {tok_a}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    # Older post gets engagement (1 like + 1 comment = 2 + 3 = 5)
    p1 = client.post(
        "/api/v1/community/posts",
        headers=hdr_a,
        json={"category": "free", "title": "인기글", "content": "좋아요와 댓글이 있어요"},
    )
    assert p1.status_code == 201
    p1_id = p1.json()["id"]

    # Newer post has 0 engagement
    p2 = client.post(
        "/api/v1/community/posts",
        headers=hdr_b,
        json={"category": "free", "title": "최신글", "content": "방금 올린 글"},
    )
    assert p2.status_code == 201
    p2_id = p2.json()["id"]

    assert client.post(f"/api/v1/community/posts/{p1_id}/like", headers=hdr_b).status_code == 200
    assert (
        client.post(
            f"/api/v1/community/posts/{p1_id}/comments",
            headers=hdr_b,
            json={"content": "대박 기운 받아갑니다!"},
        ).status_code
        == 201
    )

    latest = client.get("/api/v1/community/posts?sort=latest")
    assert latest.status_code == 200
    assert [item["id"] for item in latest.json()["items"]] == [p2_id, p1_id]

    popular = client.get("/api/v1/community/posts?sort=popular")
    assert popular.status_code == 200
    assert [item["id"] for item in popular.json()["items"]] == [p1_id, p2_id]

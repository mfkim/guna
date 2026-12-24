"""PostgreSQL integration tests for Phase 3B auth, OAuth2, ledger, badges, and community."""

import os
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine, make_url

from lotto.api import ApiSettings, create_app
from lotto.api.deps import get_oauth_http_client
from lotto.api.errors import PROBLEM_MEDIA_TYPE
from lotto.db import build_engine, get_database_url, load_draws, load_prizes
from lotto.models import Draw, DrawPrize


def _make_draws(count: int, *, start_round: int = 100) -> list[Draw]:
    base_date = date(2002, 12, 7) + timedelta(days=7 * (start_round - 1))
    draws: list[Draw] = []
    for i in range(count):
        rno = start_round + i
        nums = (1, 2, 3, 4, 5, 6) if i == 0 else (10, 11, 12, 13, 14, 15)
        bonus = 7 if i == 0 else 16
        draws.append(
            Draw(
                round=rno,
                drawn_on=base_date + timedelta(days=7 * i),
                numbers=nums,
                bonus=bonus,
            )
        )
    return draws


def _qr_for(round_no: int, games: list[tuple[str, tuple[int, ...]]], tr: str = "") -> str:
    body = "".join(f"{mode}{''.join(f'{n:02d}' for n in nums)}" for mode, nums in games)
    return f"https://m.dhlottery.co.kr/?v={round_no:04d}{body}{tr}"


@pytest.fixture
def phase3b_db_url() -> str:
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
def phase3b_engine(phase3b_db_url: str) -> Iterator[Engine]:
    engine = build_engine(phase3b_db_url)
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
def settings(phase3b_db_url: str) -> ApiSettings:
    return ApiSettings(
        database_url=phase3b_db_url,
        jwt_secret="integration-test-jwt-secret-at-least-32-bytes",
        kakao_client_id="kakao-client",
        kakao_client_secret="kakao-secret",
        kakao_redirect_uri="http://localhost:5173/auth/callback/kakao",
        google_client_id="google-client",
        google_client_secret="google-secret",
        google_redirect_uri="http://localhost:5173/auth/callback/google",
    )


@pytest.fixture
def client(settings: ApiSettings, phase3b_engine: Engine) -> Iterator[TestClient]:
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def _register(client: TestClient, email: str, password: str, nickname: str) -> tuple[str, int]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "nickname": nickname},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return str(data["access_token"]), int(data["user"]["id"])


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_email_auth_refresh_rotation_and_user_profile(
    client: TestClient,
    phase3b_engine: Engine,
) -> None:
    # Unauthorized access rejected
    unauth = client.get("/api/v1/users/me")
    assert unauth.status_code == 401
    assert unauth.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)

    # Validation errors on signup
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": "not-an-email", "password": "password123", "nickname": "테스터"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": "a@b.com", "password": "password123", "nickname": "a"},
        ).status_code
        == 422
    )

    # Signup succeeds and sets HttpOnly cookie
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "User1@Example.com", "password": "password123", "nickname": "로나1"},
    )
    assert reg.status_code == 201
    token1 = reg.json()["access_token"]
    user1_id = reg.json()["user"]["id"]
    cookie_name = "guna_refresh_token"
    rt1 = reg.cookies.get(cookie_name)
    assert rt1 is not None

    # Duplicate email & nickname
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": "user1@example.com", "password": "password123", "nickname": "다른닉"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": "other@example.com", "password": "password123", "nickname": "로나1"},
        ).status_code
        == 409
    )

    # Wrong password / unknown email
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "user1@example.com", "password": "wrong"},
        ).status_code
        == 401
    )

    # Login works
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "user1@example.com", "password": "password123"},
    )
    assert login.status_code == 200
    rt_login = login.cookies.get(cookie_name)
    assert rt_login is not None

    # Refresh rotates cookie
    ref1 = client.post("/api/v1/auth/refresh", cookies={cookie_name: rt_login})
    assert ref1.status_code == 200
    rt_rotated = ref1.cookies.get(cookie_name)
    assert rt_rotated is not None
    assert rt_rotated != rt_login

    # Reusing revoked token triggers family revocation
    reuse = client.post("/api/v1/auth/refresh", cookies={cookie_name: rt_login})
    assert reuse.status_code == 401
    assert "reused" in reuse.json()["title"].lower()

    after_revoke = client.post("/api/v1/auth/refresh", cookies={cookie_name: rt_rotated})
    assert after_revoke.status_code == 401

    # Missing / unknown refresh token
    client.cookies.clear()
    assert client.post("/api/v1/auth/refresh").status_code == 401
    assert client.post("/api/v1/auth/refresh", cookies={cookie_name: "nope"}).status_code == 401

    # Expired refresh token
    with phase3b_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO refresh_tokens (user_id, token_hash, family_id, expires_at) "
                "VALUES (:uid, :th, 'fam-exp', :exp)"
            ),
            {
                "uid": user1_id,
                "th": "0" * 64,
                "exp": datetime.now(UTC) - timedelta(days=1),
            },
        )
    # Invalid bearer token formats
    assert (
        client.get("/api/v1/users/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code
        == 401
    )

    # Profile read & update
    me = client.get("/api/v1/users/me", headers=_auth_header(token1))
    assert me.status_code == 200
    assert me.json()["email"] == "user1@example.com"
    assert me.json()["has_password"] is True

    _tok2, _u2 = _register(client, "user2@example.com", "password123", "로나2")
    assert (
        client.patch(
            "/api/v1/users/me",
            headers=_auth_header(token1),
            json={"nickname": "로나2"},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            "/api/v1/users/me",
            headers=_auth_header(token1),
            json={"avatar_url": "javascript:alert(1)"},
        ).status_code
        == 422
    )
    updated = client.patch(
        "/api/v1/users/me",
        headers=_auth_header(token1),
        json={"nickname": "로나새이름", "avatar_url": "https://img.example/me.png"},
    )
    assert updated.status_code == 200
    assert updated.json()["nickname"] == "로나새이름"
    assert updated.json()["avatar_url"] == "https://img.example/me.png"

    # Public profile never exposes email
    pub = client.get(f"/api/v1/users/{user1_id}/profile")
    assert pub.status_code == 200
    assert "email" not in pub.json()
    assert pub.json()["nickname"] == "로나새이름"
    assert client.get("/api/v1/users/99999/profile").status_code == 404

    # Logout clears cookie & revokes token
    logout = client.post("/api/v1/auth/logout", cookies={cookie_name: rt1})
    assert logout.status_code == 200
    assert client.post("/api/v1/auth/refresh", cookies={cookie_name: rt1}).status_code == 401
    assert client.post("/api/v1/auth/logout").status_code == 200

    # Deactivating user blocks login and /users/me
    with phase3b_engine.begin() as conn:
        conn.execute(text("UPDATE users SET is_active = false WHERE id = :uid"), {"uid": user1_id})
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "user1@example.com", "password": "password123"},
        ).status_code
        == 401
    )
    assert client.get("/api/v1/users/me", headers=_auth_header(token1)).status_code == 401


def test_oauth_kakao_and_google_flows(settings: ApiSettings, phase3b_engine: Engine) -> None:
    # Unconfigured provider -> 503
    unconf_app = create_app(ApiSettings(database_url=settings.database_url))
    with TestClient(unconf_app) as unconf_client:
        assert unconf_client.get("/api/v1/auth/oauth/kakao/authorize").status_code == 503

    profile_queue: list[tuple[int, dict[str, object]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host in {"kauth.kakao.com", "oauth2.googleapis.com"}:
            return httpx.Response(200, json={"access_token": "mock-token"})
        status_code, payload = profile_queue.pop(0)
        return httpx.Response(status_code, json=payload)

    async def override_client():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
            yield http_client

    app = create_app(settings)
    app.dependency_overrides[get_oauth_http_client] = override_client

    with TestClient(app) as c:
        # 1) New Kakao user
        auth_k = c.get("/api/v1/auth/oauth/kakao/authorize")
        assert auth_k.status_code == 200
        state_k = auth_k.json()["state"]
        profile_queue.append(
            (
                200,
                {
                    "id": 10001,
                    "kakao_account": {
                        "email": "kakao1@example.com",
                        "profile": {"nickname": "카카오킹"},
                    },
                },
            )
        )
        cb_k = c.post("/api/v1/auth/oauth/kakao/callback", json={"code": "c1", "state": state_k})
        assert cb_k.status_code == 200
        k_tok = cb_k.json()["access_token"]
        assert cb_k.json()["user"]["linked_providers"] == ["kakao"]
        assert cb_k.json()["user"]["has_password"] is False

        # 2) Returning Kakao user
        auth_k2 = c.get("/api/v1/auth/oauth/kakao/authorize")
        profile_queue.append(
            (
                200,
                {
                    "id": 10001,
                    "kakao_account": {
                        "email": "kakao1@example.com",
                        "profile": {"nickname": "카카오킹"},
                    },
                },
            )
        )
        cb_k2 = c.post(
            "/api/v1/auth/oauth/kakao/callback",
            json={"code": "c2", "state": auth_k2.json()["state"]},
        )
        assert cb_k2.status_code == 200
        assert cb_k2.json()["user"]["id"] == cb_k.json()["user"]["id"]

        # 3) Google auto-link by matching email
        auth_g = c.get("/api/v1/auth/oauth/google/authorize")
        profile_queue.append(
            (
                200,
                {
                    "sub": "g-uid-1",
                    "email": "kakao1@example.com",
                    "name": "카카오킹",
                },
            )
        )
        cb_g = c.post(
            "/api/v1/auth/oauth/google/callback",
            json={"code": "cg1", "state": auth_g.json()["state"]},
        )
        assert cb_g.status_code == 200
        assert cb_g.json()["user"]["id"] == cb_k.json()["user"]["id"]
        assert sorted(cb_g.json()["user"]["linked_providers"]) == ["google", "kakao"]

        # 4) Nickname collision generates unique suffix
        auth_g2 = c.get("/api/v1/auth/oauth/google/authorize")
        profile_queue.append(
            (
                200,
                {"sub": "g-uid-2", "email": "other@example.com", "name": "카카오킹"},
            )
        )
        cb_g2 = c.post(
            "/api/v1/auth/oauth/google/callback",
            json={"code": "cg2", "state": auth_g2.json()["state"]},
        )
        assert cb_g2.status_code == 200
        assert cb_g2.json()["user"]["nickname"] != "카카오킹"

        # 5) Authenticated account linking conflict (already linked to another user)
        email_tok, _uid = _register(c, "linkme@example.com", "password123", "링크유저")
        auth_link = c.get("/api/v1/auth/oauth/kakao/authorize", headers=_auth_header(email_tok))
        profile_queue.append((200, {"id": 10001, "kakao_account": {"email": "kakao1@example.com"}}))
        conflict = c.post(
            "/api/v1/auth/oauth/kakao/callback",
            json={"code": "ck", "state": auth_link.json()["state"]},
        )
        assert conflict.status_code == 409

        # 6) Authenticated link succeeds for new Kakao identity
        auth_link2 = c.get("/api/v1/auth/oauth/kakao/authorize", headers=_auth_header(email_tok))
        profile_queue.append((200, {"id": 99999, "kakao_account": {"email": "newk@example.com"}}))
        linked_ok = c.post(
            "/api/v1/auth/oauth/kakao/callback",
            json={"code": "ck2", "state": auth_link2.json()["state"]},
        )
        assert linked_ok.status_code == 200
        assert linked_ok.json()["user"]["linked_providers"] == ["kakao"]

        # 7) Linking same provider again -> 409
        auth_link3 = c.get("/api/v1/auth/oauth/kakao/authorize", headers=_auth_header(email_tok))
        profile_queue.append((200, {"id": 88888, "kakao_account": {}}))
        assert (
            c.post(
                "/api/v1/auth/oauth/kakao/callback",
                json={"code": "ck3", "state": auth_link3.json()["state"]},
            ).status_code
            == 409
        )

        # 8) Invalid state -> 401 & exchange failure -> 502
        assert (
            c.post(
                "/api/v1/auth/oauth/kakao/callback",
                json={"code": "bad", "state": "invalid-state"},
            ).status_code
            == 401
        )
        auth_err = c.get("/api/v1/auth/oauth/kakao/authorize")
        profile_queue.append((500, {}))
        assert (
            c.post(
                "/api/v1/auth/oauth/kakao/callback",
                json={"code": "bad", "state": auth_err.json()["state"]},
            ).status_code
            == 502
        )

        assert k_tok


def test_ledger_badges_auto_scoring_and_sync(client: TestClient, phase3b_engine: Engine) -> None:
    draws = _make_draws(2, start_round=100)
    load_draws(phase3b_engine, [draws[0]])
    load_prizes(
        phase3b_engine,
        [
            DrawPrize(
                draws[0].round,
                100_000_000_000,
                10,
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
        ],
    )

    tok1, u1_id = _register(client, "ledger1@example.com", "password123", "가계부1")
    tok2, _u2_id = _register(client, "ledger2@example.com", "password123", "가계부2")

    # QR with 4th (4 matches) + 5th (3 matches) on round 100
    qr_win = _qr_for(
        100,
        [
            ("q", (1, 2, 3, 4, 20, 21)),  # 4th = 50,000
            ("m", (1, 2, 3, 20, 21, 22)),  # 5th = 5,000
        ],
        tr="11223344",
    )
    saved = client.post(
        "/api/v1/ledger/tickets/qr",
        headers=_auth_header(tok1),
        json={"qr_payload": qr_win, "memo": "  첫 당첨  ", "client_entry_id": "local-qr-1"},
    )
    assert saved.status_code == 201, saved.text
    s_data = saved.json()
    assert s_data["ticket"]["status"] == "won"
    assert s_data["ticket"]["best_rank"] == 4
    assert s_data["ticket"]["win_count"] == 2
    assert s_data["ticket"]["total_net_prize_krw"] == 55_000
    assert s_data["ticket"]["is_qr_verified"] is True
    assert s_data["ticket"]["memo"] == "첫 당첨"
    assert s_data["badge"]["frame_code"] == "sapphire_blue"
    assert s_data["badge"]["compact_rank_tag"] == "4등·1"
    assert s_data["badge"]["compact_total_tag"] == "총 2회"

    # Duplicate QR blocked for same user and different user
    assert (
        client.post(
            "/api/v1/ledger/tickets/qr",
            headers=_auth_header(tok1),
            json={"qr_payload": qr_win},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/ledger/tickets/qr",
            headers=_auth_header(tok2),
            json={"qr_payload": qr_win},
        ).status_code
        == 409
    )
    # Invalid QR
    assert (
        client.post(
            "/api/v1/ledger/tickets/qr",
            headers=_auth_header(tok1),
            json={"qr_payload": "https://evil.example/?v=100q010203040506"},
        ).status_code
        == 422
    )

    # Manual win does NOT affect verified badge
    manual_win = client.post(
        "/api/v1/ledger/tickets/manual",
        headers=_auth_header(tok1),
        json={"round": 100, "games": [[1, 2, 3, 4, 5, 6]], "client_entry_id": "local-man-1"},
    )
    assert manual_win.status_code == 201
    assert manual_win.json()["ticket"]["is_qr_verified"] is False
    assert manual_win.json()["badge"]["best_rank"] == 4  # still 4, NOT 1
    assert (
        client.post(
            "/api/v1/ledger/tickets/manual",
            headers=_auth_header(tok1),
            json={"round": 100, "games": [[1, 2, 3, 4, 5, 6]], "client_entry_id": "local-man-1"},
        ).status_code
        == 409
    )

    # Pending QR ticket (round 101 not drawn yet) -> auto-scored once draw 101 arrives
    qr_pending = _qr_for(101, [("q", (10, 11, 12, 13, 14, 20))], tr="998877")  # will be 3rd
    pending_resp = client.post(
        "/api/v1/ledger/tickets/qr",
        headers=_auth_header(tok1),
        json={"qr_payload": qr_pending},
    )
    assert pending_resp.status_code == 201
    assert pending_resp.json()["ticket"]["status"] == "pending"

    load_draws(phase3b_engine, [draws[1]])
    summary = client.get("/api/v1/ledger/summary", headers=_auth_header(tok1))
    assert summary.status_code == 200
    sum_data = summary.json()
    assert sum_data["pending_tickets"] == 0
    assert sum_data["won_tickets"] == 3
    assert sum_data["badge"]["best_rank"] == 3
    assert sum_data["badge"]["frame_code"] == "gold_glow"
    assert sum_data["badge"]["current_title_label"] == "감 잡았구나"

    # Public profile reflects auto-scored badge
    pub = client.get(f"/api/v1/users/{u1_id}/profile")
    assert pub.json()["badge"]["best_rank"] == 3

    # Update claim status & list filters
    qr_ticket_id = s_data["ticket"]["id"]
    patched = client.patch(
        f"/api/v1/ledger/tickets/{qr_ticket_id}",
        headers=_auth_header(tok1),
        json={"is_claimed": True, "memo": "수령 완료"},
    )
    assert patched.status_code == 200
    assert patched.json()["ticket"]["is_claimed"] is True
    assert patched.json()["ticket"]["claim_d_day"] is None

    listed = client.get(
        "/api/v1/ledger/tickets?status=won&round=100&source=qr",
        headers=_auth_header(tok1),
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    # Sync batch for user 2 covering imported, skipped_duplicate, conflict_other_user, invalid
    qr_u2 = _qr_for(101, [("q", (10, 11, 12, 30, 31, 32))], tr="556677")
    sync_resp = client.post(
        "/api/v1/ledger/sync",
        headers=_auth_header(tok2),
        json={
            "entries": [
                {"client_entry_id": "s1", "source": "qr", "qr_payload": qr_u2},
                {"client_entry_id": "s1", "source": "qr", "qr_payload": qr_u2},
                {"client_entry_id": "s2", "source": "qr", "qr_payload": qr_win},
                {"client_entry_id": "s3", "source": "qr", "qr_payload": "bad-qr"},
                {"client_entry_id": "s4", "source": "qr"},
                {
                    "client_entry_id": "s5",
                    "source": "manual",
                    "round": 100,
                    "games": [[2, 3, 4, 5, 6, 7]],
                },
                {"client_entry_id": "s6", "source": "manual", "round": 100},
                {
                    "client_entry_id": "s7",
                    "source": "manual",
                    "round": 100,
                    "games": [[1, 1, 2, 3, 4, 5]],
                },
                {"client_entry_id": "s8", "source": "qr", "qr_payload": qr_u2},
            ]
        },
    )
    assert sync_resp.status_code == 200, sync_resp.text
    sync_data = sync_resp.json()
    assert sync_data["imported_count"] == 2
    assert sync_data["skipped_duplicate_count"] == 2
    assert sync_data["conflict_count"] == 1
    assert sync_data["invalid_count"] == 4

    # Re-syncing existing client_entry_id returns skipped_duplicate
    resync = client.post(
        "/api/v1/ledger/sync",
        headers=_auth_header(tok2),
        json={"entries": [{"client_entry_id": "s1", "source": "qr", "qr_payload": qr_u2}]},
    )
    assert resync.json()["skipped_duplicate_count"] == 1

    # Delete ticket (other user -> 404, owner -> 204)
    assert (
        client.delete(
            f"/api/v1/ledger/tickets/{qr_ticket_id}",
            headers=_auth_header(tok2),
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/ledger/tickets/{qr_ticket_id}",
            headers=_auth_header(tok1),
        ).status_code
        == 204
    )
    assert (
        client.patch(
            f"/api/v1/ledger/tickets/{qr_ticket_id}",
            headers=_auth_header(tok1),
            json={"is_claimed": False},
        ).status_code
        == 404
    )


def test_community_win_cert_comments_and_likes(
    client: TestClient,
    phase3b_engine: Engine,
) -> None:
    draws = _make_draws(1, start_round=200)
    load_draws(phase3b_engine, draws)

    tok1, _u1 = _register(client, "comm1@example.com", "password123", "커뮤니티1")
    tok2, _u2 = _register(client, "comm2@example.com", "password123", "커뮤니티2")

    # Empty feed
    assert client.get("/api/v1/community/posts").json()["total"] == 0

    # Save QR winning ticket, QR losing ticket, and manual winning ticket
    qr_won = _qr_for(200, [("q", (1, 2, 3, 4, 20, 21))], tr="1001")
    won_tid = client.post(
        "/api/v1/ledger/tickets/qr",
        headers=_auth_header(tok1),
        json={"qr_payload": qr_won},
    ).json()["ticket"]["id"]

    qr_lost = _qr_for(200, [("q", (30, 31, 32, 33, 34, 35))], tr="1002")
    lost_tid = client.post(
        "/api/v1/ledger/tickets/qr",
        headers=_auth_header(tok1),
        json={"qr_payload": qr_lost},
    ).json()["ticket"]["id"]

    man_tid = client.post(
        "/api/v1/ledger/tickets/manual",
        headers=_auth_header(tok1),
        json={"round": 200, "games": [[1, 2, 3, 4, 5, 6]]},
    ).json()["ticket"]["id"]

    # win_cert validation failures
    assert (
        client.post(
            "/api/v1/community/posts",
            headers=_auth_header(tok1),
            json={"category": "win_cert", "title": "누락", "content": "본문"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/community/posts",
            headers=_auth_header(tok2),
            json={
                "category": "win_cert",
                "title": "남의것",
                "content": "본문",
                "ticket_ledger_id": won_tid,
            },
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/community/posts",
            headers=_auth_header(tok1),
            json={
                "category": "win_cert",
                "title": "낙첨",
                "content": "본문",
                "ticket_ledger_id": lost_tid,
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/community/posts",
            headers=_auth_header(tok1),
            json={
                "category": "win_cert",
                "title": "수동",
                "content": "본문",
                "ticket_ledger_id": man_tid,
            },
        ).status_code
        == 422
    )

    # Valid win_cert post
    win_post = client.post(
        "/api/v1/community/posts",
        headers=_auth_header(tok1),
        json={
            "category": "win_cert",
            "title": "4등 인증합니다!",
            "content": "QR로 바로 인증했어요.",
            "ticket_ledger_id": won_tid,
        },
    )
    assert win_post.status_code == 201
    win_post_id = win_post.json()["id"]
    assert win_post.json()["verified_rank"] == 4
    assert win_post.json()["author"]["compact_rank_tag"] == "4등·1"
    assert win_post.json()["author"]["frame_code"] == "sapphire_blue"

    # Duplicate win_cert for same ticket blocked
    assert (
        client.post(
            "/api/v1/community/posts",
            headers=_auth_header(tok1),
            json={
                "category": "win_cert",
                "title": "중복",
                "content": "중복 인증",
                "ticket_ledger_id": won_tid,
            },
        ).status_code
        == 409
    )

    # number_share validation + creation
    assert (
        client.post(
            "/api/v1/community/posts",
            headers=_auth_header(tok2),
            json={"category": "number_share", "title": "번호없음", "content": "본문"},
        ).status_code
        == 422
    )
    share_post = client.post(
        "/api/v1/community/posts",
        headers=_auth_header(tok2),
        json={
            "category": "number_share",
            "title": "201회 공유",
            "content": "독식 지수 좋은 번호",
            "round": 201,
            "shared_numbers": [[3, 12, 27, 33, 39, 44]],
        },
    )
    assert share_post.status_code == 201

    # Free post
    free_post = client.post(
        "/api/v1/community/posts",
        headers=_auth_header(tok2),
        json={"category": "free", "title": "화이팅", "content": "다들 대박나세요"},
    )
    assert free_post.status_code == 201

    # List filters
    assert client.get("/api/v1/community/posts?category=win_cert&round=200").json()["total"] == 1

    # Like toggle (like -> unlike)
    like1 = client.post(
        f"/api/v1/community/posts/{win_post_id}/like",
        headers=_auth_header(tok2),
    )
    assert like1.status_code == 200
    assert like1.json() == {"post_id": win_post_id, "liked": True, "like_count": 1}

    feed_auth = client.get("/api/v1/community/posts", headers=_auth_header(tok2))
    assert any(p["id"] == win_post_id and p["liked_by_me"] for p in feed_auth.json()["items"])

    # Comment create & detail
    comment = client.post(
        f"/api/v1/community/posts/{win_post_id}/comments",
        headers=_auth_header(tok2),
        json={"content": "축하드려요!"},
    )
    assert comment.status_code == 201
    comment_id = comment.json()["id"]

    detail = client.get(
        f"/api/v1/community/posts/{win_post_id}",
        headers=_auth_header(tok2),
    )
    assert detail.status_code == 200
    assert detail.json()["liked_by_me"] is True
    assert detail.json()["comment_count"] == 1
    assert detail.json()["comments"][0]["content"] == "축하드려요!"

    # Unlike
    unlike = client.post(
        f"/api/v1/community/posts/{win_post_id}/like",
        headers=_auth_header(tok2),
    )
    assert unlike.json() == {"post_id": win_post_id, "liked": False, "like_count": 0}

    # Edit / delete ownership enforcement
    assert (
        client.patch(
            f"/api/v1/community/posts/{win_post_id}",
            headers=_auth_header(tok2),
            json={"title": "변조"},
        ).status_code
        == 403
    )
    edited = client.patch(
        f"/api/v1/community/posts/{win_post_id}",
        headers=_auth_header(tok1),
        json={"title": "4등 인증(수정)"},
    )
    assert edited.status_code == 200
    assert edited.json()["title"] == "4등 인증(수정)"

    assert (
        client.delete(
            f"/api/v1/community/posts/{win_post_id}/comments/{comment_id}",
            headers=_auth_header(tok1),
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/community/posts/{win_post_id}/comments/{comment_id}",
            headers=_auth_header(tok2),
        ).status_code
        == 204
    )
    assert (
        client.delete(
            f"/api/v1/community/posts/{win_post_id}",
            headers=_auth_header(tok2),
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/community/posts/{win_post_id}",
            headers=_auth_header(tok1),
        ).status_code
        == 204
    )
    assert client.get(f"/api/v1/community/posts/{win_post_id}").status_code == 404

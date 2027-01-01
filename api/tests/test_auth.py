"""PostgreSQL 18 integration tests for v2 auth, sessions, and user profile APIs."""

import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from guna_api.config import Settings, get_settings
from guna_api.main import create_app
from guna_api.security import create_access_token, decode_access_token, hash_refresh_token


@pytest.fixture
def auth_settings() -> Settings:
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

    sync_url = test_url.replace("+psycopg", "+psycopg")
    engine = create_engine(sync_url)
    try:
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE TABLE refresh_tokens, users RESTART IDENTITY CASCADE"))
    finally:
        engine.dispose()

    return Settings(
        database_url=test_url,
        test_database_url=test_url,
        app_env="test",
        jwt_secret="test-secret-v2-auth-at-least-32-bytes-long",
        refresh_cookie_secure=False,
    )


@pytest.fixture
def client(auth_settings: Settings) -> Iterator[TestClient]:
    app = create_app(auth_settings)
    with TestClient(app) as tc:
        yield tc


def test_providers_endpoint(client: TestClient) -> None:
    res = client.get("/api/v1/auth/providers")
    assert res.status_code == 200
    assert res.json() == {"kakao": False, "google": False}


def test_nickname_check_and_validation(client: TestClient) -> None:
    bad = client.get("/api/v1/auth/check-nickname", params={"nickname": "a b"})
    assert bad.status_code == 200
    assert bad.json()["available"] is False

    ok = client.get("/api/v1/auth/check-nickname", params={"nickname": "행운고래"})
    assert ok.status_code == 200
    assert ok.json() == {"nickname": "행운고래", "available": True, "reason": None}

    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": "not-an-email", "password": "StrongPassword123", "nickname": "행운고래"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": "a@example.com", "password": "StrongPassword123", "nickname": "a b"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "bad-email", "password": "secret"},
        ).status_code
        == 422
    )


def test_register_login_refresh_replay_and_logout(
    client: TestClient, auth_settings: Settings
) -> None:
    # Register new user
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "User@Example.com",
            "password": "StrongPassword123",
            "nickname": "행운다람쥐",
        },
        headers={"User-Agent": "pytest-agent"},
    )
    assert reg.status_code == 201, reg.text
    token1 = reg.json()["access_token"]
    cookie1 = reg.cookies.get(auth_settings.refresh_cookie_name)
    assert cookie1 is not None
    assert reg.json()["user"]["email"] == "user@example.com"

    # Duplicate email / nickname rejected with 409
    dup_email = client.post(
        "/api/v1/auth/register",
        json={
            "email": "user@example.com",
            "password": "StrongPassword123",
            "nickname": "다른닉네임",
        },
    )
    assert dup_email.status_code == 409

    dup_nick = client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@example.com",
            "password": "StrongPassword123",
            "nickname": "행운다람쥐",
        },
    )
    assert dup_nick.status_code == 409

    taken = client.get("/api/v1/auth/check-nickname", params={"nickname": "행운다람쥐"})
    assert taken.status_code == 200
    assert taken.json()["available"] is False

    # Wrong password -> 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Valid login
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "StrongPassword123"},
    )
    assert login.status_code == 200
    cookie2 = login.cookies.get(auth_settings.refresh_cookie_name)
    assert cookie2 is not None

    # Profile GET & PATCH
    assert client.get("/api/v1/users/me").status_code == 401
    assert (
        client.get("/api/v1/users/me", headers={"Authorization": "Bearer invalid"}).status_code
        == 401
    )
    bad_user_tok = create_access_token(
        user_id=99999,
        secret=auth_settings.jwt_secret,
        ttl_seconds=60,
    )
    assert (
        client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {bad_user_tok}"},
        ).status_code
        == 401
    )
    assert decode_access_token("not-a-jwt", secret=auth_settings.jwt_secret) is None

    hdr = {"Authorization": f"Bearer {token1}"}
    me = client.get("/api/v1/users/me", headers=hdr)
    assert me.status_code == 200
    assert me.json()["nickname"] == "행운다람쥐"

    same = client.patch("/api/v1/users/me", headers=hdr, json={"nickname": "행운다람쥐"})
    assert same.status_code == 200

    renamed = client.patch("/api/v1/users/me", headers=hdr, json={"nickname": "새닉네임"})
    assert renamed.status_code == 200
    assert renamed.json()["nickname"] == "새닉네임"

    # Register second user to test nickname collision on PATCH
    reg2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "second@example.com",
            "password": "StrongPassword123",
            "nickname": "두번째유저",
        },
    )
    assert reg2.status_code == 201
    assert (
        client.patch(
            "/api/v1/users/me",
            headers=hdr,
            json={"nickname": "두번째유저"},
        ).status_code
        == 409
    )

    # Rotate refresh cookie2 -> cookie3
    client.cookies.set(auth_settings.refresh_cookie_name, cookie2, path="/api/v1/auth")
    ref = client.post("/api/v1/auth/refresh")
    assert ref.status_code == 200
    cookie3 = ref.cookies.get(auth_settings.refresh_cookie_name)
    assert cookie3 is not None
    assert cookie3 != cookie2

    # Replay revoked cookie2 -> 401 and revokes entire family including cookie3
    client.cookies.set(auth_settings.refresh_cookie_name, cookie2, path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh").status_code == 401

    client.cookies.set(auth_settings.refresh_cookie_name, cookie3, path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh").status_code == 401

    # Missing & unknown refresh token
    client.cookies.clear()
    assert client.post("/api/v1/auth/refresh").status_code == 401
    client.cookies.set(auth_settings.refresh_cookie_name, "nonexistent", path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh").status_code == 401

    # Expired refresh token
    engine = create_engine(auth_settings.test_database_url)
    try:
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE refresh_tokens SET expires_at = :past WHERE token_hash = :th"),
                {
                    "past": datetime.now(UTC) - timedelta(days=1),
                    "th": hash_refresh_token(cookie1),
                },
            )
    finally:
        engine.dispose()
    client.cookies.set(auth_settings.refresh_cookie_name, cookie1, path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh").status_code == 401

    # Logout with empty and valid cookie
    client.cookies.clear()
    assert client.post("/api/v1/auth/logout").status_code == 204
    client.cookies.set(auth_settings.refresh_cookie_name, cookie1, path="/api/v1/auth")
    assert client.post("/api/v1/auth/logout").status_code == 204

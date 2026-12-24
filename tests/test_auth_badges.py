"""Unit tests for Argon2id/JWT security, OAuth2 helpers, and badge profiles."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest

from lotto.api.config import ApiSettings
from lotto.auth import (
    OAuthConfigError,
    OAuthExchangeError,
    TokenError,
    build_authorize_url,
    create_access_token,
    create_oauth_state,
    decode_access_token,
    exchange_oauth_code,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    needs_rehash,
    verify_oauth_state,
    verify_password,
)
from lotto.badges import compute_badge_profile


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("super-secret-password")
    assert hashed != "super-secret-password"
    assert verify_password(hashed, "super-secret-password") is True
    assert verify_password(hashed, "wrong-password") is False
    assert verify_password("not-a-valid-hash", "anything") is False
    assert needs_rehash(hashed) is False
    assert needs_rehash("not-a-valid-hash") is True


def test_access_token_roundtrip_and_errors() -> None:
    secret = "test-jwt-secret-key-at-least-32-bytes-long"
    token = create_access_token(42, secret=secret, ttl_seconds=60)
    assert decode_access_token(token, secret=secret) == 42

    with pytest.raises(TokenError, match="Invalid or expired"):
        decode_access_token(token, secret="different-secret-key-at-least-32-bytes")

    expired = create_access_token(42, secret=secret, ttl_seconds=-10)
    with pytest.raises(TokenError, match="Invalid or expired"):
        decode_access_token(expired, secret=secret)

    wrong_type = jwt.encode(
        {
            "sub": "42",
            "typ": "other",
            "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    with pytest.raises(TokenError, match="Unexpected token type"):
        decode_access_token(wrong_type, secret=secret)

    bad_sub = jwt.encode(
        {
            "sub": "not-a-number",
            "typ": "access",
            "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    with pytest.raises(TokenError, match="subject is invalid"):
        decode_access_token(bad_sub, secret=secret)


def test_refresh_token_and_oauth_state() -> None:
    raw, digest = generate_refresh_token()
    assert raw != digest
    assert hash_refresh_token(raw) == digest
    assert len(digest) == 64

    secret = "state-secret-key-at-least-32-bytes-long!!"
    state = create_oauth_state("kakao", secret=secret)
    assert verify_oauth_state(state, expected_provider="kakao", secret=secret) is None

    linked_state = create_oauth_state("google", secret=secret, link_user_id=77)
    assert verify_oauth_state(linked_state, expected_provider="google", secret=secret) == 77

    with pytest.raises(TokenError, match="provider mismatch"):
        verify_oauth_state(state, expected_provider="google", secret=secret)

    with pytest.raises(TokenError, match="Invalid or expired"):
        verify_oauth_state("bad-token", expected_provider="kakao", secret=secret)

    wrong_type = jwt.encode(
        {
            "typ": "access",
            "prv": "kakao",
            "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    with pytest.raises(TokenError, match="state type"):
        verify_oauth_state(wrong_type, expected_provider="kakao", secret=secret)

    bad_lnk = jwt.encode(
        {
            "typ": "oauth_state",
            "prv": "kakao",
            "lnk": "abc",
            "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    with pytest.raises(TokenError, match="link subject"):
        verify_oauth_state(bad_lnk, expected_provider="kakao", secret=secret)


def test_oauth_authorize_url_and_missing_config() -> None:
    empty_cfg = ApiSettings()
    with pytest.raises(OAuthConfigError):
        build_authorize_url("kakao", empty_cfg, "st")
    with pytest.raises(OAuthConfigError):
        build_authorize_url("google", empty_cfg, "st")

    cfg = ApiSettings(
        kakao_client_id="kakao-id",
        kakao_redirect_uri="https://guna.kr/cb/kakao",
        google_client_id="google-id",
        google_redirect_uri="https://guna.kr/cb/google",
    )
    k_url = urlparse(build_authorize_url("kakao", cfg, "state-1"))
    assert k_url.hostname == "kauth.kakao.com"
    assert parse_qs(k_url.query)["client_id"] == ["kakao-id"]
    assert parse_qs(k_url.query)["state"] == ["state-1"]

    g_url = urlparse(build_authorize_url("google", cfg, "state-2"))
    assert g_url.hostname == "accounts.google.com"
    assert parse_qs(g_url.query)["client_id"] == ["google-id"]
    assert parse_qs(g_url.query)["scope"] == ["openid email profile"]


def test_oauth_exchange_kakao_and_google_and_errors() -> None:
    cfg = ApiSettings(
        kakao_client_id="k-id",
        kakao_client_secret="k-sec",
        kakao_redirect_uri="https://guna.kr/cb/kakao",
        google_client_id="g-id",
        google_client_secret="g-sec",
        google_redirect_uri="https://guna.kr/cb/google",
    )

    def kakao_handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "kauth.kakao.com":
            return httpx.Response(200, json={"access_token": "k-tok"})
        return httpx.Response(
            200,
            json={
                "id": 987654,
                "kakao_account": {
                    "email": "Kim@Example.com",
                    "profile": {
                        "nickname": "카카오구나",
                        "profile_image_url": "https://img.example/k.png",
                    },
                },
            },
        )

    def google_handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "g-tok"})
        return httpx.Response(
            200,
            json={
                "sub": "google-sub-1234",
                "email": "User@Gmail.com",
                "name": "구글러",
                "picture": "https://img.example/g.png",
            },
        )

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(kakao_handler)) as client:
            k_prof = await exchange_oauth_code("kakao", "code-k", cfg, client)
        assert k_prof.provider == "kakao"
        assert k_prof.provider_user_id == "987654"
        assert k_prof.email == "kim@example.com"
        assert k_prof.nickname == "카카오구나"
        assert k_prof.avatar_url == "https://img.example/k.png"

        async with httpx.AsyncClient(transport=httpx.MockTransport(google_handler)) as client:
            g_prof = await exchange_oauth_code("google", "code-g", cfg, client)
        assert g_prof.provider == "google"
        assert g_prof.provider_user_id == "google-sub-1234"
        assert g_prof.email == "user@gmail.com"
        assert g_prof.nickname == "구글러"
        assert g_prof.avatar_url == "https://img.example/g.png"

        # Token endpoint HTTP error
        def err_token(_req: httpx.Request) -> httpx.Response:
            return httpx.Response(400, json={"error": "invalid_grant"})

        async with httpx.AsyncClient(transport=httpx.MockTransport(err_token)) as client:
            with pytest.raises(OAuthExchangeError, match="authorization code"):
                await exchange_oauth_code("kakao", "bad", cfg, client)

        # Missing access_token
        def no_tok(_req: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={})

        async with httpx.AsyncClient(transport=httpx.MockTransport(no_tok)) as client:
            with pytest.raises(OAuthExchangeError, match="missing access_token"):
                await exchange_oauth_code("kakao", "bad", cfg, client)

        # Profile HTTP error
        def err_profile(req: httpx.Request) -> httpx.Response:
            if req.url.host == "kauth.kakao.com":
                return httpx.Response(200, json={"access_token": "tok"})
            return httpx.Response(500)

        async with httpx.AsyncClient(transport=httpx.MockTransport(err_profile)) as client:
            with pytest.raises(OAuthExchangeError, match="user profile"):
                await exchange_oauth_code("kakao", "ok", cfg, client)

        # Profile invalid JSON type (list)
        def list_profile(req: httpx.Request) -> httpx.Response:
            if req.url.host == "kauth.kakao.com":
                return httpx.Response(200, json={"access_token": "tok"})
            return httpx.Response(
                200,
                content=json.dumps([]),
                headers={"content-type": "application/json"},
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(list_profile)) as client:
            with pytest.raises(OAuthExchangeError, match="invalid"):
                await exchange_oauth_code("kakao", "ok", cfg, client)

        # Kakao missing id
        def kakao_no_id(req: httpx.Request) -> httpx.Response:
            if req.url.host == "kauth.kakao.com":
                return httpx.Response(200, json={"access_token": "tok"})
            return httpx.Response(200, json={"kakao_account": {}})

        async with httpx.AsyncClient(transport=httpx.MockTransport(kakao_no_id)) as client:
            with pytest.raises(OAuthExchangeError, match="missing id"):
                await exchange_oauth_code("kakao", "ok", cfg, client)

        # Google missing sub
        def google_no_sub(req: httpx.Request) -> httpx.Response:
            if req.url.host == "oauth2.googleapis.com":
                return httpx.Response(200, json={"access_token": "tok"})
            return httpx.Response(200, json={"email": "a@b.com"})

        async with httpx.AsyncClient(transport=httpx.MockTransport(google_no_sub)) as client:
            with pytest.raises(OAuthExchangeError, match="missing sub"):
                await exchange_oauth_code("google", "ok", cfg, client)

        # Fallback nickname when empty
        def kakao_minimal(req: httpx.Request) -> httpx.Response:
            if req.url.host == "kauth.kakao.com":
                return httpx.Response(200, json={"access_token": "tok"})
            return httpx.Response(
                200,
                json={"id": 123456, "kakao_account": {"profile": {"nickname": "  "}}},
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(kakao_minimal)) as client:
            minimal = await exchange_oauth_code("kakao", "ok", cfg, client)
        assert minimal.nickname == "구나유저3456"
        assert minimal.email is None

    asyncio.run(run())


def test_badge_profile_roadmap_examples_and_tiers() -> None:
    empty = compute_badge_profile({})
    assert empty.best_rank is None
    assert empty.frame_code == "none"
    assert empty.compact_rank_tag is None
    assert empty.compact_total_tag is None
    assert empty.current_title_label == "도전자"
    assert empty.next_title_label == "첫 손맛"
    assert empty.wins_to_next_title == 1
    assert empty.progress_pct == 0.0

    # Roadmap §3-3 example: 4th x 2 + 5th x 4
    example = compute_badge_profile({4: 2, 5: 4}, total_verified_net_prize_krw=120_000)
    assert example.best_rank == 4
    assert example.best_rank_wins == 2
    assert example.frame_code == "sapphire_blue"
    assert example.frame_label == "사파이어 블루 링"
    assert example.representative_badge == "4등"
    assert example.compact_rank_tag == "4등·2"
    assert example.compact_total_tag == "총 6회"
    assert example.total_verified_wins == 6
    assert example.current_title_label == "감 잡았구나"
    assert example.next_title_label == "단골 당첨러"
    assert example.wins_to_next_title == 4
    assert example.progress_pct == round((3 / 7) * 100.0, 1)

    first = compute_badge_profile({1: 1})
    assert first.frame_code == "prism_diamond"
    assert first.representative_badge == "👑 1등 전설"
    assert first.compact_rank_tag == "👑 1등·1"
    assert first.current_title_label == "첫 손맛"

    legend = compute_badge_profile({2: 10, 3: 20, 5: 75})
    assert legend.frame_code == "violet_platinum"
    assert legend.total_verified_wins == 105
    assert legend.current_title_label == "전설의 손"
    assert legend.next_title_label is None
    assert legend.wins_to_next_title == 0
    assert legend.progress_pct == 100.0

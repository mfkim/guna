"""Kakao and Google OAuth2 authorization URL builders and token exchangers."""

from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlencode

import httpx

from lotto.api.config import ApiSettings

type OAuthProvider = Literal["kakao", "google"]

KAKAO_AUTHORIZE_URL = "https://kauth.kakao.com/oauth/authorize"
KAKAO_TOKEN_URL = "https://kauth.kakao.com/oauth/token"  # noqa: S105
KAKAO_USERINFO_URL = "https://kapi.kakao.com/v2/user/me"

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


class OAuthConfigError(ValueError):
    """Raised when OAuth2 client credentials or redirect URI are not configured."""


class OAuthExchangeError(RuntimeError):
    """Raised when exchanging an authorization code or fetching profile info fails."""


@dataclass(frozen=True, slots=True)
class OAuthProfile:
    """Normalized identity profile returned by Kakao or Google."""

    provider: OAuthProvider
    provider_user_id: str
    email: str | None
    nickname: str
    avatar_url: str | None


def _require_provider_config(
    provider: OAuthProvider,
    settings: ApiSettings,
) -> tuple[str, str | None, str]:
    if provider == "kakao":
        client_id = settings.kakao_client_id
        client_secret = settings.kakao_client_secret
        redirect_uri = settings.kakao_redirect_uri
    else:
        client_id = settings.google_client_id
        client_secret = settings.google_client_secret
        redirect_uri = settings.google_redirect_uri

    if not client_id or not redirect_uri:
        msg = f"{provider} OAuth2 is not configured on this server."
        raise OAuthConfigError(msg)
    return client_id, client_secret, redirect_uri


def build_authorize_url(
    provider: OAuthProvider,
    settings: ApiSettings,
    state: str,
) -> str:
    """Build the provider OAuth2 authorization redirect URL."""
    client_id, _secret, redirect_uri = _require_provider_config(provider, settings)
    if provider == "kakao":
        params = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "state": state,
        }
        return f"{KAKAO_AUTHORIZE_URL}?{urlencode(params)}"

    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": "openid email profile",
        "state": state,
        "access_type": "offline",
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTHORIZE_URL}?{urlencode(params)}"


def _clean_optional_str(value: object) -> str | None:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return None


async def exchange_oauth_code(
    provider: OAuthProvider,
    code: str,
    settings: ApiSettings,
    client: httpx.AsyncClient,
) -> OAuthProfile:
    """Exchange an authorization code for a normalized ``OAuthProfile``."""
    client_id, client_secret, redirect_uri = _require_provider_config(provider, settings)
    token_data: dict[str, str] = {
        "grant_type": "authorization_code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "code": code,
    }
    if client_secret:
        token_data["client_secret"] = client_secret

    token_url = KAKAO_TOKEN_URL if provider == "kakao" else GOOGLE_TOKEN_URL
    userinfo_url = KAKAO_USERINFO_URL if provider == "kakao" else GOOGLE_USERINFO_URL

    try:
        token_resp = await client.post(token_url, data=token_data)
        token_resp.raise_for_status()
        token_json = token_resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        msg = f"Failed to exchange {provider} authorization code."
        raise OAuthExchangeError(msg) from exc

    access_token = token_json.get("access_token") if isinstance(token_json, dict) else None
    if not isinstance(access_token, str) or not access_token:
        msg = f"{provider} token response is missing access_token."
        raise OAuthExchangeError(msg)

    try:
        profile_resp = await client.get(
            userinfo_url,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        profile_resp.raise_for_status()
        raw_profile = profile_resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        msg = f"Failed to fetch {provider} user profile."
        raise OAuthExchangeError(msg) from exc

    if not isinstance(raw_profile, dict):
        msg = f"{provider} user profile response is invalid."
        raise OAuthExchangeError(msg)

    if provider == "kakao":
        raw_id = raw_profile.get("id")
        if raw_id is None:
            msg = "kakao user profile is missing id."
            raise OAuthExchangeError(msg)
        account = raw_profile.get("kakao_account")
        account_dict = account if isinstance(account, dict) else {}
        profile_obj = account_dict.get("profile")
        profile_dict = profile_obj if isinstance(profile_obj, dict) else {}
        email = _clean_optional_str(account_dict.get("email"))
        if email is not None:
            email = email.lower()
        nickname = (
            _clean_optional_str(profile_dict.get("nickname")) or f"구나유저{str(raw_id)[-4:]}"
        )
        avatar_url = _clean_optional_str(profile_dict.get("profile_image_url"))
        return OAuthProfile(
            provider="kakao",
            provider_user_id=str(raw_id),
            email=email,
            nickname=nickname,
            avatar_url=avatar_url,
        )

    sub = _clean_optional_str(raw_profile.get("sub"))
    if sub is None:
        msg = "google user profile is missing sub."
        raise OAuthExchangeError(msg)
    email = _clean_optional_str(raw_profile.get("email"))
    if email is not None:
        email = email.lower()
    nickname = _clean_optional_str(raw_profile.get("name")) or f"구나유저{sub[-4:]}"
    avatar_url = _clean_optional_str(raw_profile.get("picture"))
    return OAuthProfile(
        provider="google",
        provider_user_id=sub,
        email=email,
        nickname=nickname,
        avatar_url=avatar_url,
    )

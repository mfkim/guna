"""Authentication and OAuth2 domain utilities."""

from lotto.auth.oauth import (
    OAuthConfigError,
    OAuthExchangeError,
    OAuthProfile,
    OAuthProvider,
    build_authorize_url,
    exchange_oauth_code,
)
from lotto.auth.security import (
    TokenError,
    create_access_token,
    create_oauth_state,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    needs_rehash,
    verify_oauth_state,
    verify_password,
)

__all__ = [
    "OAuthConfigError",
    "OAuthExchangeError",
    "OAuthProfile",
    "OAuthProvider",
    "TokenError",
    "build_authorize_url",
    "create_access_token",
    "create_oauth_state",
    "decode_access_token",
    "exchange_oauth_code",
    "generate_refresh_token",
    "hash_password",
    "hash_refresh_token",
    "needs_rehash",
    "verify_oauth_state",
    "verify_password",
]

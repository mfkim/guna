"""Argon2id password hashing, JWT access tokens, refresh tokens, and OAuth state."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_HASHER = PasswordHasher()


class TokenError(ValueError):
    """Raised when a JWT access token or OAuth state token is invalid or expired."""


def hash_password(plain: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _HASHER.hash(plain)


def verify_password(password_hash: str, plain: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _HASHER.verify(password_hash, plain)
    except VerifyMismatchError, InvalidHashError:
        return False


def needs_rehash(password_hash: str) -> bool:
    """Return True if the stored Argon2id hash uses outdated parameters."""
    try:
        return _HASHER.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def create_access_token(
    user_id: int,
    *,
    secret: str,
    algorithm: str = "HS256",
    ttl_seconds: int = 900,
) -> str:
    """Mint a signed short-lived JWT access token for ``user_id``."""
    now = datetime.now(UTC)
    payload: dict[str, object] = {
        "sub": str(user_id),
        "typ": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=algorithm)


def decode_access_token(
    token: str,
    *,
    secret: str,
    algorithm: str = "HS256",
) -> int:
    """Decode and validate a JWT access token, returning the numeric user ID."""
    try:
        payload = jwt.decode(token, secret, algorithms=[algorithm])
    except jwt.PyJWTError as exc:
        msg = "Invalid or expired access token."
        raise TokenError(msg) from exc

    if payload.get("typ") != "access":
        msg = "Unexpected token type."
        raise TokenError(msg)

    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub.isdigit():
        msg = "Token subject is invalid."
        raise TokenError(msg)
    return int(sub)


def hash_refresh_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest used to store/lookup a refresh token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_refresh_token() -> tuple[str, str]:
    """Generate a cryptographically random ``(raw_token, token_hash)`` pair."""
    raw = secrets.token_urlsafe(48)
    return raw, hash_refresh_token(raw)


def create_oauth_state(
    provider: str,
    *,
    secret: str,
    algorithm: str = "HS256",
    ttl_seconds: int = 600,
    link_user_id: int | None = None,
) -> str:
    """Create a signed CSRF-safe state JWT for an OAuth2 authorization flow."""
    now = datetime.now(UTC)
    payload: dict[str, object] = {
        "typ": "oauth_state",
        "prv": provider,
        "nonce": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
    }
    if link_user_id is not None:
        payload["lnk"] = str(link_user_id)
    return jwt.encode(payload, secret, algorithm=algorithm)


def verify_oauth_state(
    state: str,
    *,
    expected_provider: str,
    secret: str,
    algorithm: str = "HS256",
) -> int | None:
    """Verify an OAuth2 state token; return ``link_user_id`` if linking an account."""
    try:
        payload = jwt.decode(state, secret, algorithms=[algorithm])
    except jwt.PyJWTError as exc:
        msg = "Invalid or expired OAuth state."
        raise TokenError(msg) from exc

    if payload.get("typ") != "oauth_state":
        msg = "Invalid OAuth state type."
        raise TokenError(msg)
    if payload.get("prv") != expected_provider:
        msg = "OAuth state provider mismatch."
        raise TokenError(msg)

    link_raw = payload.get("lnk")
    if link_raw is None:
        return None
    if not isinstance(link_raw, str) or not link_raw.isdigit():
        msg = "OAuth state link subject is invalid."
        raise TokenError(msg)
    return int(link_raw)

"""Runtime configuration for the FastAPI service."""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiSettings(BaseSettings):
    """Environment-driven settings for the Lotto 6/45 API."""

    model_config = SettingsConfigDict(env_prefix="LOTTO_API_", extra="ignore")

    title: str = "Korean Lotto 6/45 Analytics API"
    version: str = "0.1.0"
    database_url: str | None = None
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://127.0.0.1:15173", "http://localhost:15173"]
    )

    jwt_secret: str = "dev-only-insecure-secret-change-in-prod-guna-2026"  # noqa: S105
    jwt_algorithm: str = "HS256"
    access_token_ttl_seconds: int = 900
    refresh_token_ttl_days: int = 30
    refresh_cookie_name: str = "guna_refresh_token"
    refresh_cookie_secure: bool = False
    refresh_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    refresh_cookie_path: str = "/api/v1/auth"
    oauth_state_ttl_seconds: int = 600

    kakao_client_id: str | None = None
    kakao_client_secret: str | None = None
    kakao_redirect_uri: str | None = None

    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str | None = None

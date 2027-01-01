"""Application settings loaded from GUNA_* environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the slim FastAPI backend."""

    model_config = SettingsConfigDict(
        env_prefix="GUNA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_title: str = "구나 API"
    app_version: str = "2.0.0"
    app_env: str = "development"
    database_url: str = "postgresql+psycopg://guna:guna_dev@127.0.0.1:15432/guna"
    test_database_url: str = "postgresql+psycopg://guna:guna_dev@127.0.0.1:15432/guna_test"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    jwt_secret: str = "dev-only-change-me-at-least-32-bytes-secret"  # noqa: S105
    access_token_ttl_seconds: int = 900
    refresh_token_ttl_days: int = 30
    refresh_cookie_name: str = "guna_refresh"
    refresh_cookie_secure: bool = False
    refresh_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    kakao_client_id: str | None = None
    google_client_id: str | None = None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings."""
    return Settings()

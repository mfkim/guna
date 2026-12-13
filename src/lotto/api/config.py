"""Runtime configuration for the FastAPI service."""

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

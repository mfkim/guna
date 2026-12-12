"""Database URL normalization and SQLAlchemy engine construction."""

import os

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

DEFAULT_DATABASE_URL = "postgresql://lotto:lotto_dev@db:5432/lotto"


def normalize_database_url(url: str) -> str:
    """Convert standard ``postgresql://`` URLs to use the psycopg v3 driver."""
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    return url


def get_database_url(explicit: str | None = None) -> str:
    """Resolve the database URL from an explicit override or ``DATABASE_URL``."""
    raw = explicit if explicit is not None else os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)
    return normalize_database_url(raw)


def build_engine(url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine with connection pre-ping enabled."""
    return create_engine(get_database_url(url), pool_pre_ping=True)

"""Async SQLAlchemy 2 engine and session factory backed by psycopg v3."""

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from lotto.db.engine import get_database_url


def build_async_engine(database_url: str | None = None) -> AsyncEngine:
    """Create an async SQLAlchemy engine using the psycopg v3 async driver."""
    return create_async_engine(get_database_url(database_url), pool_pre_ping=True)


def build_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Build an async session factory with expire_on_commit disabled."""
    return async_sessionmaker(engine, expire_on_commit=False)

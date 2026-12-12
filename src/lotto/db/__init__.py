"""PostgreSQL database layer (SQLAlchemy 2 + Alembic)."""

from lotto.db.engine import (
    DEFAULT_DATABASE_URL,
    build_engine,
    get_database_url,
    normalize_database_url,
)
from lotto.db.loader import (
    DatabaseConflictError,
    LoadReport,
    PrizeLoadReport,
    RetailerLoadReport,
    load_draws,
    load_prizes,
    load_retailers,
    read_draws,
    read_loaded_retailer_rounds,
)
from lotto.db.models import Base, DrawRow, RetailerRow, WinningRetailerRow

__all__ = [
    "DEFAULT_DATABASE_URL",
    "Base",
    "DatabaseConflictError",
    "DrawRow",
    "LoadReport",
    "PrizeLoadReport",
    "RetailerLoadReport",
    "RetailerRow",
    "WinningRetailerRow",
    "build_engine",
    "get_database_url",
    "load_draws",
    "load_prizes",
    "load_retailers",
    "normalize_database_url",
    "read_draws",
    "read_loaded_retailer_rounds",
]

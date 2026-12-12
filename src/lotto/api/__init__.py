"""FastAPI backend package."""

from lotto.api.app import create_app
from lotto.api.config import ApiSettings

__all__ = ["ApiSettings", "create_app"]

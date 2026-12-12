"""Idempotent loader and reader for the ``draws`` table."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from lotto.db.models import DrawRow
from lotto.models import Draw


class DatabaseConflictError(RuntimeError):
    """Raised when incoming draw data disagrees with an immutable row already in PostgreSQL."""


@dataclass(frozen=True, slots=True)
class LoadReport:
    """Summary returned by :func:`load_draws`."""

    inserted: int
    unchanged: int
    total: int


def load_draws(engine: Engine, draws: Sequence[Draw]) -> LoadReport:
    """Insert missing draws and verify that all existing rounds match exactly."""
    with Session(engine) as session, session.begin():
        existing_rows = session.scalars(select(DrawRow).order_by(DrawRow.round)).all()
        existing = {row.round: row.to_domain() for row in existing_rows}

        to_insert: list[DrawRow] = []
        unchanged = 0
        for draw in draws:
            stored = existing.get(draw.round)
            if stored is not None:
                if stored != draw:
                    msg = f"round {draw.round} mismatch: db={stored} incoming={draw}"
                    raise DatabaseConflictError(msg)
                unchanged += 1
            else:
                to_insert.append(DrawRow.from_domain(draw))

        if to_insert:
            session.add_all(to_insert)

        return LoadReport(
            inserted=len(to_insert),
            unchanged=unchanged,
            total=len(existing) + len(to_insert),
        )


def read_draws(engine: Engine) -> list[Draw]:
    """Read all draws from PostgreSQL ordered by round ascending."""
    with Session(engine) as session:
        rows = session.scalars(select(DrawRow).order_by(DrawRow.round)).all()
        return [row.to_domain() for row in rows]

"""Idempotent loaders and readers for draws, prizes, and winning retailers."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from lotto.db.models import DrawRow, RetailerRow, WinningRetailerRow
from lotto.models import Draw, DrawPrize, Retailer, WinningRetailerEvent


class DatabaseConflictError(RuntimeError):
    """Raised when incoming draw data disagrees with an immutable row already in PostgreSQL."""


@dataclass(frozen=True, slots=True)
class LoadReport:
    """Summary returned by :func:`load_draws`."""

    inserted: int
    unchanged: int
    total: int


@dataclass(frozen=True, slots=True)
class PrizeLoadReport:
    """Summary returned by :func:`load_prizes`."""

    updated: int
    unchanged: int
    missing_rounds: int


@dataclass(frozen=True, slots=True)
class RetailerLoadReport:
    """Summary returned by :func:`load_retailers`."""

    retailers_inserted: int
    retailers_updated: int
    events_inserted: int
    events_updated: int
    events_unchanged: int
    rounds_covered: int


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


def load_prizes(engine: Engine, prizes: Sequence[DrawPrize]) -> PrizeLoadReport:
    """Idempotently enrich existing ``draws`` rows with official prize and sales data."""
    with Session(engine) as session, session.begin():
        existing = {row.round: row for row in session.scalars(select(DrawRow)).all()}
        updated = 0
        unchanged = 0
        missing = 0
        for prize in prizes:
            row = existing.get(prize.round)
            if row is None:
                missing += 1
                continue
            if row.apply_prize(prize):
                updated += 1
            else:
                unchanged += 1
        return PrizeLoadReport(updated=updated, unchanged=unchanged, missing_rounds=missing)


def load_retailers(
    engine: Engine,
    retailers: Sequence[Retailer],
    events: Sequence[WinningRetailerEvent],
) -> RetailerLoadReport:
    """Idempotently upsert retailers and winning retailer events into PostgreSQL."""
    with Session(engine) as session, session.begin():
        event_rounds = {event.round for event in events}
        if event_rounds:
            existing_draw_rounds = set(
                session.scalars(select(DrawRow.round).where(DrawRow.round.in_(event_rounds))).all()
            )
            missing_draws = sorted(event_rounds - existing_draw_rounds)
            if missing_draws:
                msg = f"cannot load retailer events for missing draw rounds: {missing_draws[:10]}"
                raise DatabaseConflictError(msg)

        retailer_ids = {r.retailer_id for r in retailers}
        existing_retailers = (
            {
                row.retailer_id: row
                for row in session.scalars(
                    select(RetailerRow).where(RetailerRow.retailer_id.in_(retailer_ids))
                ).all()
            }
            if retailer_ids
            else {}
        )

        retailers_inserted = 0
        retailers_updated = 0
        for retailer in retailers:
            stored = existing_retailers.get(retailer.retailer_id)
            if stored is None:
                session.add(RetailerRow.from_domain(retailer))
                retailers_inserted += 1
            elif stored.apply_domain(retailer):
                retailers_updated += 1

        session.flush()

        existing_events = (
            {
                (row.round, row.rank, row.retailer_id, row.purchase_type): row
                for row in session.scalars(
                    select(WinningRetailerRow).where(WinningRetailerRow.round.in_(event_rounds))
                ).all()
            }
            if event_rounds
            else {}
        )

        events_inserted = 0
        events_updated = 0
        events_unchanged = 0
        for event in events:
            key = (event.round, event.rank, event.retailer_id, event.purchase_type)
            stored_event = existing_events.get(key)
            if stored_event is None:
                session.add(WinningRetailerRow.from_domain(event))
                events_inserted += 1
            elif stored_event.win_count != event.win_count:
                stored_event.win_count = event.win_count
                events_updated += 1
            else:
                events_unchanged += 1

        return RetailerLoadReport(
            retailers_inserted=retailers_inserted,
            retailers_updated=retailers_updated,
            events_inserted=events_inserted,
            events_updated=events_updated,
            events_unchanged=events_unchanged,
            rounds_covered=len(event_rounds),
        )


def read_loaded_retailer_rounds(engine: Engine) -> set[int]:
    """Return the set of draw rounds that already have winning retailer rows."""
    with Session(engine) as session:
        rows = session.scalars(select(WinningRetailerRow.round).distinct()).all()
        return set(rows)

"""PostgreSQL 19 integration tests for schema, Alembic migrations, loader, and CLI."""

import os
from datetime import date, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from lotto.cli import main
from lotto.db import (
    DatabaseConflictError,
    DrawRow,
    LoadReport,
    build_engine,
    get_database_url,
    load_draws,
    normalize_database_url,
    read_draws,
)
from lotto.db.engine import DEFAULT_DATABASE_URL
from lotto.ingest.store import read_csv
from lotto.models import Draw

SAMPLE_DRAWS = [
    Draw(round=1, drawn_on=date(2002, 12, 7), numbers=(10, 23, 29, 33, 37, 40), bonus=16),
    Draw(round=2, drawn_on=date(2002, 12, 14), numbers=(9, 13, 21, 25, 32, 42), bonus=2),
]


def _alembic_config(database_url: str) -> Config:
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", database_url)
    return cfg


@pytest.fixture(scope="session")
def test_db_url() -> str:
    """Ensure an isolated ``*_test`` database exists and is migrated to head."""
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        target_url = normalize_database_url(explicit)
    else:
        parsed = make_url(get_database_url())
        base_db = parsed.database or "lotto"
        test_db = f"{base_db}_test"
        admin_engine = build_engine(parsed.render_as_string(hide_password=False))
        try:
            with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
                exists = conn.execute(
                    text("SELECT 1 FROM pg_database WHERE datname = :name"),
                    {"name": test_db},
                ).scalar()
                if not exists:
                    conn.execute(text(f'CREATE DATABASE "{test_db}"'))
        finally:
            admin_engine.dispose()
        target_url = parsed.set(database=test_db).render_as_string(hide_password=False)

    command.upgrade(_alembic_config(target_url), "head")
    return target_url


@pytest.fixture
def db_engine(test_db_url: str):
    """Yield a clean SQLAlchemy engine against the isolated test database."""
    engine = build_engine(test_db_url)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE draws CASCADE"))
    try:
        yield engine
    finally:
        engine.dispose()


def test_normalize_and_get_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    assert (
        normalize_database_url("postgresql://u:p@h:5432/db") == "postgresql+psycopg://u:p@h:5432/db"
    )
    assert (
        normalize_database_url("postgres://u:p@h:5432/db") == "postgresql+psycopg://u:p@h:5432/db"
    )
    assert (
        normalize_database_url("postgresql+psycopg://u:p@h:5432/db")
        == "postgresql+psycopg://u:p@h:5432/db"
    )

    monkeypatch.setenv("DATABASE_URL", "postgresql://env:pw@db:5432/lotto")
    assert get_database_url() == "postgresql+psycopg://env:pw@db:5432/lotto"
    assert get_database_url("postgres://x:y@db:5432/z") == "postgresql+psycopg://x:y@db:5432/z"

    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert get_database_url() == normalize_database_url(DEFAULT_DATABASE_URL)


def test_alembic_downgrade_and_upgrade_roundtrip(test_db_url: str) -> None:
    cfg = _alembic_config(test_db_url)
    command.downgrade(cfg, "base")

    engine = build_engine(test_db_url)
    try:
        assert not inspect(engine).has_table("draws")
    finally:
        engine.dispose()

    command.upgrade(cfg, "head")

    engine = build_engine(test_db_url)
    try:
        assert inspect(engine).has_table("draws")
    finally:
        engine.dispose()


def test_draw_row_roundtrip() -> None:
    draw = SAMPLE_DRAWS[0]
    row = DrawRow.from_domain(draw)
    assert row.to_domain() == draw


def test_load_draws_idempotent_incremental_and_empty(db_engine) -> None:
    assert load_draws(db_engine, []) == LoadReport(inserted=0, unchanged=0, total=0)
    assert read_draws(db_engine) == []

    first = load_draws(db_engine, [SAMPLE_DRAWS[0]])
    assert first == LoadReport(inserted=1, unchanged=0, total=1)

    repeat = load_draws(db_engine, [SAMPLE_DRAWS[0]])
    assert repeat == LoadReport(inserted=0, unchanged=1, total=1)

    second = load_draws(db_engine, SAMPLE_DRAWS)
    assert second == LoadReport(inserted=1, unchanged=1, total=2)
    assert read_draws(db_engine) == SAMPLE_DRAWS


def test_load_draws_rejects_conflicting_history(db_engine) -> None:
    load_draws(db_engine, [SAMPLE_DRAWS[0]])
    tampered = Draw(
        round=1,
        drawn_on=date(2002, 12, 7),
        numbers=(1, 2, 3, 4, 5, 6),
        bonus=7,
    )
    with pytest.raises(DatabaseConflictError, match="round 1 mismatch"):
        load_draws(db_engine, [tampered])
    assert read_draws(db_engine) == [SAMPLE_DRAWS[0]]


@pytest.mark.parametrize(
    ("label", "values"),
    [
        ("round_positive", "(0, '2002-12-07', 1, 2, 3, 4, 5, 6, 7)"),
        ("n1_min", "(1, '2002-12-07', 0, 2, 3, 4, 5, 6, 7)"),
        ("n6_max", "(1, '2002-12-07', 1, 2, 3, 4, 5, 46, 7)"),
        ("strict_ascending", "(1, '2002-12-07', 1, 3, 2, 4, 5, 6, 7)"),
        ("bonus_range", "(1, '2002-12-07', 1, 2, 3, 4, 5, 6, 46)"),
        ("bonus_distinct", "(1, '2002-12-07', 1, 2, 3, 4, 5, 6, 6)"),
        ("drawn_on_saturday", "(1, '2002-12-08', 1, 2, 3, 4, 5, 6, 7)"),
    ],
)
def test_postgres_check_constraints(db_engine, label: str, values: str) -> None:
    sql = f"INSERT INTO draws (round, drawn_on, n1, n2, n3, n4, n5, n6, bonus) VALUES {values}"
    with pytest.raises(IntegrityError), db_engine.begin() as conn:
        conn.execute(text(sql))


def test_postgres_unique_drawn_on_constraint(db_engine) -> None:
    load_draws(db_engine, [SAMPLE_DRAWS[0]])
    sql = (
        "INSERT INTO draws (round, drawn_on, n1, n2, n3, n4, n5, n6, bonus) "
        "VALUES (2, '2002-12-07', 1, 2, 3, 4, 5, 6, 7)"
    )
    with pytest.raises(IntegrityError), db_engine.begin() as conn:
        conn.execute(text(sql))


def test_cli_db_load_and_verify_full_dataset(
    db_engine, test_db_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    draws = read_csv(Path("data/processed/draws.csv"))
    total = len(draws)
    last_round = draws[-1].round

    assert main(["db", "load", "--database-url", test_db_url]) == 0
    assert f"inserted={total}, unchanged=0, total={total}" in capsys.readouterr().out

    assert main(["db", "load", "--database-url", test_db_url]) == 0
    assert f"inserted=0, unchanged={total}, total={total}" in capsys.readouterr().out

    assert main(["db", "verify", "--database-url", test_db_url]) == 0
    assert f"OK (db): {total} rounds (1..{last_round})" in capsys.readouterr().out


def test_cli_db_load_validation_failure(
    db_engine, test_db_url: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lines = Path("data/processed/draws.csv").read_text(encoding="utf-8").splitlines()
    bad_dir = tmp_path / "processed"
    bad_dir.mkdir(parents=True)
    # Header + round 1 + round 3 (missing round 2)
    (bad_dir / "draws.csv").write_text("\n".join([lines[0], lines[1], lines[3]]) + "\n")

    assert main(["db", "load", "--data-dir", str(tmp_path), "--database-url", test_db_url]) == 1
    assert "db load aborted" in capsys.readouterr().err
    assert read_draws(db_engine) == []


def test_cli_db_load_conflict_failure(
    db_engine, test_db_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    tampered = Draw(
        round=1,
        drawn_on=date(2002, 12, 7),
        numbers=(1, 2, 3, 4, 5, 6),
        bonus=7,
    )
    load_draws(db_engine, [tampered])

    assert main(["db", "load", "--database-url", test_db_url]) == 1
    assert "db load failed" in capsys.readouterr().err


def test_cli_db_verify_failure_on_empty_db(
    db_engine, test_db_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["db", "verify", "--database-url", test_db_url]) == 1
    assert "db verify failed" in capsys.readouterr().err


def test_cli_analyze_db_empty_and_rejected(
    db_engine, test_db_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["analyze", "--source", "db", "--database-url", test_db_url]) == 1
    assert "no draws available" in capsys.readouterr().err

    biased = [
        Draw(
            round=r,
            drawn_on=date(2002, 12, 7) + __import__("datetime").timedelta(days=7 * (r - 1)),
            numbers=(1, 2, 3, 4, 5, 6),
            bonus=7,
        )
        for r in range(1, 21)
    ]
    load_draws(db_engine, biased)

    assert main(["analyze", "--source", "db", "--database-url", test_db_url]) == 0
    out = capsys.readouterr().out
    assert "=== Lotto 6/45 Analysis (db: rounds 1..20) ===" in out
    assert "[REJECT]" in out


def test_cli_backtest_db_empty_and_significant_diff(
    db_engine, test_db_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["backtest", "--source", "db", "--database-url", test_db_url]) == 1
    assert "no draws available" in capsys.readouterr().err

    biased = [
        Draw(
            round=r,
            drawn_on=date(2002, 12, 7) + timedelta(days=7 * (r - 1)),
            numbers=(1, 2, 3, 4, 5, 6),
            bonus=7,
        )
        for r in range(1, 31)
    ]
    load_draws(db_engine, biased)

    assert (
        main(
            [
                "backtest",
                "--source",
                "db",
                "--database-url",
                test_db_url,
                "--warmup",
                "5",
                "--games",
                "3",
                "--permutations",
                "200",
                "--seed",
                "7",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "=== Walk-Forward Backtest (db: rounds 6..30, n=25) ===" in out
    assert "[DIFF]" in out

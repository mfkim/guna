"""Command line interface: ``lotto ingest | verify | score | db``."""

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from lotto.db.engine import build_engine
from lotto.db.loader import DatabaseConflictError, load_draws, read_draws
from lotto.ingest.pipeline import DRAWS_CSV, run_ingest
from lotto.ingest.sources import IngestError, build_client
from lotto.ingest.store import read_csv
from lotto.scoring import rank
from lotto.validate import check_history

KST = ZoneInfo("Asia/Seoul")


def _cmd_ingest(args: argparse.Namespace) -> int:
    sources = ("official", "mirror") if args.source == "auto" else (args.source,)
    now = datetime.now(UTC)
    try:
        with build_client() as client:
            report = run_ingest(
                client,
                data_dir=args.data_dir,
                today=now.astimezone(KST).date(),
                now=now,
                sources=sources,
            )
    except IngestError as exc:
        print(f"ingest failed: {exc}", file=sys.stderr)
        return 1
    if report.new_rounds:
        print(
            f"[{report.source}] added rounds {report.new_rounds[0]}..{report.new_rounds[-1]} "
            f"(total {report.total_rounds}) -> {report.csv_path}"
        )
    else:
        print(f"[{report.source}] already up to date (total {report.total_rounds})")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    draws = read_csv(args.data_dir / DRAWS_CSV)
    issues = check_history(draws, today=datetime.now(KST).date())
    if issues:
        print(f"verify failed ({len(issues)} issues):", file=sys.stderr)
        for issue in issues[:20]:
            print(f"  - {issue}", file=sys.stderr)
        return 1
    print(f"OK: {len(draws)} rounds (1..{draws[-1].round})")
    return 0


def _cmd_score(args: argparse.Namespace) -> int:
    prediction = json.loads(args.prediction.read_text(encoding="utf-8"))
    draws = {d.round: d for d in read_csv(args.data_dir / DRAWS_CSV)}
    draw = draws.get(prediction["round"])
    if draw is None:
        print(
            f"round {prediction['round']} not ingested yet - run `lotto ingest` first",
            file=sys.stderr,
        )
        return 1
    print(f"round {draw.round}: {list(draw.numbers)} + {draw.bonus}")
    for index, game in enumerate(prediction["games"]):
        matches = len(set(game) & set(draw.numbers))
        result = rank(game, draw)
        label = f"{result}등" if result else "낙첨"
        print(f"  game {chr(ord('A') + index)}: {game} -> {matches} match, {label}")
    return 0


def _cmd_db_load(args: argparse.Namespace) -> int:
    draws = read_csv(args.data_dir / DRAWS_CSV)
    issues = check_history(draws, today=datetime.now(KST).date())
    if issues:
        print(f"db load aborted ({len(issues)} validation issues):", file=sys.stderr)
        for issue in issues[:20]:
            print(f"  - {issue}", file=sys.stderr)
        return 1
    engine = build_engine(args.database_url)
    try:
        report = load_draws(engine, draws)
    except DatabaseConflictError as exc:
        print(f"db load failed: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    print(f"loaded: inserted={report.inserted}, unchanged={report.unchanged}, total={report.total}")
    return 0


def _cmd_db_verify(args: argparse.Namespace) -> int:
    engine = build_engine(args.database_url)
    try:
        draws = read_draws(engine)
    finally:
        engine.dispose()
    issues = check_history(draws, today=datetime.now(KST).date())
    if issues:
        print(f"db verify failed ({len(issues)} issues):", file=sys.stderr)
        for issue in issues[:20]:
            print(f"  - {issue}", file=sys.stderr)
        return 1
    print(f"OK (db): {len(draws)} rounds (1..{draws[-1].round})")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lotto", description="Lotto 6/45 toolkit")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="fetch, validate and store draw history")
    ingest.add_argument("--data-dir", type=Path, default=Path("data"))
    ingest.add_argument("--source", choices=["auto", "official", "mirror"], default="auto")
    ingest.set_defaults(handler=_cmd_ingest)

    verify = sub.add_parser("verify", help="validate the stored CSV")
    verify.add_argument("--data-dir", type=Path, default=Path("data"))
    verify.set_defaults(handler=_cmd_verify)

    score = sub.add_parser("score", help="score a predictions/*.json file")
    score.add_argument("prediction", type=Path)
    score.add_argument("--data-dir", type=Path, default=Path("data"))
    score.set_defaults(handler=_cmd_score)

    db_parser = sub.add_parser("db", help="load and verify draw history in PostgreSQL")
    db_sub = db_parser.add_subparsers(dest="db_command", required=True)

    db_load = db_sub.add_parser("load", help="load draws.csv into PostgreSQL (idempotent)")
    db_load.add_argument("--data-dir", type=Path, default=Path("data"))
    db_load.add_argument("--database-url", default=None)
    db_load.set_defaults(handler=_cmd_db_load)

    db_verify = db_sub.add_parser("verify", help="validate draws stored in PostgreSQL")
    db_verify.add_argument("--database-url", default=None)
    db_verify.set_defaults(handler=_cmd_db_verify)

    args = parser.parse_args(argv)
    return int(args.handler(args))

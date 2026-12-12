"""Command line interface: ``lotto ingest | verify | score | db | analyze | backtest``."""

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from lotto.backtest import (
    DEFAULT_GAMES_PER_ROUND,
    DEFAULT_PERMUTATIONS,
    DEFAULT_SEED,
    DEFAULT_WARMUP,
    BacktestReport,
    run_backtest,
)
from lotto.db.engine import build_engine
from lotto.db.loader import DatabaseConflictError, load_draws, read_draws
from lotto.features.extract import FeatureSummary, extract_features, summarize_features
from lotto.ingest.pipeline import DRAWS_CSV, run_ingest
from lotto.ingest.sources import IngestError, build_client
from lotto.ingest.store import read_csv
from lotto.models import Draw
from lotto.scoring import rank
from lotto.stats.randomness import DEFAULT_ALPHA, RandomnessReport, run_randomness_tests
from lotto.validate import check_history

KST = ZoneInfo("Asia/Seoul")


def _load_draws_from_source(
    source: str,
    data_dir: Path,
    database_url: str | None,
) -> list[Draw]:
    if source == "db":
        engine = build_engine(database_url)
        try:
            return read_draws(engine)
        finally:
            engine.dispose()
    return read_csv(data_dir / DRAWS_CSV)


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


def _print_analysis_text(
    source: str,
    summary: FeatureSummary,
    report: RandomnessReport,
) -> None:
    print(
        f"=== Lotto 6/45 Analysis "
        f"({source}: rounds {summary.first_round}..{summary.last_round}) ==="
    )
    print(
        f"Sum: mean={summary.sum_mean:.2f} (theory=138.00), std={summary.sum_std:.2f}, "
        f"range=[{summary.sum_min}, {summary.sum_max}], "
        f"in 100..175={summary.sum_in_100_175_pct:.1f}%"
    )
    odd_str = ", ".join(f"{k}:{6 - k}={v}" for k, v in summary.odd_distribution.items())
    print(f"Odd:Even: {odd_str}")
    decade_str = ", ".join(f"{label}={count}" for label, count in summary.decade_totals.items())
    print(f"Decades: {decade_str}")
    consec_str = ", ".join(f"{k}pair={v}" for k, v in summary.consecutive_distribution.items())
    print(f"Consecutive: {consec_str}")
    print(
        f"Above 31: mean={summary.above_31_mean:.2f}, >=2 in {summary.above_31_ge_2_pct:.1f}% | "
        f"Prev-round repeat mean={summary.repeat_mean:.3f} (theory=0.800)"
    )

    ranked_nums = sorted(summary.number_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    top5 = ", ".join(f"#{n}({c})" for n, c in ranked_nums[:5])
    bottom5 = ", ".join(f"#{n}({c})" for n, c in ranked_nums[-5:])
    print(f"Main ball spread (noise check): top5=[{top5}] | bottom5=[{bottom5}]")

    print("")
    print(f"=== Randomness Hypothesis Tests (Holm-Bonferroni alpha={report.alpha:.2f}) ===")
    for test in report.tests:
        verdict = "REJECT" if test.reject_h0 else "PASS"
        print(
            f"  [{verdict:<6}] {test.name:<26} "
            f"{test.statistic_name}={test.statistic:>7.3f}  "
            f"p={test.p_value:.4f}  p_adj={test.adjusted_p_value:.4f}  ({test.detail})"
        )
    print(f"Conclusion: {report.conclusion}")


def _cmd_analyze(args: argparse.Namespace) -> int:
    draws = _load_draws_from_source(args.source, args.data_dir, args.database_url)
    if not draws:
        print(f"analyze failed: no draws available from {args.source}", file=sys.stderr)
        return 1

    try:
        features = extract_features(draws)
        summary = summarize_features(draws, features)
        report = run_randomness_tests(draws, alpha=args.alpha)
    except ValueError as exc:
        print(f"analyze failed: {exc}", file=sys.stderr)
        return 1

    if args.output_format == "json":
        payload = {
            "source": args.source,
            "summary": asdict(summary),
            "randomness": asdict(report),
        }
        print(json.dumps(payload, indent=2))
    else:
        _print_analysis_text(args.source, summary, report)
    return 0


def _print_backtest_text(source: str, report: BacktestReport) -> None:
    print(
        f"=== Walk-Forward Backtest ({source}: rounds "
        f"{report.first_eval_round}..{report.last_eval_round}, "
        f"n={report.rounds_evaluated}) ==="
    )
    print(
        f"Config: warmup={report.warmup}, games/round={report.games_per_round} "
        f"(total={report.total_games_per_strategy}/strategy), "
        f"permutations={report.n_permutations}, seed={report.seed}, alpha={report.alpha:.2f}"
    )
    print("Theory: 0.8000 match/game, 2.36% prize rate (1st..5th)")
    print("")
    for res in report.results:
        if res.is_baseline:
            tag = "BASE"
        elif res.significant_diff:
            tag = "DIFF"
        else:
            tag = "ZERO"
        ranks_str = "/".join(f"{r}등:{res.rank_counts[r]}" for r in range(1, 6))
        print(
            f"  [{tag:<4}] {res.name:<11} "
            f"match/game={res.mean_matches_per_game:.4f}  "
            f"diff/rnd={res.diff_vs_random:+.4f}  "
            f"p={res.p_value:.4f}  p_adj={res.adjusted_p_value:.4f}  "
            f"hit={res.prize_hit_rate_pct:.2f}% ({ranks_str})"
        )
    print("")
    print(f"Conclusion: {report.conclusion}")


def _cmd_backtest(args: argparse.Namespace) -> int:
    draws = _load_draws_from_source(args.source, args.data_dir, args.database_url)
    if not draws:
        print(f"backtest failed: no draws available from {args.source}", file=sys.stderr)
        return 1

    try:
        report = run_backtest(
            draws,
            warmup=args.warmup,
            games_per_round=args.games,
            n_permutations=args.permutations,
            seed=args.seed,
            alpha=args.alpha,
        )
    except ValueError as exc:
        print(f"backtest failed: {exc}", file=sys.stderr)
        return 1

    if args.output_format == "json":
        payload = {"source": args.source, "backtest": asdict(report)}
        print(json.dumps(payload, indent=2))
    else:
        _print_backtest_text(args.source, report)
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

    analyze = sub.add_parser("analyze", help="run feature summary and randomness tests")
    analyze.add_argument("--source", choices=["db", "csv"], default="db")
    analyze.add_argument("--data-dir", type=Path, default=Path("data"))
    analyze.add_argument("--database-url", default=None)
    analyze.add_argument("--alpha", type=float, default=DEFAULT_ALPHA)
    analyze.add_argument(
        "--format",
        dest="output_format",
        choices=["text", "json"],
        default="text",
    )
    analyze.set_defaults(handler=_cmd_analyze)

    backtest = sub.add_parser("backtest", help="walk-forward strategy comparison vs random")
    backtest.add_argument("--source", choices=["db", "csv"], default="db")
    backtest.add_argument("--data-dir", type=Path, default=Path("data"))
    backtest.add_argument("--database-url", default=None)
    backtest.add_argument("--warmup", type=int, default=DEFAULT_WARMUP)
    backtest.add_argument("--games", type=int, default=DEFAULT_GAMES_PER_ROUND)
    backtest.add_argument("--permutations", type=int, default=DEFAULT_PERMUTATIONS)
    backtest.add_argument("--seed", type=int, default=DEFAULT_SEED)
    backtest.add_argument("--alpha", type=float, default=DEFAULT_ALPHA)
    backtest.add_argument(
        "--format",
        dest="output_format",
        choices=["text", "json"],
        default="text",
    )
    backtest.set_defaults(handler=_cmd_backtest)

    args = parser.parse_args(argv)
    return int(args.handler(args))

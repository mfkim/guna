"""CLI: ``guna ingest | verify | score | db | analyze | backtest | prizes | retailers | api``."""

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from guna.api import ApiSettings, create_app
from guna.backtest import (
    DEFAULT_GAMES_PER_ROUND,
    DEFAULT_PERMUTATIONS,
    DEFAULT_SEED,
    DEFAULT_WARMUP,
    BacktestReport,
    run_backtest,
)
from guna.db.engine import build_engine
from guna.db.loader import (
    DatabaseConflictError,
    load_draws,
    load_prizes,
    load_retailers,
    read_draws,
    read_loaded_retailer_rounds,
)
from guna.db.models import DrawRow
from guna.features.extract import FeatureSummary, extract_features, summarize_features
from guna.ingest.pipeline import DRAWS_CSV, run_ingest
from guna.ingest.retailers import fetch_official_prizes, fetch_retailers_range
from guna.ingest.sources import FetchError, IngestError, ParseError, build_client
from guna.ingest.store import read_csv
from guna.models import RETAILER_START_ROUND, Draw
from guna.recommend import (
    DEFAULT_N_GAMES,
    DEFAULT_POOL_SIZE,
    generate_anti_crowding_games,
)
from guna.recommend import DEFAULT_SEED as DEFAULT_RECOMMEND_SEED
from guna.retailers import RetailerReport, analyze_retailers
from guna.scoring import rank
from guna.stats.randomness import DEFAULT_ALPHA, RandomnessReport, run_randomness_tests
from guna.validate import check_history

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
            f"round {prediction['round']} not ingested yet - run `guna ingest` first",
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


def _cmd_prizes_sync(args: argparse.Namespace) -> int:
    try:
        with build_client() as client:
            prizes = fetch_official_prizes(client)
    except (FetchError, ParseError) as exc:
        print(f"prizes sync failed: {exc}", file=sys.stderr)
        return 1

    engine = build_engine(args.database_url)
    try:
        report = load_prizes(engine, prizes)
    finally:
        engine.dispose()
    print(
        f"prizes synced: updated={report.updated}, "
        f"unchanged={report.unchanged}, missing_rounds={report.missing_rounds}"
    )
    return 0


def _cmd_retailers_sync(args: argparse.Namespace) -> int:
    engine = build_engine(args.database_url)
    try:
        draws = read_draws(engine)
        if not draws:
            print("retailers sync failed: no draws in database", file=sys.stderr)
            return 1
        latest_round = draws[-1].round
        start_round = (
            max(RETAILER_START_ROUND, latest_round - args.recent + 1)
            if args.recent is not None
            else max(RETAILER_START_ROUND, args.from_round)
        )
        end_round = min(latest_round, args.to_round) if args.to_round is not None else latest_round
        if start_round > end_round:
            print(
                f"retailers sync failed: invalid range {start_round}..{end_round}", file=sys.stderr
            )
            return 1

        target_rounds = list(range(start_round, end_round + 1))
        if not args.force:
            already_loaded = read_loaded_retailer_rounds(engine)
            target_rounds = [r for r in target_rounds if r not in already_loaded]

        if not target_rounds:
            print(f"retailers already up to date (range {start_round}..{end_round})")
            return 0

        try:
            with build_client() as client:
                retailers, events = fetch_retailers_range(
                    client,
                    target_rounds,
                    max_workers=args.workers,
                )
        except (FetchError, ParseError, ValueError) as exc:
            print(f"retailers sync failed: {exc}", file=sys.stderr)
            return 1

        report = load_retailers(engine, retailers, events)
    except DatabaseConflictError as exc:
        print(f"retailers sync failed: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()

    print(
        f"retailers synced ({target_rounds[0]}..{target_rounds[-1]}): "
        f"rounds={report.rounds_covered}, "
        f"shops=+{report.retailers_inserted}/~{report.retailers_updated}, "
        f"events=+{report.events_inserted}/~{report.events_updated}/={report.events_unchanged}"
    )
    return 0


def _print_retailers_text(report: RetailerReport) -> None:
    scope = f"region={report.region_filter}" if report.region_filter else "nationwide"
    print(
        f"=== Winning Retailers ({scope}: rounds {report.first_round}..{report.last_round}, "
        f"n={report.rounds_covered}) ==="
    )
    print(
        f"Totals: 1st={report.total_rank1_wins} (auto={report.auto_rank1_share_pct:.1f}%), "
        f"2nd={report.total_rank2_wins} | "
        f"Online excluded from rankings: 1st={report.online_rank1_wins}, "
        f"2nd={report.online_rank2_wins}"
    )
    print(
        "Note: High-win shops reflect ticket volume (base-rate effect), not higher per-ticket odds."
    )
    print("")
    print("=== Top Offline Retailers (All Covered Rounds) ===")
    for idx, shop in enumerate(report.top_offline_all, 1):
        loc = f"{shop.region} {shop.district}" if shop.district else shop.region
        print(
            f"  {idx:>2}. {shop.name} ({loc}) — "
            f"1등 {shop.rank1_wins}회 (자동:{shop.auto_rank1}/수동:{shop.manual_rank1}/"
            f"반자동:{shop.semi_auto_rank1}), 2등 {shop.rank2_wins}회 "
            f"[{shop.first_win_round}..{shop.last_win_round}]"
        )

    if report.top_offline_recent:
        print("")
        print(f"=== Recent {report.recent_window} Rounds Hotspots ===")
        for idx, shop in enumerate(report.top_offline_recent[:5], 1):
            loc = f"{shop.region} {shop.district}" if shop.district else shop.region
            print(
                f"  {idx:>2}. {shop.name} ({loc}) — "
                f"1등 {shop.rank1_wins}회, 2등 {shop.rank2_wins}회"
            )

    if report.regions:
        print("")
        print("=== Regional Distribution (Offline) ===")
        for reg in report.regions[:8]:
            print(
                f"  {reg.region:<4} 1등={reg.rank1_wins:>4}  2등={reg.rank2_wins:>5}  "
                f"shops={reg.unique_shops:>4}  auto={reg.auto_rank1_share_pct:.1f}%"
            )

    if report.multi_manual_alerts:
        print("")
        print("=== Same-Round Multi-Manual 1st Wins (Duplicate Ticket Signal) ===")
        for alert in report.multi_manual_alerts[:5]:
            print(
                f"  round {alert.round}: {alert.name} ({alert.region}) — "
                f"수동 1등 {alert.win_count}건 동시 배출"
            )

    if report.prize_crowding is not None:
        pc = report.prize_crowding
        print("")
        print(f"=== Prize Crowding Check (n={pc.rounds_with_prizes} rounds with 1st winners) ===")
        print(
            f"  Overall: mean {pc.mean_first_winners:.2f} winners, "
            f"{pc.mean_first_prize_krw / 1e8:.2f}억원/인 "
            f"(max={pc.max_first_winners} winners at round {pc.max_first_winners_round})"
        )
        low_band_share_pct = (pc.birthday_heavy_rounds * 100.0) / max(pc.rounds_with_prizes, 1)
        low_band_winner_ratio = pc.birthday_heavy_mean_winners / max(pc.mean_first_winners, 1e-9)
        print(
            f"  Low-number (<=31) heavy ({low_band_share_pct:.1f}% of rounds): "
            f"{low_band_winner_ratio:.2f}x overall mean winners, "
            f"{pc.birthday_heavy_mean_prize_krw / 1e8:.2f}억원/인"
        )
        print(
            f"  High-number    (>=3 nums >31,  n={pc.high_number_rounds}): "
            f"mean {pc.high_number_mean_winners:.2f} winners, "
            f"{pc.high_number_mean_prize_krw / 1e8:.2f}억원/인"
        )


def _cmd_retailers_analyze(args: argparse.Namespace) -> int:
    engine = build_engine(args.database_url)
    try:
        report = analyze_retailers(
            engine,
            top_n=args.top,
            recent_rounds=args.recent,
            region=args.region,
        )
    except ValueError as exc:
        print(f"retailers analyze failed: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()

    if args.output_format == "json":
        print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
    else:
        _print_retailers_text(report)
    return 0


def _cmd_recommend(args: argparse.Namespace) -> int:
    engine = build_engine(args.database_url)
    try:
        with Session(engine) as session:
            draws = list(session.scalars(select(DrawRow).order_by(DrawRow.round)).all())
    finally:
        engine.dispose()

    try:
        result = generate_anti_crowding_games(
            draws,
            n_games=args.games,
            pool_size=args.pool_size,
            seed=args.seed,
        )
    except ValueError as exc:
        print(f"recommend failed: {exc}", file=sys.stderr)
        return 1

    if args.output_format == "json":
        print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
        return 0

    r2_txt = f"{result.model_r2:.4f}" if result.model_r2 is not None else "n/a"
    print(
        f"=== Anti-Crowding Recommendations ({result.strategy}: "
        f"trained={result.trained_rounds} rounds, R2={r2_txt}) ==="
    )
    print(f"Notice: {result.disclaimer}")
    weights_str = ", ".join(f"{k}={v:+.4f}" for k, v in result.feature_weights.items())
    print(f"Weights: {weights_str}")
    print("")
    for idx, game in enumerate(result.games):
        label = chr(ord("A") + idx)
        nums = ", ".join(f"{n:>2}" for n in game.numbers)
        why = " | ".join(game.reasons)
        print(
            f"  game {label}: [{nums}]  crowding={game.predicted_crowding_ratio:.3f}x  "
            f"sum={game.total_sum:>3}  (>31:{game.high_number_count})  {why}"
        )
    return 0


def _cmd_api_serve(args: argparse.Namespace) -> int:
    import uvicorn

    settings = ApiSettings(database_url=args.database_url)
    app = create_app(settings)
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


def _cmd_api_export_openapi(args: argparse.Namespace) -> int:
    app = create_app()
    schema = app.openapi()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"exported OpenAPI {schema.get('openapi', '')} -> {args.output}")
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

    prizes_parser = sub.add_parser("prizes", help="sync official prize and sales history")
    prizes_sub = prizes_parser.add_subparsers(dest="prizes_command", required=True)
    prizes_sync = prizes_sub.add_parser("sync", help="fetch and load official prize breakdown")
    prizes_sync.add_argument("--database-url", default=None)
    prizes_sync.set_defaults(handler=_cmd_prizes_sync)

    retailers_parser = sub.add_parser("retailers", help="sync and analyze winning retailers")
    retailers_sub = retailers_parser.add_subparsers(dest="retailers_command", required=True)

    ret_sync = retailers_sub.add_parser("sync", help="fetch and load official winning retailers")
    ret_sync.add_argument("--from-round", type=int, default=RETAILER_START_ROUND)
    ret_sync.add_argument("--to-round", type=int, default=None)
    ret_sync.add_argument("--recent", type=int, default=None)
    ret_sync.add_argument("--workers", type=int, default=6)
    ret_sync.add_argument("--force", action="store_true")
    ret_sync.add_argument("--database-url", default=None)
    ret_sync.set_defaults(handler=_cmd_retailers_sync)

    ret_analyze = retailers_sub.add_parser("analyze", help="analyze winning retailers and crowding")
    ret_analyze.add_argument("--top", type=int, default=10)
    ret_analyze.add_argument("--recent", type=int, default=52)
    ret_analyze.add_argument("--region", default=None)
    ret_analyze.add_argument(
        "--format",
        dest="output_format",
        choices=["text", "json"],
        default="text",
    )
    ret_analyze.add_argument("--database-url", default=None)
    ret_analyze.set_defaults(handler=_cmd_retailers_analyze)

    rec = sub.add_parser("recommend", help="generate anti-crowding 6/45 games")
    rec.add_argument("--games", type=int, default=DEFAULT_N_GAMES)
    rec.add_argument("--pool-size", type=int, default=DEFAULT_POOL_SIZE)
    rec.add_argument("--seed", type=int, default=DEFAULT_RECOMMEND_SEED)
    rec.add_argument(
        "--format",
        dest="output_format",
        choices=["text", "json"],
        default="text",
    )
    rec.add_argument("--database-url", default=None)
    rec.set_defaults(handler=_cmd_recommend)

    api_parser = sub.add_parser("api", help="run FastAPI backend or export OpenAPI contract")
    api_sub = api_parser.add_subparsers(dest="api_command", required=True)

    api_serve = api_sub.add_parser("serve", help="start the FastAPI backend server")
    api_serve.add_argument("--host", default="127.0.0.1")
    api_serve.add_argument("--port", type=int, default=18000)
    api_serve.add_argument("--database-url", default=None)
    api_serve.set_defaults(handler=_cmd_api_serve)

    api_export = api_sub.add_parser("export-openapi", help="export OpenAPI 3.1 JSON schema")
    api_export.add_argument("--output", type=Path, default=Path("openapi.json"))
    api_export.set_defaults(handler=_cmd_api_export_openapi)

    args = parser.parse_args(argv)
    return int(args.handler(args))

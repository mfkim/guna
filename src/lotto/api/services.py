"""Async application services for draws, snapshots, retailers, and predictions."""

import json
from collections import defaultdict
from dataclasses import asdict
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.errors import ApiError
from lotto.api.schemas import (
    BacktestAnalyticsResponse,
    BacktestReportSchema,
    DrawDetail,
    OverviewAnalyticsResponse,
    PredictionCreateRequest,
    PredictionResponse,
    RetailerDetailResponse,
    RetailerMapPoint,
    RetailerMapResponse,
    RetailerWinEventSchema,
    ScoredGameSchema,
)
from lotto.backtest import (
    DEFAULT_GAMES_PER_ROUND,
    DEFAULT_PERMUTATIONS,
    DEFAULT_SEED,
    DEFAULT_WARMUP,
    BacktestReport,
    run_backtest,
)
from lotto.db.models import (
    AnalysisSnapshotRow,
    DrawRow,
    PredictionRow,
    RetailerRow,
    WinningRetailerRow,
)
from lotto.features.extract import extract_features, summarize_features
from lotto.scoring import rank as score_rank
from lotto.stats.randomness import DEFAULT_ALPHA, run_randomness_tests

OVERVIEW_SNAPSHOT_KEY = "overview"
BACKTEST_SNAPSHOT_KEY = "backtest_default"


def draw_row_to_detail(row: DrawRow) -> DrawDetail:
    """Serialize a ``DrawRow`` ORM instance into a ``DrawDetail`` schema."""
    return DrawDetail(
        round=row.round,
        drawn_on=row.drawn_on,
        numbers=[row.n1, row.n2, row.n3, row.n4, row.n5, row.n6],
        bonus=row.bonus,
        total_sales_amount=row.total_sales_amount,
        first_winners=row.first_winners,
        first_prize_amount=row.first_prize_amount,
        first_auto_winners=row.first_auto_winners,
        first_manual_winners=row.first_manual_winners,
        first_semi_auto_winners=row.first_semi_auto_winners,
        second_winners=row.second_winners,
        second_prize_amount=row.second_prize_amount,
        third_winners=row.third_winners,
        third_prize_amount=row.third_prize_amount,
        fourth_winners=row.fourth_winners,
        fifth_winners=row.fifth_winners,
    )


def _json_roundtrip(payload: dict[str, object]) -> dict[str, object]:
    loaded: dict[str, object] = json.loads(json.dumps(payload))
    return loaded


async def _upsert_snapshot(
    session: AsyncSession,
    *,
    key: str,
    as_of_round: int,
    payload: dict[str, object],
) -> None:
    clean = _json_roundtrip(payload)
    stored = await session.get(AnalysisSnapshotRow, key)
    now = datetime.now(UTC)
    if stored is None:
        session.add(
            AnalysisSnapshotRow(
                snapshot_key=key,
                as_of_round=as_of_round,
                payload=clean,
                computed_at=now,
            )
        )
    else:
        stored.as_of_round = as_of_round
        stored.payload = clean
        stored.computed_at = now
    await session.commit()


async def get_overview_analytics(
    session: AsyncSession,
    *,
    force_refresh: bool = False,
) -> OverviewAnalyticsResponse:
    """Return cached or freshly computed overview summary and randomness tests."""
    latest_round = await session.scalar(select(func.max(DrawRow.round)))
    if latest_round is None:
        raise ApiError(404, "No draw data", "No draws exist in the database yet.")

    if not force_refresh:
        snap = await session.get(AnalysisSnapshotRow, OVERVIEW_SNAPSHOT_KEY)
        if snap is not None and snap.as_of_round == latest_round:
            return OverviewAnalyticsResponse.model_validate(
                {
                    "as_of_round": latest_round,
                    "cached": True,
                    "summary": snap.payload["summary"],
                    "randomness": snap.payload["randomness"],
                }
            )

    rows = list((await session.scalars(select(DrawRow).order_by(DrawRow.round))).all())
    draws = [row.to_domain() for row in rows]
    features = extract_features(draws)
    summary = summarize_features(draws, features)
    report = run_randomness_tests(draws, alpha=DEFAULT_ALPHA)

    payload: dict[str, object] = _json_roundtrip(
        {"summary": asdict(summary), "randomness": asdict(report)}
    )
    await _upsert_snapshot(
        session,
        key=OVERVIEW_SNAPSHOT_KEY,
        as_of_round=latest_round,
        payload=payload,
    )
    return OverviewAnalyticsResponse.model_validate(
        {
            "as_of_round": latest_round,
            "cached": False,
            "summary": payload["summary"],
            "randomness": payload["randomness"],
        }
    )


def _serialize_backtest(report: BacktestReport) -> dict[str, object]:
    raw = asdict(report)
    raw["any_significant"] = any(res.significant_diff for res in report.results)
    total_games = report.rounds_evaluated * report.games_per_round
    for item in raw["results"]:
        item["total_games"] = total_games
    return raw


async def get_backtest_analytics(
    session: AsyncSession,
    *,
    warmup: int = DEFAULT_WARMUP,
    games_per_round: int = DEFAULT_GAMES_PER_ROUND,
    n_permutations: int = DEFAULT_PERMUTATIONS,
    seed: int = DEFAULT_SEED,
    alpha: float = DEFAULT_ALPHA,
    force_refresh: bool = False,
) -> BacktestAnalyticsResponse:
    """Return walk-forward backtest results (snapshot-cached for default parameters)."""
    latest_round = await session.scalar(select(func.max(DrawRow.round)))
    if latest_round is None:
        raise ApiError(404, "No draw data", "No draws exist in the database yet.")

    is_default = (
        warmup == DEFAULT_WARMUP
        and games_per_round == DEFAULT_GAMES_PER_ROUND
        and n_permutations == DEFAULT_PERMUTATIONS
        and seed == DEFAULT_SEED
        and alpha == DEFAULT_ALPHA
    )

    if is_default and not force_refresh:
        snap = await session.get(AnalysisSnapshotRow, BACKTEST_SNAPSHOT_KEY)
        if snap is not None and snap.as_of_round == latest_round:
            return BacktestAnalyticsResponse(
                as_of_round=latest_round,
                cached=True,
                backtest=BacktestReportSchema.model_validate(snap.payload["backtest"]),
            )

    rows = list((await session.scalars(select(DrawRow).order_by(DrawRow.round))).all())
    draws = [row.to_domain() for row in rows]
    try:
        report = run_backtest(
            draws,
            warmup=warmup,
            games_per_round=games_per_round,
            n_permutations=n_permutations,
            seed=seed,
            alpha=alpha,
        )
    except ValueError as exc:
        raise ApiError(422, "Invalid backtest parameters", str(exc)) from exc

    payload: dict[str, object] = _json_roundtrip({"backtest": _serialize_backtest(report)})
    if is_default:
        await _upsert_snapshot(
            session,
            key=BACKTEST_SNAPSHOT_KEY,
            as_of_round=latest_round,
            payload=payload,
        )
    return BacktestAnalyticsResponse(
        as_of_round=latest_round,
        cached=False,
        backtest=BacktestReportSchema.model_validate(payload["backtest"]),
    )


async def get_retailer_map_points(
    session: AsyncSession,
    *,
    region: str | None = None,
    min_rank1: int = 0,
    limit: int = 500,
) -> RetailerMapResponse:
    """Return geocoded offline retailers with aggregated 1st/2nd prize counts for map rendering."""
    geocoded: dict[str, tuple[RetailerRow, float, float]] = {
        row.retailer_id: (row, row.latitude, row.longitude)
        for row in (await session.scalars(select(RetailerRow))).all()
        if not row.is_online
        and row.latitude is not None
        and row.longitude is not None
        and (region is None or row.region == region)
    }

    events = list((await session.scalars(select(WinningRetailerRow))).all())
    r1_counts: dict[str, int] = defaultdict(int)
    r2_counts: dict[str, int] = defaultdict(int)
    last_rounds: dict[str, int] = defaultdict(int)

    for ev in events:
        if ev.retailer_id not in geocoded:
            continue
        if ev.rank == 1:
            r1_counts[ev.retailer_id] += ev.win_count
        else:
            r2_counts[ev.retailer_id] += ev.win_count
        last_rounds[ev.retailer_id] = max(last_rounds[ev.retailer_id], ev.round)

    points = [
        RetailerMapPoint(
            retailer_id=rid,
            name=shop.name,
            region=shop.region,
            district=shop.district,
            address=shop.address,
            status=shop.status,
            latitude=lat,
            longitude=lon,
            rank1_wins=r1_counts[rid],
            rank2_wins=r2_counts[rid],
            last_win_round=last_rounds[rid],
        )
        for rid, (shop, lat, lon) in geocoded.items()
        if r1_counts[rid] >= min_rank1 and (r1_counts[rid] > 0 or r2_counts[rid] > 0)
    ]
    points.sort(key=lambda p: (-p.rank1_wins, -p.rank2_wins, p.retailer_id))
    return RetailerMapResponse(
        total=len(points),
        region_filter=region,
        points=points[:limit],
    )


async def get_retailer_detail(
    session: AsyncSession,
    retailer_id: str,
) -> RetailerDetailResponse:
    """Return full store profile and chronological winning history."""
    shop = await session.get(RetailerRow, retailer_id)
    if shop is None:
        raise ApiError(404, "Retailer not found", f"Retailer {retailer_id!r} does not exist.")

    events = list(
        (
            await session.scalars(
                select(WinningRetailerRow)
                .where(WinningRetailerRow.retailer_id == retailer_id)
                .order_by(WinningRetailerRow.round.desc(), WinningRetailerRow.rank.asc())
            )
        ).all()
    )
    return RetailerDetailResponse(
        retailer_id=shop.retailer_id,
        name=shop.name,
        address=shop.address,
        road_address=shop.road_address,
        region=shop.region,
        district=shop.district,
        phone=shop.phone,
        status=shop.status,
        is_online=shop.is_online,
        latitude=shop.latitude,
        longitude=shop.longitude,
        rank1_wins=sum(ev.win_count for ev in events if ev.rank == 1),
        rank2_wins=sum(ev.win_count for ev in events if ev.rank == 2),
        events=[
            RetailerWinEventSchema(
                round=ev.round,
                rank=ev.rank,
                purchase_type=ev.purchase_type,
                win_count=ev.win_count,
            )
            for ev in events
        ],
    )


def _format_prediction(row: PredictionRow, draw_row: DrawRow | None) -> PredictionResponse:
    scored_games: list[ScoredGameSchema] = []
    draw = draw_row.to_domain() if draw_row is not None else None
    for idx, game in enumerate(row.games):
        game_label = chr(ord("A") + idx)
        if draw is None:
            scored_games.append(
                ScoredGameSchema(
                    game_label=game_label,
                    numbers=game,
                    matches=None,
                    rank=None,
                    result_label="추첨 대기",
                )
            )
        else:
            matches = len(set(game) & set(draw.numbers))
            prize_rank = score_rank(game, draw)
            scored_games.append(
                ScoredGameSchema(
                    game_label=game_label,
                    numbers=game,
                    matches=matches,
                    rank=prize_rank,
                    result_label=f"{prize_rank}등" if prize_rank is not None else "낙첨",
                )
            )

    return PredictionResponse(
        id=row.id,
        round=row.round,
        label=row.label,
        strategy=row.strategy,
        created_at=row.created_at,
        metadata=row.metadata_json,
        scored=draw is not None,
        winning_numbers=list(draw.numbers) if draw is not None else None,
        bonus_number=draw.bonus if draw is not None else None,
        games=scored_games,
    )


async def create_prediction(
    session: AsyncSession,
    body: PredictionCreateRequest,
) -> PredictionResponse:
    """Persist a pre-registered game set and return its live scoring view."""
    existing = await session.scalar(
        select(PredictionRow).where(
            PredictionRow.round == body.round,
            PredictionRow.label == body.label,
        )
    )
    if existing is not None:
        raise ApiError(
            409,
            "Duplicate prediction",
            f"Prediction for round {body.round} with label {body.label!r} already exists.",
        )

    row = PredictionRow(
        round=body.round,
        label=body.label,
        strategy=body.strategy,
        games=body.games,
        metadata_json=_json_roundtrip(body.metadata),
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)

    draw_row = await session.get(DrawRow, row.round)
    return _format_prediction(row, draw_row)


async def list_predictions(
    session: AsyncSession,
    *,
    round_no: int | None = None,
) -> list[PredictionResponse]:
    """List pre-registered predictions ordered by round descending, with live scoring."""
    stmt = select(PredictionRow).order_by(PredictionRow.round.desc(), PredictionRow.id.desc())
    if round_no is not None:
        stmt = stmt.where(PredictionRow.round == round_no)
    rows = list((await session.scalars(stmt)).all())
    if not rows:
        return []

    rounds = {r.round for r in rows}
    draws = {
        d.round: d
        for d in (await session.scalars(select(DrawRow).where(DrawRow.round.in_(rounds)))).all()
    }
    return [_format_prediction(r, draws.get(r.round)) for r in rows]

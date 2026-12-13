"""Analytics for winning retailers, multi-manual clusters, and prize crowding."""

from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from lotto.db.models import DrawRow, RetailerRow, WinningRetailerRow

BIRTHDAY_MAX = 31


@dataclass(frozen=True, slots=True)
class RetailerRanking:
    """Aggregated winning record for one store."""

    retailer_id: str
    name: str
    region: str
    district: str | None
    address: str
    status: str
    is_online: bool
    rank1_wins: int
    rank2_wins: int
    auto_rank1: int
    manual_rank1: int
    semi_auto_rank1: int
    first_win_round: int
    last_win_round: int


@dataclass(frozen=True, slots=True)
class RegionStat:
    """Regional concentration and purchase-mode split (offline stores)."""

    region: str
    rank1_wins: int
    rank2_wins: int
    unique_shops: int
    auto_rank1_share_pct: float


@dataclass(frozen=True, slots=True)
class MultiManualAlert:
    """Same-round multiple manual 1st-place wins at one store."""

    round: int
    retailer_id: str
    name: str
    region: str
    win_count: int


@dataclass(frozen=True, slots=True)
class PrizeCrowdingSummary:
    """Empirical comparison of 1st-place crowding on birthday-heavy vs high-number draws."""

    rounds_with_prizes: int
    mean_first_winners: float
    mean_first_prize_krw: float
    max_first_winners_round: int
    max_first_winners: int
    birthday_heavy_rounds: int
    birthday_heavy_mean_winners: float
    birthday_heavy_mean_prize_krw: float
    high_number_rounds: int
    high_number_mean_winners: float
    high_number_mean_prize_krw: float


@dataclass(frozen=True, slots=True)
class RetailerReport:
    """Complete retailer and crowding analytics report."""

    rounds_covered: int
    first_round: int
    last_round: int
    region_filter: str | None
    total_rank1_wins: int
    total_rank2_wins: int
    online_rank1_wins: int
    online_rank2_wins: int
    auto_rank1_share_pct: float
    top_offline_all: tuple[RetailerRanking, ...]
    recent_window: int
    top_offline_recent: tuple[RetailerRanking, ...]
    regions: tuple[RegionStat, ...]
    multi_manual_alerts: tuple[MultiManualAlert, ...]
    prize_crowding: PrizeCrowdingSummary | None


def _build_rankings(
    events: list[WinningRetailerRow],
    retailers: dict[str, RetailerRow],
    *,
    top_n: int,
) -> tuple[RetailerRanking, ...]:
    agg: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "r1": 0,
            "r2": 0,
            "auto": 0,
            "manual": 0,
            "semi": 0,
            "first": 10**9,
            "last": 0,
        }
    )
    for ev in events:
        shop = retailers[ev.retailer_id]
        if shop.is_online:
            continue
        bucket = agg[ev.retailer_id]
        if ev.rank == 1:
            bucket["r1"] += ev.win_count
            if ev.purchase_type == "auto":
                bucket["auto"] += ev.win_count
            elif ev.purchase_type == "manual":
                bucket["manual"] += ev.win_count
            elif ev.purchase_type == "semi_auto":
                bucket["semi"] += ev.win_count
        else:
            bucket["r2"] += ev.win_count
        bucket["first"] = min(bucket["first"], ev.round)
        bucket["last"] = max(bucket["last"], ev.round)

    ranked = sorted(
        agg.items(),
        key=lambda kv: (-kv[1]["r1"], -kv[1]["r2"], kv[0]),
    )[:top_n]

    return tuple(
        RetailerRanking(
            retailer_id=rid,
            name=retailers[rid].name,
            region=retailers[rid].region,
            district=retailers[rid].district,
            address=retailers[rid].address,
            status=retailers[rid].status,
            is_online=False,
            rank1_wins=stats["r1"],
            rank2_wins=stats["r2"],
            auto_rank1=stats["auto"],
            manual_rank1=stats["manual"],
            semi_auto_rank1=stats["semi"],
            first_win_round=stats["first"],
            last_win_round=stats["last"],
        )
        for rid, stats in ranked
    )


def _compute_prize_crowding(draws: list[DrawRow]) -> PrizeCrowdingSummary | None:
    priced = [
        d
        for d in draws
        if d.first_winners is not None and d.first_prize_amount is not None and d.first_winners > 0
    ]
    if not priced:
        return None

    bday_heavy = [
        d
        for d in priced
        if sum(1 for n in (d.n1, d.n2, d.n3, d.n4, d.n5, d.n6) if n <= BIRTHDAY_MAX) >= 5
    ]
    high_heavy = [
        d
        for d in priced
        if sum(1 for n in (d.n1, d.n2, d.n3, d.n4, d.n5, d.n6) if n > BIRTHDAY_MAX) >= 3
    ]

    max_row = max(priced, key=lambda d: (d.first_winners or 0, d.round))
    mean_winners = sum(d.first_winners or 0 for d in priced) / len(priced)
    mean_prize = sum(d.first_prize_amount or 0 for d in priced) / len(priced)

    def _avg_winners(rows: list[DrawRow]) -> float:
        return sum(r.first_winners or 0 for r in rows) / len(rows) if rows else 0.0

    def _avg_prize(rows: list[DrawRow]) -> float:
        return sum(r.first_prize_amount or 0 for r in rows) / len(rows) if rows else 0.0

    return PrizeCrowdingSummary(
        rounds_with_prizes=len(priced),
        mean_first_winners=mean_winners,
        mean_first_prize_krw=mean_prize,
        max_first_winners_round=max_row.round,
        max_first_winners=max_row.first_winners or 0,
        birthday_heavy_rounds=len(bday_heavy),
        birthday_heavy_mean_winners=_avg_winners(bday_heavy),
        birthday_heavy_mean_prize_krw=_avg_prize(bday_heavy),
        high_number_rounds=len(high_heavy),
        high_number_mean_winners=_avg_winners(high_heavy),
        high_number_mean_prize_krw=_avg_prize(high_heavy),
    )


def analyze_retailer_records(
    retailers: dict[str, RetailerRow],
    events: list[WinningRetailerRow],
    draws: list[DrawRow],
    *,
    top_n: int = 10,
    recent_rounds: int = 52,
    region: str | None = None,
) -> RetailerReport:
    """Pure retailer analytics shared by sync CLI and async API."""
    if top_n < 1:
        msg = f"top_n must be >= 1, got {top_n}"
        raise ValueError(msg)
    if recent_rounds < 1:
        msg = f"recent_rounds must be >= 1, got {recent_rounds}"
        raise ValueError(msg)

    filtered = (
        [ev for ev in events if retailers[ev.retailer_id].region == region]
        if region is not None
        else events
    )
    if not filtered:
        msg = "no winning retailer records available"
        if region is not None:
            msg = f"{msg} for region={region!r}"
        raise ValueError(msg)

    rounds = sorted({ev.round for ev in filtered})
    last_round = rounds[-1]
    recent_cutoff = last_round - recent_rounds + 1
    recent_events = [ev for ev in filtered if ev.round >= recent_cutoff]

    total_r1 = sum(ev.win_count for ev in filtered if ev.rank == 1)
    total_r2 = sum(ev.win_count for ev in filtered if ev.rank == 2)
    online_r1 = sum(
        ev.win_count for ev in filtered if ev.rank == 1 and retailers[ev.retailer_id].is_online
    )
    online_r2 = sum(
        ev.win_count for ev in filtered if ev.rank == 2 and retailers[ev.retailer_id].is_online
    )
    auto_r1 = sum(ev.win_count for ev in filtered if ev.rank == 1 and ev.purchase_type == "auto")
    auto_share = (100.0 * auto_r1 / total_r1) if total_r1 else 0.0

    region_r1: dict[str, int] = defaultdict(int)
    region_r2: dict[str, int] = defaultdict(int)
    region_auto: dict[str, int] = defaultdict(int)
    region_shops: dict[str, set[str]] = defaultdict(set)
    for ev in filtered:
        shop = retailers[ev.retailer_id]
        if shop.is_online:
            continue
        region_shops[shop.region].add(shop.retailer_id)
        if ev.rank == 1:
            region_r1[shop.region] += ev.win_count
            if ev.purchase_type == "auto":
                region_auto[shop.region] += ev.win_count
        else:
            region_r2[shop.region] += ev.win_count

    region_stats = tuple(
        RegionStat(
            region=reg,
            rank1_wins=region_r1[reg],
            rank2_wins=region_r2[reg],
            unique_shops=len(region_shops[reg]),
            auto_rank1_share_pct=(
                100.0 * region_auto[reg] / region_r1[reg] if region_r1[reg] else 0.0
            ),
        )
        for reg in sorted(
            region_shops,
            key=lambda r: (-region_r1[r], -region_r2[r], r),
        )
    )

    alerts = tuple(
        MultiManualAlert(
            round=ev.round,
            retailer_id=ev.retailer_id,
            name=retailers[ev.retailer_id].name,
            region=retailers[ev.retailer_id].region,
            win_count=ev.win_count,
        )
        for ev in sorted(
            (
                ev
                for ev in filtered
                if ev.rank == 1 and ev.purchase_type == "manual" and ev.win_count >= 2
            ),
            key=lambda e: (-e.win_count, -e.round, e.retailer_id),
        )[:top_n]
    )

    return RetailerReport(
        rounds_covered=len(rounds),
        first_round=rounds[0],
        last_round=last_round,
        region_filter=region,
        total_rank1_wins=total_r1,
        total_rank2_wins=total_r2,
        online_rank1_wins=online_r1,
        online_rank2_wins=online_r2,
        auto_rank1_share_pct=auto_share,
        top_offline_all=_build_rankings(filtered, retailers, top_n=top_n),
        recent_window=recent_rounds,
        top_offline_recent=_build_rankings(recent_events, retailers, top_n=top_n),
        regions=region_stats,
        multi_manual_alerts=alerts,
        prize_crowding=_compute_prize_crowding(draws),
    )


def analyze_retailers(
    engine: Engine,
    *,
    top_n: int = 10,
    recent_rounds: int = 52,
    region: str | None = None,
) -> RetailerReport:
    """Compute retailer rankings, regional density, multi-manual alerts, and prize crowding."""
    with Session(engine) as session:
        retailers = {row.retailer_id: row for row in session.scalars(select(RetailerRow)).all()}
        events = list(session.scalars(select(WinningRetailerRow)).all())
        draws = list(session.scalars(select(DrawRow).order_by(DrawRow.round)).all())
    return analyze_retailer_records(
        retailers,
        events,
        draws,
        top_n=top_n,
        recent_rounds=recent_rounds,
        region=region,
    )

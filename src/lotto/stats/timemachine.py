"""Historical Time-Machine simulator with anti-crowding diagnostics."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np

from lotto.db.models import DrawRow
from lotto.models import MAX_NUMBER, MIN_NUMBER, NUMBERS_PER_DRAW
from lotto.recommend.anticrowding import (
    combination_features,
    crowding_tier_label,
    explain_crowding,
    fit_crowding_model,
    ticket_price_krw,
)
from lotto.scoring import rank as score_rank
from lotto.tickets.qr import ESTIMATED_PRIZE_BY_RANK, FIXED_PRIZE_BY_RANK, calculate_prize_tax

MAX_TOP_HITS = 10


@dataclass(frozen=True, slots=True)
class TimeMachineHit:
    """One historical winning draw hit during a Time-Machine simulation."""

    round: int
    drawn_on: date
    rank: int
    matched_numbers: tuple[int, ...]
    bonus_matched: bool
    gross_prize_krw: int
    net_prize_krw: int
    prize_is_estimated: bool


@dataclass(frozen=True, slots=True)
class TimeMachineResult:
    """Aggregated Time-Machine simulation result plus crowding diagnostics."""

    numbers: tuple[int, ...]
    first_round: int
    last_round: int
    rounds_simulated: int
    total_spent_krw: int
    total_gross_prize_krw: int
    total_net_prize_krw: int
    net_profit_krw: int
    roi_pct: float
    best_rank: int | None
    total_hits: int
    used_estimated_prizes: bool
    rank_counts: dict[int, int]
    top_hits: tuple[TimeMachineHit, ...]
    predicted_crowding_ratio: float
    crowding_label: str
    crowding_reasons: tuple[str, ...]
    share_headline: str


def _validate_numbers(numbers: Sequence[int]) -> tuple[int, ...]:
    if len(numbers) != NUMBERS_PER_DRAW:
        msg = f"Expected exactly {NUMBERS_PER_DRAW} numbers, got {len(numbers)}."
        raise ValueError(msg)
    if any(n < MIN_NUMBER or n > MAX_NUMBER for n in numbers):
        msg = f"Numbers must be between {MIN_NUMBER} and {MAX_NUMBER}."
        raise ValueError(msg)
    if len(set(numbers)) != NUMBERS_PER_DRAW:
        msg = "Numbers must be distinct."
        raise ValueError(msg)
    return tuple(sorted(numbers))


def _resolve_prize(prize_rank: int, draw_row: DrawRow) -> tuple[int, bool]:
    if prize_rank in FIXED_PRIZE_BY_RANK:
        return (FIXED_PRIZE_BY_RANK[prize_rank], False)
    prize_map: dict[int, int | None] = {
        1: draw_row.first_prize_amount,
        2: draw_row.second_prize_amount,
        3: draw_row.third_prize_amount,
    }
    actual = prize_map[prize_rank]
    if actual is not None:
        return (actual, False)
    return (ESTIMATED_PRIZE_BY_RANK[prize_rank], True)


def _build_headline(
    first_round: int,
    last_round: int,
    rounds_simulated: int,
    best_rank: int | None,
    total_hits: int,
    net_profit_krw: int,
) -> str:
    sign = "+" if net_profit_krw >= 0 else ""
    if best_rank is None:
        return (
            f"{first_round}~{last_round}회 타임머신: "
            f"{rounds_simulated}회 전패 ({sign}{net_profit_krw:,}원)"
        )
    return (
        f"{first_round}~{last_round}회 타임머신: "
        f"최고 {best_rank}등 · 총 {total_hits}회 당첨 ({sign}{net_profit_krw:,}원)"
    )


def simulate_time_machine(
    numbers: Sequence[int],
    draws: Sequence[DrawRow],
    *,
    start_round: int | None = None,
    end_round: int | None = None,
) -> TimeMachineResult:
    """Replay a 6-number ticket across historical draws and diagnose crowding risk."""
    ordered = _validate_numbers(numbers)
    if start_round is not None and end_round is not None and start_round > end_round:
        msg = f"start_round ({start_round}) must be <= end_round ({end_round})."
        raise ValueError(msg)

    filtered = [
        d
        for d in draws
        if (start_round is None or d.round >= start_round)
        and (end_round is None or d.round <= end_round)
    ]
    if not filtered:
        msg = "No draws available in the requested round range."
        raise ValueError(msg)

    rank_counts: dict[int, int] = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    hits: list[TimeMachineHit] = []
    total_spent = 0
    total_gross = 0
    total_net = 0
    used_estimated = False
    ticket_set = set(ordered)

    for row in filtered:
        unit_price = ticket_price_krw(row.round)
        total_spent += unit_price
        domain = row.to_domain()
        prize_rank = score_rank(ordered, domain)
        if prize_rank is None:
            continue

        rank_counts[prize_rank] += 1
        gross, is_est = _resolve_prize(prize_rank, row)
        if is_est:
            used_estimated = True
        _, net = calculate_prize_tax(gross, ticket_cost_krw=unit_price)
        total_gross += gross
        total_net += net
        matched = tuple(n for n in ordered if n in set(domain.numbers))
        hits.append(
            TimeMachineHit(
                round=row.round,
                drawn_on=row.drawn_on,
                rank=prize_rank,
                matched_numbers=matched,
                bonus_matched=domain.bonus in ticket_set,
                gross_prize_krw=gross,
                net_prize_krw=net,
                prize_is_estimated=is_est,
            )
        )

    hits.sort(key=lambda h: (h.rank, -h.round))
    top_hits = tuple(hits[:MAX_TOP_HITS])
    total_hits = len(hits)
    best_rank = top_hits[0].rank if top_hits else None
    net_profit = total_net - total_spent
    roi_pct = round((net_profit / total_spent) * 100.0, 2)

    model = fit_crowding_model(draws)
    feat_vec = np.asarray([combination_features(ordered)], dtype=np.float64)
    ratio = round(float(model.predict_batch(feat_vec)[0]), 3)
    tier_label = crowding_tier_label(ratio)
    reasons = explain_crowding(ordered, ratio)

    first_round = filtered[0].round
    last_round = filtered[-1].round
    headline = _build_headline(
        first_round,
        last_round,
        len(filtered),
        best_rank,
        total_hits,
        net_profit,
    )

    return TimeMachineResult(
        numbers=ordered,
        first_round=first_round,
        last_round=last_round,
        rounds_simulated=len(filtered),
        total_spent_krw=total_spent,
        total_gross_prize_krw=total_gross,
        total_net_prize_krw=total_net,
        net_profit_krw=net_profit,
        roi_pct=roi_pct,
        best_rank=best_rank,
        total_hits=total_hits,
        used_estimated_prizes=used_estimated,
        rank_counts=rank_counts,
        top_hits=top_hits,
        predicted_crowding_ratio=ratio,
        crowding_label=tier_label,
        crowding_reasons=reasons,
        share_headline=headline,
    )

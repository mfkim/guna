"""Per-draw feature extraction and aggregate summary statistics."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import pairwise

import numpy as np

from lotto.models import MAX_NUMBER, MIN_NUMBER, Draw

DECADE_LABELS: tuple[str, str, str, str, str] = (
    "1-9",
    "10-19",
    "20-29",
    "30-39",
    "40-45",
)
BIRTHDAY_MAX = 31


@dataclass(frozen=True, slots=True)
class DrawFeatures:
    """Structural features derived from a single weekly draw."""

    round: int
    drawn_on: date
    total_sum: int
    odd_count: int
    even_count: int
    decades: tuple[int, int, int, int, int]
    consecutive_pairs: int
    above_31_count: int
    unique_last_digits: int
    span: int
    repeat_from_prev: int | None


@dataclass(frozen=True, slots=True)
class FeatureSummary:
    """Aggregate descriptive statistics across a sequence of draws."""

    rounds: int
    first_round: int
    last_round: int
    sum_mean: float
    sum_std: float
    sum_min: int
    sum_max: int
    sum_in_100_175_pct: float
    odd_distribution: dict[int, int]
    decade_totals: dict[str, int]
    consecutive_distribution: dict[int, int]
    above_31_mean: float
    above_31_ge_2_pct: float
    repeat_mean: float
    repeat_distribution: dict[int, int]
    number_counts: dict[int, int]
    bonus_counts: dict[int, int]


def extract_features(draws: Sequence[Draw]) -> list[DrawFeatures]:
    """Extract per-round structural features ordered by round ascending."""
    ordered = sorted(draws, key=lambda d: d.round)
    results: list[DrawFeatures] = []
    prev_draw: Draw | None = None

    for draw in ordered:
        nums = draw.numbers
        odd_count = sum(1 for n in nums if n % 2 == 1)
        decade_bins = [0, 0, 0, 0, 0]
        for n in nums:
            decade_bins[n // 10] += 1

        repeat_from_prev: int | None = None
        if prev_draw is not None and prev_draw.round + 1 == draw.round:
            repeat_from_prev = len(set(nums) & set(prev_draw.numbers))

        results.append(
            DrawFeatures(
                round=draw.round,
                drawn_on=draw.drawn_on,
                total_sum=sum(nums),
                odd_count=odd_count,
                even_count=len(nums) - odd_count,
                decades=(
                    decade_bins[0],
                    decade_bins[1],
                    decade_bins[2],
                    decade_bins[3],
                    decade_bins[4],
                ),
                consecutive_pairs=sum(1 for a, b in pairwise(nums) if b - a == 1),
                above_31_count=sum(1 for n in nums if n > BIRTHDAY_MAX),
                unique_last_digits=len({n % 10 for n in nums}),
                span=nums[-1] - nums[0],
                repeat_from_prev=repeat_from_prev,
            )
        )
        prev_draw = draw

    return results


def summarize_features(
    draws: Sequence[Draw],
    features: Sequence[DrawFeatures] | None = None,
) -> FeatureSummary:
    """Summarize draw history and extracted structural features."""
    if not draws:
        msg = "draws must not be empty"
        raise ValueError(msg)

    ordered = sorted(draws, key=lambda d: d.round)
    feat_list = list(features) if features is not None else extract_features(ordered)
    if len(feat_list) != len(ordered):
        msg = "features length must match draws length"
        raise ValueError(msg)

    sums = np.asarray([f.total_sum for f in feat_list], dtype=np.float64)
    sum_std = float(np.std(sums, ddof=1)) if len(sums) > 1 else 0.0

    odd_dist = dict.fromkeys(range(7), 0)
    consec_dist = dict.fromkeys(range(6), 0)
    decade_totals = dict.fromkeys(DECADE_LABELS, 0)
    repeat_dist = dict.fromkeys(range(7), 0)
    repeats: list[int] = []

    for feat in feat_list:
        odd_dist[feat.odd_count] += 1
        consec_dist[feat.consecutive_pairs] += 1
        for label, count in zip(DECADE_LABELS, feat.decades, strict=True):
            decade_totals[label] += count
        if feat.repeat_from_prev is not None:
            repeat_dist[feat.repeat_from_prev] += 1
            repeats.append(feat.repeat_from_prev)

    number_counts = dict.fromkeys(range(MIN_NUMBER, MAX_NUMBER + 1), 0)
    bonus_counts = dict.fromkeys(range(MIN_NUMBER, MAX_NUMBER + 1), 0)
    for draw in ordered:
        for n in draw.numbers:
            number_counts[n] += 1
        bonus_counts[draw.bonus] += 1

    total_rounds = len(feat_list)
    return FeatureSummary(
        rounds=total_rounds,
        first_round=ordered[0].round,
        last_round=ordered[-1].round,
        sum_mean=float(np.mean(sums)),
        sum_std=sum_std,
        sum_min=min(f.total_sum for f in feat_list),
        sum_max=max(f.total_sum for f in feat_list),
        sum_in_100_175_pct=100.0
        * sum(1 for f in feat_list if 100 <= f.total_sum <= 175)
        / total_rounds,
        odd_distribution=odd_dist,
        decade_totals=decade_totals,
        consecutive_distribution=consec_dist,
        above_31_mean=sum(f.above_31_count for f in feat_list) / total_rounds,
        above_31_ge_2_pct=100.0 * sum(1 for f in feat_list if f.above_31_count >= 2) / total_rounds,
        repeat_mean=sum(repeats) / len(repeats) if repeats else 0.0,
        repeat_distribution=repeat_dist,
        number_counts=number_counts,
        bonus_counts=bonus_counts,
    )

"""Hypothesis tests evaluating H0: Korean Lotto 6/45 draws are i.i.d. uniform."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np
from scipy.stats import chi2, norm
from scipy.stats import t as student_t

from lotto.features.extract import DrawFeatures, extract_features
from lotto.models import MAX_NUMBER, MIN_NUMBER, NUMBERS_PER_DRAW, Draw

DEFAULT_ALPHA = 0.05
THEORETICAL_SUM_MEDIAN = 138
ODD_POOL_COUNT = 23


@dataclass(frozen=True, slots=True)
class TestResult:
    """Result of a single statistical hypothesis test."""

    name: str
    hypothesis: str
    statistic_name: str
    statistic: float
    p_value: float
    adjusted_p_value: float
    reject_h0: bool
    detail: str


@dataclass(frozen=True, slots=True)
class RandomnessReport:
    """Family-wise corrected randomness report across all six tests."""

    rounds: int
    first_round: int
    last_round: int
    alpha: float
    tests: tuple[TestResult, ...]
    any_rejected: bool
    conclusion: str


def _hypergeom_pmf(population: int, successes: int, sample_size: int, hits: int) -> float:
    return (
        math.comb(successes, hits)
        * math.comb(population - successes, sample_size - hits)
        / math.comb(population, sample_size)
    )


def holm_bonferroni(p_values: Sequence[float]) -> list[float]:
    """Adjust raw p-values using the step-down Holm-Bonferroni procedure."""
    count = len(p_values)
    order = sorted(range(count), key=lambda idx: p_values[idx])
    adjusted = [0.0] * count
    running_max = 0.0
    for rank_idx, orig_idx in enumerate(order):
        scaled = p_values[orig_idx] * (count - rank_idx)
        running_max = min(1.0, max(running_max, scaled))
        adjusted[orig_idx] = running_max
    return adjusted


def _main_uniformity_test(draws: Sequence[Draw]) -> tuple[str, str, str, float, float, str]:
    counts = dict.fromkeys(range(MIN_NUMBER, MAX_NUMBER + 1), 0)
    for draw in draws:
        for n in draw.numbers:
            counts[n] += 1

    expected = len(draws) * NUMBERS_PER_DRAW / MAX_NUMBER
    raw_chi2 = sum((obs - expected) ** 2 / expected for obs in counts.values())
    # Finite-population correction for sampling 6 of 45 without replacement per draw.
    fpc = (MAX_NUMBER - 1) / (MAX_NUMBER - NUMBERS_PER_DRAW)
    stat = fpc * raw_chi2
    df = MAX_NUMBER - 1
    p_val = float(chi2.sf(stat, df=df))
    detail = f"df={df}, fpc={fpc:.4f}, expected={expected:.2f}/ball"
    return (
        "main_number_uniformity",
        "All 45 main numbers are equally likely (without-replacement FPC)",
        "chi2_fpc",
        stat,
        p_val,
        detail,
    )


def _bonus_uniformity_test(draws: Sequence[Draw]) -> tuple[str, str, str, float, float, str]:
    counts = dict.fromkeys(range(MIN_NUMBER, MAX_NUMBER + 1), 0)
    for draw in draws:
        counts[draw.bonus] += 1

    expected = len(draws) / MAX_NUMBER
    stat = sum((obs - expected) ** 2 / expected for obs in counts.values())
    df = MAX_NUMBER - 1
    p_val = float(chi2.sf(stat, df=df))
    detail = f"df={df}, expected={expected:.2f}/ball"
    return (
        "bonus_number_uniformity",
        "All 45 bonus numbers are equally likely",
        "chi2",
        stat,
        p_val,
        detail,
    )


def _sum_runs_test(features: Sequence[DrawFeatures]) -> tuple[str, str, str, float, float, str]:
    signs = [
        1 if feat.total_sum > THEORETICAL_SUM_MEDIAN else -1
        for feat in features
        if feat.total_sum != THEORETICAL_SUM_MEDIAN
    ]
    n_above = sum(1 for sign in signs if sign == 1)
    n_below = len(signs) - n_above
    runs = 1 + sum(1 for a, b in pairwise(signs) if a != b) if signs else 0

    if n_above == 0 or n_below == 0:
        z_stat = 0.0
        p_val = 1.0
        expected_runs = float(runs)
    else:
        total = n_above + n_below
        expected_runs = (2.0 * n_above * n_below) / total + 1.0
        denom = (total * total) * (total - 1)
        variance = (2.0 * n_above * n_below * (2.0 * n_above * n_below - total)) / denom
        if variance <= 0.0:
            z_stat = 0.0
            p_val = 1.0
        else:
            z_stat = (runs - expected_runs) / math.sqrt(variance)
            p_val = float(2.0 * norm.sf(abs(z_stat)))

    detail = (
        f"runs={runs}, expected={expected_runs:.1f}, "
        f"above={n_above}, below={n_below} (median={THEORETICAL_SUM_MEDIAN})"
    )
    return (
        "sum_runs_test",
        "Draw sums fluctuate randomly above/below theoretical median (138)",
        "z",
        z_stat,
        p_val,
        detail,
    )


def _sum_lag1_autocorr_test(
    features: Sequence[DrawFeatures],
) -> tuple[str, str, str, float, float, str]:
    pairs = [
        (prev.total_sum, curr.total_sum)
        for prev, curr in pairwise(features)
        if curr.round == prev.round + 1
    ]
    n_pairs = len(pairs)
    if n_pairs < 3:
        corr = 0.0
        p_val = 1.0
    else:
        x_vals = np.asarray([p[0] for p in pairs], dtype=np.float64)
        y_vals = np.asarray([p[1] for p in pairs], dtype=np.float64)
        if float(np.std(x_vals)) == 0.0 or float(np.std(y_vals)) == 0.0:
            corr = 0.0
            p_val = 1.0
        else:
            raw_corr = float(np.corrcoef(x_vals, y_vals)[0, 1])
            corr = max(-1.0, min(1.0, raw_corr))
            if abs(corr) >= 1.0:
                p_val = 0.0
            else:
                t_stat = corr * math.sqrt((n_pairs - 2) / (1.0 - corr * corr))
                p_val = float(2.0 * student_t.sf(abs(t_stat), df=n_pairs - 2))

    return (
        "sum_lag1_autocorrelation",
        "Consecutive round sums have zero lag-1 autocorrelation",
        "r",
        corr,
        p_val,
        f"pairs={n_pairs}",
    )


def _repeat_count_test(features: Sequence[DrawFeatures]) -> tuple[str, str, str, float, float, str]:
    repeats = [feat.repeat_from_prev for feat in features if feat.repeat_from_prev is not None]
    n_pairs = len(repeats)
    if n_pairs == 0:
        stat = 0.0
        p_val = 1.0
        mean_repeat = 0.0
    else:
        probs = [
            _hypergeom_pmf(MAX_NUMBER, NUMBERS_PER_DRAW, NUMBERS_PER_DRAW, k) for k in (0, 1, 2)
        ]
        probs.append(1.0 - sum(probs))
        observed = [sum(1 for r in repeats if r == k) for k in (0, 1, 2)]
        observed.append(sum(1 for r in repeats if r >= 3))
        stat = sum(
            (obs - n_pairs * prob) ** 2 / (n_pairs * prob)
            for obs, prob in zip(observed, probs, strict=True)
        )
        p_val = float(chi2.sf(stat, df=3))
        mean_repeat = sum(repeats) / n_pairs

    return (
        "consecutive_repeat_gof",
        "Overlap with previous draw follows Hypergeometric(45, 6, 6)",
        "chi2",
        stat,
        p_val,
        f"df=3 (bins 0,1,2,3+), pairs={n_pairs}, mean={mean_repeat:.3f} (theory=0.800)",
    )


def _odd_even_test(features: Sequence[DrawFeatures]) -> tuple[str, str, str, float, float, str]:
    n_draws = len(features)
    probs = [
        _hypergeom_pmf(MAX_NUMBER, ODD_POOL_COUNT, NUMBERS_PER_DRAW, k)
        for k in range(NUMBERS_PER_DRAW + 1)
    ]
    observed = [
        sum(1 for feat in features if feat.odd_count == k) for k in range(NUMBERS_PER_DRAW + 1)
    ]
    stat = sum(
        (obs - n_draws * prob) ** 2 / (n_draws * prob)
        for obs, prob in zip(observed, probs, strict=True)
    )
    df = NUMBERS_PER_DRAW
    p_val = float(chi2.sf(stat, df=df))
    return (
        "odd_even_split_gof",
        "Odd-number count follows Hypergeometric(45, 23, 6)",
        "chi2",
        stat,
        p_val,
        f"df={df} (bins 0..6), draws={n_draws}",
    )


def run_randomness_tests(
    draws: Sequence[Draw],
    *,
    alpha: float = DEFAULT_ALPHA,
) -> RandomnessReport:
    """Execute six randomness hypothesis tests with Holm-Bonferroni correction."""
    if not draws:
        msg = "draws must not be empty"
        raise ValueError(msg)
    if not 0.0 < alpha < 1.0:
        msg = f"alpha must be between 0 and 1, got {alpha}"
        raise ValueError(msg)

    ordered = sorted(draws, key=lambda d: d.round)
    features = extract_features(ordered)

    raw_results = [
        _main_uniformity_test(ordered),
        _bonus_uniformity_test(ordered),
        _sum_runs_test(features),
        _sum_lag1_autocorr_test(features),
        _repeat_count_test(features),
        _odd_even_test(features),
    ]
    adjusted_p = holm_bonferroni([row[4] for row in raw_results])

    tests = tuple(
        TestResult(
            name=name,
            hypothesis=hypothesis,
            statistic_name=stat_name,
            statistic=stat,
            p_value=raw_p,
            adjusted_p_value=adj_p,
            reject_h0=adj_p < alpha,
            detail=detail,
        )
        for (name, hypothesis, stat_name, stat, raw_p, detail), adj_p in zip(
            raw_results, adjusted_p, strict=True
        )
    )
    any_rejected = any(test.reject_h0 for test in tests)
    if any_rejected:
        conclusion = (
            f"At least one test rejected H0 after Holm-Bonferroni correction (alpha={alpha:.2f})."
        )
    else:
        conclusion = (
            "No test rejected H0 after Holm-Bonferroni correction "
            f"(alpha={alpha:.2f}); draws are consistent with i.i.d. uniform randomness."
        )

    return RandomnessReport(
        rounds=len(ordered),
        first_round=ordered[0].round,
        last_round=ordered[-1].round,
        alpha=alpha,
        tests=tests,
        any_rejected=any_rejected,
        conclusion=conclusion,
    )

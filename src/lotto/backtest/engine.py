"""Walk-forward backtest runner and paired sign-flip permutation test."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from lotto.backtest.strategies import DEFAULT_STRATEGIES, StrategyFn, random_strategy
from lotto.models import Draw
from lotto.scoring import rank
from lotto.stats.randomness import DEFAULT_ALPHA, holm_bonferroni

DEFAULT_WARMUP = 100
DEFAULT_GAMES_PER_ROUND = 5
DEFAULT_PERMUTATIONS = 2000
DEFAULT_SEED = 42
_TIE_TOL = 1e-12


@dataclass(frozen=True, slots=True)
class StrategyResult:
    """Aggregate out-of-sample performance for one strategy."""

    name: str
    is_baseline: bool
    mean_matches_per_game: float
    mean_matches_per_round: float
    diff_vs_random: float
    p_value: float
    adjusted_p_value: float
    significant_diff: bool
    rank_counts: dict[int, int]
    prize_hit_rate_pct: float


@dataclass(frozen=True, slots=True)
class BacktestReport:
    """Complete walk-forward comparison against uniform random tickets."""

    rounds_evaluated: int
    first_eval_round: int
    last_eval_round: int
    warmup: int
    games_per_round: int
    total_games_per_strategy: int
    n_permutations: int
    seed: int
    alpha: float
    results: tuple[StrategyResult, ...]
    any_beats_random: bool
    conclusion: str


def paired_permutation_test(
    diffs: np.ndarray,
    *,
    n_permutations: int,
    rng: np.random.Generator,
) -> tuple[float, float]:
    """Two-sided paired sign-flip permutation test on per-round score differences."""
    if len(diffs) == 0:
        msg = "diffs must not be empty"
        raise ValueError(msg)
    if n_permutations < 1:
        msg = f"n_permutations must be >= 1, got {n_permutations}"
        raise ValueError(msg)

    obs_mean = float(np.mean(diffs))
    signs = rng.choice(
        np.asarray([-1.0, 1.0], dtype=np.float64),
        size=(n_permutations, len(diffs)),
    )
    perm_means = (signs @ diffs) / len(diffs)
    extreme = int(np.sum(np.abs(perm_means) >= abs(obs_mean) - _TIE_TOL))
    p_value = (1 + extreme) / (n_permutations + 1)
    return obs_mean, p_value


def _score_tickets(
    tickets: Sequence[tuple[int, ...]],
    target: Draw,
    target_set: set[int],
    rank_counts: dict[int, int],
) -> int:
    total_matches = 0
    for ticket in tickets:
        total_matches += len(target_set.intersection(ticket))
        prize = rank(ticket, target)
        if prize is not None:
            rank_counts[prize] += 1
    return total_matches


def run_backtest(
    draws: Sequence[Draw],
    *,
    warmup: int = DEFAULT_WARMUP,
    games_per_round: int = DEFAULT_GAMES_PER_ROUND,
    n_permutations: int = DEFAULT_PERMUTATIONS,
    seed: int = DEFAULT_SEED,
    alpha: float = DEFAULT_ALPHA,
    strategies: Mapping[str, StrategyFn] | None = None,
) -> BacktestReport:
    """Evaluate strategies out-of-sample against uniform random sampling."""
    if warmup < 1:
        msg = f"warmup must be >= 1, got {warmup}"
        raise ValueError(msg)
    if games_per_round < 1:
        msg = f"games_per_round must be >= 1, got {games_per_round}"
        raise ValueError(msg)
    if n_permutations < 1:
        msg = f"n_permutations must be >= 1, got {n_permutations}"
        raise ValueError(msg)
    if not 0.0 < alpha < 1.0:
        msg = f"alpha must be between 0 and 1, got {alpha}"
        raise ValueError(msg)

    ordered = sorted(draws, key=lambda d: d.round)
    if len(ordered) <= warmup:
        msg = f"need more than warmup ({warmup}) draws, got {len(ordered)}"
        raise ValueError(msg)

    active = dict(DEFAULT_STRATEGIES if strategies is None else strategies)
    if not active:
        msg = "strategies must not be empty"
        raise ValueError(msg)

    strategy_names = list(active.keys())
    child_seeds = np.random.SeedSequence(seed).spawn(len(strategy_names) + 2)
    baseline_rng = np.random.default_rng(child_seeds[0])
    strategy_rngs = {
        name: np.random.default_rng(child_seeds[idx + 1]) for idx, name in enumerate(strategy_names)
    }
    perm_rng = np.random.default_rng(child_seeds[-1])

    eval_count = len(ordered) - warmup
    total_games = eval_count * games_per_round
    draw_sets = [set(d.numbers) for d in ordered]

    baseline_scores = np.zeros(eval_count, dtype=np.float64)
    baseline_ranks = dict.fromkeys(range(1, 6), 0)
    strat_scores = {name: np.zeros(eval_count, dtype=np.float64) for name in strategy_names}
    strat_ranks = {name: dict.fromkeys(range(1, 6), 0) for name in strategy_names}

    for step, idx in enumerate(range(warmup, len(ordered))):
        history = ordered[:idx]
        target = ordered[idx]
        target_set = draw_sets[idx]

        base_tickets = random_strategy(history, games_per_round, baseline_rng)
        baseline_scores[step] = _score_tickets(base_tickets, target, target_set, baseline_ranks)

        for name in strategy_names:
            tickets = active[name](history, games_per_round, strategy_rngs[name])
            strat_scores[name][step] = _score_tickets(
                tickets,
                target,
                target_set,
                strat_ranks[name],
            )

    baseline_round_mean = float(np.mean(baseline_scores))
    baseline_result = StrategyResult(
        name="random",
        is_baseline=True,
        mean_matches_per_game=baseline_round_mean / games_per_round,
        mean_matches_per_round=baseline_round_mean,
        diff_vs_random=0.0,
        p_value=1.0,
        adjusted_p_value=1.0,
        significant_diff=False,
        rank_counts=baseline_ranks,
        prize_hit_rate_pct=100.0 * sum(baseline_ranks.values()) / total_games,
    )

    raw_diffs: list[float] = []
    raw_p_values: list[float] = []
    for name in strategy_names:
        diff_arr = strat_scores[name] - baseline_scores
        obs_diff, p_val = paired_permutation_test(
            diff_arr,
            n_permutations=n_permutations,
            rng=perm_rng,
        )
        raw_diffs.append(obs_diff)
        raw_p_values.append(p_val)

    adjusted_p_values = holm_bonferroni(raw_p_values)
    results: list[StrategyResult] = [baseline_result]
    for name, diff, p_val, adj_p in zip(
        strategy_names,
        raw_diffs,
        raw_p_values,
        adjusted_p_values,
        strict=True,
    ):
        round_mean = float(np.mean(strat_scores[name]))
        ranks = strat_ranks[name]
        results.append(
            StrategyResult(
                name=name,
                is_baseline=False,
                mean_matches_per_game=round_mean / games_per_round,
                mean_matches_per_round=round_mean,
                diff_vs_random=diff,
                p_value=p_val,
                adjusted_p_value=adj_p,
                significant_diff=adj_p < alpha,
                rank_counts=ranks,
                prize_hit_rate_pct=100.0 * sum(ranks.values()) / total_games,
            )
        )

    any_beats_random = any(
        res.significant_diff and res.diff_vs_random > 0.0 for res in results if not res.is_baseline
    )
    if any_beats_random:
        conclusion = (
            "At least one strategy outperformed uniform random sampling after "
            f"Holm-Bonferroni correction (alpha={alpha:.2f})."
        )
    else:
        conclusion = (
            "No strategy outperformed uniform random sampling after "
            f"Holm-Bonferroni correction (alpha={alpha:.2f}); observed edge is zero."
        )

    return BacktestReport(
        rounds_evaluated=eval_count,
        first_eval_round=ordered[warmup].round,
        last_eval_round=ordered[-1].round,
        warmup=warmup,
        games_per_round=games_per_round,
        total_games_per_strategy=total_games,
        n_permutations=n_permutations,
        seed=seed,
        alpha=alpha,
        results=tuple(results),
        any_beats_random=any_beats_random,
        conclusion=conclusion,
    )

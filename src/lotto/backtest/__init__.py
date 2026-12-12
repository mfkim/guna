"""Walk-forward strategy backtesting and permutation testing for Korean Lotto 6/45."""

from lotto.backtest.engine import (
    DEFAULT_GAMES_PER_ROUND,
    DEFAULT_PERMUTATIONS,
    DEFAULT_SEED,
    DEFAULT_WARMUP,
    BacktestReport,
    StrategyResult,
    paired_permutation_test,
    run_backtest,
)
from lotto.backtest.strategies import (
    DEFAULT_STRATEGIES,
    StrategyFn,
    cold_strategy,
    hot_strategy,
    passes_structural_filter,
    random_strategy,
    recent_hot_strategy,
    structural_strategy,
)

__all__ = [
    "DEFAULT_GAMES_PER_ROUND",
    "DEFAULT_PERMUTATIONS",
    "DEFAULT_SEED",
    "DEFAULT_STRATEGIES",
    "DEFAULT_WARMUP",
    "BacktestReport",
    "StrategyFn",
    "StrategyResult",
    "cold_strategy",
    "hot_strategy",
    "paired_permutation_test",
    "passes_structural_filter",
    "random_strategy",
    "recent_hot_strategy",
    "run_backtest",
    "structural_strategy",
]

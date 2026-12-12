"""Selection strategies evaluated against uniform random sampling."""

from collections.abc import Callable, Sequence
from itertools import pairwise

import numpy as np

from lotto.models import MAX_NUMBER, MIN_NUMBER, NUMBERS_PER_DRAW, Draw

ALL_NUMBERS = np.arange(MIN_NUMBER, MAX_NUMBER + 1, dtype=np.int64)
POOL_SIZE = 15
RECENT_WINDOW = 20
BIRTHDAY_MAX = 31


type StrategyFn = Callable[
    [Sequence[Draw], int, np.random.Generator],
    list[tuple[int, ...]],
]


def _sample_from_pool(pool: np.ndarray, rng: np.random.Generator) -> tuple[int, ...]:
    chosen = rng.choice(pool, size=NUMBERS_PER_DRAW, replace=False)
    return tuple(sorted(int(x) for x in chosen))


def _ranked_pool(history: Sequence[Draw], *, ascending: bool) -> np.ndarray:
    counts = dict.fromkeys(range(MIN_NUMBER, MAX_NUMBER + 1), 0)
    for draw in history:
        for num in draw.numbers:
            counts[num] += 1
    ordered = sorted(
        counts.items(),
        key=lambda kv: (kv[1], kv[0]) if ascending else (-kv[1], kv[0]),
    )
    return np.asarray([num for num, _ in ordered[:POOL_SIZE]], dtype=np.int64)


def passes_structural_filter(numbers: tuple[int, ...]) -> bool:
    """Check whether a 6-number ticket satisfies the kickoff structural criteria."""
    total = sum(numbers)
    if not 100 <= total <= 175:
        return False
    odd_count = sum(1 for n in numbers if n % 2 == 1)
    if not 2 <= odd_count <= 4:
        return False
    consec = sum(1 for a, b in pairwise(numbers) if b - a == 1)
    if consec > 1:
        return False
    above_31 = sum(1 for n in numbers if n > BIRTHDAY_MAX)
    return above_31 >= 2


def random_strategy(
    history: Sequence[Draw],
    games: int,
    rng: np.random.Generator,
) -> list[tuple[int, ...]]:
    """Baseline: uniform random 6-of-45 tickets."""
    _ = history
    return [_sample_from_pool(ALL_NUMBERS, rng) for _ in range(games)]


def hot_strategy(
    history: Sequence[Draw],
    games: int,
    rng: np.random.Generator,
) -> list[tuple[int, ...]]:
    """Sample from the top 15 most frequent historical numbers."""
    pool = _ranked_pool(history, ascending=False)
    return [_sample_from_pool(pool, rng) for _ in range(games)]


def cold_strategy(
    history: Sequence[Draw],
    games: int,
    rng: np.random.Generator,
) -> list[tuple[int, ...]]:
    """Sample from the bottom 15 least frequent historical numbers."""
    pool = _ranked_pool(history, ascending=True)
    return [_sample_from_pool(pool, rng) for _ in range(games)]


def recent_hot_strategy(
    history: Sequence[Draw],
    games: int,
    rng: np.random.Generator,
) -> list[tuple[int, ...]]:
    """Sample from the top 15 most frequent numbers in the last 20 draws."""
    pool = _ranked_pool(history[-RECENT_WINDOW:], ascending=False)
    return [_sample_from_pool(pool, rng) for _ in range(games)]


def structural_strategy(
    history: Sequence[Draw],
    games: int,
    rng: np.random.Generator,
) -> list[tuple[int, ...]]:
    """Rejection-sample uniform tickets passing the structural filter."""
    _ = history
    picked: list[tuple[int, ...]] = []
    while len(picked) < games:
        candidate = _sample_from_pool(ALL_NUMBERS, rng)
        if passes_structural_filter(candidate):
            picked.append(candidate)
    return picked


DEFAULT_STRATEGIES: dict[str, StrategyFn] = {
    "hot": hot_strategy,
    "cold": cold_strategy,
    "recent_hot": recent_hot_strategy,
    "structural": structural_strategy,
}

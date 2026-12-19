"""Anti-crowding game generator backed by sales-normalized Ridge regression.

Every 6-number ticket has the exact same 1st-prize probability (1 / 8,145,060).
This module models *human ticket popularity* (prize-splitting risk) by fitting
a Ridge regression on the empirical crowding ratio:

    crowding_ratio = actual_first_winners / expected_first_winners_under_uniform

where expected winners are computed from official round sales and historical
ticket price (2,000 KRW for rounds 1..87, 1,000 KRW from round 88 onward).
"""

import itertools
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from lotto.db.models import DrawRow
from lotto.models import MAX_NUMBER, NUMBERS_PER_DRAW

TOTAL_COMBINATIONS = 8_145_060
LEGACY_PRICE_LAST_ROUND = 87
LEGACY_TICKET_PRICE_KRW = 2_000
CURRENT_TICKET_PRICE_KRW = 1_000
THEORETICAL_SUM_MEAN = 138.0
THEORETICAL_SUM_STD = 30.7
MIN_TRAINING_ROUNDS = 30

DEFAULT_N_GAMES = 5
DEFAULT_POOL_SIZE = 2_000
DEFAULT_RIDGE_ALPHA = 10.0
DEFAULT_SEED = 42

FEATURE_NAMES: tuple[str, ...] = (
    "birthday_count",
    "low_month_count",
    "consecutive_pairs",
    "same_last_digit_pairs",
    "sum_deviation",
    "span",
    "slip_col_max",
)

HEURISTIC_WEIGHTS: tuple[float, ...] = (
    0.18,  # birthday_count (<=31) increases crowding
    0.12,  # low_month_count (<=12) increases crowding
    -0.06,  # consecutive pairs are slightly avoided by manual players
    0.04,  # repeated endings mildly crowded
    -0.05,  # extreme sums slightly less crowded
    -0.04,  # wider spread slightly less crowded
    0.10,  # vertical OMR slip column clusters increase crowding
)

DISCLAIMER = (
    "모든 로또 6/45 조합의 1등 당첨 확률은 1/8,145,060으로 완전히 동일합니다. "
    "안티크라우딩 모델은 당첨 확률을 높이지 않으며, 당첨 시 1등 당첨금을 "
    "다른 수동 구매자와 덜 나누도록 인기 패턴을 회피하는 조합을 선별합니다."
)


@dataclass(frozen=True, slots=True)
class CrowdingModel:
    """Standardized linear model predicting sales-normalized crowding ratio."""

    strategy: str
    trained_rounds: int
    r2: float | None
    intercept: float
    means: tuple[float, ...]
    stds: tuple[float, ...]
    weights: tuple[float, ...]

    def predict_batch(self, feature_matrix: np.ndarray) -> np.ndarray:
        """Predict crowding ratios for a 2D array of shape (n_samples, n_features)."""
        means = np.asarray(self.means, dtype=np.float64)
        stds = np.asarray(self.stds, dtype=np.float64)
        weights = np.asarray(self.weights, dtype=np.float64)
        standardized = (feature_matrix - means) / stds
        raw = self.intercept + standardized @ weights
        return np.clip(raw, 0.05, 10.0)

    def feature_weight_map(self) -> dict[str, float]:
        """Return rounded standardized weights keyed by feature name."""
        return {
            name: round(float(weight), 4)
            for name, weight in zip(FEATURE_NAMES, self.weights, strict=True)
        }


@dataclass(frozen=True, slots=True)
class RecommendedGame:
    """One recommended 6-number ticket with crowding diagnostics."""

    numbers: tuple[int, ...]
    predicted_crowding_ratio: float
    birthday_count: int
    high_number_count: int
    consecutive_pairs: int
    total_sum: int
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RecommendationResult:
    """Full recommendation batch with model transparency metadata."""

    strategy: str
    trained_rounds: int
    model_r2: float | None
    pool_size: int
    seed: int
    feature_weights: dict[str, float]
    games: tuple[RecommendedGame, ...]
    disclaimer: str


def ticket_price_krw(round_no: int) -> int:
    """Return official ticket price in KRW for ``round_no``."""
    return (
        LEGACY_TICKET_PRICE_KRW if round_no <= LEGACY_PRICE_LAST_ROUND else CURRENT_TICKET_PRICE_KRW
    )


def crowding_ratio(round_no: int, total_sales_amount: int, first_winners: int) -> float:
    """Compute actual / expected 1st-place winners normalized by round ticket volume."""
    if total_sales_amount <= 0:
        msg = f"total_sales_amount must be > 0, got {total_sales_amount}"
        raise ValueError(msg)
    tickets = total_sales_amount / ticket_price_krw(round_no)
    expected_winners = tickets / TOTAL_COMBINATIONS
    return first_winners / expected_winners


def combination_features(numbers: Sequence[int]) -> tuple[float, ...]:
    """Extract 7 crowding-related features from a sorted 6-number combination."""
    ordered = tuple(sorted(numbers))
    birthday_count = float(sum(1 for n in ordered if n <= 31))
    low_month_count = float(sum(1 for n in ordered if n <= 12))
    consecutive_pairs = float(sum(1 for a, b in itertools.pairwise(ordered) if b - a == 1))
    endings = Counter(n % 10 for n in ordered)
    same_last_digit_pairs = float(sum(c * (c - 1) // 2 for c in endings.values()))
    sum_deviation = abs(sum(ordered) - THEORETICAL_SUM_MEAN) / THEORETICAL_SUM_STD
    span = float(ordered[-1] - ordered[0])
    slip_cols = Counter((n - 1) % 7 for n in ordered)
    slip_col_max = float(max(slip_cols.values()))
    return (
        birthday_count,
        low_month_count,
        consecutive_pairs,
        same_last_digit_pairs,
        sum_deviation,
        span,
        slip_col_max,
    )


def fit_crowding_model(
    draws: Sequence[DrawRow],
    *,
    ridge_alpha: float = DEFAULT_RIDGE_ALPHA,
) -> CrowdingModel:
    """Fit Ridge regression on sales-normalized crowding ratios (fallback to heuristic)."""
    if ridge_alpha <= 0:
        msg = f"ridge_alpha must be > 0, got {ridge_alpha}"
        raise ValueError(msg)

    rows = [
        d
        for d in draws
        if d.total_sales_amount is not None
        and d.total_sales_amount > 0
        and d.first_winners is not None
    ]
    if len(rows) < MIN_TRAINING_ROUNDS:
        return CrowdingModel(
            strategy="anti_crowding_heuristic_v1",
            trained_rounds=len(rows),
            r2=None,
            intercept=1.0,
            means=(4.13, 1.60, 0.67, 1.15, 0.80, 32.0, 2.0),
            stds=(1.05, 0.95, 0.72, 0.90, 0.60, 6.5, 0.65),
            weights=HEURISTIC_WEIGHTS,
        )

    x_mat = np.asarray(
        [combination_features((d.n1, d.n2, d.n3, d.n4, d.n5, d.n6)) for d in rows],
        dtype=np.float64,
    )
    y_vec = np.asarray(
        [crowding_ratio(d.round, d.total_sales_amount or 0, d.first_winners or 0) for d in rows],
        dtype=np.float64,
    )

    means = x_mat.mean(axis=0)
    stds = np.where(x_mat.std(axis=0) > 1e-12, x_mat.std(axis=0), 1.0)
    z_mat = (x_mat - means) / stds

    y_mean = float(y_vec.mean())
    y_centered = y_vec - y_mean
    n_feat = z_mat.shape[1]
    weights = np.linalg.solve(
        z_mat.T @ z_mat + ridge_alpha * np.eye(n_feat, dtype=np.float64),
        z_mat.T @ y_centered,
    )

    y_pred = y_mean + z_mat @ weights
    ss_tot = float(np.sum((y_vec - y_mean) ** 2))
    ss_res = float(np.sum((y_vec - y_pred) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0

    return CrowdingModel(
        strategy="anti_crowding_ridge_v1",
        trained_rounds=len(rows),
        r2=round(r2, 4),
        intercept=y_mean,
        means=tuple(float(v) for v in means),
        stds=tuple(float(v) for v in stds),
        weights=tuple(float(v) for v in weights),
    )


def crowding_tier_label(ratio: float) -> str:
    """Convert predicted crowding ratio into a concise Korean label."""
    if ratio < 0.90:
        return "독식 유리"
    if ratio <= 1.15:
        return "보통"
    return "인기 집중"


def explain_crowding(numbers: tuple[int, ...], ratio: float) -> tuple[str, ...]:
    """Generate concise Korean explanations of a ticket's crowding profile."""
    reasons: list[str] = []
    high_cnt = sum(1 for n in numbers if n > 31)
    low_month = sum(1 for n in numbers if n <= 12)
    consec = sum(1 for a, b in itertools.pairwise(numbers) if b - a == 1)
    max_col = max(Counter((n - 1) % 7 for n in numbers).values())

    if high_cnt >= 3:
        reasons.append(f"32~45 고번호 {high_cnt}개 포함 (생일 번호 편중 회피)")
    if low_month >= 3:
        reasons.append(f"1~12 월 번호 {low_month}개 집중 (당첨자 쏠림 주의)")
    elif low_month <= 1:
        reasons.append(f"1~12 월 번호 {low_month}개로 억제")
    if consec >= 1:
        reasons.append(f"연속번호 {consec}쌍 포함 (수동 기피 패턴)")
    if max_col >= 3:
        reasons.append(f"OMR 세로줄 {max_col}개 몰림 (인기 마킹 주의)")
    if not reasons:
        reasons.append(f"예상 혼잡도 {ratio:.2f}x (평균 1.00x 기준)")
    return tuple(reasons)


def _explain_game(numbers: tuple[int, ...], pred_ratio: float) -> tuple[str, ...]:
    reasons: list[str] = []
    high_cnt = sum(1 for n in numbers if n > 31)
    low_month = sum(1 for n in numbers if n <= 12)
    consec = sum(1 for a, b in itertools.pairwise(numbers) if b - a == 1)
    max_col = max(Counter((n - 1) % 7 for n in numbers).values())

    if high_cnt >= 3:
        reasons.append(f"32~45 고번호 {high_cnt}개 포함(생일 번호 편중 회피)")
    if low_month <= 1:
        reasons.append(f"1~12 월 번호 {low_month}개로 억제")
    if consec >= 1:
        reasons.append(f"연속번호 {consec}쌍 포함(수동 기피 패턴 활용)")
    if max_col <= 2:
        reasons.append("OMR 용지 세로줄 쏠림 없음")
    if not reasons:
        reasons.append(f"예상 크라우딩 지수 {pred_ratio:.2f}x (평균 1.00x 대비 저혼잡)")
    return tuple(reasons)


def generate_anti_crowding_games(
    draws: Sequence[DrawRow],
    *,
    n_games: int = DEFAULT_N_GAMES,
    pool_size: int = DEFAULT_POOL_SIZE,
    seed: int = DEFAULT_SEED,
    max_overlap: int = 2,
) -> RecommendationResult:
    """Sample uniform candidate tickets and select the least crowded diverse set."""
    if not 1 <= n_games <= 10:
        msg = f"n_games must be between 1 and 10, got {n_games}"
        raise ValueError(msg)
    if pool_size < n_games * 10:
        msg = f"pool_size must be >= {n_games * 10}, got {pool_size}"
        raise ValueError(msg)

    model = fit_crowding_model(draws)
    rng = np.random.default_rng(seed)

    candidates: list[tuple[int, ...]] = []
    seen: set[tuple[int, ...]] = set()
    while len(candidates) < pool_size:
        draw = tuple(
            int(v)
            for v in np.sort(rng.choice(MAX_NUMBER, size=NUMBERS_PER_DRAW, replace=False) + 1)
        )
        if draw not in seen:
            seen.add(draw)
            candidates.append(draw)

    feat_matrix = np.asarray([combination_features(c) for c in candidates], dtype=np.float64)
    scores = model.predict_batch(feat_matrix)
    order = np.argsort(scores, kind="mergesort")

    selected_indices: list[int] = []
    selected_sets: list[set[int]] = []
    for idx_np in order:
        idx = int(idx_np)
        cand_set = set(candidates[idx])
        if all(len(cand_set & prev) <= max_overlap for prev in selected_sets):
            selected_indices.append(idx)
            selected_sets.append(cand_set)
            if len(selected_indices) == n_games:
                break

    if len(selected_indices) < n_games:
        picked = set(selected_indices)
        remaining = [int(i) for i in order if int(i) not in picked]
        selected_indices.extend(remaining[: n_games - len(selected_indices)])

    games = tuple(
        RecommendedGame(
            numbers=candidates[idx],
            predicted_crowding_ratio=round(float(scores[idx]), 3),
            birthday_count=sum(1 for n in candidates[idx] if n <= 31),
            high_number_count=sum(1 for n in candidates[idx] if n > 31),
            consecutive_pairs=sum(
                1 for a, b in zip(candidates[idx], candidates[idx][1:], strict=False) if b - a == 1
            ),
            total_sum=sum(candidates[idx]),
            reasons=_explain_game(candidates[idx], float(scores[idx])),
        )
        for idx in selected_indices
    )

    return RecommendationResult(
        strategy=model.strategy,
        trained_rounds=model.trained_rounds,
        model_r2=model.r2,
        pool_size=pool_size,
        seed=seed,
        feature_weights=model.feature_weight_map(),
        games=games,
        disclaimer=DISCLAIMER,
    )

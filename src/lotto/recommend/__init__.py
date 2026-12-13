"""Sales-normalized anti-crowding recommendation model."""

from lotto.recommend.anticrowding import (
    DEFAULT_N_GAMES,
    DEFAULT_POOL_SIZE,
    DEFAULT_RIDGE_ALPHA,
    DEFAULT_SEED,
    CrowdingModel,
    RecommendationResult,
    RecommendedGame,
    combination_features,
    crowding_ratio,
    fit_crowding_model,
    generate_anti_crowding_games,
)

__all__ = [
    "DEFAULT_N_GAMES",
    "DEFAULT_POOL_SIZE",
    "DEFAULT_RIDGE_ALPHA",
    "DEFAULT_SEED",
    "CrowdingModel",
    "RecommendationResult",
    "RecommendedGame",
    "combination_features",
    "crowding_ratio",
    "fit_crowding_model",
    "generate_anti_crowding_games",
]

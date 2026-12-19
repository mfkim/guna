"""Pydantic v2 contract schemas exported to OpenAPI 3.1."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from lotto.models import MAX_NUMBER, MIN_NUMBER, NUMBERS_PER_DRAW


class HealthResponse(BaseModel):
    status: str
    database: str | None = None
    latest_round: int | None = None


class DrawDetail(BaseModel):
    round: int
    drawn_on: date
    numbers: list[int]
    bonus: int
    total_sales_amount: int | None = None
    first_winners: int | None = None
    first_prize_amount: int | None = None
    first_auto_winners: int | None = None
    first_manual_winners: int | None = None
    first_semi_auto_winners: int | None = None
    second_winners: int | None = None
    second_prize_amount: int | None = None
    third_winners: int | None = None
    third_prize_amount: int | None = None
    fourth_winners: int | None = None
    fifth_winners: int | None = None


class DrawListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[DrawDetail]


class FeatureSummarySchema(BaseModel):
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
    number_counts: dict[int, int]
    bonus_counts: dict[int, int]


class HypothesisTestSchema(BaseModel):
    name: str
    statistic_name: str
    statistic: float
    p_value: float
    adjusted_p_value: float
    reject_h0: bool
    detail: str


class RandomnessReportSchema(BaseModel):
    rounds: int
    alpha: float
    any_rejected: bool
    tests: list[HypothesisTestSchema]
    conclusion: str


class OverviewAnalyticsResponse(BaseModel):
    as_of_round: int
    cached: bool
    summary: FeatureSummarySchema
    randomness: RandomnessReportSchema


class StrategyResultSchema(BaseModel):
    name: str
    is_baseline: bool
    total_games: int
    mean_matches_per_game: float
    diff_vs_random: float
    p_value: float
    adjusted_p_value: float
    significant_diff: bool
    prize_hit_rate_pct: float
    rank_counts: dict[int, int]


class BacktestReportSchema(BaseModel):
    first_eval_round: int
    last_eval_round: int
    rounds_evaluated: int
    warmup: int
    games_per_round: int
    total_games_per_strategy: int
    n_permutations: int
    seed: int
    alpha: float
    any_significant: bool
    results: list[StrategyResultSchema]
    conclusion: str


class BacktestAnalyticsResponse(BaseModel):
    as_of_round: int
    cached: bool
    backtest: BacktestReportSchema


class SnapshotRefreshResponse(BaseModel):
    as_of_round: int
    refreshed_keys: list[str]


class RetailerRankingSchema(BaseModel):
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


class RegionStatSchema(BaseModel):
    region: str
    rank1_wins: int
    rank2_wins: int
    unique_shops: int
    auto_rank1_share_pct: float


class MultiManualAlertSchema(BaseModel):
    round: int
    retailer_id: str
    name: str
    region: str
    win_count: int


class PrizeCrowdingSchema(BaseModel):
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


class RetailerSummaryResponse(BaseModel):
    rounds_covered: int
    first_round: int
    last_round: int
    region_filter: str | None
    total_rank1_wins: int
    total_rank2_wins: int
    online_rank1_wins: int
    online_rank2_wins: int
    auto_rank1_share_pct: float
    top_offline_all: list[RetailerRankingSchema]
    recent_window: int
    top_offline_recent: list[RetailerRankingSchema]
    regions: list[RegionStatSchema]
    multi_manual_alerts: list[MultiManualAlertSchema]
    prize_crowding: PrizeCrowdingSchema | None


class RetailerMapPoint(BaseModel):
    retailer_id: str
    name: str
    region: str
    district: str | None
    address: str
    status: str
    latitude: float
    longitude: float
    rank1_wins: int
    rank2_wins: int
    last_win_round: int


class RetailerMapResponse(BaseModel):
    total: int
    region_filter: str | None
    points: list[RetailerMapPoint]


class RetailerWinEventSchema(BaseModel):
    round: int
    rank: int
    purchase_type: str
    win_count: int


class RetailerDetailResponse(BaseModel):
    retailer_id: str
    name: str
    address: str
    road_address: str | None
    region: str
    district: str | None
    phone: str | None
    status: str
    is_online: bool
    latitude: float | None
    longitude: float | None
    rank1_wins: int
    rank2_wins: int
    events: list[RetailerWinEventSchema]


class RecommendationRequest(BaseModel):
    n_games: int = Field(default=5, ge=1, le=10)
    pool_size: int = Field(default=2000, ge=100, le=10000)
    seed: int = Field(default=42, ge=0, le=2_147_483_647)


class RecommendedGameSchema(BaseModel):
    numbers: list[int]
    predicted_crowding_ratio: float
    birthday_count: int
    high_number_count: int
    consecutive_pairs: int
    total_sum: int
    reasons: list[str]


class RecommendationResponse(BaseModel):
    strategy: str
    trained_rounds: int
    model_r2: float | None
    pool_size: int
    seed: int
    feature_weights: dict[str, float]
    games: list[RecommendedGameSchema]
    disclaimer: str


class PredictionCreateRequest(BaseModel):
    round: int = Field(ge=1)
    label: str = Field(min_length=1, max_length=100)
    strategy: str = Field(default="anti_crowding_ridge_v1", min_length=1, max_length=64)
    games: list[list[int]] = Field(min_length=1, max_length=10)
    metadata: dict[str, object] = Field(default_factory=dict)

    @field_validator("games")
    @classmethod
    def validate_games(cls, games: list[list[int]]) -> list[list[int]]:
        normalized: list[list[int]] = []
        for idx, game in enumerate(games):
            if len(game) != NUMBERS_PER_DRAW:
                msg = f"game {idx + 1} must have exactly {NUMBERS_PER_DRAW} numbers"
                raise ValueError(msg)
            if len(set(game)) != NUMBERS_PER_DRAW:
                msg = f"game {idx + 1} has duplicate numbers"
                raise ValueError(msg)
            if any(n < MIN_NUMBER or n > MAX_NUMBER for n in game):
                msg = f"game {idx + 1} numbers must be between {MIN_NUMBER} and {MAX_NUMBER}"
                raise ValueError(msg)
            normalized.append(sorted(game))
        return normalized


class ScoredGameSchema(BaseModel):
    game_label: str
    numbers: list[int]
    matches: int | None = None
    rank: int | None = None
    result_label: str


class PredictionResponse(BaseModel):
    id: int
    round: int
    label: str
    strategy: str
    created_at: datetime
    metadata: dict[str, object]
    scored: bool
    winning_numbers: list[int] | None = None
    bonus_number: int | None = None
    games: list[ScoredGameSchema]


class PredictionListResponse(BaseModel):
    total: int
    items: list[PredictionResponse]


def _validate_six_unique_numbers(numbers: list[int], *, context: str = "numbers") -> list[int]:
    if len(numbers) != NUMBERS_PER_DRAW:
        msg = f"{context} must have exactly {NUMBERS_PER_DRAW} numbers"
        raise ValueError(msg)
    if len(set(numbers)) != NUMBERS_PER_DRAW:
        msg = f"{context} has duplicate numbers"
        raise ValueError(msg)
    if any(n < MIN_NUMBER or n > MAX_NUMBER for n in numbers):
        msg = f"{context} must be between {MIN_NUMBER} and {MAX_NUMBER}"
        raise ValueError(msg)
    return sorted(numbers)


class QrScanRequest(BaseModel):
    qr_payload: str = Field(min_length=1, max_length=500)


class ManualTicketCheckRequest(BaseModel):
    round: int = Field(ge=1)
    games: list[list[int]] = Field(min_length=1, max_length=5)

    @field_validator("games")
    @classmethod
    def validate_games(cls, games: list[list[int]]) -> list[list[int]]:
        return [
            _validate_six_unique_numbers(game, context=f"game {idx + 1}")
            for idx, game in enumerate(games)
        ]


class ScoredTicketGameSchema(BaseModel):
    game_label: str
    purchase_type: str
    numbers: list[int]
    matched_numbers: list[int]
    bonus_matched: bool
    rank: int | None = None
    result_label: str
    gross_prize_krw: int
    tax_krw: int
    net_prize_krw: int
    prize_is_estimated: bool


class TicketCheckResponse(BaseModel):
    round: int
    status: str
    drawn_on: date | None = None
    scheduled_draw_date: date
    claim_deadline: date | None = None
    winning_numbers: list[int] | None = None
    bonus_number: int | None = None
    ticket_fingerprint: str | None = None
    has_tr_code: bool
    total_cost_krw: int
    total_gross_prize_krw: int
    total_tax_krw: int
    total_net_prize_krw: int
    best_rank: int | None = None
    win_count: int
    games: list[ScoredTicketGameSchema]


class TimeMachineRequest(BaseModel):
    numbers: list[int] = Field(min_length=NUMBERS_PER_DRAW, max_length=NUMBERS_PER_DRAW)
    start_round: int | None = Field(default=None, ge=1)
    end_round: int | None = Field(default=None, ge=1)

    @field_validator("numbers")
    @classmethod
    def validate_numbers(cls, numbers: list[int]) -> list[int]:
        return _validate_six_unique_numbers(numbers)


class TimeMachineHitSchema(BaseModel):
    round: int
    drawn_on: date
    rank: int
    matched_numbers: list[int]
    bonus_matched: bool
    gross_prize_krw: int
    net_prize_krw: int
    prize_is_estimated: bool


class TimeMachineResponse(BaseModel):
    numbers: list[int]
    first_round: int
    last_round: int
    rounds_simulated: int
    total_spent_krw: int
    total_gross_prize_krw: int
    total_net_prize_krw: int
    net_profit_krw: int
    roi_pct: float
    best_rank: int | None = None
    total_hits: int
    used_estimated_prizes: bool
    rank_counts: dict[int, int]
    top_hits: list[TimeMachineHitSchema]
    predicted_crowding_ratio: float
    crowding_label: str
    crowding_reasons: list[str]
    share_headline: str


class LuckyRecommendRequest(BaseModel):
    mode: str = Field(pattern="^(saju|dream|mood)$")
    n_games: int = Field(default=5, ge=1, le=5)
    target_round: int | None = Field(default=None, ge=1)
    reroll_nonce: int = Field(default=0, ge=0, le=100_000)
    birth_date: date | None = None
    birth_time: str | None = Field(default=None, max_length=5)
    calendar_type: str = Field(default="solar", pattern="^(solar|lunar)$")
    dream_keywords: list[str] = Field(default_factory=list, max_length=5)
    dream_text: str | None = Field(default=None, max_length=200)
    mood: str | None = Field(default=None, max_length=32)
    mood_note: str | None = Field(default=None, max_length=120)


class SajuProfileSchema(BaseModel):
    birth_date: date
    birth_time: str | None = None
    calendar_type: str
    year_pillar: str
    month_pillar: str
    day_pillar: str
    hour_pillar: str | None = None
    element_counts: dict[str, int]
    dominant_element: str
    balancing_element: str
    lucky_digits: list[int]
    summary: str


class LuckyGameSchema(BaseModel):
    numbers: list[int]
    predicted_crowding_ratio: float
    crowding_label: str
    total_sum: int
    odd_count: int
    high_number_count: int
    reasons: list[str]


class LuckyRecommendResponse(BaseModel):
    mode: str
    target_round: int
    reroll_nonce: int
    headline: str
    story: str
    anchor_numbers: list[int]
    saju_profile: SajuProfileSchema | None = None
    games: list[LuckyGameSchema]
    disclaimer: str


class DreamPresetSchema(BaseModel):
    code: str
    label: str
    meaning: str
    anchor_numbers: list[int]


class MoodPresetSchema(BaseModel):
    code: str
    label: str
    emoji: str
    tagline: str
    story: str
    anchor_numbers: list[int]


class LuckyPresetsResponse(BaseModel):
    dreams: list[DreamPresetSchema]
    moods: list[MoodPresetSchema]

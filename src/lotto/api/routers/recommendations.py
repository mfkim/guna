"""Anti-crowding game generator and pre-registration ledger endpoints."""

from dataclasses import asdict
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.deps import get_session
from lotto.api.errors import ApiError
from lotto.api.schemas import (
    DreamPresetSchema,
    LuckyPresetsResponse,
    LuckyRecommendRequest,
    LuckyRecommendResponse,
    MoodPresetSchema,
    PredictionCreateRequest,
    PredictionListResponse,
    PredictionResponse,
    RecommendationRequest,
    RecommendationResponse,
)
from lotto.api.services import create_prediction, list_predictions
from lotto.db.models import DrawRow
from lotto.recommend import (
    DREAM_PRESETS,
    MOOD_PRESETS,
    generate_anti_crowding_games,
    generate_lucky_recommendations,
)

router = APIRouter(prefix="/api/v1", tags=["recommendations"])


@router.post(
    "/recommendations/generate",
    response_model=RecommendationResponse,
    operation_id="generateRecommendations",
)
async def generate_recommendations(
    body: RecommendationRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RecommendationResponse:
    """Generate a diverse set of anti-crowding 6-number tickets."""
    draws = list((await session.scalars(select(DrawRow).order_by(DrawRow.round))).all())
    result = generate_anti_crowding_games(
        draws,
        n_games=body.n_games,
        pool_size=body.pool_size,
        seed=body.seed,
    )
    return RecommendationResponse.model_validate(asdict(result))


@router.post(
    "/recommendations/lucky",
    response_model=LuckyRecommendResponse,
    operation_id="generateLuckyRecommendations",
)
async def generate_lucky(
    body: LuckyRecommendRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LuckyRecommendResponse:
    """Generate Saju, dream, or mood-based picks with anti-crowding diagnostics."""
    draws = list((await session.scalars(select(DrawRow).order_by(DrawRow.round))).all())
    try:
        result = generate_lucky_recommendations(
            draws,
            mode=cast(Literal["saju", "dream", "mood"], body.mode),
            n_games=body.n_games,
            target_round=body.target_round,
            reroll_nonce=body.reroll_nonce,
            birth_date=body.birth_date,
            birth_time=body.birth_time,
            calendar_type=cast(Literal["solar", "lunar"], body.calendar_type),
            dream_keywords=body.dream_keywords,
            dream_text=body.dream_text,
            mood=body.mood,
            mood_note=body.mood_note,
        )
    except ValueError as exc:
        raise ApiError(
            422,
            "Invalid lucky request",
            str(exc),
            error_type="urn:lotto:error:invalid-lucky-request",
        ) from exc
    return LuckyRecommendResponse.model_validate(asdict(result))


@router.get(
    "/recommendations/lucky/presets",
    response_model=LuckyPresetsResponse,
    operation_id="getLuckyPresets",
)
async def get_lucky_presets() -> LuckyPresetsResponse:
    """Return available dream symbols and mood presets for Lucky Studio."""
    return LuckyPresetsResponse(
        dreams=[DreamPresetSchema.model_validate(asdict(p)) for p in DREAM_PRESETS],
        moods=[MoodPresetSchema.model_validate(asdict(p)) for p in MOOD_PRESETS],
    )


@router.get(
    "/predictions",
    response_model=PredictionListResponse,
    operation_id="listPredictions",
)
async def get_predictions(
    session: Annotated[AsyncSession, Depends(get_session)],
    round_no: Annotated[int | None, Query(alias="round", ge=1)] = None,
) -> PredictionListResponse:
    """List pre-registered predictions with automatic scoring once draws complete."""
    items = await list_predictions(session, round_no=round_no)
    return PredictionListResponse(total=len(items), items=items)


@router.post(
    "/predictions",
    response_model=PredictionResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="createPrediction",
)
async def post_prediction(
    body: PredictionCreateRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PredictionResponse:
    """Register a pre-draw prediction set into the permanent PostgreSQL ledger."""
    return await create_prediction(session, body)

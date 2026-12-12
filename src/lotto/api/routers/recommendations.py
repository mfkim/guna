"""Anti-crowding game generator and pre-registration ledger endpoints."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.deps import get_session
from lotto.api.schemas import (
    PredictionCreateRequest,
    PredictionListResponse,
    PredictionResponse,
    RecommendationRequest,
    RecommendationResponse,
)
from lotto.api.services import create_prediction, list_predictions
from lotto.db.models import DrawRow
from lotto.recommend import generate_anti_crowding_games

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

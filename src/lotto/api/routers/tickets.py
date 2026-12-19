"""Ticket QR scanning and manual ticket checking endpoints."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.deps import get_session
from lotto.api.errors import ApiError
from lotto.api.schemas import ManualTicketCheckRequest, QrScanRequest, TicketCheckResponse
from lotto.db.models import DrawRow
from lotto.tickets import (
    ParsedTicketGame,
    QrParseError,
    parse_dhlottery_qr,
    score_ticket_games,
)

router = APIRouter(prefix="/api/v1/tickets", tags=["tickets"])

_GAME_LABELS = ("A", "B", "C", "D", "E")


@router.post(
    "/scan-qr",
    response_model=TicketCheckResponse,
    operation_id="scanTicketQr",
)
async def scan_ticket_qr(
    body: QrScanRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TicketCheckResponse:
    """Parse a Donghaeng Lottery QR URL/payload and compute after-tax payouts."""
    try:
        parsed = parse_dhlottery_qr(body.qr_payload)
    except QrParseError as exc:
        raise ApiError(
            422,
            "Invalid Lotto QR",
            str(exc),
            error_type="urn:lotto:error:invalid-qr",
        ) from exc

    draw_row = await session.get(DrawRow, parsed.round)
    result = score_ticket_games(
        parsed.round,
        parsed.games,
        draw_row,
        ticket_fingerprint=parsed.ticket_fingerprint,
        has_tr_code=parsed.has_tr_code,
    )
    return TicketCheckResponse.model_validate(asdict(result))


@router.post(
    "/check",
    response_model=TicketCheckResponse,
    operation_id="checkTicketGames",
)
async def check_ticket_games(
    body: ManualTicketCheckRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TicketCheckResponse:
    """Manually score 1..5 games against a round draw with tax calculation."""
    draw_row = await session.get(DrawRow, body.round)
    games = tuple(
        ParsedTicketGame(
            game_label=_GAME_LABELS[idx],
            purchase_type="manual",
            numbers=tuple(game),
        )
        for idx, game in enumerate(body.games)
    )
    result = score_ticket_games(body.round, games, draw_row)
    return TicketCheckResponse.model_validate(asdict(result))

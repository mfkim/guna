"""QR scan, manual ticket checking, and slim number-picker endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from guna_api.deps import get_session
from guna_api.lotto_core import generate_picks, next_draw_info
from guna_api.schemas_lotto import (
    PickGameResponse,
    PickGenerateRequest,
    PickGenerateResponse,
    QrScanRequest,
    TicketCheckRequest,
    TicketCheckResponse,
)
from guna_api.service_lotto import check_manual_ticket, scan_qr_ticket

router = APIRouter(prefix="/api/v1", tags=["tickets"])


@router.post("/tickets/scan-qr", response_model=TicketCheckResponse, operation_id="scanQrTicket")
async def post_scan_qr(
    body: QrScanRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TicketCheckResponse:
    """Parse and score a Donghaeng Lottery 6/45 QR URL or raw payload."""
    return await scan_qr_ticket(session, body.payload)


@router.post(
    "/tickets/check",
    response_model=TicketCheckResponse,
    operation_id="checkManualTicket",
)
async def post_check_manual(
    body: TicketCheckRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TicketCheckResponse:
    """Score manually entered games against official draw results."""
    return await check_manual_ticket(session, body)


@router.post(
    "/picks/generate",
    response_model=PickGenerateResponse,
    operation_id="generatePicks",
)
async def post_generate_picks(body: PickGenerateRequest) -> PickGenerateResponse:
    """Generate 1..5 recommended games instantaneously with zero heavy deps."""
    next_round, _ = next_draw_info()
    picks = generate_picks(style=body.style, count=body.count)
    return PickGenerateResponse(
        style=body.style,
        next_round=next_round,
        games=[
            PickGameResponse(
                game_label=p.game_label,
                numbers=list(p.numbers),
                high_count=p.high_count,
                sum_value=p.sum_value,
                odd_count=p.odd_count,
                summary=p.summary,
            )
            for p in picks
        ],
    )

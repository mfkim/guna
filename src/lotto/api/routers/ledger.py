"""Server-side ticket ledger, ROI summary, and local-to-server sync endpoints."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.deps import get_current_user, get_session
from lotto.api.schemas_ledger import (
    LedgerManualCreateRequest,
    LedgerQrCreateRequest,
    LedgerSummaryResponse,
    LedgerSyncRequest,
    LedgerSyncResponse,
    LedgerTicketListResponse,
    LedgerTicketSaveResponse,
    LedgerTicketUpdateRequest,
)
from lotto.api.service_ledger import (
    delete_ledger_ticket,
    get_ledger_summary,
    list_ledger_tickets,
    save_manual_ticket,
    save_qr_ticket,
    sync_local_ledger,
    update_ledger_ticket,
)
from lotto.db.models import UserRow

router = APIRouter(prefix="/api/v1/ledger", tags=["ledger"])


@router.get(
    "/summary",
    response_model=LedgerSummaryResponse,
    operation_id="getLedgerSummary",
)
async def ledger_summary(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> LedgerSummaryResponse:
    """Return cumulative spend, payouts, ROI, unclaimed D-day, and verified badges."""
    return await get_ledger_summary(session, user_id=current_user.id)


@router.get(
    "/tickets",
    response_model=LedgerTicketListResponse,
    operation_id="listLedgerTickets",
)
async def list_tickets(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
    ticket_status: Annotated[
        Literal["pending", "won", "lost"] | None,
        Query(alias="status"),
    ] = None,
    round_no: Annotated[int | None, Query(alias="round", ge=1)] = None,
    source: Annotated[Literal["qr", "manual"] | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> LedgerTicketListResponse:
    """List saved ledger tickets (auto-scoring any pending rounds that are now drawn)."""
    return await list_ledger_tickets(
        session,
        user_id=current_user.id,
        status=ticket_status,
        round_no=round_no,
        source=source,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/tickets/qr",
    response_model=LedgerTicketSaveResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="saveQrTicket",
)
async def create_qr_ticket(
    body: LedgerQrCreateRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> LedgerTicketSaveResponse:
    """Save a QR-verified ticket into the user's ledger and recalculate badges."""
    return await save_qr_ticket(session, user_id=current_user.id, body=body)


@router.post(
    "/tickets/manual",
    response_model=LedgerTicketSaveResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="saveManualTicket",
)
async def create_manual_ticket(
    body: LedgerManualCreateRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> LedgerTicketSaveResponse:
    """Save a manual ticket entry into the user's ledger (unverified for badges)."""
    return await save_manual_ticket(session, user_id=current_user.id, body=body)


@router.post(
    "/sync",
    response_model=LedgerSyncResponse,
    operation_id="syncLocalLedger",
)
async def sync_tickets(
    body: LedgerSyncRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> LedgerSyncResponse:
    """Batch-sync local guest ledger entries into the authenticated account."""
    return await sync_local_ledger(session, user_id=current_user.id, body=body)


@router.patch(
    "/tickets/{ticket_id}",
    response_model=LedgerTicketSaveResponse,
    operation_id="updateLedgerTicket",
)
async def patch_ticket(
    ticket_id: Annotated[int, Path(ge=1)],
    body: LedgerTicketUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> LedgerTicketSaveResponse:
    """Update claim status or memo on a saved ledger ticket."""
    return await update_ledger_ticket(
        session,
        user_id=current_user.id,
        ticket_id=ticket_id,
        body=body,
    )


@router.delete(
    "/tickets/{ticket_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteLedgerTicket",
)
async def remove_ticket(
    ticket_id: Annotated[int, Path(ge=1)],
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> Response:
    """Delete a saved ledger ticket belonging to the authenticated user."""
    await delete_ledger_ticket(session, user_id=current_user.id, ticket_id=ticket_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

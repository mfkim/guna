"""Authenticated unified lotto ledger endpoints (QR, pick, manual)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from guna_api.deps import get_current_user, get_session
from guna_api.models import UserRow
from guna_api.schemas_lotto import (
    LedgerCreateRequest,
    LedgerEntryResponse,
    LedgerFilter,
    LedgerPatchRequest,
    LedgerSummaryResponse,
    LedgerSyncRequest,
    LedgerSyncResponse,
)
from guna_api.service_lotto import (
    create_ledger_entry,
    delete_ledger_entry,
    get_ledger_summary,
    list_ledger_entries,
    patch_ledger_entry,
    sync_ledger_entries,
)

router = APIRouter(prefix="/api/v1/ledger", tags=["ledger"])


@router.get("/summary", response_model=LedgerSummaryResponse, operation_id="getLedgerSummary")
async def read_ledger_summary(
    user: Annotated[UserRow, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LedgerSummaryResponse:
    """Return purchased spend, after-tax prize, ROI, and watch-only count."""
    return await get_ledger_summary(session, user)


@router.get("/entries", response_model=list[LedgerEntryResponse], operation_id="listLedgerEntries")
async def read_ledger_entries(
    user: Annotated[UserRow, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    filter_kind: Annotated[LedgerFilter, Query(alias="filter")] = "all",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[LedgerEntryResponse]:
    """List the caller's ledger entries with lazy auto-scoring for newly drawn rounds."""
    return await list_ledger_entries(session, user, filter_kind=filter_kind, limit=limit)


@router.post(
    "/entries",
    response_model=LedgerEntryResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="createLedgerEntry",
)
async def post_ledger_entry(
    body: LedgerCreateRequest,
    user: Annotated[UserRow, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LedgerEntryResponse:
    """Save a QR ticket, recommended pick set, or manual games directly into the ledger."""
    return await create_ledger_entry(session, user, body)


@router.post("/sync", response_model=LedgerSyncResponse, operation_id="syncLedgerEntries")
async def post_ledger_sync(
    body: LedgerSyncRequest,
    user: Annotated[UserRow, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LedgerSyncResponse:
    """Idempotently sync guest localStorage ledger entries into the user account."""
    return await sync_ledger_entries(session, user, body)


@router.patch(
    "/entries/{entry_id}",
    response_model=LedgerEntryResponse,
    operation_id="updateLedgerEntry",
)
async def patch_ledger_entry_route(
    entry_id: Annotated[int, Path(ge=1)],
    body: LedgerPatchRequest,
    user: Annotated[UserRow, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LedgerEntryResponse:
    """Toggle purchased/claimed flags or update memo on an owned ledger entry."""
    return await patch_ledger_entry(session, user, entry_id, body)


@router.delete(
    "/entries/{entry_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteLedgerEntry",
)
async def delete_ledger_entry_route(
    entry_id: Annotated[int, Path(ge=1)],
    user: Annotated[UserRow, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    """Delete an owned ledger entry."""
    await delete_ledger_entry(session, user, entry_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

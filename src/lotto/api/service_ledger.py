"""Async services for server-side ticket ledger, sync, scoring, and badges."""

from collections.abc import Iterable, Sequence
from dataclasses import asdict
from datetime import UTC, date, datetime
from typing import Literal, cast
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lotto.api.errors import ApiError
from lotto.api.schemas import _validate_six_unique_numbers
from lotto.api.schemas_auth import BadgeProfileSchema
from lotto.api.schemas_ledger import (
    LedgerGameSchema,
    LedgerManualCreateRequest,
    LedgerQrCreateRequest,
    LedgerSummaryResponse,
    LedgerSyncItemResult,
    LedgerSyncRequest,
    LedgerSyncResponse,
    LedgerTicketListResponse,
    LedgerTicketResponse,
    LedgerTicketSaveResponse,
    LedgerTicketUpdateRequest,
)
from lotto.badges import BadgeProfile, compute_badge_profile
from lotto.db.models import DrawRow, TicketLedgerRow
from lotto.models import PurchaseType
from lotto.tickets import (
    ParsedTicketGame,
    QrParseError,
    TicketCheckResult,
    parse_dhlottery_qr,
    score_ticket_games,
)

KST = ZoneInfo("Asia/Seoul")
_GAME_LABELS = ("A", "B", "C", "D", "E")


def badge_profile_to_schema(profile: BadgeProfile) -> BadgeProfileSchema:
    """Convert a domain ``BadgeProfile`` to its Pydantic API schema."""
    return BadgeProfileSchema.model_validate(asdict(profile))


def _kst_today() -> date:
    return datetime.now(KST).date()


def _rank_counts_from_result(result: TicketCheckResult) -> dict[str, int]:
    counts: dict[str, int] = {str(r): 0 for r in range(1, 6)}
    for game in result.games:
        if game.rank is not None:
            counts[str(game.rank)] += 1
    return counts


def _normalize_rank_counts(raw: dict[str, int]) -> dict[int, int]:
    return {r: max(0, int(raw.get(str(r), 0))) for r in range(1, 6)}


def _serialize_games(games: Sequence[ParsedTicketGame]) -> list[dict[str, object]]:
    return [
        {
            "game_label": g.game_label,
            "purchase_type": g.purchase_type,
            "numbers": list(g.numbers),
        }
        for g in games
    ]


def _deserialize_games(raw_games: list[dict[str, object]]) -> list[ParsedTicketGame]:
    parsed: list[ParsedTicketGame] = []
    for item in raw_games:
        raw_nums = item["numbers"]
        assert isinstance(raw_nums, list)
        nums = tuple(int(v) for v in raw_nums)
        parsed.append(
            ParsedTicketGame(
                game_label=str(item["game_label"]),
                purchase_type=cast(PurchaseType, str(item["purchase_type"])),
                numbers=nums,
            )
        )
    return parsed


def _apply_check_result(row: TicketLedgerRow, result: TicketCheckResult) -> None:
    row.status = result.status
    row.best_rank = result.best_rank
    row.win_count = result.win_count
    row.rank_counts = _rank_counts_from_result(result)
    row.total_gross_prize_krw = result.total_gross_prize_krw
    row.total_tax_krw = result.total_tax_krw
    row.total_net_prize_krw = result.total_net_prize_krw
    row.claim_deadline = result.claim_deadline


def ledger_row_to_response(
    row: TicketLedgerRow,
    *,
    today: date | None = None,
) -> LedgerTicketResponse:
    """Serialize a ``TicketLedgerRow`` with KST ``claim_d_day``."""
    ref_date = today if today is not None else _kst_today()
    d_day: int | None = None
    if row.status == "won" and not row.is_claimed and row.claim_deadline is not None:
        d_day = (row.claim_deadline - ref_date).days

    return LedgerTicketResponse(
        id=row.id,
        round=row.round,
        source=row.source,
        ticket_fingerprint=row.ticket_fingerprint,
        client_entry_id=row.client_entry_id,
        has_tr_code=row.has_tr_code,
        is_qr_verified=row.is_qr_verified,
        games=[
            LedgerGameSchema(
                game_label=str(item["game_label"]),
                purchase_type=str(item["purchase_type"]),
                numbers=[int(v) for v in cast(list[int], item["numbers"])],
            )
            for item in row.games
        ],
        game_count=row.game_count,
        total_cost_krw=row.total_cost_krw,
        status=row.status,
        best_rank=row.best_rank,
        win_count=row.win_count,
        rank_counts=_normalize_rank_counts(row.rank_counts),
        total_gross_prize_krw=row.total_gross_prize_krw,
        total_tax_krw=row.total_tax_krw,
        total_net_prize_krw=row.total_net_prize_krw,
        claim_deadline=row.claim_deadline,
        claim_d_day=d_day,
        is_claimed=row.is_claimed,
        claimed_at=row.claimed_at,
        memo=row.memo,
        purchased_at=row.purchased_at,
        created_at=row.created_at,
    )


async def score_pending_tickets_for_users(
    session: AsyncSession,
    user_ids: Iterable[int],
) -> int:
    """Auto-score any pending tickets whose draw rounds are now stored in DB."""
    ids = list(set(user_ids))
    if not ids:
        return 0

    pending = list(
        (
            await session.scalars(
                select(TicketLedgerRow).where(
                    TicketLedgerRow.user_id.in_(ids),
                    TicketLedgerRow.status == "pending",
                )
            )
        ).all()
    )
    if not pending:
        return 0

    rounds = {row.round for row in pending}
    draws = {
        d.round: d
        for d in (await session.scalars(select(DrawRow).where(DrawRow.round.in_(rounds)))).all()
    }
    if not draws:
        return 0

    updated = 0
    for row in pending:
        draw_row = draws.get(row.round)
        if draw_row is None:
            continue
        games = _deserialize_games(row.games)
        result = score_ticket_games(
            row.round,
            games,
            draw_row,
            ticket_fingerprint=row.ticket_fingerprint,
            has_tr_code=row.has_tr_code,
        )
        _apply_check_result(row, result)
        updated += 1

    if updated > 0:
        await session.commit()
    return updated


async def get_badge_profiles_for_users(
    session: AsyncSession,
    user_ids: Iterable[int],
) -> dict[int, BadgeProfile]:
    """Batch-compute verified winning badge profiles for a set of user IDs."""
    ids = list(set(user_ids))
    if not ids:
        return {}

    await score_pending_tickets_for_users(session, ids)

    rows = list(
        (
            await session.scalars(
                select(TicketLedgerRow).where(
                    TicketLedgerRow.user_id.in_(ids),
                    TicketLedgerRow.is_qr_verified.is_(True),
                    TicketLedgerRow.status == "won",
                )
            )
        ).all()
    )

    counts_by_user: dict[int, dict[int, int]] = {uid: dict.fromkeys(range(1, 6), 0) for uid in ids}
    prize_by_user: dict[int, int] = dict.fromkeys(ids, 0)

    for row in rows:
        user_counts = counts_by_user[row.user_id]
        for rank_int, cnt in _normalize_rank_counts(row.rank_counts).items():
            user_counts[rank_int] += cnt
        prize_by_user[row.user_id] += row.total_net_prize_krw

    return {uid: compute_badge_profile(counts_by_user[uid], prize_by_user[uid]) for uid in ids}


async def _check_duplicate_client_entry(
    session: AsyncSession,
    user_id: int,
    client_entry_id: str | None,
) -> None:
    if client_entry_id is None:
        return
    existing = await session.scalar(
        select(TicketLedgerRow.id).where(
            TicketLedgerRow.user_id == user_id,
            TicketLedgerRow.client_entry_id == client_entry_id,
        )
    )
    if existing is not None:
        raise ApiError(
            409,
            "Duplicate ledger entry",
            "This client_entry_id has already been recorded for your account.",
            error_type="urn:lotto:error:duplicate-entry",
        )


def _clean_memo(memo: str | None) -> str | None:
    if memo is None:
        return None
    stripped = memo.strip()
    return stripped or None


def _build_qr_row(
    *,
    user_id: int,
    parsed_round: int,
    games: Sequence[ParsedTicketGame],
    ticket_fingerprint: str,
    has_tr_code: bool,
    result: TicketCheckResult,
    memo: str | None,
    client_entry_id: str | None,
    purchased_at: datetime | None,
    is_claimed: bool = False,
) -> TicketLedgerRow:
    now = datetime.now(UTC)
    return TicketLedgerRow(
        user_id=user_id,
        round=parsed_round,
        source="qr",
        ticket_fingerprint=ticket_fingerprint,
        client_entry_id=client_entry_id,
        has_tr_code=has_tr_code,
        is_qr_verified=True,
        games=_serialize_games(games),
        game_count=len(games),
        total_cost_krw=result.total_cost_krw,
        status=result.status,
        best_rank=result.best_rank,
        win_count=result.win_count,
        rank_counts=_rank_counts_from_result(result),
        total_gross_prize_krw=result.total_gross_prize_krw,
        total_tax_krw=result.total_tax_krw,
        total_net_prize_krw=result.total_net_prize_krw,
        claim_deadline=result.claim_deadline,
        is_claimed=is_claimed and result.status == "won",
        claimed_at=now if (is_claimed and result.status == "won") else None,
        memo=_clean_memo(memo),
        purchased_at=purchased_at or now,
    )


def _build_manual_row(
    *,
    user_id: int,
    round_no: int,
    games: Sequence[ParsedTicketGame],
    result: TicketCheckResult,
    memo: str | None,
    client_entry_id: str | None,
    purchased_at: datetime | None,
    is_claimed: bool = False,
) -> TicketLedgerRow:
    now = datetime.now(UTC)
    return TicketLedgerRow(
        user_id=user_id,
        round=round_no,
        source="manual",
        ticket_fingerprint=None,
        client_entry_id=client_entry_id,
        has_tr_code=False,
        is_qr_verified=False,
        games=_serialize_games(games),
        game_count=len(games),
        total_cost_krw=result.total_cost_krw,
        status=result.status,
        best_rank=result.best_rank,
        win_count=result.win_count,
        rank_counts=_rank_counts_from_result(result),
        total_gross_prize_krw=result.total_gross_prize_krw,
        total_tax_krw=result.total_tax_krw,
        total_net_prize_krw=result.total_net_prize_krw,
        claim_deadline=result.claim_deadline,
        is_claimed=is_claimed and result.status == "won",
        claimed_at=now if (is_claimed and result.status == "won") else None,
        memo=_clean_memo(memo),
        purchased_at=purchased_at or now,
    )


async def save_qr_ticket(
    session: AsyncSession,
    *,
    user_id: int,
    body: LedgerQrCreateRequest,
) -> LedgerTicketSaveResponse:
    """Validate, deduplicate, score, and persist a QR ticket into the ledger."""
    try:
        parsed = parse_dhlottery_qr(body.qr_payload)
    except QrParseError as exc:
        raise ApiError(
            422,
            "Invalid Lotto QR",
            str(exc),
            error_type="urn:lotto:error:invalid-qr",
        ) from exc

    existing_fp = await session.scalar(
        select(TicketLedgerRow).where(
            TicketLedgerRow.ticket_fingerprint == parsed.ticket_fingerprint
        )
    )
    if existing_fp is not None:
        detail = (
            "This ticket is already saved in your ledger."
            if existing_fp.user_id == user_id
            else "This QR ticket has already been registered by another account."
        )
        raise ApiError(
            409,
            "Duplicate QR ticket",
            detail,
            error_type="urn:lotto:error:duplicate-qr",
        )

    await _check_duplicate_client_entry(session, user_id, body.client_entry_id)

    draw_row = await session.get(DrawRow, parsed.round)
    result = score_ticket_games(
        parsed.round,
        parsed.games,
        draw_row,
        ticket_fingerprint=parsed.ticket_fingerprint,
        has_tr_code=parsed.has_tr_code,
    )
    row = _build_qr_row(
        user_id=user_id,
        parsed_round=parsed.round,
        games=parsed.games,
        ticket_fingerprint=parsed.ticket_fingerprint,
        has_tr_code=parsed.has_tr_code,
        result=result,
        memo=body.memo,
        client_entry_id=body.client_entry_id,
        purchased_at=body.purchased_at,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)

    badge = (await get_badge_profiles_for_users(session, [user_id]))[user_id]
    return LedgerTicketSaveResponse(
        ticket=ledger_row_to_response(row),
        badge=badge_profile_to_schema(badge),
    )


async def save_manual_ticket(
    session: AsyncSession,
    *,
    user_id: int,
    body: LedgerManualCreateRequest,
) -> LedgerTicketSaveResponse:
    """Score and persist a manual ticket entry (does not grant verified badges)."""
    await _check_duplicate_client_entry(session, user_id, body.client_entry_id)

    games = tuple(
        ParsedTicketGame(
            game_label=_GAME_LABELS[idx],
            purchase_type="manual",
            numbers=tuple(game),
        )
        for idx, game in enumerate(body.games)
    )
    draw_row = await session.get(DrawRow, body.round)
    result = score_ticket_games(body.round, games, draw_row)
    row = _build_manual_row(
        user_id=user_id,
        round_no=body.round,
        games=games,
        result=result,
        memo=body.memo,
        client_entry_id=body.client_entry_id,
        purchased_at=body.purchased_at,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)

    badge = (await get_badge_profiles_for_users(session, [user_id]))[user_id]
    return LedgerTicketSaveResponse(
        ticket=ledger_row_to_response(row),
        badge=badge_profile_to_schema(badge),
    )


async def get_ledger_summary(
    session: AsyncSession,
    *,
    user_id: int,
) -> LedgerSummaryResponse:
    """Aggregate investment, payout, ROI, unclaimed D-day, and verified badge summary."""
    await score_pending_tickets_for_users(session, [user_id])

    rows = list(
        (
            await session.scalars(select(TicketLedgerRow).where(TicketLedgerRow.user_id == user_id))
        ).all()
    )
    today = _kst_today()

    pending = sum(1 for r in rows if r.status == "pending")
    won = sum(1 for r in rows if r.status == "won")
    lost = sum(1 for r in rows if r.status == "lost")
    total_spent = sum(r.total_cost_krw for r in rows)
    total_gross = sum(r.total_gross_prize_krw for r in rows)
    total_tax = sum(r.total_tax_krw for r in rows)
    total_net = sum(r.total_net_prize_krw for r in rows)
    net_profit = total_net - total_spent
    roi_pct = round((net_profit / total_spent) * 100.0, 2) if total_spent > 0 else 0.0

    unclaimed_rows = [r for r in rows if r.status == "won" and not r.is_claimed]
    unclaimed_net = sum(r.total_net_prize_krw for r in unclaimed_rows)
    deadlines = [r.claim_deadline for r in unclaimed_rows if r.claim_deadline is not None]
    nearest_deadline = min(deadlines) if deadlines else None
    nearest_d_day = (nearest_deadline - today).days if nearest_deadline is not None else None

    verified_counts: dict[int, int] = dict.fromkeys(range(1, 6), 0)
    verified_net = 0
    for row in rows:
        if row.is_qr_verified and row.status == "won":
            for rank_int, cnt in _normalize_rank_counts(row.rank_counts).items():
                verified_counts[rank_int] += cnt
            verified_net += row.total_net_prize_krw
    badge = compute_badge_profile(verified_counts, verified_net)

    return LedgerSummaryResponse(
        total_tickets=len(rows),
        pending_tickets=pending,
        won_tickets=won,
        lost_tickets=lost,
        total_spent_krw=total_spent,
        total_gross_prize_krw=total_gross,
        total_tax_krw=total_tax,
        total_net_prize_krw=total_net,
        net_profit_krw=net_profit,
        roi_pct=roi_pct,
        unclaimed_won_count=len(unclaimed_rows),
        unclaimed_net_prize_krw=unclaimed_net,
        nearest_claim_deadline=nearest_deadline,
        nearest_claim_d_day=nearest_d_day,
        badge=badge_profile_to_schema(badge),
    )


async def list_ledger_tickets(
    session: AsyncSession,
    *,
    user_id: int,
    status: Literal["pending", "won", "lost"] | None = None,
    round_no: int | None = None,
    source: Literal["qr", "manual"] | None = None,
    limit: int = 20,
    offset: int = 0,
) -> LedgerTicketListResponse:
    """List a user's ledger tickets ordered by newest round and purchase time."""
    await score_pending_tickets_for_users(session, [user_id])

    filters = [TicketLedgerRow.user_id == user_id]
    if status is not None:
        filters.append(TicketLedgerRow.status == status)
    if round_no is not None:
        filters.append(TicketLedgerRow.round == round_no)
    if source is not None:
        filters.append(TicketLedgerRow.source == source)

    total = int(await session.scalar(select(func.count(TicketLedgerRow.id)).where(*filters)) or 0)
    rows = list(
        (
            await session.scalars(
                select(TicketLedgerRow)
                .where(*filters)
                .order_by(
                    TicketLedgerRow.round.desc(),
                    TicketLedgerRow.purchased_at.desc(),
                    TicketLedgerRow.id.desc(),
                )
                .limit(limit)
                .offset(offset)
            )
        ).all()
    )
    today = _kst_today()
    return LedgerTicketListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[ledger_row_to_response(r, today=today) for r in rows],
    )


async def update_ledger_ticket(
    session: AsyncSession,
    *,
    user_id: int,
    ticket_id: int,
    body: LedgerTicketUpdateRequest,
) -> LedgerTicketSaveResponse:
    """Update claim status or memo on a ticket owned by ``user_id``."""
    row = await session.scalar(
        select(TicketLedgerRow).where(
            TicketLedgerRow.id == ticket_id,
            TicketLedgerRow.user_id == user_id,
        )
    )
    if row is None:
        raise ApiError(404, "Ticket not found", f"Ledger ticket {ticket_id} was not found.")

    if "is_claimed" in body.model_fields_set and body.is_claimed is not None:
        row.is_claimed = body.is_claimed
        row.claimed_at = datetime.now(UTC) if body.is_claimed else None
    if "memo" in body.model_fields_set:
        row.memo = _clean_memo(body.memo)

    await session.commit()
    await session.refresh(row)

    badge = (await get_badge_profiles_for_users(session, [user_id]))[user_id]
    return LedgerTicketSaveResponse(
        ticket=ledger_row_to_response(row),
        badge=badge_profile_to_schema(badge),
    )


async def delete_ledger_ticket(
    session: AsyncSession,
    *,
    user_id: int,
    ticket_id: int,
) -> None:
    """Delete a ledger ticket owned by ``user_id``."""
    row = await session.scalar(
        select(TicketLedgerRow).where(
            TicketLedgerRow.id == ticket_id,
            TicketLedgerRow.user_id == user_id,
        )
    )
    if row is None:
        raise ApiError(404, "Ticket not found", f"Ledger ticket {ticket_id} was not found.")

    await session.delete(row)
    await session.commit()


async def sync_local_ledger(
    session: AsyncSession,
    *,
    user_id: int,
    body: LedgerSyncRequest,
) -> LedgerSyncResponse:
    """Batch-import local browser ledger entries into the user's server ledger."""
    client_ids = [entry.client_entry_id for entry in body.entries]
    existing_by_client: dict[str, int] = {
        str(cid): int(tid)
        for cid, tid in (
            await session.execute(
                select(TicketLedgerRow.client_entry_id, TicketLedgerRow.id).where(
                    TicketLedgerRow.user_id == user_id,
                    TicketLedgerRow.client_entry_id.in_(client_ids),
                )
            )
        ).all()
        if cid is not None
    }

    existing_by_fp: dict[str, tuple[int, int]] = {}
    fps_to_check: list[str] = []
    rounds_needed: set[int] = set()

    for entry in body.entries:
        if entry.source == "qr" and entry.qr_payload:
            try:
                parsed = parse_dhlottery_qr(entry.qr_payload)
            except QrParseError:
                continue
            fps_to_check.append(parsed.ticket_fingerprint)
            rounds_needed.add(parsed.round)
        elif entry.source == "manual" and entry.round is not None:
            rounds_needed.add(entry.round)

    if fps_to_check:
        for fp, owner_id, tid in (
            await session.execute(
                select(
                    TicketLedgerRow.ticket_fingerprint,
                    TicketLedgerRow.user_id,
                    TicketLedgerRow.id,
                ).where(TicketLedgerRow.ticket_fingerprint.in_(fps_to_check))
            )
        ).all():
            if fp is not None:
                existing_by_fp[str(fp)] = (int(owner_id), int(tid))

    draws_by_round: dict[int, DrawRow] = {}
    if rounds_needed:
        draws_by_round = {
            d.round: d
            for d in (
                await session.scalars(select(DrawRow).where(DrawRow.round.in_(rounds_needed)))
            ).all()
        }

    results: list[LedgerSyncItemResult] = []
    seen_clients: set[str] = set()
    seen_fps: set[str] = set()
    new_rows: list[TicketLedgerRow] = []
    imported = 0
    skipped = 0
    conflicts = 0
    invalid = 0

    for entry in body.entries:
        cid = entry.client_entry_id
        if cid in existing_by_client:
            skipped += 1
            results.append(
                LedgerSyncItemResult(
                    client_entry_id=cid,
                    status="skipped_duplicate",
                    ticket_id=existing_by_client[cid],
                    detail="Already synced by client_entry_id.",
                )
            )
            continue
        if cid in seen_clients:
            skipped += 1
            results.append(
                LedgerSyncItemResult(
                    client_entry_id=cid,
                    status="skipped_duplicate",
                    detail="Duplicate client_entry_id within sync batch.",
                )
            )
            continue

        if entry.source == "qr":
            if not entry.qr_payload:
                invalid += 1
                results.append(
                    LedgerSyncItemResult(
                        client_entry_id=cid,
                        status="invalid",
                        detail="qr_payload is required for qr entries.",
                    )
                )
                continue
            try:
                parsed_qr = parse_dhlottery_qr(entry.qr_payload)
            except QrParseError as exc:
                invalid += 1
                results.append(
                    LedgerSyncItemResult(
                        client_entry_id=cid,
                        status="invalid",
                        detail=str(exc),
                    )
                )
                continue

            fp = parsed_qr.ticket_fingerprint
            if fp in existing_by_fp:
                owner_id, existing_tid = existing_by_fp[fp]
                if owner_id == user_id:
                    skipped += 1
                    results.append(
                        LedgerSyncItemResult(
                            client_entry_id=cid,
                            status="skipped_duplicate",
                            ticket_id=existing_tid,
                            detail="Ticket QR already saved in your ledger.",
                        )
                    )
                else:
                    conflicts += 1
                    results.append(
                        LedgerSyncItemResult(
                            client_entry_id=cid,
                            status="conflict_other_user",
                            detail="Ticket QR is already registered by another account.",
                        )
                    )
                continue
            if fp in seen_fps:
                skipped += 1
                results.append(
                    LedgerSyncItemResult(
                        client_entry_id=cid,
                        status="skipped_duplicate",
                        detail="Duplicate ticket QR within sync batch.",
                    )
                )
                continue

            check = score_ticket_games(
                parsed_qr.round,
                parsed_qr.games,
                draws_by_round.get(parsed_qr.round),
                ticket_fingerprint=fp,
                has_tr_code=parsed_qr.has_tr_code,
            )
            row = _build_qr_row(
                user_id=user_id,
                parsed_round=parsed_qr.round,
                games=parsed_qr.games,
                ticket_fingerprint=fp,
                has_tr_code=parsed_qr.has_tr_code,
                result=check,
                memo=entry.memo,
                client_entry_id=cid,
                purchased_at=entry.purchased_at,
                is_claimed=entry.is_claimed,
            )
            seen_clients.add(cid)
            seen_fps.add(fp)
            new_rows.append(row)
            imported += 1
            results.append(LedgerSyncItemResult(client_entry_id=cid, status="imported"))
            continue

        # Manual entry
        if entry.round is None or not entry.games or len(entry.games) > 5:
            invalid += 1
            results.append(
                LedgerSyncItemResult(
                    client_entry_id=cid,
                    status="invalid",
                    detail="Manual entries require round and 1..5 games.",
                )
            )
            continue

        try:
            validated_games = [
                _validate_six_unique_numbers(g, context=f"game {g_idx + 1}")
                for g_idx, g in enumerate(entry.games)
            ]
        except ValueError as exc:
            invalid += 1
            results.append(
                LedgerSyncItemResult(
                    client_entry_id=cid,
                    status="invalid",
                    detail=str(exc),
                )
            )
            continue

        games = tuple(
            ParsedTicketGame(
                game_label=_GAME_LABELS[g_idx],
                purchase_type="manual",
                numbers=tuple(game),
            )
            for g_idx, game in enumerate(validated_games)
        )
        check = score_ticket_games(entry.round, games, draws_by_round.get(entry.round))
        row = _build_manual_row(
            user_id=user_id,
            round_no=entry.round,
            games=games,
            result=check,
            memo=entry.memo,
            client_entry_id=cid,
            purchased_at=entry.purchased_at,
            is_claimed=entry.is_claimed,
        )
        seen_clients.add(cid)
        new_rows.append(row)
        imported += 1
        results.append(LedgerSyncItemResult(client_entry_id=cid, status="imported"))

    if new_rows:
        session.add_all(new_rows)
        await session.flush()
        row_iter = iter(new_rows)
        for item in results:
            if item.status == "imported":
                item.ticket_id = next(row_iter).id
        await session.commit()

    summary = await get_ledger_summary(session, user_id=user_id)
    return LedgerSyncResponse(
        imported_count=imported,
        skipped_duplicate_count=skipped,
        conflict_count=conflicts,
        invalid_count=invalid,
        results=results,
        summary=summary,
    )

"""Service layer for official draws, QR/manual checking, picks, and unified ledger."""

from collections.abc import Sequence
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from guna_api.errors import ApiError
from guna_api.lotto_core import (
    GAME_LABELS,
    ParsedTicketGame,
    PurchaseType,
    QrParseError,
    TicketCheckResult,
    TicketStatus,
    calculate_prize_tax,
    next_draw_info,
    parse_dhlottery_qr,
    score_ticket_games,
    ticket_price_krw,
)
from guna_api.models import DrawRow, LedgerEntryRow, UserRow
from guna_api.schemas_lotto import (
    DrawResponse,
    LatestDrawResponse,
    LedgerCreateRequest,
    LedgerEntryResponse,
    LedgerFilter,
    LedgerPatchRequest,
    LedgerSource,
    LedgerSummaryResponse,
    LedgerSyncRequest,
    LedgerSyncResponse,
    ScoredGameResponse,
    TicketCheckRequest,
    TicketCheckResponse,
)


def _draw_to_response(row: DrawRow) -> DrawResponse:
    first_net: int | None = None
    if row.first_prize_amount is not None:
        _, first_net = calculate_prize_tax(
            row.first_prize_amount,
            ticket_cost_krw=ticket_price_krw(row.round),
        )
    return DrawResponse(
        round=row.round,
        drawn_on=row.drawn_on,
        numbers=[row.n1, row.n2, row.n3, row.n4, row.n5, row.n6],
        bonus=row.bonus,
        first_prize_amount=row.first_prize_amount,
        first_prize_net_amount=first_net,
        first_winners=row.first_winners,
        second_prize_amount=row.second_prize_amount,
        third_prize_amount=row.third_prize_amount,
        total_sales=row.total_sales,
    )


def _result_to_check_response(result: TicketCheckResult) -> TicketCheckResponse:
    return TicketCheckResponse(
        round=result.round,
        status=result.status,
        drawn_on=result.drawn_on,
        scheduled_draw_date=result.scheduled_draw_date,
        claim_deadline=result.claim_deadline,
        winning_numbers=list(result.winning_numbers) if result.winning_numbers else None,
        bonus_number=result.bonus_number,
        ticket_fingerprint=result.ticket_fingerprint,
        has_tr_code=result.has_tr_code,
        total_cost_krw=result.total_cost_krw,
        total_gross_prize_krw=result.total_gross_prize_krw,
        total_tax_krw=result.total_tax_krw,
        total_net_prize_krw=result.total_net_prize_krw,
        best_rank=result.best_rank,
        win_count=result.win_count,
        games=[
            ScoredGameResponse(
                game_label=g.game_label,
                purchase_type=g.purchase_type,
                numbers=list(g.numbers),
                matched_numbers=list(g.matched_numbers),
                bonus_matched=g.bonus_matched,
                rank=g.rank,
                result_label=g.result_label,
                gross_prize_krw=g.gross_prize_krw,
                tax_krw=g.tax_krw,
                net_prize_krw=g.net_prize_krw,
                prize_is_estimated=g.prize_is_estimated,
            )
            for g in result.games
        ],
    )


def _games_from_json(raw_games: list[dict[str, object]]) -> list[ParsedTicketGame]:
    parsed: list[ParsedTicketGame] = []
    for idx, g in enumerate(raw_games):
        raw_nums = g.get("numbers", [])
        nums = tuple(int(str(n)) for n in raw_nums) if isinstance(raw_nums, list) else ()
        raw_type = str(g.get("purchase_type", "manual"))
        purchase_type: PurchaseType = (
            raw_type if raw_type in {"auto", "manual", "semi_auto"} else "manual"
        )
        label = str(g.get("game_label") or GAME_LABELS[idx])
        parsed.append(
            ParsedTicketGame(
                game_label=label,
                purchase_type=purchase_type,
                numbers=nums,
            )
        )
    return parsed


def _entry_to_response(entry: LedgerEntryRow, draw_row: DrawRow | None) -> LedgerEntryResponse:
    games = _games_from_json(entry.games)
    scored = score_ticket_games(
        entry.round,
        games,
        draw_row,
        ticket_fingerprint=entry.ticket_fingerprint,
        has_tr_code=entry.is_qr_verified,
    )
    return LedgerEntryResponse(
        id=entry.id,
        round=entry.round,
        source=cast(LedgerSource, entry.source),
        is_qr_verified=entry.is_qr_verified,
        is_purchased=entry.is_purchased,
        status=cast(TicketStatus, entry.status),
        drawn_on=scored.drawn_on,
        scheduled_draw_date=scored.scheduled_draw_date,
        claim_deadline=entry.claim_deadline,
        is_claimed=entry.is_claimed,
        memo=entry.memo,
        game_count=entry.game_count,
        total_cost_krw=entry.total_cost_krw,
        total_gross_prize_krw=entry.total_gross_prize_krw,
        total_tax_krw=entry.total_tax_krw,
        total_net_prize_krw=entry.total_net_prize_krw,
        best_rank=entry.best_rank,
        win_count=entry.win_count,
        winning_numbers=list(scored.winning_numbers) if scored.winning_numbers else None,
        bonus_number=scored.bonus_number,
        games=[
            ScoredGameResponse(
                game_label=g.game_label,
                purchase_type=g.purchase_type,
                numbers=list(g.numbers),
                matched_numbers=list(g.matched_numbers),
                bonus_matched=g.bonus_matched,
                rank=g.rank,
                result_label=g.result_label,
                gross_prize_krw=g.gross_prize_krw,
                tax_krw=g.tax_krw,
                net_prize_krw=g.net_prize_krw,
                prize_is_estimated=g.prize_is_estimated,
            )
            for g in scored.games
        ],
        created_at=entry.created_at,
    )


async def get_latest_draw_payload(session: AsyncSession) -> LatestDrawResponse:
    """Return latest stored official draw alongside KST next-draw countdown metadata."""
    total_rounds = await session.scalar(select(func.count(DrawRow.round))) or 0
    latest_row = await session.scalar(select(DrawRow).order_by(DrawRow.round.desc()).limit(1))
    next_round, next_draw_at = next_draw_info()
    return LatestDrawResponse(
        latest=_draw_to_response(latest_row) if latest_row is not None else None,
        total_rounds=int(total_rounds),
        next_round=next_round,
        next_draw_at=next_draw_at,
    )


async def get_draw_by_round(session: AsyncSession, round_no: int) -> DrawResponse:
    """Return official draw details for ``round_no`` or raise 404."""
    row = await session.get(DrawRow, round_no)
    if row is None:
        raise ApiError(
            404,
            "회차를 찾을 수 없습니다",
            f"제 {round_no}회 공식 추첨 데이터가 아직 없습니다.",
            error_type="urn:guna:error:draw-not-found",
        )
    return _draw_to_response(row)


async def scan_qr_ticket(session: AsyncSession, payload: str) -> TicketCheckResponse:
    """Validate and score a Donghaeng Lottery QR payload."""
    try:
        parsed = parse_dhlottery_qr(payload)
    except QrParseError as exc:
        raise ApiError(
            400,
            "QR 코드를 읽지 못했습니다",
            str(exc),
            error_type="urn:guna:error:invalid-qr",
        ) from exc

    draw_row = await session.get(DrawRow, parsed.round)
    scored = score_ticket_games(
        parsed.round,
        parsed.games,
        draw_row,
        ticket_fingerprint=parsed.ticket_fingerprint,
        has_tr_code=parsed.has_tr_code,
    )
    return _result_to_check_response(scored)


async def check_manual_ticket(
    session: AsyncSession,
    body: TicketCheckRequest,
) -> TicketCheckResponse:
    """Score manually submitted games against official draw data."""
    games = tuple(
        ParsedTicketGame(
            game_label=GAME_LABELS[idx],
            purchase_type=g.purchase_type,
            numbers=tuple(g.numbers),
        )
        for idx, g in enumerate(body.games)
    )
    draw_row = await session.get(DrawRow, body.round)
    scored = score_ticket_games(body.round, games, draw_row)
    return _result_to_check_response(scored)


def _normalize_memo(raw: str | None) -> str | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    return cleaned or None


def _resolve_create_input(
    body: LedgerCreateRequest,
) -> tuple[int, tuple[ParsedTicketGame, ...], str | None, bool]:
    if body.source == "qr":
        if not body.qr_payload:
            raise ApiError(
                400,
                "QR 코드가 필요합니다",
                "QR 인증 저장에는 QR 코드 값이 필요합니다.",
                error_type="urn:guna:error:invalid-qr",
            )
        try:
            parsed = parse_dhlottery_qr(body.qr_payload)
        except QrParseError as exc:
            raise ApiError(
                400,
                "QR 코드를 읽지 못했습니다",
                str(exc),
                error_type="urn:guna:error:invalid-qr",
            ) from exc
        return (parsed.round, parsed.games, parsed.ticket_fingerprint, True)

    if body.round is None or not body.games:
        raise ApiError(
            400,
            "저장할 번호가 부족합니다",
            "회차와 최소 1개 이상의 게임 번호를 선택해 주세요.",
            error_type="urn:guna:error:invalid-ledger-input",
        )
    games = tuple(
        ParsedTicketGame(
            game_label=GAME_LABELS[idx],
            purchase_type=g.purchase_type,
            numbers=tuple(g.numbers),
        )
        for idx, g in enumerate(body.games)
    )
    return (body.round, games, None, False)


async def _load_draws_map(session: AsyncSession, rounds: set[int]) -> dict[int, DrawRow]:
    if not rounds:
        return {}
    rows = (await session.scalars(select(DrawRow).where(DrawRow.round.in_(rounds)))).all()
    return {r.round: r for r in rows}


async def _refresh_pending_entries(
    session: AsyncSession,
    entries: Sequence[LedgerEntryRow],
    draws_map: dict[int, DrawRow],
) -> None:
    dirty = False
    for entry in entries:
        if entry.status != "pending":
            continue
        draw_row = draws_map.get(entry.round)
        if draw_row is None:
            continue
        scored = score_ticket_games(
            entry.round,
            _games_from_json(entry.games),
            draw_row,
            ticket_fingerprint=entry.ticket_fingerprint,
            has_tr_code=entry.is_qr_verified,
        )
        entry.status = scored.status
        entry.best_rank = scored.best_rank
        entry.win_count = scored.win_count
        entry.total_gross_prize_krw = scored.total_gross_prize_krw
        entry.total_tax_krw = scored.total_tax_krw
        entry.total_net_prize_krw = scored.total_net_prize_krw
        entry.claim_deadline = scored.claim_deadline
        dirty = True
    if dirty:
        await session.commit()


async def create_ledger_entry(
    session: AsyncSession,
    user: UserRow,
    body: LedgerCreateRequest,
) -> LedgerEntryResponse:
    """Create a ledger entry from QR scan, recommended picks, or manual input."""
    round_no, games, fingerprint, is_qr_verified = _resolve_create_input(body)

    if body.client_entry_id:
        existing_client = await session.scalar(
            select(LedgerEntryRow).where(
                LedgerEntryRow.user_id == user.id,
                LedgerEntryRow.client_entry_id == body.client_entry_id,
            )
        )
        if existing_client is not None:
            draw_row = await session.get(DrawRow, existing_client.round)
            return _entry_to_response(existing_client, draw_row)

    if fingerprint is not None:
        dup = await session.scalar(
            select(LedgerEntryRow.id).where(
                LedgerEntryRow.user_id == user.id,
                LedgerEntryRow.ticket_fingerprint == fingerprint,
            )
        )
        if dup is not None:
            raise ApiError(
                409,
                "이미 가계부에 저장된 복권입니다",
                "같은 QR 복권이 이미 내 가계부에 등록되어 있습니다.",
                error_type="urn:guna:error:duplicate-ticket",
            )

    draw_row = await session.get(DrawRow, round_no)
    scored = score_ticket_games(
        round_no,
        games,
        draw_row,
        ticket_fingerprint=fingerprint,
        has_tr_code=is_qr_verified,
    )
    entry = LedgerEntryRow(
        user_id=user.id,
        round=round_no,
        source=body.source,
        ticket_fingerprint=fingerprint,
        client_entry_id=body.client_entry_id,
        is_qr_verified=is_qr_verified,
        is_purchased=body.is_purchased,
        games=[
            {
                "game_label": g.game_label,
                "purchase_type": g.purchase_type,
                "numbers": list(g.numbers),
            }
            for g in games
        ],
        game_count=len(games),
        total_cost_krw=scored.total_cost_krw,
        status=scored.status,
        best_rank=scored.best_rank,
        win_count=scored.win_count,
        total_gross_prize_krw=scored.total_gross_prize_krw,
        total_tax_krw=scored.total_tax_krw,
        total_net_prize_krw=scored.total_net_prize_krw,
        claim_deadline=scored.claim_deadline,
        is_claimed=False,
        memo=_normalize_memo(body.memo),
    )
    session.add(entry)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ApiError(
            409,
            "이미 저장된 기록입니다",
            "중복된 복권 기록은 저장할 수 없습니다.",
            error_type="urn:guna:error:duplicate-ticket",
        ) from exc
    await session.refresh(entry)
    return _entry_to_response(entry, draw_row)


async def list_ledger_entries(
    session: AsyncSession,
    user: UserRow,
    *,
    filter_kind: LedgerFilter = "all",
    limit: int = 50,
) -> list[LedgerEntryResponse]:
    """Return user ledger entries, lazily scoring any newly drawn pending entries."""
    all_entries = (
        await session.scalars(
            select(LedgerEntryRow)
            .where(LedgerEntryRow.user_id == user.id)
            .order_by(LedgerEntryRow.created_at.desc(), LedgerEntryRow.id.desc())
        )
    ).all()
    draws_map = await _load_draws_map(session, {e.round for e in all_entries})
    await _refresh_pending_entries(session, all_entries, draws_map)

    if filter_kind == "won":
        filtered = [e for e in all_entries if e.status == "won"]
    elif filter_kind == "pending":
        filtered = [e for e in all_entries if e.status == "pending"]
    elif filter_kind == "watch":
        filtered = [e for e in all_entries if not e.is_purchased]
    else:
        filtered = list(all_entries)

    return [_entry_to_response(e, draws_map.get(e.round)) for e in filtered[:limit]]


async def get_ledger_summary(session: AsyncSession, user: UserRow) -> LedgerSummaryResponse:
    """Compute spend/prize/ROI summary across purchased entries (watch-only counted separately)."""
    entries = (
        await session.scalars(select(LedgerEntryRow).where(LedgerEntryRow.user_id == user.id))
    ).all()
    draws_map = await _load_draws_map(session, {e.round for e in entries})
    await _refresh_pending_entries(session, entries, draws_map)

    purchased = [e for e in entries if e.is_purchased]
    watch_count = len(entries) - len(purchased)
    total_games = sum(e.game_count for e in purchased)
    total_cost = sum(e.total_cost_krw for e in purchased)
    total_gross = sum(e.total_gross_prize_krw for e in purchased)
    total_tax = sum(e.total_tax_krw for e in purchased)
    total_net = sum(e.total_net_prize_krw for e in purchased)
    net_profit = total_net - total_cost
    roi_percent = round((net_profit / total_cost) * 100, 1) if total_cost > 0 else 0.0
    win_entries = sum(1 for e in purchased if e.status == "won")
    pending_entries = sum(1 for e in purchased if e.status == "pending")
    ranks = [e.best_rank for e in purchased if e.best_rank is not None]
    return LedgerSummaryResponse(
        purchased_entries=len(purchased),
        watch_entries=watch_count,
        total_games=total_games,
        total_cost_krw=total_cost,
        total_gross_prize_krw=total_gross,
        total_tax_krw=total_tax,
        total_net_prize_krw=total_net,
        net_profit_krw=net_profit,
        roi_percent=roi_percent,
        win_entries=win_entries,
        pending_entries=pending_entries,
        best_rank=min(ranks) if ranks else None,
    )


async def patch_ledger_entry(
    session: AsyncSession,
    user: UserRow,
    entry_id: int,
    body: LedgerPatchRequest,
) -> LedgerEntryResponse:
    """Update purchase flag, claimed flag, or memo on an owned ledger entry."""
    entry = await session.scalar(
        select(LedgerEntryRow).where(
            LedgerEntryRow.id == entry_id,
            LedgerEntryRow.user_id == user.id,
        )
    )
    if entry is None:
        raise ApiError(
            404,
            "가계부 기록을 찾을 수 없습니다",
            "요청한 기록이 없거나 접근 권한이 없습니다.",
            error_type="urn:guna:error:ledger-not-found",
        )
    if body.is_purchased is not None:
        entry.is_purchased = body.is_purchased
    if body.is_claimed is not None:
        entry.is_claimed = body.is_claimed
    if "memo" in body.model_fields_set:
        entry.memo = _normalize_memo(body.memo)

    await session.commit()
    await session.refresh(entry)
    draw_row = await session.get(DrawRow, entry.round)
    return _entry_to_response(entry, draw_row)


async def delete_ledger_entry(session: AsyncSession, user: UserRow, entry_id: int) -> None:
    """Delete an owned ledger entry or raise 404."""
    entry = await session.scalar(
        select(LedgerEntryRow).where(
            LedgerEntryRow.id == entry_id,
            LedgerEntryRow.user_id == user.id,
        )
    )
    if entry is None:
        raise ApiError(
            404,
            "가계부 기록을 찾을 수 없습니다",
            "삭제할 기록이 없거나 접근 권한이 없습니다.",
            error_type="urn:guna:error:ledger-not-found",
        )
    await session.delete(entry)
    await session.commit()


async def sync_ledger_entries(
    session: AsyncSession,
    user: UserRow,
    body: LedgerSyncRequest,
) -> LedgerSyncResponse:
    """Idempotently import guest localStorage ledger entries into the user's account."""
    imported = 0
    skipped = 0
    out: list[LedgerEntryResponse] = []

    for item in body.entries:
        if item.client_entry_id:
            exists = await session.scalar(
                select(LedgerEntryRow.id).where(
                    LedgerEntryRow.user_id == user.id,
                    LedgerEntryRow.client_entry_id == item.client_entry_id,
                )
            )
            if exists is not None:
                skipped += 1
                continue
        try:
            created = await create_ledger_entry(session, user, item)
        except ApiError as exc:
            if exc.status in {400, 409}:
                skipped += 1
                continue
            raise
        imported += 1
        out.append(created)

    return LedgerSyncResponse(imported=imported, skipped=skipped, entries=out)

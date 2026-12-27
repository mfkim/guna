"""Async services for shareable group lotto pots and prize split calculation."""

import re
import secrets
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from guna.api.errors import ApiError
from guna.api.schemas_pots import (
    PotCreateRequest,
    PotDetailResponse,
    PotEntryCreateRequest,
    PotEntryResponse,
    PotListResponse,
    PotSummaryResponse,
)
from guna.db.models import DrawRow, LottoPotEntryRow, LottoPotRow, UserRow
from guna.tickets.qr import ParsedTicketGame, score_ticket_games

INVITE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
INVITE_CODE_RE = re.compile(r"^[A-Z0-9]{6,16}$")
MAX_POT_ENTRIES = 50
ENTRY_COST_KRW = 1_000


def _generate_invite_code(length: int = 8) -> str:
    return "".join(secrets.choice(INVITE_ALPHABET) for _ in range(length))


def _normalize_invite_code(raw: str) -> str:
    code = raw.strip().upper()
    if not INVITE_CODE_RE.match(code):
        raise ApiError(
            404,
            "Pot not found",
            "유효하지 않은 로또 팟 초대 코드입니다.",
            error_type="urn:guna:error:pot-not-found",
        )
    return code


def _resolve_participant_name(raw: str | None, viewer: UserRow | None, *, field_label: str) -> str:
    if raw:
        return raw
    if viewer is not None:
        return viewer.nickname
    raise ApiError(
        422,
        "Nickname required",
        f"비로그인 참여 시 {field_label} 입력이 필요합니다.",
        error_type="urn:guna:error:nickname-required",
    )


def _evaluate_pot(
    pot: LottoPotRow,
    entries: list[LottoPotEntryRow],
    draw_row: DrawRow | None,
) -> PotDetailResponse:
    parsed_games = [
        ParsedTicketGame(
            game_label=str(idx + 1),
            purchase_type="manual",
            numbers=tuple(entry.numbers),
        )
        for idx, entry in enumerate(entries)
    ]
    unique_participants = len({e.participant_name.strip().lower() for e in entries})

    if parsed_games:
        result = score_ticket_games(pot.round, parsed_games, draw_row)
        total_cost = len(entries) * pot.entry_cost_krw
        total_gross = result.total_gross_prize_krw
        total_tax = result.total_tax_krw
        total_net = result.total_net_prize_krw
        status: Literal["pending", "won", "lost"] = result.status
        winning_numbers = (
            list(result.winning_numbers) if result.winning_numbers is not None else None
        )
        bonus_number = result.bonus_number
        drawn_on = result.drawn_on
        entry_responses = [
            PotEntryResponse(
                id=entry.id,
                participant_name=entry.participant_name,
                user_id=entry.user_id,
                numbers=list(scored.numbers),
                matched_numbers=list(scored.matched_numbers),
                bonus_matched=scored.bonus_matched,
                rank=scored.rank,
                result_label=scored.result_label,
                gross_prize_krw=scored.gross_prize_krw,
                tax_krw=scored.tax_krw,
                net_prize_krw=scored.net_prize_krw,
                created_at=entry.created_at,
            )
            for entry, scored in zip(entries, result.games, strict=True)
        ]
    else:
        total_cost = 0
        total_gross = 0
        total_tax = 0
        total_net = 0
        status = "pending" if draw_row is None else "lost"
        winning_numbers = list(draw_row.to_domain().numbers) if draw_row is not None else None
        bonus_number = draw_row.bonus if draw_row is not None else None
        drawn_on = draw_row.drawn_on if draw_row is not None else None
        entry_responses = []

    per_person_net = total_net // unique_participants if unique_participants > 0 else 0
    return PotDetailResponse(
        invite_code=pot.invite_code,
        title=pot.title,
        round=pot.round,
        host_nickname=pot.host_nickname,
        note=pot.note,
        entry_count=len(entries),
        participant_count=unique_participants,
        status=status,
        total_cost_krw=total_cost,
        total_net_prize_krw=total_net,
        created_at=pot.created_at,
        entry_cost_krw=pot.entry_cost_krw,
        max_entries=MAX_POT_ENTRIES,
        drawn_on=drawn_on,
        winning_numbers=winning_numbers,
        bonus_number=bonus_number,
        total_gross_prize_krw=total_gross,
        total_tax_krw=total_tax,
        per_person_net_prize_krw=per_person_net,
        entries=entry_responses,
    )


async def _build_pot_detail(session: AsyncSession, pot: LottoPotRow) -> PotDetailResponse:
    entries = list(
        (
            await session.scalars(
                select(LottoPotEntryRow)
                .where(LottoPotEntryRow.pot_id == pot.id)
                .order_by(LottoPotEntryRow.created_at.asc(), LottoPotEntryRow.id.asc())
            )
        ).all()
    )
    draw_row = await session.get(DrawRow, pot.round)
    return _evaluate_pot(pot, entries, draw_row)


async def create_lotto_pot(
    session: AsyncSession,
    *,
    body: PotCreateRequest,
    viewer: UserRow | None = None,
) -> PotDetailResponse:
    """Create a shareable group lotto pot room and optional host entry."""
    host_name = _resolve_participant_name(body.host_nickname, viewer, field_label="방장 닉네임")
    latest_drawn_round = int(await session.scalar(select(func.max(DrawRow.round))) or 0)
    target_round = body.round if body.round is not None else latest_drawn_round + 1

    invite_code = ""
    for _ in range(5):
        candidate = _generate_invite_code()
        exists = await session.scalar(
            select(LottoPotRow.id).where(LottoPotRow.invite_code == candidate)
        )
        if exists is None:
            invite_code = candidate
            break
    if not invite_code:
        raise ApiError(500, "Invite code generation failed", "초대 코드 생성에 실패했습니다.")

    pot = LottoPotRow(
        invite_code=invite_code,
        title=body.title,
        round=target_round,
        host_nickname=host_name,
        host_user_id=viewer.id if viewer is not None else None,
        note=body.note,
        entry_cost_krw=ENTRY_COST_KRW,
    )
    session.add(pot)
    await session.flush()

    if body.initial_numbers is not None:
        session.add(
            LottoPotEntryRow(
                pot_id=pot.id,
                participant_name=host_name,
                user_id=viewer.id if viewer is not None else None,
                numbers=body.initial_numbers,
            )
        )

    await session.commit()
    await session.refresh(pot)
    return await _build_pot_detail(session, pot)


async def get_lotto_pot(session: AsyncSession, *, invite_code: str) -> PotDetailResponse:
    """Fetch a group lotto pot room with dynamically scored entries."""
    code = _normalize_invite_code(invite_code)
    pot = await session.scalar(select(LottoPotRow).where(LottoPotRow.invite_code == code))
    if pot is None:
        raise ApiError(
            404,
            "Pot not found",
            "해당 초대 코드의 로또 팟을 찾을 수 없습니다.",
            error_type="urn:guna:error:pot-not-found",
        )
    return await _build_pot_detail(session, pot)


async def add_lotto_pot_entry(
    session: AsyncSession,
    *,
    invite_code: str,
    body: PotEntryCreateRequest,
    viewer: UserRow | None = None,
) -> PotDetailResponse:
    """Append a participant game entry to a group lotto pot."""
    code = _normalize_invite_code(invite_code)
    pot = await session.scalar(select(LottoPotRow).where(LottoPotRow.invite_code == code))
    if pot is None:
        raise ApiError(
            404,
            "Pot not found",
            "해당 초대 코드의 로또 팟을 찾을 수 없습니다.",
            error_type="urn:guna:error:pot-not-found",
        )

    participant_name = _resolve_participant_name(
        body.participant_name, viewer, field_label="참여자 닉네임"
    )
    current_count = int(
        await session.scalar(
            select(func.count(LottoPotEntryRow.id)).where(LottoPotEntryRow.pot_id == pot.id)
        )
        or 0
    )
    if current_count >= MAX_POT_ENTRIES:
        raise ApiError(
            409,
            "Pot is full",
            f"로또 팟은 최대 {MAX_POT_ENTRIES}게임까지 참여할 수 있습니다.",
            error_type="urn:guna:error:pot-full",
        )

    session.add(
        LottoPotEntryRow(
            pot_id=pot.id,
            participant_name=participant_name,
            user_id=viewer.id if viewer is not None else None,
            numbers=body.numbers,
        )
    )
    await session.commit()
    return await _build_pot_detail(session, pot)


async def list_my_lotto_pots(
    session: AsyncSession,
    *,
    user_id: int,
    limit: int = 30,
) -> PotListResponse:
    """List pots hosted by or joined by the authenticated user."""
    joined_pot_ids = select(LottoPotEntryRow.pot_id).where(LottoPotEntryRow.user_id == user_id)
    pots = list(
        (
            await session.scalars(
                select(LottoPotRow)
                .where(
                    or_(
                        LottoPotRow.host_user_id == user_id,
                        LottoPotRow.id.in_(joined_pot_ids),
                    )
                )
                .order_by(LottoPotRow.created_at.desc(), LottoPotRow.id.desc())
                .limit(limit)
            )
        ).all()
    )
    if not pots:
        return PotListResponse(total=0, items=[])

    pot_ids = [p.id for p in pots]
    entries_by_pot: dict[int, list[LottoPotEntryRow]] = {pid: [] for pid in pot_ids}
    for entry in (
        await session.scalars(
            select(LottoPotEntryRow)
            .where(LottoPotEntryRow.pot_id.in_(pot_ids))
            .order_by(LottoPotEntryRow.created_at.asc(), LottoPotEntryRow.id.asc())
        )
    ).all():
        entries_by_pot[entry.pot_id].append(entry)

    rounds = list({p.round for p in pots})
    draws = {
        d.round: d
        for d in (await session.scalars(select(DrawRow).where(DrawRow.round.in_(rounds))))
    }

    items: list[PotSummaryResponse] = []
    for pot in pots:
        detail = _evaluate_pot(pot, entries_by_pot[pot.id], draws.get(pot.round))
        items.append(
            PotSummaryResponse(
                invite_code=detail.invite_code,
                title=detail.title,
                round=detail.round,
                host_nickname=detail.host_nickname,
                note=detail.note,
                entry_count=detail.entry_count,
                participant_count=detail.participant_count,
                status=detail.status,
                total_cost_krw=detail.total_cost_krw,
                total_net_prize_krw=detail.total_net_prize_krw,
                created_at=detail.created_at,
            )
        )
    return PotListResponse(total=len(items), items=items)

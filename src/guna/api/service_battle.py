"""Async services for weekly prediction battles, lazy scoring, and leaderboard."""

from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from guna.api.errors import ApiError
from guna.api.schemas_battle import (
    BattleEntryResponse,
    BattleEntryUpsertRequest,
    BattleLeaderboardResponse,
    BattleLeaderboardRowSchema,
    CurrentBattleResponse,
)
from guna.api.schemas_community import AuthorBadgeSummarySchema
from guna.api.service_community import _load_author_summaries
from guna.db.models import DrawRow, WeeklyBattleEntryRow
from guna.scoring import rank as score_rank

POINTS_BY_RANK: dict[int, int] = {
    1: 1000,
    2: 300,
    3: 100,
    4: 30,
    5: 10,
}
POINTS_BY_MATCHES: dict[int, int] = {
    2: 3,
    1: 1,
    0: 0,
}


def _battle_points(prize_rank: int | None, matches: int) -> int:
    if prize_rank is not None:
        return POINTS_BY_RANK[prize_rank]
    return POINTS_BY_MATCHES.get(matches, 0)


async def score_pending_battle_entries(session: AsyncSession) -> int:
    """Lazily and idempotently score battle entries for rounds that have been drawn."""
    pending_rounds = list(
        (
            await session.scalars(
                select(WeeklyBattleEntryRow.round)
                .where(WeeklyBattleEntryRow.scored_at.is_(None))
                .distinct()
            )
        ).all()
    )
    if not pending_rounds:
        return 0

    drawn_rows = {
        row.round: row
        for row in (await session.scalars(select(DrawRow).where(DrawRow.round.in_(pending_rounds))))
    }
    if not drawn_rows:
        return 0

    entries = list(
        (
            await session.scalars(
                select(WeeklyBattleEntryRow).where(
                    WeeklyBattleEntryRow.scored_at.is_(None),
                    WeeklyBattleEntryRow.round.in_(list(drawn_rows.keys())),
                )
            )
        ).all()
    )
    now = datetime.now(UTC)
    scored_count = 0
    for entry in entries:
        draw = drawn_rows[entry.round].to_domain()
        matches = len(set(entry.numbers) & set(draw.numbers))
        bonus_matched = draw.bonus in entry.numbers
        prize_rank = score_rank(entry.numbers, draw)
        entry.matches = matches
        entry.bonus_matched = bonus_matched
        entry.rank = prize_rank
        entry.points = _battle_points(prize_rank, matches)
        entry.scored_at = now
        scored_count += 1

    if scored_count > 0:
        await session.commit()
    return scored_count


def _entry_to_response(
    entry: WeeklyBattleEntryRow,
    author: AuthorBadgeSummarySchema,
) -> BattleEntryResponse:
    return BattleEntryResponse(
        id=entry.id,
        round=entry.round,
        numbers=list(entry.numbers),
        motto=entry.motto,
        matches=entry.matches,
        bonus_matched=entry.bonus_matched,
        rank=entry.rank,
        points=entry.points,
        scored_at=entry.scored_at,
        author=author,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


async def get_current_battle(
    session: AsyncSession,
    *,
    viewer_id: int | None = None,
) -> CurrentBattleResponse:
    """Return current target-round entries, viewer entry, and last scored round top 10."""
    await score_pending_battle_entries(session)

    latest_drawn_round = int(await session.scalar(select(func.max(DrawRow.round))) or 0)
    target_round = latest_drawn_round + 1
    latest_scored_round_raw = await session.scalar(
        select(func.max(WeeklyBattleEntryRow.round)).where(
            WeeklyBattleEntryRow.scored_at.is_not(None)
        )
    )
    latest_scored_round = int(latest_scored_round_raw) if latest_scored_round_raw else None

    participant_count = int(
        await session.scalar(
            select(func.count(WeeklyBattleEntryRow.id)).where(
                WeeklyBattleEntryRow.round == target_round
            )
        )
        or 0
    )

    current_rows = list(
        (
            await session.scalars(
                select(WeeklyBattleEntryRow)
                .where(WeeklyBattleEntryRow.round == target_round)
                .order_by(WeeklyBattleEntryRow.updated_at.desc(), WeeklyBattleEntryRow.id.desc())
                .limit(30)
            )
        ).all()
    )

    my_entry_row: WeeklyBattleEntryRow | None = None
    if viewer_id is not None:
        my_entry_row = await session.scalar(
            select(WeeklyBattleEntryRow).where(
                WeeklyBattleEntryRow.round == target_round,
                WeeklyBattleEntryRow.user_id == viewer_id,
            )
        )

    last_top_rows: list[WeeklyBattleEntryRow] = []
    if latest_scored_round is not None:
        last_top_rows = list(
            (
                await session.scalars(
                    select(WeeklyBattleEntryRow)
                    .where(
                        WeeklyBattleEntryRow.round == latest_scored_round,
                        WeeklyBattleEntryRow.scored_at.is_not(None),
                    )
                    .order_by(
                        WeeklyBattleEntryRow.points.desc(),
                        WeeklyBattleEntryRow.matches.desc(),
                        WeeklyBattleEntryRow.id.asc(),
                    )
                    .limit(10)
                )
            ).all()
        )

    user_ids = [r.user_id for r in current_rows] + [r.user_id for r in last_top_rows]
    if my_entry_row is not None:
        user_ids.append(my_entry_row.user_id)
    authors = await _load_author_summaries(session, user_ids)

    return CurrentBattleResponse(
        latest_drawn_round=latest_drawn_round,
        target_round=target_round,
        latest_scored_round=latest_scored_round,
        participant_count=participant_count,
        my_entry=(
            _entry_to_response(my_entry_row, authors[my_entry_row.user_id])
            if my_entry_row is not None
            else None
        ),
        entries=[_entry_to_response(r, authors[r.user_id]) for r in current_rows],
        last_round_top=[_entry_to_response(r, authors[r.user_id]) for r in last_top_rows],
    )


async def upsert_battle_entry(
    session: AsyncSession,
    *,
    user_id: int,
    body: BattleEntryUpsertRequest,
) -> BattleEntryResponse:
    """Create or update the user's single prediction for an undrawn round."""
    latest_drawn_round = int(await session.scalar(select(func.max(DrawRow.round))) or 0)
    target_round = body.round if body.round is not None else latest_drawn_round + 1

    already_drawn = await session.get(DrawRow, target_round)
    if already_drawn is not None:
        raise ApiError(
            409,
            "Battle round closed",
            f"제 {target_round}회는 이미 추첨이 완료되어 예측 배틀에 참여할 수 없습니다.",
            error_type="urn:guna:error:battle-round-closed",
        )

    existing = await session.scalar(
        select(WeeklyBattleEntryRow).where(
            WeeklyBattleEntryRow.round == target_round,
            WeeklyBattleEntryRow.user_id == user_id,
        )
    )
    now = datetime.now(UTC)
    if existing is None:
        existing = WeeklyBattleEntryRow(
            round=target_round,
            user_id=user_id,
            numbers=body.numbers,
            motto=body.motto,
            created_at=now,
            updated_at=now,
        )
        session.add(existing)
    else:
        existing.numbers = body.numbers
        existing.motto = body.motto
        existing.updated_at = now

    await session.commit()
    await session.refresh(existing)
    authors = await _load_author_summaries(session, [user_id])
    return _entry_to_response(existing, authors[user_id])


async def get_battle_leaderboard(
    session: AsyncSession,
    *,
    round_no: int | None = None,
    limit: int = 30,
) -> BattleLeaderboardResponse:
    """Aggregate scored battle entries into an overall or per-round leaderboard."""
    await score_pending_battle_entries(session)

    stmt = select(WeeklyBattleEntryRow).where(WeeklyBattleEntryRow.scored_at.is_not(None))
    if round_no is not None:
        stmt = stmt.where(WeeklyBattleEntryRow.round == round_no)

    scored_rows = list((await session.scalars(stmt)).all())
    if not scored_rows:
        return BattleLeaderboardResponse(round_filter=round_no, total=0, items=[])

    stats: dict[int, dict[str, int | None]] = defaultdict(
        lambda: {
            "total_points": 0,
            "rounds": 0,
            "hits": 0,
            "best_rank": None,
            "matches": 0,
        }
    )
    for row in scored_rows:
        bucket = stats[row.user_id]
        bucket["total_points"] = int(bucket["total_points"] or 0) + int(row.points or 0)
        bucket["rounds"] = int(bucket["rounds"] or 0) + 1
        bucket["matches"] = int(bucket["matches"] or 0) + int(row.matches or 0)
        if row.rank is not None:
            bucket["hits"] = int(bucket["hits"] or 0) + 1
            prev_best = bucket["best_rank"]
            bucket["best_rank"] = row.rank if prev_best is None else min(prev_best, row.rank)

    ranked_users = sorted(
        stats.items(),
        key=lambda item: (
            -int(item[1]["total_points"] or 0),
            -int(item[1]["hits"] or 0),
            -int(item[1]["matches"] or 0),
            item[0],
        ),
    )
    total_users = len(ranked_users)
    top_slice = ranked_users[:limit]
    authors = await _load_author_summaries(session, [uid for uid, _ in top_slice])

    items = [
        BattleLeaderboardRowSchema(
            position=idx + 1,
            author=authors[uid],
            total_points=int(bucket["total_points"] or 0),
            rounds_participated=int(bucket["rounds"] or 0),
            hit_count=int(bucket["hits"] or 0),
            best_rank=bucket["best_rank"],
            total_matches=int(bucket["matches"] or 0),
        )
        for idx, (uid, bucket) in enumerate(top_slice)
    ]
    return BattleLeaderboardResponse(
        round_filter=round_no,
        total=total_users,
        items=items,
    )

"""Async services for community posts, comments, likes, and author badges."""

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from guna.api.errors import ApiError
from guna.api.schemas_community import (
    AuthorBadgeSummarySchema,
    CommentCreateRequest,
    CommentResponse,
    PostCreateRequest,
    PostDetailResponse,
    PostLikeToggleResponse,
    PostListResponse,
    PostSummaryResponse,
    PostUpdateRequest,
)
from guna.api.service_ledger import get_badge_profiles_for_users, score_pending_tickets_for_users
from guna.db.models import CommentRow, PostLikeRow, PostRow, TicketLedgerRow, UserRow


async def _load_author_summaries(
    session: AsyncSession,
    user_ids: Iterable[int],
) -> dict[int, AuthorBadgeSummarySchema]:
    ids = list(set(user_ids))
    if not ids:
        return {}

    users = {
        u.id: u for u in (await session.scalars(select(UserRow).where(UserRow.id.in_(ids)))).all()
    }
    badges = await get_badge_profiles_for_users(session, ids)
    summaries: dict[int, AuthorBadgeSummarySchema] = {}
    for uid in ids:
        user = users[uid]
        badge = badges[uid]
        summaries[uid] = AuthorBadgeSummarySchema(
            user_id=user.id,
            nickname=user.nickname,
            avatar_url=user.avatar_url,
            best_rank=badge.best_rank,
            best_rank_wins=badge.best_rank_wins,
            frame_code=badge.frame_code,
            representative_badge=badge.representative_badge,
            compact_rank_tag=badge.compact_rank_tag,
            compact_total_tag=badge.compact_total_tag,
            current_title_label=badge.current_title_label,
        )
    return summaries


def _post_row_to_summary(
    row: PostRow,
    *,
    author: AuthorBadgeSummarySchema,
    liked_by_me: bool,
) -> PostSummaryResponse:
    return PostSummaryResponse(
        id=row.id,
        category=row.category,
        title=row.title,
        content=row.content,
        round=row.round,
        shared_numbers=row.shared_numbers,
        ticket_ledger_id=row.ticket_ledger_id,
        verified_rank=row.verified_rank,
        verified_net_prize_krw=row.verified_net_prize_krw,
        like_count=row.like_count,
        comment_count=row.comment_count,
        liked_by_me=liked_by_me,
        author=author,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def list_posts(
    session: AsyncSession,
    *,
    category: Literal["win_cert", "number_share", "free"] | None = None,
    round_no: int | None = None,
    sort: Literal["latest", "popular"] = "latest",
    limit: int = 20,
    offset: int = 0,
    viewer_id: int | None = None,
) -> PostListResponse:
    """List community posts with batch-loaded author badge summaries."""
    filters = []
    if category is not None:
        filters.append(PostRow.category == category)
    if round_no is not None:
        filters.append(PostRow.round == round_no)

    order_by = (
        (
            (PostRow.like_count * 2 + PostRow.comment_count * 3).desc(),
            PostRow.like_count.desc(),
            PostRow.created_at.desc(),
            PostRow.id.desc(),
        )
        if sort == "popular"
        else (PostRow.created_at.desc(), PostRow.id.desc())
    )

    total = int(await session.scalar(select(func.count(PostRow.id)).where(*filters)) or 0)
    rows = list(
        (
            await session.scalars(
                select(PostRow).where(*filters).order_by(*order_by).limit(limit).offset(offset)
            )
        ).all()
    )
    if not rows:
        return PostListResponse(total=total, limit=limit, offset=offset, items=[])

    authors = await _load_author_summaries(session, [r.user_id for r in rows])
    liked_ids: set[int] = set()
    if viewer_id is not None:
        liked_ids = {
            int(pid)
            for pid in (
                await session.scalars(
                    select(PostLikeRow.post_id).where(
                        PostLikeRow.user_id == viewer_id,
                        PostLikeRow.post_id.in_([r.id for r in rows]),
                    )
                )
            ).all()
        }

    return PostListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[
            _post_row_to_summary(
                r,
                author=authors[r.user_id],
                liked_by_me=r.id in liked_ids,
            )
            for r in rows
        ],
    )


async def create_post(
    session: AsyncSession,
    *,
    user_id: int,
    body: PostCreateRequest,
) -> PostSummaryResponse:
    """Create a community post; ``win_cert`` requires a verified winning QR ticket."""
    verified_rank: int | None = None
    verified_net_prize: int | None = None
    post_round = body.round
    ticket_ledger_id: int | None = None
    shared_numbers = body.shared_numbers

    if body.category == "win_cert":
        if body.ticket_ledger_id is None:
            raise ApiError(
                422,
                "Verified ticket required",
                "win_cert posts require ticket_ledger_id referencing a winning QR ticket.",
                error_type="urn:guna:error:ticket-required",
            )
        await score_pending_tickets_for_users(session, [user_id])
        ticket = await session.get(TicketLedgerRow, body.ticket_ledger_id)
        if ticket is None or ticket.user_id != user_id:
            raise ApiError(
                404,
                "Ticket not found",
                "The referenced ledger ticket does not exist in your account.",
            )
        if not ticket.is_qr_verified or ticket.status != "won" or ticket.best_rank is None:
            raise ApiError(
                422,
                "Ticket is not a verified win",
                "Only QR-verified winning tickets can be certified in win_cert posts.",
                error_type="urn:guna:error:ticket-not-verified",
            )
        already_posted = await session.scalar(
            select(PostRow.id).where(PostRow.ticket_ledger_id == ticket.id)
        )
        if already_posted is not None:
            raise ApiError(
                409,
                "Ticket already certified",
                "This ticket already has a win certification post.",
                error_type="urn:guna:error:duplicate-win-cert",
            )
        ticket_ledger_id = ticket.id
        post_round = ticket.round
        verified_rank = ticket.best_rank
        verified_net_prize = ticket.total_net_prize_krw
    elif body.category == "number_share" and not shared_numbers:
        raise ApiError(
            422,
            "Numbers required",
            "number_share posts require at least 1 game in shared_numbers.",
            error_type="urn:guna:error:numbers-required",
        )

    post = PostRow(
        user_id=user_id,
        category=body.category,
        title=body.title,
        content=body.content,
        round=post_round,
        shared_numbers=shared_numbers,
        ticket_ledger_id=ticket_ledger_id,
        verified_rank=verified_rank,
        verified_net_prize_krw=verified_net_prize,
    )
    session.add(post)
    await session.commit()
    await session.refresh(post)

    author = (await _load_author_summaries(session, [user_id]))[user_id]
    return _post_row_to_summary(post, author=author, liked_by_me=False)


async def get_post_detail(
    session: AsyncSession,
    *,
    post_id: int,
    viewer_id: int | None = None,
) -> PostDetailResponse:
    """Return a single post along with comments and batch-loaded author badges."""
    post = await session.get(PostRow, post_id)
    if post is None:
        raise ApiError(404, "Post not found", f"Post {post_id} was not found.")

    comments = list(
        (
            await session.scalars(
                select(CommentRow)
                .where(CommentRow.post_id == post_id)
                .order_by(CommentRow.created_at.asc(), CommentRow.id.asc())
            )
        ).all()
    )
    authors = await _load_author_summaries(session, [post.user_id, *(c.user_id for c in comments)])

    liked_by_me = False
    if viewer_id is not None:
        liked = await session.scalar(
            select(PostLikeRow.post_id).where(
                PostLikeRow.post_id == post_id,
                PostLikeRow.user_id == viewer_id,
            )
        )
        liked_by_me = liked is not None

    summary = _post_row_to_summary(post, author=authors[post.user_id], liked_by_me=liked_by_me)
    return PostDetailResponse(
        **summary.model_dump(),
        comments=[
            CommentResponse(
                id=c.id,
                post_id=c.post_id,
                author=authors[c.user_id],
                content=c.content,
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
            for c in comments
        ],
    )


async def update_post(
    session: AsyncSession,
    *,
    post_id: int,
    user_id: int,
    body: PostUpdateRequest,
) -> PostSummaryResponse:
    """Update a post's title/content (author only)."""
    post = await session.get(PostRow, post_id)
    if post is None:
        raise ApiError(404, "Post not found", f"Post {post_id} was not found.")
    if post.user_id != user_id:
        raise ApiError(403, "Forbidden", "You can only edit your own posts.")

    if body.title is not None:
        post.title = body.title
    if body.content is not None:
        post.content = body.content
    post.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(post)

    liked = await session.scalar(
        select(PostLikeRow.post_id).where(
            PostLikeRow.post_id == post_id,
            PostLikeRow.user_id == user_id,
        )
    )
    author = (await _load_author_summaries(session, [user_id]))[user_id]
    return _post_row_to_summary(post, author=author, liked_by_me=liked is not None)


async def delete_post(
    session: AsyncSession,
    *,
    post_id: int,
    user_id: int,
) -> None:
    """Delete a post (author only)."""
    post = await session.get(PostRow, post_id)
    if post is None:
        raise ApiError(404, "Post not found", f"Post {post_id} was not found.")
    if post.user_id != user_id:
        raise ApiError(403, "Forbidden", "You can only delete your own posts.")

    await session.delete(post)
    await session.commit()


async def toggle_post_like(
    session: AsyncSession,
    *,
    post_id: int,
    user_id: int,
) -> PostLikeToggleResponse:
    """Toggle a user's like on a post and keep ``like_count`` synchronized."""
    post = await session.get(PostRow, post_id)
    if post is None:
        raise ApiError(404, "Post not found", f"Post {post_id} was not found.")

    existing = await session.get(PostLikeRow, (post_id, user_id))
    if existing is None:
        session.add(PostLikeRow(post_id=post_id, user_id=user_id))
        post.like_count += 1
        liked = True
    else:
        await session.delete(existing)
        post.like_count = max(0, post.like_count - 1)
        liked = False

    await session.commit()
    return PostLikeToggleResponse(post_id=post_id, liked=liked, like_count=post.like_count)


async def create_comment(
    session: AsyncSession,
    *,
    post_id: int,
    user_id: int,
    body: CommentCreateRequest,
) -> CommentResponse:
    """Add a comment to a post and increment ``comment_count``."""
    post = await session.get(PostRow, post_id)
    if post is None:
        raise ApiError(404, "Post not found", f"Post {post_id} was not found.")

    comment = CommentRow(post_id=post_id, user_id=user_id, content=body.content)
    session.add(comment)
    post.comment_count += 1
    await session.commit()
    await session.refresh(comment)

    author = (await _load_author_summaries(session, [user_id]))[user_id]
    return CommentResponse(
        id=comment.id,
        post_id=comment.post_id,
        author=author,
        content=comment.content,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
    )


async def delete_comment(
    session: AsyncSession,
    *,
    post_id: int,
    comment_id: int,
    user_id: int,
) -> None:
    """Delete a comment (author only) and decrement ``comment_count``."""
    comment = await session.scalar(
        select(CommentRow).where(
            CommentRow.id == comment_id,
            CommentRow.post_id == post_id,
        )
    )
    if comment is None:
        raise ApiError(404, "Comment not found", f"Comment {comment_id} was not found.")
    if comment.user_id != user_id:
        raise ApiError(403, "Forbidden", "You can only delete your own comments.")

    post = await session.get(PostRow, post_id)
    if post is not None:
        post.comment_count = max(0, post.comment_count - 1)
    await session.delete(comment)
    await session.commit()

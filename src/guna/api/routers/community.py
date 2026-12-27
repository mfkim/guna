"""Community feed CRUD endpoints: posts, win certifications, comments, and likes."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from guna.api.deps import get_current_user, get_optional_current_user, get_session
from guna.api.schemas_community import (
    CommentCreateRequest,
    CommentResponse,
    PostCreateRequest,
    PostDetailResponse,
    PostLikeToggleResponse,
    PostListResponse,
    PostSummaryResponse,
    PostUpdateRequest,
)
from guna.api.service_community import (
    create_comment,
    create_post,
    delete_comment,
    delete_post,
    get_post_detail,
    list_posts,
    toggle_post_like,
    update_post,
)
from guna.db.models import UserRow

router = APIRouter(prefix="/api/v1/community", tags=["community"])


@router.get(
    "/posts",
    response_model=PostListResponse,
    operation_id="listCommunityPosts",
)
async def get_posts(
    session: Annotated[AsyncSession, Depends(get_session)],
    viewer: Annotated[UserRow | None, Depends(get_optional_current_user)],
    category: Annotated[Literal["win_cert", "number_share", "free"] | None, Query()] = None,
    round_no: Annotated[int | None, Query(alias="round", ge=1)] = None,
    sort: Annotated[Literal["latest", "popular"], Query()] = "latest",
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PostListResponse:
    """List community posts with compact author badge tags and frame codes."""
    return await list_posts(
        session,
        category=category,
        round_no=round_no,
        sort=sort,
        limit=limit,
        offset=offset,
        viewer_id=viewer.id if viewer is not None else None,
    )


@router.post(
    "/posts",
    response_model=PostSummaryResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="createCommunityPost",
)
async def post_create(
    body: PostCreateRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> PostSummaryResponse:
    """Create a community post (win_cert posts require a QR-verified winning ticket)."""
    return await create_post(session, user_id=current_user.id, body=body)


@router.get(
    "/posts/{post_id}",
    response_model=PostDetailResponse,
    operation_id="getCommunityPost",
)
async def get_post(
    post_id: Annotated[int, Path(ge=1)],
    session: Annotated[AsyncSession, Depends(get_session)],
    viewer: Annotated[UserRow | None, Depends(get_optional_current_user)],
) -> PostDetailResponse:
    """Fetch a community post with comments and author badge summaries."""
    return await get_post_detail(
        session,
        post_id=post_id,
        viewer_id=viewer.id if viewer is not None else None,
    )


@router.patch(
    "/posts/{post_id}",
    response_model=PostSummaryResponse,
    operation_id="updateCommunityPost",
)
async def patch_post(
    post_id: Annotated[int, Path(ge=1)],
    body: PostUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> PostSummaryResponse:
    """Edit title or content of a post authored by the current user."""
    return await update_post(session, post_id=post_id, user_id=current_user.id, body=body)


@router.delete(
    "/posts/{post_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteCommunityPost",
)
async def remove_post(
    post_id: Annotated[int, Path(ge=1)],
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> Response:
    """Delete a post authored by the current user."""
    await delete_post(session, post_id=post_id, user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/posts/{post_id}/like",
    response_model=PostLikeToggleResponse,
    operation_id="togglePostLike",
)
async def post_like_toggle(
    post_id: Annotated[int, Path(ge=1)],
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> PostLikeToggleResponse:
    """Like or unlike a community post."""
    return await toggle_post_like(session, post_id=post_id, user_id=current_user.id)


@router.post(
    "/posts/{post_id}/comments",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="createPostComment",
)
async def post_comment_create(
    post_id: Annotated[int, Path(ge=1)],
    body: CommentCreateRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> CommentResponse:
    """Add a comment to a community post."""
    return await create_comment(session, post_id=post_id, user_id=current_user.id, body=body)


@router.delete(
    "/posts/{post_id}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deletePostComment",
)
async def remove_comment(
    post_id: Annotated[int, Path(ge=1)],
    comment_id: Annotated[int, Path(ge=1)],
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> Response:
    """Delete a comment authored by the current user."""
    await delete_comment(
        session,
        post_id=post_id,
        comment_id=comment_id,
        user_id=current_user.id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

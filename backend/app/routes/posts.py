from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_optional_current_user
from app.database import get_db
from app.schemas import CommentCreate, CommentResponse, PostCreate, PostResponse
from app.services import add_comment, create_post, delete_comment, get_comments, get_posts, get_public_collage_posts, like_post, unlike_post

router = APIRouter(prefix="/posts", tags=["posts"])


@router.get("", response_model=list[PostResponse])
def list_posts(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    viewer=Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> list[PostResponse]:
    return get_posts(db, viewer, limit=limit, offset=offset)


@router.get("/public-collage")
def public_collage(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[dict]:
    return get_public_collage_posts(db, limit=limit)


@router.post("", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
def publish_post(payload: PostCreate, user=Depends(get_current_user), db: Session = Depends(get_db)) -> PostResponse:
    return create_post(payload, user, db)


@router.post("/{post_id}/like", response_model=PostResponse)
def like(post_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)) -> PostResponse:
    return like_post(post_id, user, db)


@router.delete("/{post_id}/like", response_model=PostResponse)
def unlike(post_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)) -> PostResponse:
    return unlike_post(post_id, user, db)


@router.get("/{post_id}/comments", response_model=list[CommentResponse])
def list_comments(
    post_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    viewer=Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> list[CommentResponse]:
    return get_comments(post_id, db, viewer, limit=limit, offset=offset)


@router.post("/{post_id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
def create_comment(post_id: int, payload: CommentCreate, user=Depends(get_current_user), db: Session = Depends(get_db)) -> CommentResponse:
    return add_comment(post_id, payload, user, db)


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_comment(comment_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    delete_comment(comment_id, user, db)

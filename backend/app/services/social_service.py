from fastapi import HTTPException, status
import re
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models import Comment, Follow, Like, Post, User
from app.schemas import CommentCreate, CommentResponse, ExploreResponse, PostCreate, PostResponse, ProfileResponse, ProfileUpdate, UserSummary


def _post_options():
    return (joinedload(Post.user),)


def _post_responses(posts: list[Post], db: Session, viewer: User | None = None) -> list[PostResponse]:
    if not posts:
        return []
    post_ids = [post.id for post in posts]
    like_counts = dict(db.execute(select(Like.post_id, func.count(Like.id)).where(Like.post_id.in_(post_ids)).group_by(Like.post_id)).all())
    comment_counts = dict(db.execute(select(Comment.post_id, func.count(Comment.id)).where(Comment.post_id.in_(post_ids)).group_by(Comment.post_id)).all())
    liked_ids = set()
    if viewer is not None:
        liked_ids = set(db.scalars(select(Like.post_id).where(Like.user_id == viewer.id, Like.post_id.in_(post_ids))).all())
    return [
        PostResponse(
            id=post.id,
            profile_id=post.user_id,
            username=post.user.username,
            name=post.user.name,
            avatar=post.user.profile_picture,
            text=post.content,
            created_at=post.created_at,
            updated_at=post.updated_at,
            likes=like_counts.get(post.id, 0),
            comments=comment_counts.get(post.id, 0),
            liked_by_me=post.id in liked_ids,
        )
        for post in posts
    ]


def _user_summary(user: User, db: Session, viewer: User | None = None) -> UserSummary:
    followers = db.scalar(select(func.count()).select_from(Follow).where(Follow.following_id == user.id)) or 0
    following = db.scalar(select(func.count()).select_from(Follow).where(Follow.follower_id == user.id)) or 0
    is_following = bool(viewer and db.scalar(select(Follow.id).where(Follow.follower_id == viewer.id, Follow.following_id == user.id)))
    return UserSummary(id=user.id, name=user.name, username=user.username, bio=user.bio, avatar=user.profile_picture, followers=followers, following=following, is_following=is_following)


def _user_summaries(users: list[User], db: Session, viewer: User | None = None) -> list[UserSummary]:
    """Build summaries in a fixed number of queries instead of one set per user."""
    user_ids = [user.id for user in users]
    if not user_ids:
        return []
    follower_counts = dict(db.execute(select(Follow.following_id, func.count(Follow.id)).where(Follow.following_id.in_(user_ids)).group_by(Follow.following_id)).all())
    following_counts = dict(db.execute(select(Follow.follower_id, func.count(Follow.id)).where(Follow.follower_id.in_(user_ids)).group_by(Follow.follower_id)).all())
    followed_ids = set()
    if viewer:
        followed_ids = set(db.scalars(select(Follow.following_id).where(Follow.follower_id == viewer.id, Follow.following_id.in_(user_ids))).all())
    return [UserSummary(id=user.id, name=user.name, username=user.username, bio=user.bio, avatar=user.profile_picture, followers=follower_counts.get(user.id, 0), following=following_counts.get(user.id, 0), is_following=user.id in followed_ids) for user in users]


def get_posts(db: Session, viewer: User | None = None, *, limit: int = 20, offset: int = 0) -> list[PostResponse]:
    statement = select(Post).join(User, Post.user_id == User.id).options(*_post_options())
    if viewer is None:
        statement = statement.where(User.is_private.is_(False))
    else:
        statement = statement.where(or_(User.is_private.is_(False), Post.user_id == viewer.id))
    posts = list(db.scalars(statement.order_by(Post.created_at.desc(), Post.id.desc()).limit(limit).offset(offset)))
    return _post_responses(posts, db, viewer)


_MARKDOWN_IMAGE = re.compile(r"^!\[(?P<caption>[^\]]*)\]\((?P<url>https?://[^\s)]+)\)$", re.IGNORECASE)
_IMAGE_URL = re.compile(r"^https?://[^\s]+\.(?:png|jpe?g|gif|webp|avif)(?:\?[^\s]*)?$", re.IGNORECASE)


def get_public_collage_posts(db: Session, *, limit: int = 30) -> list[dict]:
    """Return public posts encoded as a direct image URL or Markdown image in content."""
    posts = db.scalars(
        select(Post).join(User, Post.user_id == User.id)
        .where(User.is_private.is_(False))
        .order_by(Post.created_at.desc(), Post.id.desc())
        .limit(limit * 3)
    ).all()
    collage = []
    for post in posts:
        content = post.content.strip()
        markdown_image = _MARKDOWN_IMAGE.fullmatch(content)
        if markdown_image:
            caption, image_url = markdown_image.group("caption"), markdown_image.group("url")
        elif _IMAGE_URL.fullmatch(content):
            caption, image_url = "", content
        else:
            continue
        collage.append({"id": post.id, "username": post.user.username, "handle": post.user.username,
                        "caption": caption, "image_url": image_url, "is_private": False})
        if len(collage) >= limit:
            break
    return collage


def get_profile(profile_id: int, db: Session, include_email: bool = False, viewer: User | None = None, *, limit: int = 20, offset: int = 0) -> ProfileResponse:
    user = db.get(User, profile_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")
    post_filter = Post.user_id == user.id
    if user.is_private and (viewer is None or viewer.id != user.id):
        post_filter = Post.user_id == user.id  # Retain the profile but expose no private posts.
        posts = []
        posts_count = 0
    else:
        posts = list(db.scalars(
            select(Post).where(post_filter).options(*_post_options()).order_by(Post.created_at.desc(), Post.id.desc()).limit(limit).offset(offset)
        ))
        posts_count = int(db.scalar(select(func.count(Post.id)).where(post_filter)) or 0)
    profile_posts = _post_responses(posts, db, viewer)
    summary = _user_summary(user, db, viewer)
    return ProfileResponse(id=user.id, name=user.name, username=user.username, email=user.email if include_email else None, location=user.location, bio=user.bio, avatar=user.profile_picture, posts_count=posts_count, followers=summary.followers, following=summary.following, is_following=summary.is_following, is_private=user.is_private, posts=profile_posts)


def update_profile(user: User, payload: ProfileUpdate, db: Session) -> ProfileResponse:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(user)
    return get_profile(user.id, db, include_email=True, viewer=user)


def create_post(payload: PostCreate, user: User, db: Session) -> PostResponse:
    content = payload.text.strip()
    if not content:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Post text cannot be blank")
    post = Post(user_id=user.id, content=content)
    db.add(post)
    db.commit()
    post = db.scalar(select(Post).where(Post.id == post.id).options(*_post_options()))
    return _post_responses([post], db, user)[0]


def like_post(post_id: int, user: User, db: Session) -> PostResponse:
    post = db.scalar(select(Post).where(Post.id == post_id).options(*_post_options()))
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    if db.scalar(select(Like.id).where(Like.user_id == user.id, Like.post_id == post.id)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Post is already liked")
    db.add(Like(user_id=user.id, post_id=post.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Post is already liked")
    updated = db.scalar(select(Post).where(Post.id == post_id).options(*_post_options()))
    return _post_responses([updated], db, user)[0]


def unlike_post(post_id: int, user: User, db: Session) -> PostResponse:
    like = db.scalar(select(Like).where(Like.post_id == post_id, Like.user_id == user.id))
    if like is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Like not found")
    db.delete(like)
    db.commit()
    post = db.scalar(select(Post).where(Post.id == post_id).options(*_post_options()))
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    return _post_responses([post], db, user)[0]


def _comment_response(comment: Comment, viewer: User | None = None) -> CommentResponse:
    return CommentResponse(id=comment.id, post_id=comment.post_id, user_id=comment.user_id, username=comment.user.username, name=comment.user.name, avatar=comment.user.profile_picture, content=comment.content, created_at=comment.created_at, can_delete=bool(viewer and viewer.id == comment.user_id))


def get_comments(post_id: int, db: Session, viewer: User | None = None, *, limit: int = 20, offset: int = 0) -> list[CommentResponse]:
    if db.get(Post, post_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    comments = db.scalars(select(Comment).where(Comment.post_id == post_id).options(joinedload(Comment.user)).order_by(Comment.created_at.asc(), Comment.id.asc()).limit(limit).offset(offset)).all()
    return [_comment_response(comment, viewer) for comment in comments]


def add_comment(post_id: int, payload: CommentCreate, user: User, db: Session) -> CommentResponse:
    if db.get(Post, post_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Comment cannot be blank")
    comment = Comment(post_id=post_id, user_id=user.id, content=content)
    db.add(comment)
    db.commit()
    return _comment_response(db.scalar(select(Comment).where(Comment.id == comment.id).options(joinedload(Comment.user))), user)


def delete_comment(comment_id: int, user: User, db: Session) -> None:
    comment = db.get(Comment, comment_id)
    if comment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found")
    if comment.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only delete your own comments")
    db.delete(comment)
    db.commit()


def follow_user(user_id: int, viewer: User, db: Session) -> UserSummary:
    if user_id == viewer.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot follow yourself")
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if db.scalar(select(Follow.id).where(Follow.follower_id == viewer.id, Follow.following_id == user_id)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You already follow this user")
    db.add(Follow(follower_id=viewer.id, following_id=user_id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You already follow this user")
    return _user_summary(target, db, viewer)


def unfollow_user(user_id: int, viewer: User, db: Session) -> UserSummary:
    follow = db.scalar(select(Follow).where(Follow.follower_id == viewer.id, Follow.following_id == user_id))
    if follow is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Follow not found")
    target = db.get(User, user_id)
    db.delete(follow)
    db.commit()
    return _user_summary(target, db, viewer)


def get_user_connections(user_id: int, relation: str, db: Session, viewer: User | None = None, *, limit: int = 20, offset: int = 0) -> list[UserSummary]:
    if db.get(User, user_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    target_column = Follow.follower_id if relation == "followers" else Follow.following_id
    condition = Follow.following_id == user_id if relation == "followers" else Follow.follower_id == user_id
    users = db.scalars(select(User).join(Follow, User.id == target_column).where(condition).order_by(User.name, User.id).limit(limit).offset(offset)).all()
    return _user_summaries(users, db, viewer)


def explore(db: Session, viewer: User | None = None) -> ExploreResponse:
    post_statement = select(Post).join(User, Post.user_id == User.id).options(*_post_options())
    if viewer is None:
        post_statement = post_statement.where(User.is_private.is_(False))
    else:
        post_statement = post_statement.where(or_(User.is_private.is_(False), Post.user_id == viewer.id))
    posts = db.scalars(post_statement.order_by(Post.created_at.desc(), Post.id.desc()).limit(20)).all()
    user_statement = select(User)
    if viewer is None:
        user_statement = user_statement.where(User.is_private.is_(False))
    else:
        user_statement = user_statement.where(or_(User.is_private.is_(False), User.id == viewer.id))
    users = db.scalars(user_statement.order_by(User.created_at.desc()).limit(12)).all()
    return ExploreResponse(posts=_post_responses(list(posts), db, viewer), users=_user_summaries(users, db, viewer))


def search_users(query: str, db: Session, viewer: User | None = None) -> list[UserSummary]:
    term = query.strip()
    if not term:
        return []
    user_filter = or_(User.username.ilike(f"%{term}%"), User.name.ilike(f"%{term}%"))
    if viewer is None:
        user_filter = user_filter & User.is_private.is_(False)
    else:
        user_filter = user_filter & or_(User.is_private.is_(False), User.id == viewer.id)
    users = db.scalars(select(User).where(user_filter).order_by(User.username).limit(20)).all()
    return _user_summaries(users, db, viewer)

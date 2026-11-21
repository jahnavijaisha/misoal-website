from datetime import datetime

from pydantic import BaseModel, Field

from .post import PostResponse


class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=1000)


class CommentResponse(BaseModel):
    id: int
    post_id: int
    user_id: int
    username: str
    name: str
    avatar: str
    content: str
    created_at: datetime
    can_delete: bool = False


class UserSummary(BaseModel):
    id: int
    name: str
    username: str
    bio: str
    avatar: str
    followers: int
    following: int
    is_following: bool = False


class ExploreResponse(BaseModel):
    posts: list[PostResponse]
    users: list[UserSummary]

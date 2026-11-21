from pydantic import BaseModel

from .post import PostResponse


class ProfileResponse(BaseModel):
    id: int
    name: str
    username: str
    email: str | None = None
    location: str
    bio: str
    avatar: str
    posts_count: int
    followers: int
    following: int
    is_following: bool = False
    is_private: bool
    posts: list[PostResponse]

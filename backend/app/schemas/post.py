from datetime import datetime

from pydantic import BaseModel, Field


class PostCreate(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class PostResponse(BaseModel):
    id: int
    profile_id: int
    username: str
    name: str
    avatar: str
    text: str
    created_at: datetime
    likes: int
    liked_by_me: bool = False
    comments: int
    updated_at: datetime

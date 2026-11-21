from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_optional_current_user
from app.database import get_db
from app.schemas import ExploreResponse, UserSummary
from app.services.social_service import explore, follow_user, get_user_connections, search_users, unfollow_user

router = APIRouter(tags=["users"])


@router.get("/explore", response_model=ExploreResponse)
def get_explore(viewer=Depends(get_optional_current_user), db: Session = Depends(get_db)) -> ExploreResponse:
    return explore(db, viewer)


@router.get("/users/search", response_model=list[UserSummary])
def search(q: str = "", viewer=Depends(get_optional_current_user), db: Session = Depends(get_db)) -> list[UserSummary]:
    return search_users(q, db, viewer)


@router.post("/users/{user_id}/follow", response_model=UserSummary)
def follow(user_id: int, viewer=Depends(get_current_user), db: Session = Depends(get_db)) -> UserSummary:
    return follow_user(user_id, viewer, db)


@router.delete("/users/{user_id}/follow", response_model=UserSummary)
def unfollow(user_id: int, viewer=Depends(get_current_user), db: Session = Depends(get_db)) -> UserSummary:
    return unfollow_user(user_id, viewer, db)


@router.get("/users/{user_id}/followers", response_model=list[UserSummary])
def followers(
    user_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    viewer=Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> list[UserSummary]:
    return get_user_connections(user_id, "followers", db, viewer, limit=limit, offset=offset)


@router.get("/users/{user_id}/following", response_model=list[UserSummary])
def following(
    user_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    viewer=Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> list[UserSummary]:
    return get_user_connections(user_id, "following", db, viewer, limit=limit, offset=offset)

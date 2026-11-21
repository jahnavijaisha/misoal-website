from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_optional_current_user
from app.database import get_db
from app.schemas import ProfileResponse, ProfileUpdate
from app.services import get_profile, update_profile

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("/me", response_model=ProfileResponse)
def retrieve_own_profile(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return get_profile(user.id, db, include_email=True, viewer=user, limit=limit, offset=offset)


@router.put("/me", response_model=ProfileResponse)
def edit_own_profile(payload: ProfileUpdate, user=Depends(get_current_user), db: Session = Depends(get_db)) -> ProfileResponse:
    return update_profile(user, payload, db)


@router.get("/{profile_id}", response_model=ProfileResponse)
def retrieve_profile(
    profile_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    current_user=Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return get_profile(profile_id, db, include_email=current_user is not None and current_user.id == profile_id, viewer=current_user, limit=limit, offset=offset)

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.security import create_user_token, hash_password, verify_password
from app.models import PrivacyMonitorUser
from app.schemas.auth import UserLogin, UserRegistration


def register_user(db: Session, payload: UserRegistration) -> tuple[PrivacyMonitorUser, str, int]:
    user = PrivacyMonitorUser(email=str(payload.email).lower(), password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with that email already exists")
    db.refresh(user)
    token, expires_in = create_user_token(user.id)
    return user, token, expires_in


def login_user(db: Session, payload: UserLogin) -> tuple[PrivacyMonitorUser, str, int]:
    user = db.scalar(select(PrivacyMonitorUser).where(PrivacyMonitorUser.email == str(payload.email).lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token, expires_in = create_user_token(user.id)
    return user, token, expires_in

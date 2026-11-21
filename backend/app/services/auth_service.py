from datetime import datetime, timezone

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.auth.security import create_access_token, hash_password, verify_password
from app.models import AuthToken, User
from app.schemas import AuthResponse, AuthUserResponse, LoginRequest, RegisterRequest
from fastapi import HTTPException, status


def user_response(user: User) -> AuthUserResponse:
    return AuthUserResponse(
        id=user.id, name=user.name, username=user.username, email=user.email,
        bio=user.bio, location=user.location, profile_picture=user.profile_picture,
        is_private=user.is_private,
    )


def _issue_token(user: User, db: Session) -> tuple[AuthResponse, str]:
    access_token, token_id, expires_at = create_access_token(user.id)
    db.add(AuthToken(id=token_id, user_id=user.id, expires_at=expires_at))
    db.commit()
    return AuthResponse(user=user_response(user)), access_token


def register_user(payload: RegisterRequest, db: Session) -> tuple[AuthResponse, str]:
    username = payload.username.strip().lower()
    email = str(payload.email).strip().lower()
    existing = db.scalar(select(User.id).where(or_(User.username == username, User.email == email)).limit(1))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username or email is already registered")
    user = User(
        name=payload.name.strip(),
        username=username,
        email=email,
        password_hash=hash_password(payload.password),
        is_private=payload.is_private,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _issue_token(user, db)


def login_user(payload: LoginRequest, db: Session) -> tuple[AuthResponse, str]:
    identifier = payload.identifier.strip().lower()
    user = db.scalar(select(User).where(or_(User.username == identifier, User.email == identifier)))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username/email or password")
    return _issue_token(user, db)


def logout_user(token_id: str, db: Session) -> None:
    token = db.get(AuthToken, token_id)
    if token is not None and token.revoked_at is None:
        token.revoked_at = datetime.now(timezone.utc)
        db.commit()


def purge_expired_tokens(db: Session) -> int:
    """Keep the server-side JWT allow-list bounded; JWT expiry still enforces access."""
    result = db.execute(delete(AuthToken).where(AuthToken.expires_at < datetime.now(timezone.utc)))
    db.commit()
    return result.rowcount or 0

from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete
from sqlalchemy.orm import Session
from fastapi.security import HTTPAuthorizationCredentials

from app.auth import bearer_scheme, get_current_user
from app.database import get_db
from app.config import settings
from app.models import PrivacyMonitorUser, RevokedUserToken
from app.schemas.auth import UserAuthResponse, UserLogin, UserRegistration, UserResponse
from app.services.auth import login_user, register_user

router = APIRouter(prefix="/v1/auth", tags=["authentication"])


@router.post("/register", response_model=UserAuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegistration, db: Session = Depends(get_db)) -> UserAuthResponse:
    user, token, expires_in = register_user(db, payload)
    return UserAuthResponse(user=UserResponse.model_validate(user), access_token=token, expires_in=expires_in)


@router.post("/login", response_model=UserAuthResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)) -> UserAuthResponse:
    user, token, expires_in = login_user(db, payload)
    return UserAuthResponse(user=UserResponse.model_validate(user), access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserResponse)
def me(user: PrivacyMonitorUser = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    user: PrivacyMonitorUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    try:
        claims = jwt.decode(credentials.credentials, settings.require_jwt_secret(), algorithms=[settings.jwt_algorithm])
        token_id = str(claims["jti"])
        expires_at = datetime.fromtimestamp(int(claims["exp"]), tz=timezone.utc)
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Valid Privacy Monitor user authentication is required")
    db.execute(delete(RevokedUserToken).where(RevokedUserToken.expires_at < datetime.now(timezone.utc)))
    if db.get(RevokedUserToken, token_id) is None:
        db.add(RevokedUserToken(id=token_id, expires_at=expires_at))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

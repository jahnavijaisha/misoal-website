from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.security import decode_access_token
from app.config import settings
from app.database import get_db
from app.models import AuthToken, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: User
    token_id: str


def _credentials_error() -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication is required", headers={"WWW-Authenticate": "Bearer"})


def get_current_auth(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme), db: Session = Depends(get_db)) -> AuthContext:
    cookie_token = request.cookies.get("misoal_access_token")
    if credentials is None and not cookie_token:
        raise _credentials_error()
    if credentials is None and cookie_token and request.method not in {"GET", "HEAD", "OPTIONS"}:
        if request.headers.get("origin", "").rstrip("/") != settings.frontend_origin.rstrip("/"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-origin authenticated request rejected")
    try:
        raw_token = credentials.credentials if credentials is not None else cookie_token
        payload = decode_access_token(raw_token)
        user_id = int(str(payload["sub"]))
        token_id = str(payload["jti"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise _credentials_error()
    token_record = db.get(AuthToken, token_id)
    user = db.get(User, user_id)
    if token_record is None or token_record.user_id != user_id or token_record.revoked_at is not None or user is None:
        raise _credentials_error()
    request.state.authentication_state = "authenticated"
    return AuthContext(user=user, token_id=token_id)


def get_current_user(context: AuthContext = Depends(get_current_auth)) -> User:
    return context.user


def get_optional_current_user(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme), db: Session = Depends(get_db)) -> User | None:
    if credentials is None and not request.cookies.get("misoal_access_token"):
        return None
    return get_current_auth(request, credentials, db).user

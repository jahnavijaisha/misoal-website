import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import PrivacyMonitorUser, RevokedUserToken

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme), db: Session = Depends(get_db)) -> PrivacyMonitorUser:
    unauthorized = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Valid Privacy Monitor user authentication is required", headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    try:
        claims = jwt.decode(credentials.credentials, settings.require_jwt_secret(), algorithms=[settings.jwt_algorithm])
        if claims.get("kind") != "privacy_monitor_user":
            raise unauthorized
        user_id = str(claims["sub"])
        token_id = str(claims["jti"])
    except (jwt.PyJWTError, KeyError, TypeError):
        raise unauthorized
    user = db.get(PrivacyMonitorUser, user_id)
    if user is None or db.get(RevokedUserToken, token_id) is not None:
        raise unauthorized
    return user

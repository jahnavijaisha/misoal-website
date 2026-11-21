import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import ProtectedService

bearer_scheme = HTTPBearer(auto_error=False)


def get_active_service(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme), db: Session = Depends(get_db)) -> ProtectedService:
    unauthorized = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Valid service authentication is required", headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    try:
        claims = jwt.decode(credentials.credentials, settings.require_jwt_secret(), algorithms=[settings.jwt_algorithm])
        service_id = str(claims["sub"])
    except (jwt.PyJWTError, KeyError, TypeError):
        raise unauthorized
    service = db.get(ProtectedService, service_id)
    if service is None or service.status != "active":
        raise unauthorized
    request.state.authentication_state = "authenticated"
    return service

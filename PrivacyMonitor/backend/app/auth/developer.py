from datetime import datetime, timedelta, timezone

import httpx
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials

from app.auth.dependencies import bearer_scheme
from app.config import settings
from app.services.connections import verify_registered_service


def exchange_service_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Registered service developer authentication is required")
    try:
        response = httpx.get(
            f"{settings.privacy_shield_url}/v1/services/me",
            headers={"Authorization": f"Bearer {credentials.credentials}"},
            timeout=5.0,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Privacy Shield service authentication is unavailable") from exc
    if response.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid registered service developer credentials")
    try:
        service = response.json()
        service_id = str(service["service_id"])
        identifier = str(service["service_identifier"])
        if not service_id or not identifier:
            raise ValueError
        return {"service_id": service_id, "service_identifier": identifier}
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="Privacy Shield returned an invalid service identity") from exc


def issue_developer_token(service: dict) -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    expires_in = min(settings.access_token_minutes, 15) * 60
    token = jwt.encode(
        {
            "sub": service["service_id"],
            "service_identifier": service["service_identifier"],
            "kind": "privacy_monitor_developer",
            "iat": now,
            "exp": now + timedelta(seconds=expires_in),
        },
        settings.require_jwt_secret(),
        algorithm=settings.jwt_algorithm,
    )
    return token, expires_in


def get_current_developer(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    unauthorized = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Valid registered service developer authentication is required")
    if credentials is None:
        raise unauthorized
    try:
        claims = jwt.decode(credentials.credentials, settings.require_jwt_secret(), algorithms=[settings.jwt_algorithm])
        if claims.get("kind") != "privacy_monitor_developer":
            raise unauthorized
        service_id = str(claims["sub"])
        identifier = str(claims["service_identifier"])
    except (jwt.PyJWTError, KeyError, TypeError):
        raise unauthorized
    # Recheck service registration and ownership on every request so disabled services lose access immediately.
    verified = verify_registered_service(identifier)
    if verified["id"] != service_id:
        raise unauthorized
    return {"service_id": service_id, "service_identifier": identifier}

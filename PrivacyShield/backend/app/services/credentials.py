from datetime import datetime, timedelta, timezone
import secrets
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import settings

hasher = PasswordHasher()


def new_api_credential() -> str:
    return secrets.token_urlsafe(48)


def hash_credential(value: str) -> str:
    return hasher.hash(value)


def verify_credential(value: str, credential_hash: str) -> bool:
    try:
        return hasher.verify(credential_hash, value)
    except (InvalidHashError, VerificationError):
        return False


def create_service_token(service_id: str) -> tuple[str, int]:
    expires_in = settings.access_token_minutes * 60
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {"sub": service_id, "jti": uuid4().hex, "iat": now, "exp": now + timedelta(seconds=expires_in)},
        settings.require_jwt_secret(),
        algorithm=settings.jwt_algorithm,
    )
    return token, expires_in

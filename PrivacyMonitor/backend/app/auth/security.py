from datetime import datetime, timedelta, timezone
import secrets
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import settings

password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (InvalidHashError, VerificationError):
        return False


def create_user_token(user_id: str) -> tuple[str, int]:
    expires_in = settings.access_token_minutes * 60
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {"sub": user_id, "kind": "privacy_monitor_user", "jti": uuid4().hex, "iat": now, "exp": now + timedelta(seconds=expires_in)},
        settings.require_jwt_secret(),
        algorithm=settings.jwt_algorithm,
    )
    return token, expires_in


def new_delivery_nonce() -> str:
    return secrets.token_urlsafe(24)

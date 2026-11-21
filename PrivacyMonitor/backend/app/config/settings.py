import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class Settings:
    app_name = os.getenv("APP_NAME", "Privacy Monitor API")
    database_url = os.getenv("DATABASE_URL")
    jwt_secret = os.getenv("JWT_SECRET")
    jwt_algorithm = "HS256"
    access_token_minutes = int(os.getenv("ACCESS_TOKEN_MINUTES", "60"))
    privacy_shield_url = os.getenv("PRIVACY_SHIELD_URL", "http://127.0.0.1:8100").rstrip("/")
    privacy_shield_shared_secret = os.getenv("PRIVACY_SHIELD_SHARED_SECRET")
    instruction_signing_secret = os.getenv("INSTRUCTION_SIGNING_SECRET")
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    environment = os.getenv("ENVIRONMENT", "development")
    frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:5174").rstrip("/")

    def require_database_url(self) -> str:
        if not self.database_url:
            raise RuntimeError("DATABASE_URL is required; configure the Privacy Monitor PostgreSQL database.")
        return self.database_url

    @staticmethod
    def require_secret(value: str | None, name: str) -> str:
        if not value or len(value) < 32 or value.startswith("replace_with_"):
            raise RuntimeError(f"{name} must be a unique secret of at least 32 characters.")
        return value

    def require_jwt_secret(self) -> str:
        return self.require_secret(self.jwt_secret, "JWT_SECRET")

    def require_privacy_shield_shared_secret(self) -> str:
        return self.require_secret(self.privacy_shield_shared_secret, "PRIVACY_SHIELD_SHARED_SECRET")

    def require_instruction_signing_secret(self) -> str:
        return self.require_secret(self.instruction_signing_secret, "INSTRUCTION_SIGNING_SECRET")


settings = Settings()

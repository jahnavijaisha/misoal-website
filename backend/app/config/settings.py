import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class Settings:
    app_name = os.getenv("APP_NAME", "Misoal API")
    frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
    database_url = os.getenv("DATABASE_URL")
    seed_database = os.getenv("SEED_DATABASE", "true").lower() == "true"
    jwt_secret = os.getenv("JWT_SECRET")
    jwt_algorithm = "HS256"
    access_token_minutes = int(os.getenv("ACCESS_TOKEN_MINUTES", "60"))
    environment = os.getenv("ENVIRONMENT", "development")
    auth_cookie_secure = os.getenv("AUTH_COOKIE_SECURE", "false" if environment.lower() == "development" else "true").lower() == "true"
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    privacy_shield_enabled = os.getenv("PRIVACY_SHIELD_ENABLED", "false").lower() == "true"
    privacy_shield_url = os.getenv("PRIVACY_SHIELD_URL", "").rstrip("/")
    privacy_shield_service_id = os.getenv("PRIVACY_SHIELD_SERVICE_ID", "")
    privacy_shield_api_credential = os.getenv("PRIVACY_SHIELD_API_CREDENTIAL", "")

    def require_database_url(self) -> str:
        if not self.database_url:
            raise RuntimeError(
                "DATABASE_URL is required. Copy backend/.env.example to backend/.env "
                "and provide your PostgreSQL connection URL."
            )
        return self.database_url

    def require_jwt_secret(self) -> str:
        if not self.jwt_secret or len(self.jwt_secret) < 32 or self.jwt_secret.startswith("replace_with_"):
            raise RuntimeError("JWT_SECRET must be set to a random value of at least 32 characters.")
        return self.jwt_secret


settings = Settings()

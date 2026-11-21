import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class Settings:
    app_name = os.getenv("APP_NAME", "Privacy Shield API")
    database_url = os.getenv("DATABASE_URL")
    jwt_secret = os.getenv("JWT_SECRET")
    registration_key = os.getenv("REGISTRATION_KEY")
    privacy_monitor_enabled = os.getenv("PRIVACY_MONITOR_ENABLED", "false").lower() == "true"
    privacy_monitor_url = os.getenv("PRIVACY_MONITOR_URL", "http://127.0.0.1:8200").rstrip("/")
    privacy_monitor_shared_secret = os.getenv("PRIVACY_MONITOR_SHARED_SECRET")
    detection_ml_enabled = os.getenv("DETECTION_ML_ENABLED", "false").lower() == "true"
    detection_ml_model_path = os.getenv(
        "DETECTION_ML_MODEL_PATH",
        str(Path(__file__).resolve().parents[1] / "ml" / "artifacts" / "activity_risk.joblib"),
    )
    # Raw LogisticRegression decision margins, not calibrated probabilities.
    detection_ml_warning_threshold = os.getenv("DETECTION_ML_WARNING_THRESHOLD", "0.0")
    detection_ml_suspicious_threshold = os.getenv("DETECTION_ML_SUSPICIOUS_THRESHOLD", "1.0")
    jwt_algorithm = "HS256"
    access_token_minutes = int(os.getenv("ACCESS_TOKEN_MINUTES", "15"))
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    environment = os.getenv("ENVIRONMENT", "development")

    def require_database_url(self) -> str:
        if not self.database_url:
            raise RuntimeError("DATABASE_URL is required. Copy backend/.env.example to backend/.env and configure PostgreSQL.")
        return self.database_url

    @staticmethod
    def _require_secret(value: str | None, name: str) -> str:
        if not value or len(value) < 32 or value.startswith("replace_with_"):
            raise RuntimeError(f"{name} must be a unique secret of at least 32 characters.")
        return value

    def require_jwt_secret(self) -> str:
        return self._require_secret(self.jwt_secret, "JWT_SECRET")

    def require_registration_key(self) -> str:
        return self._require_secret(self.registration_key, "REGISTRATION_KEY")

    def require_privacy_monitor_shared_secret(self) -> str:
        return self._require_secret(self.privacy_monitor_shared_secret, "PRIVACY_MONITOR_SHARED_SECRET")


settings = Settings()

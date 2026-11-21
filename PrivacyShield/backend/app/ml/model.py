"""Optional scikit-learn model loading and informational scoring."""

from functools import lru_cache
import logging
import math
from datetime import timedelta
from numbers import Real
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.ml.features import FEATURE_NAMES, extract_event_features
from app.models import ActivityEvent

logger = logging.getLogger("privacy_shield.ml")


class ModelUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=4)
def _load_cached(path: str, modified_ns: int):
    del modified_ns  # Include the mtime in the cache key so replaced artifacts reload.
    try:
        import joblib
    except ImportError as exc:
        raise ModelUnavailable("Optional scikit-learn dependencies are not installed") from exc
    try:
        artifact = joblib.load(path)
    except Exception as exc:
        raise ModelUnavailable("Configured ML artifact could not be loaded") from exc
    if not isinstance(artifact, dict) or artifact.get("format_version") != 1:
        raise ModelUnavailable("Configured ML artifact has an unsupported format")
    if tuple(artifact.get("feature_names", ())) != FEATURE_NAMES:
        raise ModelUnavailable("Configured ML artifact feature schema does not match this application")
    estimator = artifact.get("estimator")
    if not callable(getattr(estimator, "decision_function", None)) or list(getattr(estimator, "classes_", [])) != [0, 1]:
        raise ModelUnavailable("Configured ML artifact is not a compatible binary decision-score model")
    if artifact.get("training_source") not in {"synthetic", "labeled"}:
        raise ModelUnavailable("Configured ML artifact is missing training-source metadata")
    if not isinstance(artifact.get("limitations"), str) or not artifact["limitations"].strip():
        raise ModelUnavailable("Configured ML artifact is missing training limitations")
    if getattr(estimator, "n_features_in_", len(FEATURE_NAMES)) != len(FEATURE_NAMES):
        raise ModelUnavailable("Configured ML artifact has an invalid feature count")
    return artifact


def load_model(model_path: str | Path):
    path = Path(model_path)
    try:
        metadata = path.stat()
    except OSError as exc:
        raise ModelUnavailable("Configured ML model file is unavailable") from exc
    return _load_cached(str(path.resolve()), metadata.st_mtime_ns)


def _thresholds(service) -> tuple[float, float]:
    overrides = service.configuration.get("detection", {}) if isinstance(service.configuration, dict) else {}
    if not isinstance(overrides, dict):
        overrides = {}

    def read(key: str, default: str) -> float:
        value = overrides.get(key, default)
        if isinstance(value, bool) or not isinstance(value, Real):
            if not isinstance(value, str):
                raise ValueError(f"{key} must be a finite number")
            try:
                value = float(value)
            except ValueError as exc:
                raise ValueError(f"{key} must be a finite number") from exc
        result = float(value)
        if not math.isfinite(result):
            raise ValueError(f"{key} must be a finite number")
        return result

    warning = read("ml_warning_threshold", settings.detection_ml_warning_threshold)
    suspicious = read("ml_suspicious_threshold", settings.detection_ml_suspicious_threshold)
    if warning >= suspicious:
        raise ValueError("ML warning threshold must be less than the suspicious threshold")
    return warning, suspicious


def get_informational_ml_assessment(db: Session, event: ActivityEvent, service) -> tuple[float | None, str, str | None, float | None, float | None]:
    """Return a raw, uncalibrated model margin and separate informational prediction."""
    if not settings.detection_ml_enabled:
        return None, "DISABLED", None, None, None
    try:
        warning_threshold, suspicious_threshold = _thresholds(service)
        artifact = load_model(settings.detection_ml_model_path)
        anchor = event.received_at or event.occurred_at
        recent_events = db.scalars(
            select(ActivityEvent)
            .where(
                ActivityEvent.service_id == event.service_id,
                ActivityEvent.received_at >= anchor - timedelta(seconds=300),
                ActivityEvent.received_at <= anchor,
            )
            .order_by(ActivityEvent.received_at.desc(), ActivityEvent.id.desc())
            .limit(500)
        ).all()
        features = extract_event_features(event, recent_events)
        estimator = artifact["estimator"]
        decision_scores = estimator.decision_function([features])
        if len(decision_scores) != 1:
            raise ModelUnavailable("ML model returned an invalid decision-score shape")
        score = float(decision_scores[0])
        if not math.isfinite(score):
            raise ModelUnavailable("ML model returned a non-finite decision score")
        prediction = "SUSPICIOUS" if score >= suspicious_threshold else "WARNING" if score >= warning_threshold else "NORMAL"
        return round(score, 6), "AVAILABLE", prediction, warning_threshold, suspicious_threshold
    except Exception as exc:
        logger.info("Optional activity ML assessment unavailable", extra={"reason": type(exc).__name__})
        return None, "UNAVAILABLE", None, None, None

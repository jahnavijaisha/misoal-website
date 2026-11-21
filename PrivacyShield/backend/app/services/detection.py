"""Bounded, configurable rule-based evaluation of service activity events."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
import logging
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ActivityEvent, DetectionResult, ProtectedService
from app.ml.model import get_informational_ml_assessment

MAX_WINDOW_SECONDS = 86_400
MAX_THRESHOLD = 100_000
MAX_EVENT_REFERENCES = 50
logger = logging.getLogger("privacy_shield.detection")


@dataclass(frozen=True)
class DetectionPolicy:
    request_threshold: int = 60
    request_window_seconds: int = 60
    repeat_threshold: int = 20
    repeat_window_seconds: int = 300
    rapid_threshold: int = 10
    rapid_window_seconds: int = 10

    @classmethod
    def for_service(cls, service: ProtectedService) -> "DetectionPolicy":
        defaults = {
            "request_threshold": _environment_int("DETECTION_REQUEST_THRESHOLD", 60, 1, MAX_THRESHOLD),
            "request_window_seconds": _environment_int("DETECTION_REQUEST_WINDOW_SECONDS", 60, 1, MAX_WINDOW_SECONDS),
            "repeat_threshold": _environment_int("DETECTION_REPEAT_THRESHOLD", 20, 1, MAX_THRESHOLD),
            "repeat_window_seconds": _environment_int("DETECTION_REPEAT_WINDOW_SECONDS", 300, 1, MAX_WINDOW_SECONDS),
            "rapid_threshold": _environment_int("DETECTION_RAPID_THRESHOLD", 10, 1, MAX_THRESHOLD),
            "rapid_window_seconds": _environment_int("DETECTION_RAPID_WINDOW_SECONDS", 10, 1, MAX_WINDOW_SECONDS),
        }
        overrides = service.configuration.get("detection", {}) if isinstance(service.configuration, dict) else {}
        if not isinstance(overrides, dict):
            overrides = {}
        for key in defaults:
            if key in overrides:
                maximum = MAX_WINDOW_SECONDS if "window" in key else MAX_THRESHOLD
                defaults[key] = _bounded_int(overrides[key], key, 1, maximum)
        return cls(**defaults)


def _bounded_int(value: Any, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}")
    return value


def _environment_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer") from exc
    return _bounded_int(value, name, minimum, maximum)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class DetectionService:
    """Evaluates recent, service-scoped activity and persists a non-enforcing result."""

    def __init__(self, db: Session):
        self.db = db

    def evaluate(self, service: ProtectedService, event: ActivityEvent) -> DetectionResult:
        if event.service_id != service.id:
            raise ValueError("Event does not belong to the protected service")
        existing = self.db.scalar(
            select(DetectionResult).where(
                DetectionResult.service_id == service.id,
                DetectionResult.trigger_event_id == event.id,
            )
        )
        if existing is not None:
            return existing

        policy = DetectionPolicy.for_service(service)
        evaluated_at = datetime.now(timezone.utc)
        received_at = _as_utc(event.received_at or evaluated_at)
        reasons: list[dict[str, Any]] = []
        references: list[str] = []
        risk_rank = 0

        rules = (
            ("excessive_requests", policy.request_threshold, policy.request_window_seconds, True, False),
            ("repeated_resource_access", policy.repeat_threshold, policy.repeat_window_seconds, False, True),
            ("rapid_activity", policy.rapid_threshold, policy.rapid_window_seconds, False, False),
        )
        for rule, threshold, window_seconds, requests_only, same_resource in rules:
            cutoff = received_at - timedelta(seconds=window_seconds)
            filters = [ActivityEvent.service_id == service.id, ActivityEvent.received_at >= cutoff]
            if requests_only:
                filters.append(ActivityEvent.event_type == "http_request")
            if same_resource:
                filters.append(ActivityEvent.resource_identifier == event.resource_identifier)

            count = self.db.scalar(select(func.count()).select_from(ActivityEvent).where(*filters)) or 0
            if count < threshold:
                continue

            severity = 2 if rule == "rapid_activity" or count >= threshold * 2 else 1
            risk_rank = max(risk_rank, severity)
            reasons.append({"code": rule, "observed": int(count), "threshold": threshold, "window_seconds": window_seconds})
            ids = self.db.scalars(
                select(ActivityEvent.id)
                .where(*filters)
                .order_by(ActivityEvent.received_at.desc())
                .limit(MAX_EVENT_REFERENCES)
            )
            references.extend(ids)

        if len(reasons) >= 2:
            risk_rank = 2
        # ML output is stored separately and cannot change the rule risk level or evidence.
        try:
            ml_score, ml_score_status, ml_prediction, ml_warning_threshold, ml_suspicious_threshold = (
                get_informational_ml_assessment(self.db, event, service)
            )
        except Exception as exc:
            # Keep event ingestion/rule detection available if the optional scorer fails unexpectedly.
            logger.info("Optional ML assessment failed; using rule-based result only", extra={"reason": type(exc).__name__})
            ml_score, ml_score_status, ml_prediction = None, "UNAVAILABLE", None
            ml_warning_threshold, ml_suspicious_threshold = None, None
        result = DetectionResult(
            service_id=service.id,
            trigger_event_id=event.id,
            risk_level=("NORMAL", "WARNING", "SUSPICIOUS")[risk_rank],
            triggering_reasons=reasons,
            event_references=list(dict.fromkeys(references))[:MAX_EVENT_REFERENCES],
            ml_decision_score=ml_score,
            ml_score_status=ml_score_status,
            ml_prediction=ml_prediction,
            ml_warning_threshold=ml_warning_threshold,
            ml_suspicious_threshold=ml_suspicious_threshold,
            evaluated_at=evaluated_at,
        )
        self.db.add(result)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            existing = self.db.scalar(
                select(DetectionResult).where(
                    DetectionResult.service_id == service.id,
                    DetectionResult.trigger_event_id == event.id,
                )
            )
            if existing is not None:
                return existing
            raise
        self.db.refresh(result)
        return result

    def latest_for_service(self, service: ProtectedService) -> DetectionResult | None:
        return self.db.scalar(
            select(DetectionResult)
            .where(DetectionResult.service_id == service.id)
            .order_by(DetectionResult.evaluated_at.desc(), DetectionResult.id.desc())
            .limit(1)
        )

    def list_for_service(self, service: ProtectedService, *, limit: int, offset: int) -> tuple[list[DetectionResult], int]:
        filters = DetectionResult.service_id == service.id
        total = self.db.scalar(select(func.count()).select_from(DetectionResult).where(filters)) or 0
        rows = list(self.db.scalars(
            select(DetectionResult)
            .where(filters)
            .order_by(DetectionResult.evaluated_at.desc(), DetectionResult.id.desc())
            .limit(limit)
            .offset(offset)
        ))
        return rows, int(total)

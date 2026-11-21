from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class DetectionEvaluationRequest(BaseModel):
    event_id: str = Field(min_length=36, max_length=36, pattern=r"^[0-9a-fA-F-]{36}$")


class DetectionResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    service_id: str
    trigger_event_id: str | None
    risk_level: Literal["NORMAL", "WARNING", "SUSPICIOUS"]
    triggering_reasons: list[dict[str, Any]]
    event_references: list[str]
    # This is an uncalibrated decision margin, never a probability.
    ml_decision_score: float | None = None
    ml_score_kind: Literal["UNCALIBRATED_DECISION_MARGIN"] | None = None
    ml_prediction: Literal["NORMAL", "WARNING", "SUSPICIOUS"] | None = None
    ml_score_status: Literal["DISABLED", "UNAVAILABLE", "AVAILABLE"] = "DISABLED"
    ml_warning_threshold: float | None = None
    ml_suspicious_threshold: float | None = None
    evaluated_at: datetime


class DetectionResultPage(BaseModel):
    items: list[DetectionResultResponse]
    total: int
    limit: int
    offset: int

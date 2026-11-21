from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Index, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class DetectionResult(Base):
    __tablename__ = "detection_results"
    __table_args__ = (
        Index("uq_detection_results_service_trigger_event", "service_id", "trigger_event_id", unique=True),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    service_id: Mapped[str] = mapped_column(ForeignKey("protected_services.id", ondelete="CASCADE"), index=True, nullable=False)
    trigger_event_id: Mapped[str | None] = mapped_column(ForeignKey("activity_events.id", ondelete="SET NULL"), nullable=True)
    risk_level: Mapped[str] = mapped_column(String(12), nullable=False)
    triggering_reasons: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    event_references: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    # Keep the existing physical column name for existing databases; values are raw margins.
    ml_decision_score: Mapped[float | None] = mapped_column("ml_risk_score", Float, nullable=True)
    ml_score_status: Mapped[str] = mapped_column(String(16), nullable=False, default="DISABLED", server_default="DISABLED")
    ml_prediction: Mapped[str | None] = mapped_column(String(12), nullable=True)
    ml_warning_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    ml_suspicious_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    service: Mapped["ProtectedService"] = relationship(back_populates="detection_results")

    @property
    def ml_score_kind(self) -> str | None:
        return "UNCALIBRATED_DECISION_MARGIN" if self.ml_decision_score is not None else None

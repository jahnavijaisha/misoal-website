from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class BlockRequest(Base):
    """A user's request for the connected service's developer to review an alert."""

    __tablename__ = "block_requests"
    __table_args__ = (Index("uq_block_request_user_alert", "user_id", "user_alert_id", unique=True),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("privacy_monitor_users.id", ondelete="CASCADE"), index=True, nullable=False)
    user_alert_id: Mapped[str] = mapped_column(ForeignKey("user_alerts.id", ondelete="CASCADE"), index=True, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING_REVIEW", server_default="PENDING_REVIEW")
    decision_service_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    decision_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    integration_status: Mapped[str] = mapped_column(String(32), nullable=False, default="NOT_INTEGRATED", server_default="NOT_INTEGRATED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    user: Mapped["PrivacyMonitorUser"] = relationship(back_populates="block_requests")
    user_alert: Mapped["UserAlert"] = relationship()
    enforcement_instruction: Mapped["EnforcementInstruction | None"] = relationship(back_populates="block_request", uselist=False, cascade="all, delete-orphan")

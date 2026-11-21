from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import DateTime, Index, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class SecurityEvent(Base):
    __tablename__ = "security_events"
    __table_args__ = (Index("uq_security_event_source", "service_identifier", "source_event_id", unique=True),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    service_identifier: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    source_event_id: Mapped[str] = mapped_column(String(36), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(12), nullable=False)
    explanation: Mapped[str] = mapped_column(String(500), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    alerts: Mapped[list["UserAlert"]] = relationship(back_populates="security_event", cascade="all, delete-orphan")

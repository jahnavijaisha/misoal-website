from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ProtectionIntegration(Base):
    """Per-service credential provisioned by a developer for its future host adapter."""

    __tablename__ = "protection_integrations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    service_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    service_identifier: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    credential_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    outcome_public_key: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EnforcementOutcome(Base):
    """Immutable audit record of one authenticated adapter outcome."""

    __tablename__ = "enforcement_outcomes"
    __table_args__ = (Index("uq_enforcement_outcome_integration_key", "integration_id", "outcome_id", unique=True),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    instruction_id: Mapped[str] = mapped_column(ForeignKey("enforcement_instructions.id", ondelete="CASCADE"), nullable=False, index=True)
    integration_id: Mapped[str] = mapped_column(ForeignKey("protection_integrations.id", ondelete="CASCADE"), nullable=False, index=True)
    outcome_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    detail: Mapped[str] = mapped_column(String(500), nullable=False)
    payload_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    signature: Mapped[str] = mapped_column(String(256), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    instruction: Mapped["EnforcementInstruction"] = relationship(back_populates="outcomes")

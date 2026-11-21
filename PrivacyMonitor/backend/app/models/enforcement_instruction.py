from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class EnforcementInstruction(Base):
    """Signed, non-executed instruction for a future service protection component."""

    __tablename__ = "enforcement_instructions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    block_request_id: Mapped[str] = mapped_column(ForeignKey("block_requests.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    service_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    instruction: Mapped[dict] = mapped_column(JSON, nullable=False)
    signature: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="APPROVED", server_default="APPROVED")
    integration_status: Mapped[str] = mapped_column(String(32), nullable=False, default="NOT_INTEGRATED", server_default="NOT_INTEGRATED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    block_request: Mapped["BlockRequest"] = relationship(back_populates="enforcement_instruction")
    outcomes: Mapped[list["EnforcementOutcome"]] = relationship(back_populates="instruction", cascade="all, delete-orphan")

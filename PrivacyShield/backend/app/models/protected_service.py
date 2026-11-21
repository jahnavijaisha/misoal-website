from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import DateTime, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class ProtectedService(Base):
    __tablename__ = "protected_services"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    service_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    service_identifier: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    credential_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", server_default="active", index=True)
    configuration: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    events: Mapped[list["ActivityEvent"]] = relationship(back_populates="service", cascade="all, delete-orphan")
    detection_results: Mapped[list["DetectionResult"]] = relationship(back_populates="service", cascade="all, delete-orphan")

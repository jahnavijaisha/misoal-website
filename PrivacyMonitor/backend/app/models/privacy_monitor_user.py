from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class PrivacyMonitorUser(Base):
    __tablename__ = "privacy_monitor_users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    connected_services: Mapped[list["ConnectedService"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    alerts: Mapped[list["UserAlert"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    block_requests: Mapped[list["BlockRequest"]] = relationship(back_populates="user", cascade="all, delete-orphan")

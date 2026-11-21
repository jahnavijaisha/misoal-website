from datetime import datetime
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class UserAlert(Base):
    __tablename__ = "user_alerts"
    __table_args__ = (Index("uq_user_alert_security_event", "user_id", "security_event_id", unique=True),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("privacy_monitor_users.id", ondelete="CASCADE"), index=True, nullable=False)
    security_event_id: Mapped[str] = mapped_column(ForeignKey("security_events.id", ondelete="CASCADE"), index=True, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_ignored: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    ignored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    enforcement_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    enforcement_detail: Mapped[str | None] = mapped_column(String(500), nullable=True)
    enforcement_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user: Mapped["PrivacyMonitorUser"] = relationship(back_populates="alerts")
    security_event: Mapped["SecurityEvent"] = relationship(back_populates="alerts")

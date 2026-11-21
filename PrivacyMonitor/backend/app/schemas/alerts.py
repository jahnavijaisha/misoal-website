from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class AlertResponse(BaseModel):
    id: str
    security_event_id: str
    service_identifier: str
    event_type: str
    risk_level: Literal["WARNING", "SUSPICIOUS"]
    explanation: str
    occurred_at: datetime
    created_at: datetime
    is_read: bool
    read_at: datetime | None
    is_ignored: bool
    ignored_at: datetime | None
    enforcement_status: Literal["NOT_INTEGRATED", "PENDING", "APPROVED", "COMPLETED", "FAILED", "UNAVAILABLE"] | None = None
    enforcement_detail: str | None = None
    enforcement_updated_at: datetime | None = None


class AlertPage(BaseModel):
    items: list[AlertResponse]
    total: int
    limit: int
    offset: int

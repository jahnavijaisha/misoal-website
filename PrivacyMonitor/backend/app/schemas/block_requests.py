from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class BlockRequestCreate(BaseModel):
    alert_id: str = Field(min_length=36, max_length=36, pattern=r"^[0-9a-fA-F-]{36}$")
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("reason must contain at least 3 non-whitespace characters")
        return value


class BlockRequestResponse(BaseModel):
    id: str
    alert_id: str
    service_identifier: str
    service_name: str
    reason: str
    status: Literal["PENDING_REVIEW", "APPROVED", "REJECTED"]
    integration_status: Literal["NOT_INTEGRATED", "PENDING", "APPROVED", "COMPLETED", "FAILED", "UNAVAILABLE"] = "NOT_INTEGRATED"
    decision_at: datetime | None = None
    decision_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class BlockRequestPage(BaseModel):
    items: list[BlockRequestResponse]
    total: int
    limit: int
    offset: int

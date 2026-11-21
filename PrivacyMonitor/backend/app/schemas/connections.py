from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ConnectServiceRequest(BaseModel):
    service_identifier: str = Field(min_length=3, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    consent: Literal[True]
    consent_version: str = Field(default="v1", min_length=1, max_length=32)

    @field_validator("service_identifier")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        return value.strip().lower()


class ConnectedServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    service_id: str
    service_identifier: str
    service_name: str
    status: str
    consent_version: str
    consented_at: datetime
    created_at: datetime


class SecurityDelivery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_event_id: str = Field(min_length=36, max_length=36, pattern=r"^[0-9a-fA-F-]{36}$")
    service_identifier: str = Field(min_length=3, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    event_type: Literal["activity_pattern"]
    risk_level: Literal["WARNING", "SUSPICIOUS"]
    explanation: str = Field(min_length=1, max_length=500)
    occurred_at: datetime

    @field_validator("service_identifier")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("explanation")
    @classmethod
    def explanation_is_readable(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("explanation cannot be blank")
        return value

    @field_validator("occurred_at")
    @classmethod
    def occurred_at_is_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("occurred_at must include a timezone")
        return value


class DeliveryReceipt(BaseModel):
    security_event_id: str
    alerts_created: int
    duplicate: bool

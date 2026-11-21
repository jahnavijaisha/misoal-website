from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class DeveloperDecision(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("reason must contain at least 3 non-whitespace characters")
        return value


class DeveloperBlockRequest(BaseModel):
    id: str
    service_identifier: str
    alert_id: str
    request_reason: str
    event_type: str
    risk_level: str
    explanation: str
    event_occurred_at: datetime
    status: Literal["PENDING_REVIEW", "APPROVED", "REJECTED"]
    integration_status: Literal["NOT_INTEGRATED", "PENDING", "APPROVED", "COMPLETED", "FAILED", "UNAVAILABLE"]
    created_at: datetime
    decision_at: datetime | None = None
    decision_reason: str | None = None


class DeveloperBlockRequestPage(BaseModel):
    items: list[DeveloperBlockRequest]
    total: int
    limit: int
    offset: int


class EnforcementInstructionResponse(BaseModel):
    instruction_id: str
    block_request_id: str
    service_identifier: str
    instruction: dict
    signature: str
    status: Literal["APPROVED"]
    integration_status: Literal["NOT_INTEGRATED", "PENDING", "APPROVED", "COMPLETED", "FAILED", "UNAVAILABLE"]


class IntegrationCredentialResponse(BaseModel):
    service_identifier: str
    credential: str
    message: str = "Store this credential in the installed protection component; it is returned once."


class IntegrationCredentialCreate(BaseModel):
    outcome_public_key: str = Field(min_length=80, max_length=1000)


class IntegrationInstruction(BaseModel):
    instruction_id: str
    block_request_id: str
    instruction: dict
    signature: str
    status: Literal["APPROVED"]


class IntegrationInstructionPage(BaseModel):
    items: list[IntegrationInstruction]


class IntegrationOutcomeCreate(BaseModel):
    outcome_id: str = Field(pattern=r"^[0-9a-fA-F-]{36}$")
    status: Literal["COMPLETED", "FAILED"]
    detail: str = Field(min_length=3, max_length=500)
    signature: str = Field(min_length=80, max_length=256)

    @field_validator("detail")
    @classmethod
    def normalize_detail(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("detail must contain at least 3 non-whitespace characters")
        return value


class IntegrationStatusResponse(BaseModel):
    service_identifier: str
    status: Literal["NOT_INTEGRATED", "CONNECTED", "UNAVAILABLE"]
    last_seen_at: datetime | None


class IntegrationOutcomeResponse(BaseModel):
    instruction_id: str
    outcome_id: str
    status: Literal["COMPLETED", "FAILED"]
    integration_status: Literal["COMPLETED", "FAILED"]
    duplicate: bool = False

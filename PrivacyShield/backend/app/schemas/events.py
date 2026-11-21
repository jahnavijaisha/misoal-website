from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ActivityEventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    endpoint: str = Field(min_length=1, max_length=300)
    event_type: Literal["http_request", "authentication", "data_access", "other"] = "http_request"
    resource_identifier: str | None = Field(default=None, min_length=1, max_length=300)
    occurred_at: datetime
    http_method: Literal["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]
    request_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    authentication_state: Literal["authenticated", "unauthenticated", "unknown"]
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("endpoint")
    @classmethod
    def endpoint_must_not_contain_query_or_fragment(cls, value: str) -> str:
        value = value.strip()
        if not value.startswith("/") or "?" in value or "#" in value:
            raise ValueError("endpoint must be a path only; query strings and fragments are not accepted")
        return value

    @field_validator("resource_identifier")
    @classmethod
    def resource_identifier_must_be_path_only(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value.startswith("/") or "?" in value or "#" in value:
            raise ValueError("resource_identifier must be a path only; query strings and fragments are not accepted")
        return value

    @model_validator(mode="after")
    def timestamp_must_be_timezone_aware(self):
        if self.occurred_at.tzinfo is None or self.occurred_at.utcoffset() is None:
            raise ValueError("occurred_at must include a timezone")
        if self.occurred_at.year < 2000 or self.occurred_at.year > 2200:
            raise ValueError("occurred_at must be a plausible timestamp")
        return self

    @field_validator("metadata")
    @classmethod
    def metadata_is_small_and_non_sensitive(cls, value: dict[str, Any]) -> dict[str, Any]:
        allowed = {"user_agent", "content_type", "response_status", "duration_ms", "client_type"}
        keys = {str(key).lower() for key in value}
        if keys - allowed:
            raise ValueError("metadata supports only user_agent, content_type, response_status, duration_ms, and client_type")
        if len(value) > 30 or len(str(value).encode("utf-8")) > 8192:
            raise ValueError("metadata exceeds the allowed size")
        if "user_agent" in value and (not isinstance(value["user_agent"], str) or len(value["user_agent"]) > 200):
            raise ValueError("user_agent must be a string of at most 200 characters")
        if "content_type" in value and (not isinstance(value["content_type"], str) or len(value["content_type"]) > 100):
            raise ValueError("content_type must be a string of at most 100 characters")
        if "response_status" in value and (not isinstance(value["response_status"], int) or not 100 <= value["response_status"] <= 599):
            raise ValueError("response_status must be a valid HTTP status code")
        if "duration_ms" in value and (not isinstance(value["duration_ms"], (int, float)) or value["duration_ms"] < 0):
            raise ValueError("duration_ms must be a non-negative number")
        if "client_type" in value and (not isinstance(value["client_type"], str) or len(value["client_type"]) > 40):
            raise ValueError("client_type must be a string of at most 40 characters")
        return value


class ActivityEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_id: str = Field(validation_alias="id")
    service_id: str
    endpoint: str
    event_type: str
    resource_identifier: str
    occurred_at: datetime
    http_method: str
    request_id: str | None
    authentication_state: str
    metadata: dict[str, Any] = Field(validation_alias="metadata_json")
    received_at: datetime

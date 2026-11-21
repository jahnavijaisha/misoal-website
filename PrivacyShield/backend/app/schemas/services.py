import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ServiceRegistration(BaseModel):
    service_name: str = Field(min_length=1, max_length=120)
    service_identifier: str = Field(min_length=3, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    configuration: dict[str, Any] = Field(default_factory=dict)

    @field_validator("service_name")
    @classmethod
    def service_name_cannot_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("service_name cannot be blank")
        return value

    @field_validator("service_identifier")
    @classmethod
    def service_identifier_is_normalized(cls, value: str) -> str:
        value = value.strip().lower()
        if len(value) < 3:
            raise ValueError("service_identifier must have at least 3 characters")
        return value

    @field_validator("configuration")
    @classmethod
    def configuration_size_is_limited(cls, value: dict[str, Any]) -> dict[str, Any]:
        try:
            encoded = json.dumps(value, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError):
            raise ValueError("configuration must contain only valid JSON values")
        if len(encoded) > 4096:
            raise ValueError("configuration exceeds the allowed size")
        prohibited = {"password", "token", "secret", "credential", "api_key", "authorization", "cookie", "email", "ip_address"}

        def check_keys(item: Any) -> None:
            if isinstance(item, dict):
                for key, child in item.items():
                    normalized = str(key).lower()
                    if normalized in prohibited or any(term in normalized for term in ("password", "secret", "credential", "token")):
                        raise ValueError("configuration must not contain credentials or personal identifiers")
                    check_keys(child)
            elif isinstance(item, list):
                for child in item:
                    check_keys(child)

        check_keys(value)
        return value


class ServiceRegistrationResponse(BaseModel):
    service_id: str
    service_name: str
    service_identifier: str
    api_credential: str
    status: str
    configuration: dict[str, Any]
    message: str = "Store api_credential securely; it is only returned during registration."


class ServiceAuthRequest(BaseModel):
    service_id: str = Field(min_length=36, max_length=36)
    api_credential: str = Field(min_length=32, max_length=128)


class ServiceAuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class ServiceStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    service_id: str
    service_name: str
    service_identifier: str
    status: str
    configuration: dict[str, Any]


class ServiceDirectoryResponse(BaseModel):
    service_id: str
    service_identifier: str
    service_name: str

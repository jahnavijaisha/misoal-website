from datetime import datetime, timezone
from typing import Any

import httpx


class PrivacyShieldClient:
    """Service-to-service client. Keep credentials in a secret store."""

    def __init__(self, base_url: str, service_id: str, api_credential: str, *, timeout: float = 3.0, transport: httpx.BaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.service_id = service_id
        self.api_credential = api_credential
        self.timeout = timeout
        self._access_token: str | None = None
        self._client = httpx.Client(timeout=timeout, transport=transport)

    def close(self) -> None:
        self._client.close()

    def authenticate(self) -> None:
        response = self._client.post(f"{self.base_url}/v1/services/authenticate", json={"service_id": self.service_id, "api_credential": self.api_credential})
        response.raise_for_status()
        self._access_token = response.json()["access_token"]

    def submit_event(self, *, endpoint: str, method: str, authentication_state: str, request_id: str | None = None, user_agent: str | None = None, occurred_at: datetime | None = None, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self._access_token:
            self.authenticate()
        event_metadata = dict(metadata or {})
        if user_agent:
            event_metadata["user_agent"] = user_agent[:200]
        event = {
            "endpoint": endpoint,
            "occurred_at": (occurred_at or datetime.now(timezone.utc)).isoformat(),
            "http_method": method.upper(),
            "request_id": request_id,
            "authentication_state": authentication_state,
            "metadata": event_metadata,
        }
        response = self._client.post(f"{self.base_url}/v1/events", json=event, headers={"Authorization": f"Bearer {self._access_token}"})
        if response.status_code == 401:
            self._access_token = None
            self.authenticate()
            response = self._client.post(f"{self.base_url}/v1/events", json=event, headers={"Authorization": f"Bearer {self._access_token}"})
        response.raise_for_status()
        return response.json()

    def status(self) -> dict[str, Any]:
        if not self._access_token:
            self.authenticate()
        response = self._client.get(f"{self.base_url}/v1/services/me", headers={"Authorization": f"Bearer {self._access_token}"})
        response.raise_for_status()
        return response.json()

"""Optional adapter from Misoal request metadata to the Privacy Shield SDK."""
import asyncio
from dataclasses import dataclass
from datetime import datetime
from functools import partial
import logging
from typing import Protocol

from app.config import settings

logger = logging.getLogger("misoal.privacy_shield")


@dataclass(frozen=True)
class RequestInspectionContext:
    request_id: str
    timestamp: str
    method: str
    path: str
    authentication_state: str
    user_agent: str
    response_status: int | None = None
    duration_ms: float | None = None


class PrivacyShieldInspector(Protocol):
    async def inspect(self, context: RequestInspectionContext) -> None:
        """Observe request metadata only; this must not block requests today."""


class NoOpPrivacyShieldInspector:
    async def inspect(self, context: RequestInspectionContext) -> None:
        return None

    def close(self) -> None:
        return None


class SdkPrivacyShieldInspector:
    """Submit only bounded request metadata; this adapter never enforces decisions."""

    def __init__(self, client):
        self.client = client

    async def inspect(self, context: RequestInspectionContext) -> None:
        metadata = {}
        if context.response_status is not None:
            metadata["response_status"] = context.response_status
        if context.duration_ms is not None:
            metadata["duration_ms"] = context.duration_ms
        await asyncio.to_thread(partial(
            self.client.submit_event,
            endpoint=context.path,
            method=context.method,
            authentication_state=context.authentication_state,
            request_id=context.request_id,
            user_agent=context.user_agent,
            occurred_at=datetime.fromisoformat(context.timestamp),
            metadata=metadata,
        ))

    def close(self) -> None:
        self.client.close()


def create_privacy_shield_inspector() -> PrivacyShieldInspector:
    if not settings.privacy_shield_enabled:
        return NoOpPrivacyShieldInspector()
    if not settings.privacy_shield_url or not settings.privacy_shield_service_id or not settings.privacy_shield_api_credential:
        logger.warning("Privacy Shield is enabled without complete service credentials; integration remains inactive")
        return NoOpPrivacyShieldInspector()
    try:
        from privacy_shield_sdk import PrivacyShieldClient
    except ImportError:
        logger.warning("Privacy Shield is enabled but its optional SDK is not installed; integration remains inactive")
        return NoOpPrivacyShieldInspector()
    client = PrivacyShieldClient(
        settings.privacy_shield_url,
        settings.privacy_shield_service_id,
        settings.privacy_shield_api_credential,
    )
    return SdkPrivacyShieldInspector(client)

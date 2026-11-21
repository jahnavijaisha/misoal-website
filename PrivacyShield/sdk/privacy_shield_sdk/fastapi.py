import logging
import asyncio
from functools import partial

from starlette.middleware.base import BaseHTTPMiddleware

from .client import PrivacyShieldClient

logger = logging.getLogger("privacy_shield_sdk")


class PrivacyShieldMiddleware(BaseHTTPMiddleware):
    """Optional, fail-open FastAPI adapter. Opt in explicitly per application."""

    def __init__(self, app, client: PrivacyShieldClient, *, enabled: bool = False):
        super().__init__(app)
        self.client = client
        self.enabled = enabled

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if self.enabled:
            authorization = request.headers.get("Authorization", "")
            auth_state = getattr(request.state, "authentication_state", None)
            if auth_state not in {"authenticated", "unauthenticated", "unknown"}:
                has_credentials = authorization.lower().startswith("bearer ") or bool(request.cookies)
                auth_state = "unknown" if has_credentials else "unauthenticated"
            try:
                await asyncio.to_thread(partial(
                    self.client.submit_event,
                    endpoint=getattr(request.scope.get("route"), "path", request.url.path),
                    method=request.method,
                    authentication_state=getattr(request.state, "authentication_state", auth_state),
                    request_id=getattr(request.state, "request_id", None),
                    user_agent=request.headers.get("User-Agent", "")[:200] or None,
                ))
            except Exception:
                logger.warning("Privacy Shield event submission failed", exc_info=True)
        return response

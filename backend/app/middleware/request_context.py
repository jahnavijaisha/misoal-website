import re
import time
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings
from app.logging import get_logger
from app.middleware.privacy_shield import RequestInspectionContext, create_privacy_shield_inspector

logger = get_logger("misoal.security")
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Create a minimal audit context once for every request.

    The optional Privacy Shield adapter receives only route and request metadata.
    It never receives a body, authorization token, query string, or client IP.
    """

    def __init__(self, app, inspector=None):
        super().__init__(app)
        self.inspector = inspector or create_privacy_shield_inspector()

    async def dispatch(self, request: Request, call_next):
        supplied_id = request.headers.get("X-Request-ID", "")
        request_id = supplied_id if REQUEST_ID_PATTERN.fullmatch(supplied_id) else uuid4().hex
        auth_header = request.headers.get("Authorization", "")
        authentication_state = "credentials_present" if auth_header.lower().startswith("bearer ") or request.cookies.get("misoal_access_token") else "unauthenticated"
        context = RequestInspectionContext(
            request_id=request_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            method=request.method,
            path=request.url.path,
            authentication_state=authentication_state,
            user_agent=request.headers.get("User-Agent", "unknown")[:200],
        )
        request.state.request_context = context
        request.state.authentication_state = authentication_state
        request.state.request_id = request_id
        started_at = time.perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            logger.exception("request_failed", extra={"event": "request_failed", "fields": {"request_id": request_id, "method": context.method, "path": context.path, "authentication_state": context.authentication_state}})
            raise

        route = request.scope.get("route")
        route_path = getattr(route, "path", None) or context.path
        final_auth_state = request.state.authentication_state
        if final_auth_state == "credentials_present":
            final_auth_state = "unknown"
        elapsed_ms = round((time.perf_counter() - started_at) * 1000, 2)
        context = RequestInspectionContext(
            request_id=context.request_id,
            timestamp=context.timestamp,
            method=context.method,
            path=route_path,
            authentication_state=final_auth_state,
            user_agent=context.user_agent,
            response_status=response.status_code,
            duration_ms=elapsed_ms,
        )
        request.state.request_context = context
        request.state.authentication_state = final_auth_state
        try:
            await self.inspector.inspect(context)
        except Exception as exc:
            # Privacy Shield is optional; reporting failures must never fail the Misoal request.
            logger.warning("privacy_shield_event_submission_failed", extra={"event": "privacy_shield_event_submission_failed", "fields": {"request_id": request_id, "reason": type(exc).__name__}})

        response.headers["X-Request-ID"] = request_id
        logger.info("request_completed", extra={"event": "request_completed", "fields": {"request_id": request_id, "timestamp": context.timestamp, "method": context.method, "endpoint": context.path, "status_code": response.status_code, "authentication_state": request.state.authentication_state, "user_agent": context.user_agent, "duration_ms": elapsed_ms}})
        return response

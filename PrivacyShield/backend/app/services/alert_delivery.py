"""Optional signed server-to-server delivery of non-normal detection results."""

from datetime import datetime, timezone
import hashlib
import hmac
import json
import logging
import time
from uuid import uuid4

import httpx

from app.config import settings
from app.models import DetectionResult, ProtectedService

logger = logging.getLogger("privacy_shield.alert_delivery")
REASON_LABELS = {
    "excessive_requests": "high request volume",
    "repeated_resource_access": "repeated access to the same resource",
    "rapid_activity": "unusually rapid activity",
}


def detection_explanation(result: DetectionResult) -> str:
    details = []
    for reason in result.triggering_reasons:
        label = REASON_LABELS.get(reason.get("code"), "an activity pattern")
        details.append(f"{label}: {reason.get('observed')} events within {reason.get('window_seconds')} seconds (threshold {reason.get('threshold')})")
    if not details:
        return "Recent activity matched a configured security pattern."
    return "Recent activity matched configured thresholds: " + "; ".join(details) + "."


def deliver_detection_alert(service: ProtectedService, result: DetectionResult) -> bool:
    if not settings.privacy_monitor_enabled or result.risk_level not in {"WARNING", "SUSPICIOUS"}:
        return False
    try:
        secret = settings.require_privacy_monitor_shared_secret()
        occurred_at = result.evaluated_at or datetime.now(timezone.utc)
        if occurred_at.tzinfo is None or occurred_at.utcoffset() is None:
            occurred_at = occurred_at.replace(tzinfo=timezone.utc)
        else:
            occurred_at = occurred_at.astimezone(timezone.utc)
        occurred_at_text = occurred_at.isoformat().replace("+00:00", "Z")
        payload = {
            "source_event_id": result.id,
            "service_identifier": service.service_identifier,
            "event_type": "activity_pattern",
            "risk_level": result.risk_level,
            "explanation": detection_explanation(result)[:500],
            # Match the receiver's canonical Pydantic JSON representation so
            # both services sign the same bytes (UTC is serialized with `Z`).
            "occurred_at": occurred_at_text,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        timestamp = str(int(time.time()))
        nonce = uuid4().hex
        signed = timestamp.encode("ascii") + b"\n" + nonce.encode("ascii") + b"\n" + canonical
        signature = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
        response = httpx.post(
            f"{settings.privacy_monitor_url}/v1/internal/security-events",
            json=payload,
            headers={
                "X-Privacy-Shield-Timestamp": timestamp,
                "X-Privacy-Shield-Nonce": nonce,
                "X-Privacy-Shield-Signature": signature,
            },
            timeout=3.0,
        )
        response.raise_for_status()
        return True
    except Exception:
        # Do not let optional Monitor downtime interrupt Privacy Shield's API.
        logger.warning(
            "privacy_monitor_alert_delivery_failed",
            extra={"source_event_id": result.id, "service_identifier": service.service_identifier},
        )
        return False

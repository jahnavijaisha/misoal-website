from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import re

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ConnectedService, DeliveryNonce, PrivacyMonitorUser, SecurityEvent, UserAlert
from app.schemas.connections import DeliveryReceipt, SecurityDelivery

NONCE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
DELIVERY_WINDOW_SECONDS = 300


def _canonical_payload(payload: SecurityDelivery) -> bytes:
    return json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode("utf-8")


def _signature(secret: str, timestamp: str, nonce: str, body: bytes) -> str:
    signed = timestamp.encode("ascii") + b"\n" + nonce.encode("ascii") + b"\n" + body
    return hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()


def receive_security_delivery(
    db: Session,
    payload: SecurityDelivery,
    *,
    timestamp: str | None,
    nonce: str | None,
    signature: str | None,
) -> DeliveryReceipt:
    secret = settings.require_privacy_shield_shared_secret()
    unauthorized = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authenticated Privacy Shield delivery is required")
    if not timestamp or not nonce or not signature or not NONCE_PATTERN.fullmatch(nonce):
        raise unauthorized
    try:
        timestamp_value = int(timestamp)
    except ValueError:
        raise unauthorized
    now = datetime.now(timezone.utc)
    if abs(now.timestamp() - timestamp_value) > DELIVERY_WINDOW_SECONDS:
        raise unauthorized
    expected = _signature(secret, timestamp, nonce, _canonical_payload(payload))
    if not hmac.compare_digest(signature.lower(), expected):
        raise unauthorized

    # Keep only a short replay window; each retry is signed with a fresh nonce.
    cutoff = now - timedelta(seconds=DELIVERY_WINDOW_SECONDS * 2)
    db.execute(delete(DeliveryNonce).where(DeliveryNonce.received_at < cutoff))
    db.add(DeliveryNonce(nonce=nonce))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Delivery nonce has already been used")

    canonical = _canonical_payload(payload)
    digest = hashlib.sha256(canonical).hexdigest()
    existing = db.scalar(select(SecurityEvent).where(
        SecurityEvent.service_identifier == payload.service_identifier,
        SecurityEvent.source_event_id == payload.source_event_id,
    ))
    if existing is not None:
        if not hmac.compare_digest(existing.payload_digest, digest):
            db.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Source event ID was already delivered with different content")
        db.commit()  # Consume the fresh nonce while keeping this retry idempotent.
        return DeliveryReceipt(security_event_id=existing.id, alerts_created=0, duplicate=True)

    security_event = SecurityEvent(
        service_identifier=payload.service_identifier,
        source_event_id=payload.source_event_id,
        event_type=payload.event_type,
        risk_level=payload.risk_level,
        explanation=payload.explanation,
        occurred_at=payload.occurred_at,
        payload_digest=digest,
    )
    db.add(security_event)
    db.flush()
    recipients = db.scalars(
        select(PrivacyMonitorUser)
        .join(ConnectedService, ConnectedService.user_id == PrivacyMonitorUser.id)
        .where(
            ConnectedService.service_identifier == payload.service_identifier,
            ConnectedService.status == "active",
        )
        .distinct()
    ).all()
    alerts = [UserAlert(user_id=user.id, security_event_id=security_event.id) for user in recipients]
    db.add_all(alerts)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(SecurityEvent).where(
            SecurityEvent.service_identifier == payload.service_identifier,
            SecurityEvent.source_event_id == payload.source_event_id,
        ))
        if existing is not None and hmac.compare_digest(existing.payload_digest, digest):
            return DeliveryReceipt(security_event_id=existing.id, alerts_created=0, duplicate=True)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Security event delivery conflicts with an existing event")
    return DeliveryReceipt(security_event_id=security_event.id, alerts_created=len(alerts), duplicate=False)

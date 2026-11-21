from datetime import datetime, timezone
import hashlib
import hmac
import json
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import BlockRequest, EnforcementInstruction, SecurityEvent, UserAlert
from app.schemas.developer import DeveloperBlockRequest, DeveloperDecision, EnforcementInstructionResponse


def _request_query(service_identifier: str):
    return (
        select(BlockRequest, UserAlert, SecurityEvent)
        .join(UserAlert, UserAlert.id == BlockRequest.user_alert_id)
        .join(SecurityEvent, SecurityEvent.id == UserAlert.security_event_id)
        .where(SecurityEvent.service_identifier == service_identifier)
    )


def _to_response(request: BlockRequest, alert: UserAlert, event: SecurityEvent) -> DeveloperBlockRequest:
    return DeveloperBlockRequest(
        id=request.id,
        service_identifier=event.service_identifier,
        alert_id=alert.id,
        request_reason=request.reason,
        event_type=event.event_type,
        risk_level=event.risk_level,
        explanation=event.explanation,
        event_occurred_at=event.occurred_at,
        status=request.status,
        integration_status=request.integration_status,
        created_at=request.created_at,
        decision_at=request.decision_at,
        decision_reason=request.decision_reason,
    )


def list_service_requests(db: Session, developer: dict, *, limit: int, offset: int):
    service_identifier = developer["service_identifier"]
    filters = SecurityEvent.service_identifier == service_identifier
    total = db.scalar(
        select(func.count(BlockRequest.id))
        .join(UserAlert, UserAlert.id == BlockRequest.user_alert_id)
        .join(SecurityEvent, SecurityEvent.id == UserAlert.security_event_id)
        .where(filters)
    ) or 0
    rows = db.execute(
        _request_query(service_identifier)
        .order_by(BlockRequest.created_at.desc(), BlockRequest.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_to_response(*row) for row in rows], int(total)


def get_service_request(db: Session, developer: dict, request_id: str):
    row = db.execute(_request_query(developer["service_identifier"]).where(BlockRequest.id == request_id)).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Block request not found for this registered service")
    return row


def _make_instruction(request: BlockRequest, event: SecurityEvent, service_id: str) -> EnforcementInstruction:
    instruction_id = str(uuid4())
    payload = {
        "version": 1,
        "instruction_id": instruction_id,
        "service_id": service_id,
        "service_identifier": event.service_identifier,
        "source_event_id": event.source_event_id,
        "action": "BLOCK_REQUEST_APPROVED",
        "approved_at": datetime.now(timezone.utc).isoformat(),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    signature = hmac.new(settings.require_instruction_signing_secret().encode("utf-8"), canonical, hashlib.sha256).hexdigest()
    return EnforcementInstruction(
        block_request_id=request.id,
        id=instruction_id,
        service_id=service_id,
        instruction=payload,
        signature=signature,
        status="APPROVED",
    )


def decide_service_request(db: Session, developer: dict, request_id: str, payload: DeveloperDecision):
    request, alert, event = get_service_request(db, developer, request_id)
    if request.status != "PENDING_REVIEW":
        raise HTTPException(status_code=409, detail="Only pending requests can receive a decision")
    request.status = payload.decision
    request.decision_service_id = developer["service_id"]
    request.decision_at = datetime.now(timezone.utc)
    request.decision_reason = payload.reason
    if payload.decision == "APPROVED":
        request.integration_status = "NOT_INTEGRATED"
        instruction = _make_instruction(request, event, developer["service_id"])
        db.add(instruction)
    else:
        request.integration_status = "NOT_INTEGRATED"
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Request decision conflicts with an existing enforcement instruction")
    db.refresh(request)
    return _to_response(request, alert, event)


def get_service_instruction(db: Session, developer: dict, request_id: str) -> EnforcementInstructionResponse:
    request, alert, event = get_service_request(db, developer, request_id)
    instruction = db.scalar(select(EnforcementInstruction).where(
        EnforcementInstruction.block_request_id == request.id,
        EnforcementInstruction.service_id == developer["service_id"],
    ))
    if request.status != "APPROVED" or instruction is None:
        raise HTTPException(status_code=404, detail="Approved instruction not found for this service")
    return EnforcementInstructionResponse(
        instruction_id=instruction.id,
        block_request_id=request.id,
        service_identifier=event.service_identifier,
        instruction=instruction.instruction,
        signature=instruction.signature,
        status="APPROVED",
        integration_status=instruction.integration_status,
    )

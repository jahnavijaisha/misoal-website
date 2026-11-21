from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import secrets
import base64

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import BlockRequest, EnforcementInstruction, EnforcementOutcome, ProtectionIntegration, UserAlert
from app.schemas.developer import IntegrationOutcomeCreate, IntegrationOutcomeResponse

HEARTBEAT_TTL_SECONDS = 300


def provision_integration(db: Session, developer: dict, outcome_public_key: str) -> str:
    try:
        parsed_key = serialization.load_pem_public_key(outcome_public_key.encode("utf-8"))
        if not isinstance(parsed_key, Ed25519PublicKey):
            raise ValueError("An Ed25519 public key is required")
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail="outcome_public_key must be a valid Ed25519 PEM public key") from exc
    credential = secrets.token_urlsafe(48)
    digest = hashlib.sha256(credential.encode("utf-8")).hexdigest()
    row = db.scalar(select(ProtectionIntegration).where(ProtectionIntegration.service_id == developer["service_id"]))
    if row is None:
        row = ProtectionIntegration(
            service_id=developer["service_id"],
            service_identifier=developer["service_identifier"],
            credential_hash=digest,
            outcome_public_key=outcome_public_key,
        )
        db.add(row)
    else:
        row.service_identifier = developer["service_identifier"]
        row.credential_hash = digest
        row.outcome_public_key = outcome_public_key
        row.created_at = datetime.now(timezone.utc)
        row.last_seen_at = None
        row.revoked_at = None
    db.commit()
    return credential


def revoke_integration(db: Session, developer: dict) -> None:
    row = db.scalar(select(ProtectionIntegration).where(ProtectionIntegration.service_id == developer["service_id"]))
    if row is not None and row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
        if row.last_seen_at is not None:
            pending = db.scalars(select(BlockRequest).join(
                EnforcementInstruction, EnforcementInstruction.block_request_id == BlockRequest.id,
            ).where(
                EnforcementInstruction.service_id == developer["service_id"],
                BlockRequest.integration_status == "PENDING",
            )).all()
            for request in pending:
                request.integration_status = "UNAVAILABLE"
                request.enforcement_instruction.integration_status = "UNAVAILABLE"
        db.commit()


def integration_status(db: Session, developer: dict) -> tuple[str, datetime | None]:
    row = db.scalar(select(ProtectionIntegration).where(ProtectionIntegration.service_id == developer["service_id"]))
    if row is None or row.revoked_at is not None or row.last_seen_at is None:
        return "NOT_INTEGRATED", row.last_seen_at if row else None
    now = datetime.now(timezone.utc)
    last_seen = row.last_seen_at
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=timezone.utc)
    if now - last_seen > timedelta(seconds=HEARTBEAT_TTL_SECONDS):
        pending = db.scalars(select(BlockRequest).join(
            EnforcementInstruction, EnforcementInstruction.block_request_id == BlockRequest.id,
        ).where(
            EnforcementInstruction.service_id == developer["service_id"],
            BlockRequest.integration_status == "PENDING",
        )).all()
        for request in pending:
            request.integration_status = "UNAVAILABLE"
            request.enforcement_instruction.integration_status = "UNAVAILABLE"
        if pending:
            db.commit()
        return "UNAVAILABLE", row.last_seen_at
    return "CONNECTED", row.last_seen_at


def _verify_instruction_signature(instruction: EnforcementInstruction) -> bool:
    canonical = json.dumps(instruction.instruction, sort_keys=True, separators=(",", ":")).encode("utf-8")
    expected = hmac.new(settings.require_instruction_signing_secret().encode("utf-8"), canonical, hashlib.sha256).hexdigest()
    return hmac.compare_digest(instruction.signature, expected)


def get_instructions(db: Session, integration: ProtectionIntegration, *, limit: int):
    instructions = db.scalars(
        select(EnforcementInstruction)
        .join(BlockRequest, BlockRequest.id == EnforcementInstruction.block_request_id)
        .where(
            EnforcementInstruction.service_id == integration.service_id,
            BlockRequest.status == "APPROVED",
            EnforcementInstruction.integration_status.in_(["NOT_INTEGRATED", "APPROVED", "PENDING", "FAILED", "UNAVAILABLE"]),
        )
        .order_by(EnforcementInstruction.created_at.asc(), EnforcementInstruction.id.asc())
        .limit(limit)
    ).all()
    result = []
    for instruction in instructions:
        if not _verify_instruction_signature(instruction):
            raise HTTPException(status_code=409, detail="Stored enforcement instruction failed authenticity verification")
        instruction.integration_status = "PENDING"
        instruction.block_request.integration_status = "PENDING"
        result.append(instruction)
    if instructions:
        db.commit()
    return result


def report_outcome(db: Session, integration: ProtectionIntegration, instruction_id: str, payload: IntegrationOutcomeCreate) -> IntegrationOutcomeResponse:
    instruction = db.scalar(select(EnforcementInstruction).where(
        EnforcementInstruction.id == instruction_id,
        EnforcementInstruction.service_id == integration.service_id,
    ))
    if instruction is None:
        raise HTTPException(status_code=404, detail="Approved instruction not found for this service")
    if not _verify_instruction_signature(instruction):
        raise HTTPException(status_code=409, detail="Stored enforcement instruction failed authenticity verification")
    request = db.get(BlockRequest, instruction.block_request_id)
    if request is None or request.status != "APPROVED":
        raise HTTPException(status_code=409, detail="Only developer-approved instructions accept outcomes")

    signed_payload = {
        "instruction_id": instruction.id,
        "service_id": integration.service_id,
        "outcome_id": payload.outcome_id,
        "status": payload.status,
        "detail": payload.detail,
    }
    canonical = json.dumps(signed_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    try:
        signature_bytes = base64.b64decode(payload.signature, validate=True)
        public_key = serialization.load_pem_public_key(integration.outcome_public_key.encode("utf-8"))
        if not isinstance(public_key, Ed25519PublicKey):
            raise ValueError("Invalid adapter key type")
        public_key.verify(signature_bytes, canonical)
    except (ValueError, TypeError, InvalidSignature) as exc:
        raise HTTPException(status_code=401, detail="Outcome signature is invalid for this service integration") from exc
    existing = db.scalar(select(EnforcementOutcome).where(
        EnforcementOutcome.integration_id == integration.id,
        EnforcementOutcome.outcome_id == payload.outcome_id,
    ))
    if existing is not None:
        if existing.instruction_id != instruction.id or not hmac.compare_digest(existing.payload_digest, digest):
            raise HTTPException(status_code=409, detail="Outcome ID was already used with different content")
        return IntegrationOutcomeResponse(
            instruction_id=instruction.id,
            outcome_id=existing.outcome_id,
            status=existing.status,
            integration_status=existing.status,
            duplicate=True,
        )
    if instruction.integration_status == "COMPLETED":
        raise HTTPException(status_code=409, detail="A completed instruction cannot receive another outcome")

    outcome = EnforcementOutcome(
        instruction_id=instruction.id,
        integration_id=integration.id,
        outcome_id=payload.outcome_id,
        status=payload.status,
        detail=payload.detail,
        payload_digest=digest,
        signature=payload.signature,
    )
    instruction.integration_status = payload.status
    request.integration_status = payload.status
    alert = db.get(UserAlert, request.user_alert_id)
    if alert is not None:
        alert.enforcement_status = payload.status
        alert.enforcement_detail = payload.detail
        alert.enforcement_updated_at = datetime.now(timezone.utc)
    db.add(outcome)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(EnforcementOutcome).where(
            EnforcementOutcome.integration_id == integration.id,
            EnforcementOutcome.outcome_id == payload.outcome_id,
        ))
        if existing is not None and existing.instruction_id == instruction.id and hmac.compare_digest(existing.payload_digest, digest):
            return IntegrationOutcomeResponse(
                instruction_id=instruction.id,
                outcome_id=existing.outcome_id,
                status=existing.status,
                integration_status=existing.status,
                duplicate=True,
            )
        raise HTTPException(status_code=409, detail="Outcome was concurrently submitted")
    return IntegrationOutcomeResponse(
        instruction_id=instruction.id,
        outcome_id=outcome.outcome_id,
        status=outcome.status,
        integration_status=outcome.status,
    )

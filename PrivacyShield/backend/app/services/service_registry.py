import secrets

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ActivityEvent, ProtectedService
from app.schemas import ActivityEventCreate, ServiceAuthRequest, ServiceRegistration
from app.services.credentials import create_service_token, hash_credential, new_api_credential, verify_credential
from app.services.alert_delivery import deliver_detection_alert
from app.services.detection import DetectionService


def register_service(payload: ServiceRegistration, registration_key: str | None, db: Session) -> tuple[ProtectedService, str]:
    expected = settings.require_registration_key()
    if not registration_key or not secrets.compare_digest(registration_key, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid service registration key")
    credential = new_api_credential()
    service = ProtectedService(service_name=payload.service_name.strip(), service_identifier=payload.service_identifier, credential_hash=hash_credential(credential), configuration=payload.configuration)
    if not service.service_name:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Service name cannot be blank")
    db.add(service)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Service identifier is already registered")
    db.refresh(service)
    return service, credential


def authenticate_service(payload: ServiceAuthRequest, db: Session) -> tuple[str, int]:
    service = db.get(ProtectedService, payload.service_id)
    if service is None or service.status != "active" or not verify_credential(payload.api_credential, service.credential_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid service credentials")
    return create_service_token(service.id)


def submit_activity_event(service: ProtectedService, payload: ActivityEventCreate, db: Session) -> ActivityEvent:
    event = ActivityEvent(
        service_id=service.id,
        endpoint=payload.endpoint,
        event_type=payload.event_type,
        resource_identifier=payload.resource_identifier or payload.endpoint,
        occurred_at=payload.occurred_at,
        http_method=payload.http_method,
        request_id=payload.request_id,
        authentication_state=payload.authentication_state,
        metadata_json=payload.metadata,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    result = DetectionService(db).evaluate(service, event)
    deliver_detection_alert(service, result)
    return event


def list_activity_events(service: ProtectedService, db: Session, limit: int = 100) -> list[ActivityEvent]:
    return list(db.scalars(
        select(ActivityEvent)
        .where(ActivityEvent.service_id == service.id)
        .order_by(ActivityEvent.received_at.desc())
        .limit(limit)
    ))


def service_status(service: ProtectedService) -> dict[str, object]:
    return {"service_id": service.id, "service_name": service.service_name, "service_identifier": service.service_identifier, "status": service.status, "configuration": service.configuration}


def event_exists(event_id: str, service: ProtectedService, db: Session) -> bool:
    return db.scalar(select(ActivityEvent.id).where(ActivityEvent.id == event_id, ActivityEvent.service_id == service.id)) is not None

from fastapi import HTTPException, status
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import BlockRequest, ConnectedService, PrivacyMonitorUser, SecurityEvent, UserAlert
from app.schemas.block_requests import BlockRequestCreate, BlockRequestResponse


def create_block_request(db: Session, user: PrivacyMonitorUser, payload: BlockRequestCreate) -> BlockRequestResponse:
    row = db.execute(
        select(UserAlert, SecurityEvent, ConnectedService)
        .join(SecurityEvent, SecurityEvent.id == UserAlert.security_event_id)
        .join(ConnectedService, ConnectedService.service_identifier == SecurityEvent.service_identifier)
        .where(
            UserAlert.id == payload.alert_id,
            UserAlert.user_id == user.id,
            ConnectedService.user_id == user.id,
            ConnectedService.status == "active",
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="An alert for an actively connected service was not found")
    alert, event, connection = row
    if db.scalar(select(BlockRequest.id).where(BlockRequest.user_id == user.id, BlockRequest.user_alert_id == alert.id)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A block review request already exists for this alert")

    request = BlockRequest(user_id=user.id, user_alert_id=alert.id, reason=payload.reason)
    db.add(request)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A block review request already exists for this alert")
    db.refresh(request)
    return BlockRequestResponse(
        id=request.id,
        alert_id=alert.id,
        service_identifier=event.service_identifier,
        service_name=connection.service_name,
        reason=request.reason,
        status=request.status,
        integration_status=request.integration_status,
        decision_at=request.decision_at,
        decision_reason=request.decision_reason,
        created_at=request.created_at,
        updated_at=request.updated_at,
    )


def list_block_requests(db: Session, user: PrivacyMonitorUser, *, limit: int, offset: int) -> tuple[list[BlockRequestResponse], int]:
    filters = BlockRequest.user_id == user.id
    total = db.scalar(select(func.count()).select_from(BlockRequest).where(filters)) or 0
    rows = db.execute(
        select(BlockRequest, UserAlert, SecurityEvent, ConnectedService.service_name)
        .join(UserAlert, UserAlert.id == BlockRequest.user_alert_id)
        .join(SecurityEvent, SecurityEvent.id == UserAlert.security_event_id)
        .join(ConnectedService, and_(
            ConnectedService.user_id == BlockRequest.user_id,
            ConnectedService.service_identifier == SecurityEvent.service_identifier,
        ))
        .where(filters)
        .order_by(BlockRequest.created_at.desc(), BlockRequest.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [
        BlockRequestResponse(
            id=request.id,
            alert_id=alert.id,
            service_identifier=event.service_identifier,
            service_name=service_name,
            reason=request.reason,
            status=request.status,
            integration_status=request.integration_status,
            decision_at=request.decision_at,
            decision_reason=request.decision_reason,
            created_at=request.created_at,
            updated_at=request.updated_at,
        )
        for request, alert, event, service_name in rows
    ], int(total)


def get_block_request(db: Session, user: PrivacyMonitorUser, request_id: str) -> BlockRequestResponse:
    row = db.execute(
        select(BlockRequest, UserAlert, SecurityEvent, ConnectedService.service_name)
        .join(UserAlert, UserAlert.id == BlockRequest.user_alert_id)
        .join(SecurityEvent, SecurityEvent.id == UserAlert.security_event_id)
        .join(ConnectedService, and_(
            ConnectedService.user_id == BlockRequest.user_id,
            ConnectedService.service_identifier == SecurityEvent.service_identifier,
        ))
        .where(BlockRequest.id == request_id, BlockRequest.user_id == user.id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Block request not found")
    request, alert, event, service_name = row
    return BlockRequestResponse(
        id=request.id,
        alert_id=alert.id,
        service_identifier=event.service_identifier,
        service_name=service_name,
        reason=request.reason,
        status=request.status,
        integration_status=request.integration_status,
        decision_at=request.decision_at,
        decision_reason=request.decision_reason,
        created_at=request.created_at,
        updated_at=request.updated_at,
    )

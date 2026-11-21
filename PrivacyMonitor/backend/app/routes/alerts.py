from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import PrivacyMonitorUser, SecurityEvent, UserAlert
from app.schemas.alerts import AlertPage, AlertResponse

router = APIRouter(prefix="/v1/alerts", tags=["security alerts"])


def _response(alert: UserAlert, event: SecurityEvent) -> AlertResponse:
    return AlertResponse(
        id=alert.id,
        security_event_id=event.id,
        service_identifier=event.service_identifier,
        event_type=event.event_type,
        risk_level=event.risk_level,
        explanation=event.explanation,
        occurred_at=event.occurred_at,
        created_at=alert.created_at,
        is_read=alert.is_read,
        read_at=alert.read_at,
        is_ignored=alert.is_ignored,
        ignored_at=alert.ignored_at,
        enforcement_status=alert.enforcement_status,
        enforcement_detail=alert.enforcement_detail,
        enforcement_updated_at=alert.enforcement_updated_at,
    )


@router.get("", response_model=AlertPage)
def list_alerts(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    include_ignored: bool = Query(default=False),
    user: PrivacyMonitorUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AlertPage:
    filters = [UserAlert.user_id == user.id]
    if not include_ignored:
        filters.append(UserAlert.is_ignored.is_(False))
    total = db.scalar(select(func.count()).select_from(UserAlert).where(*filters)) or 0
    rows = db.execute(
        select(UserAlert, SecurityEvent)
        .join(SecurityEvent, SecurityEvent.id == UserAlert.security_event_id)
        .where(*filters)
        .order_by(UserAlert.created_at.desc(), UserAlert.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return AlertPage(items=[_response(alert, event) for alert, event in rows], total=int(total), limit=limit, offset=offset)


@router.get("/{alert_id}", response_model=AlertResponse)
def get_alert(alert_id: str, user: PrivacyMonitorUser = Depends(get_current_user), db: Session = Depends(get_db)) -> AlertResponse:
    row = db.execute(
        select(UserAlert, SecurityEvent)
        .join(SecurityEvent, SecurityEvent.id == UserAlert.security_event_id)
        .where(UserAlert.id == alert_id, UserAlert.user_id == user.id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return _response(*row)


@router.post("/{alert_id}/read", response_model=AlertResponse)
def mark_alert_read(alert_id: str, user: PrivacyMonitorUser = Depends(get_current_user), db: Session = Depends(get_db)) -> AlertResponse:
    row = db.execute(
        select(UserAlert, SecurityEvent)
        .join(SecurityEvent, SecurityEvent.id == UserAlert.security_event_id)
        .where(UserAlert.id == alert_id, UserAlert.user_id == user.id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    alert, event = row
    if not alert.is_read:
        alert.is_read = True
        alert.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(alert)
    return _response(alert, event)


@router.post("/{alert_id}/ignore", response_model=AlertResponse)
def ignore_alert(alert_id: str, user: PrivacyMonitorUser = Depends(get_current_user), db: Session = Depends(get_db)) -> AlertResponse:
    row = db.execute(
        select(UserAlert, SecurityEvent)
        .join(SecurityEvent, SecurityEvent.id == UserAlert.security_event_id)
        .where(UserAlert.id == alert_id, UserAlert.user_id == user.id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    alert, event = row
    if not alert.is_ignored:
        alert.is_ignored = True
        alert.ignored_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(alert)
    return _response(alert, event)

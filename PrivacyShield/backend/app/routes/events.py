from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth import get_active_service
from app.database import get_db
from app.models import ProtectedService
from app.schemas import ActivityEventCreate, ActivityEventResponse
from app.services.service_registry import list_activity_events, submit_activity_event

router = APIRouter(prefix="/v1/events", tags=["activity events"])


@router.post("", response_model=ActivityEventResponse, status_code=status.HTTP_201_CREATED)
def send_event(payload: ActivityEventCreate, service: ProtectedService = Depends(get_active_service), db: Session = Depends(get_db)) -> ActivityEventResponse:
    return submit_activity_event(service, payload, db)


@router.get("", response_model=list[ActivityEventResponse])
def get_events(limit: int = Query(default=100, ge=1, le=100), service: ProtectedService = Depends(get_active_service), db: Session = Depends(get_db)) -> list[ActivityEventResponse]:
    return list_activity_events(service, db, limit)

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_active_service
from app.database import get_db
from app.models import ActivityEvent, ProtectedService
from app.schemas import DetectionEvaluationRequest, DetectionResultPage, DetectionResultResponse
from app.services.alert_delivery import deliver_detection_alert
from app.services.detection import DetectionService

router = APIRouter(prefix="/v1/detections", tags=["detections"])


@router.get("/latest", response_model=DetectionResultResponse)
def latest_detection(service: ProtectedService = Depends(get_active_service), db: Session = Depends(get_db)) -> DetectionResultResponse:
    result = DetectionService(db).latest_for_service(service)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No detection result is available")
    return result


@router.post("/evaluate", response_model=DetectionResultResponse)
def evaluate_event(payload: DetectionEvaluationRequest, service: ProtectedService = Depends(get_active_service), db: Session = Depends(get_db)) -> DetectionResultResponse:
    event = db.scalar(select(ActivityEvent).where(ActivityEvent.id == payload.event_id, ActivityEvent.service_id == service.id))
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity event not found")
    result = DetectionService(db).evaluate(service, event)
    deliver_detection_alert(service, result)
    return result


@router.get("", response_model=DetectionResultPage)
def list_detections(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    service: ProtectedService = Depends(get_active_service),
    db: Session = Depends(get_db),
) -> DetectionResultPage:
    rows, total = DetectionService(db).list_for_service(service, limit=limit, offset=offset)
    return DetectionResultPage(items=rows, total=total, limit=limit, offset=offset)

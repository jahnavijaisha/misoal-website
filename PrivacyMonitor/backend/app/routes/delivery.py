from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.connections import DeliveryReceipt, SecurityDelivery
from app.services.alert_delivery import receive_security_delivery

router = APIRouter(prefix="/v1/internal", tags=["Privacy Shield delivery"])


@router.post("/security-events", response_model=DeliveryReceipt)
def deliver_security_event(
    payload: SecurityDelivery,
    timestamp: str | None = Header(default=None, alias="X-Privacy-Shield-Timestamp"),
    nonce: str | None = Header(default=None, alias="X-Privacy-Shield-Nonce"),
    signature: str | None = Header(default=None, alias="X-Privacy-Shield-Signature"),
    db: Session = Depends(get_db),
) -> DeliveryReceipt:
    return receive_security_delivery(db, payload, timestamp=timestamp, nonce=nonce, signature=signature)

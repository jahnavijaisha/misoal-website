import hashlib
from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.auth.dependencies import bearer_scheme
from app.database import get_db
from app.models import ProtectionIntegration
from app.services.connections import verify_registered_service


def get_current_integration(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> ProtectionIntegration:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Protection integration credentials are required")
    digest = hashlib.sha256(credentials.credentials.encode("utf-8")).hexdigest()
    integration = db.query(ProtectionIntegration).filter(
        ProtectionIntegration.credential_hash == digest,
        ProtectionIntegration.revoked_at.is_(None),
    ).one_or_none()
    if integration is None:
        raise HTTPException(status_code=401, detail="Invalid or revoked protection integration credentials")
    service = verify_registered_service(integration.service_identifier)
    if service["id"] != integration.service_id:
        raise HTTPException(status_code=401, detail="Protection integration is not owned by the active registered service")
    integration.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(integration)
    return integration

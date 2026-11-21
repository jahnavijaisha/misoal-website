import secrets

from fastapi import APIRouter, Depends, Header, status
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_active_service
from app.config import settings
from app.database import get_db
from app.models import ProtectedService
from app.schemas import ServiceAuthRequest, ServiceAuthResponse, ServiceDirectoryResponse, ServiceRegistration, ServiceRegistrationResponse, ServiceStatusResponse
from app.services.credentials import create_service_token
from app.services.service_registry import authenticate_service, register_service, service_status

router = APIRouter(prefix="/v1/services", tags=["services"])


@router.get("/directory/{service_identifier}", response_model=ServiceDirectoryResponse)
def verify_registered_service(
    service_identifier: str,
    x_monitor_shared_key: str | None = Header(default=None, alias="X-Monitor-Shared-Key"),
    db: Session = Depends(get_db),
) -> ServiceDirectoryResponse:
    try:
        expected = settings.require_privacy_monitor_shared_secret()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Service directory integration is not configured") from exc
    if not x_monitor_shared_key or not secrets.compare_digest(x_monitor_shared_key, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid service directory credentials")
    service = db.scalar(select(ProtectedService).where(
        ProtectedService.service_identifier == service_identifier.lower(),
        ProtectedService.status == "active",
    ))
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active registered service not found")
    return ServiceDirectoryResponse(service_id=service.id, service_identifier=service.service_identifier, service_name=service.service_name)


@router.post("/register", response_model=ServiceRegistrationResponse, status_code=status.HTTP_201_CREATED)
def register(payload: ServiceRegistration, x_registration_key: str | None = Header(default=None), db: Session = Depends(get_db)) -> ServiceRegistrationResponse:
    service, credential = register_service(payload, x_registration_key, db)
    return ServiceRegistrationResponse(service_id=service.id, service_name=service.service_name, service_identifier=service.service_identifier, api_credential=credential, status=service.status, configuration=service.configuration)


@router.post("/authenticate", response_model=ServiceAuthResponse)
def authenticate(payload: ServiceAuthRequest, db: Session = Depends(get_db)) -> ServiceAuthResponse:
    token, expires_in = authenticate_service(payload, db)
    return ServiceAuthResponse(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=ServiceStatusResponse)
def integration_status(service: ProtectedService = Depends(get_active_service)) -> ServiceStatusResponse:
    return ServiceStatusResponse(**service_status(service))

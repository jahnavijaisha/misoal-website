from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.developer import exchange_service_token, get_current_developer, issue_developer_token
from app.database import get_db
from app.schemas.developer import DeveloperBlockRequest, DeveloperBlockRequestPage, DeveloperDecision, EnforcementInstructionResponse, IntegrationCredentialCreate, IntegrationCredentialResponse, IntegrationStatusResponse
from app.services.developer_review import decide_service_request, get_service_instruction, list_service_requests
from app.services.protection_integration import integration_status, provision_integration, revoke_integration

router = APIRouter(prefix="/v1/developer", tags=["registered service developer controls"])


@router.post("/authenticate")
def authenticate_developer(service: dict = Depends(exchange_service_token)):
    token, expires_in = issue_developer_token(service)
    return {"access_token": token, "token_type": "bearer", "expires_in": expires_in, "service_identifier": service["service_identifier"]}


@router.get("/block-requests", response_model=DeveloperBlockRequestPage)
def list_requests(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    developer: dict = Depends(get_current_developer),
    db: Session = Depends(get_db),
):
    items, total = list_service_requests(db, developer, limit=limit, offset=offset)
    return DeveloperBlockRequestPage(items=items, total=total, limit=limit, offset=offset)


@router.post("/block-requests/{request_id}/decision", response_model=DeveloperBlockRequest)
def decide_request(
    request_id: str,
    payload: DeveloperDecision,
    developer: dict = Depends(get_current_developer),
    db: Session = Depends(get_db),
):
    return decide_service_request(db, developer, request_id, payload)


@router.get("/block-requests/{request_id}/instruction", response_model=EnforcementInstructionResponse)
def get_instruction(
    request_id: str,
    developer: dict = Depends(get_current_developer),
    db: Session = Depends(get_db),
):
    return get_service_instruction(db, developer, request_id)


@router.post("/integration-credential", response_model=IntegrationCredentialResponse)
def create_integration_credential(
    payload: IntegrationCredentialCreate,
    developer: dict = Depends(get_current_developer),
    db: Session = Depends(get_db),
):
    credential = provision_integration(db, developer, payload.outcome_public_key)
    return IntegrationCredentialResponse(service_identifier=developer["service_identifier"], credential=credential)


@router.delete("/integration-credential", status_code=204)
def delete_integration_credential(
    developer: dict = Depends(get_current_developer),
    db: Session = Depends(get_db),
):
    revoke_integration(db, developer)


@router.get("/integration-status", response_model=IntegrationStatusResponse)
def get_integration_status(
    developer: dict = Depends(get_current_developer),
    db: Session = Depends(get_db),
):
    status, last_seen_at = integration_status(db, developer)
    return IntegrationStatusResponse(service_identifier=developer["service_identifier"], status=status, last_seen_at=last_seen_at)

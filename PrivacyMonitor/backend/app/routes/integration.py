from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.integration import get_current_integration
from app.database import get_db
from app.models import ProtectionIntegration
from app.schemas.developer import IntegrationInstruction, IntegrationInstructionPage, IntegrationOutcomeCreate, IntegrationOutcomeResponse, IntegrationStatusResponse
from app.services.protection_integration import get_instructions, integration_status, report_outcome

router = APIRouter(prefix="/v1/integration", tags=["developer-installed protection integration"])


@router.get("/status", response_model=IntegrationStatusResponse)
def get_status(integration: ProtectionIntegration = Depends(get_current_integration)):
    return IntegrationStatusResponse(service_identifier=integration.service_identifier, status="CONNECTED", last_seen_at=integration.last_seen_at)


@router.get("/instructions", response_model=IntegrationInstructionPage)
def list_instructions(
    limit: int = Query(default=50, ge=1, le=100),
    integration: ProtectionIntegration = Depends(get_current_integration),
    db: Session = Depends(get_db),
):
    instructions = get_instructions(db, integration, limit=limit)
    return IntegrationInstructionPage(items=[
        IntegrationInstruction(
            instruction_id=row.id,
            block_request_id=row.block_request_id,
            instruction=row.instruction,
            signature=row.signature,
            status="APPROVED",
        )
        for row in instructions
    ])


@router.post("/instructions/{instruction_id}/outcomes", response_model=IntegrationOutcomeResponse)
def submit_outcome(
    instruction_id: str,
    payload: IntegrationOutcomeCreate,
    integration: ProtectionIntegration = Depends(get_current_integration),
    db: Session = Depends(get_db),
):
    return report_outcome(db, integration, instruction_id, payload)

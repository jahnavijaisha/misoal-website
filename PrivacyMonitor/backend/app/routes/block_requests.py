from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import PrivacyMonitorUser
from app.schemas.block_requests import BlockRequestCreate, BlockRequestPage, BlockRequestResponse
from app.services.block_requests import create_block_request, get_block_request, list_block_requests

router = APIRouter(prefix="/v1/block-requests", tags=["block review requests"])


@router.post("", response_model=BlockRequestResponse, status_code=status.HTTP_201_CREATED)
def create_request(payload: BlockRequestCreate, user: PrivacyMonitorUser = Depends(get_current_user), db: Session = Depends(get_db)) -> BlockRequestResponse:
    return create_block_request(db, user, payload)


@router.get("", response_model=BlockRequestPage)
def get_requests(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    user: PrivacyMonitorUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BlockRequestPage:
    items, total = list_block_requests(db, user, limit=limit, offset=offset)
    return BlockRequestPage(items=items, total=total, limit=limit, offset=offset)


@router.get("/{request_id}", response_model=BlockRequestResponse)
def get_request(request_id: str, user: PrivacyMonitorUser = Depends(get_current_user), db: Session = Depends(get_db)) -> BlockRequestResponse:
    return get_block_request(db, user, request_id)

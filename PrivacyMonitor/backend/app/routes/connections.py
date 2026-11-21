from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import PrivacyMonitorUser
from app.schemas.connections import ConnectServiceRequest, ConnectedServiceResponse
from app.services.connections import connect_service, disconnect_service, list_connections

router = APIRouter(prefix="/v1/connections", tags=["connected services"])


@router.get("", response_model=list[ConnectedServiceResponse])
def get_connections(user: PrivacyMonitorUser = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ConnectedServiceResponse]:
    return [ConnectedServiceResponse.model_validate(item) for item in list_connections(db, user)]


@router.post("", response_model=ConnectedServiceResponse, status_code=status.HTTP_201_CREATED)
def create_connection(payload: ConnectServiceRequest, user: PrivacyMonitorUser = Depends(get_current_user), db: Session = Depends(get_db)) -> ConnectedServiceResponse:
    connection = connect_service(db, user, payload)
    return ConnectedServiceResponse.model_validate(connection)


@router.delete("/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_connection(connection_id: str, user: PrivacyMonitorUser = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    disconnect_service(db, user, connection_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

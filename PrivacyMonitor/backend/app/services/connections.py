from datetime import datetime, timezone
from urllib.parse import quote

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ConnectedService, PrivacyMonitorUser
from app.schemas.connections import ConnectServiceRequest


def verify_registered_service(service_identifier: str) -> dict[str, str]:
    secret = settings.require_privacy_shield_shared_secret()
    url = f"{settings.privacy_shield_url}/v1/services/directory/{quote(service_identifier, safe='')}"
    try:
        response = httpx.get(url, headers={"X-Monitor-Shared-Key": secret}, timeout=5.0)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Privacy Shield service registry is unavailable") from exc
    if response.status_code == 404:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active registered service has that identifier")
    if response.status_code != 200:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Privacy Shield service registry could not verify the service")
    try:
        service = response.json()
        verified_identifier = str(service["service_identifier"])
        if verified_identifier != service_identifier:
            raise ValueError("Privacy Shield returned a different service identifier")
        return {"id": str(service["service_id"]), "identifier": verified_identifier, "name": str(service["service_name"])}
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Privacy Shield returned an invalid service record") from exc


def connect_service(db: Session, user: PrivacyMonitorUser, payload: ConnectServiceRequest) -> ConnectedService:
    verified = verify_registered_service(payload.service_identifier)
    connection = db.scalar(select(ConnectedService).where(
        ConnectedService.user_id == user.id,
        ConnectedService.service_id == verified["id"],
    ))
    now = datetime.now(timezone.utc)
    if connection is None:
        connection = ConnectedService(
            user_id=user.id,
            service_id=verified["id"],
            service_identifier=verified["identifier"],
            service_name=verified["name"],
            status="active",
            consent_version=payload.consent_version,
            consented_at=now,
        )
        db.add(connection)
    else:
        connection.service_identifier = verified["identifier"]
        connection.service_name = verified["name"]
        connection.status = "active"
        connection.consent_version = payload.consent_version
        connection.consented_at = now
        connection.disconnected_at = None
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        connection = db.scalar(select(ConnectedService).where(
            ConnectedService.user_id == user.id,
            ConnectedService.service_id == verified["id"],
        ))
        if connection is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The service connection could not be saved")
    db.refresh(connection)
    return connection


def list_connections(db: Session, user: PrivacyMonitorUser) -> list[ConnectedService]:
    return list(db.scalars(select(ConnectedService).where(
        ConnectedService.user_id == user.id,
        ConnectedService.status == "active",
    ).order_by(ConnectedService.created_at.desc())))


def disconnect_service(db: Session, user: PrivacyMonitorUser, connection_id: str) -> None:
    connection = db.scalar(select(ConnectedService).where(
        ConnectedService.id == connection_id,
        ConnectedService.user_id == user.id,
        ConnectedService.status == "active",
    ))
    if connection is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connected service not found")
    connection.status = "disconnected"
    connection.disconnected_at = datetime.now(timezone.utc)
    db.commit()

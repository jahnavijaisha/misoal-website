from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # Register model metadata before creating tables.
from app.config import settings
from app.database import Base, engine
from app.database.migrations import upgrade_block_request_review_fields, upgrade_enforcement_contract_fields, upgrade_user_alert_ignore_fields
from app.routes import alerts_router, auth_router, block_requests_router, connections_router, delivery_router, developer_router, health_router, integration_router

logger = logging.getLogger("privacy_monitor")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.require_jwt_secret()
    settings.require_privacy_shield_shared_secret()
    Base.metadata.create_all(bind=engine)
    upgrade_user_alert_ignore_fields()
    upgrade_block_request_review_fields()
    upgrade_enforcement_contract_fields()
    logger.info("Privacy Monitor API started", extra={"environment": settings.environment})
    yield
    logger.info("Privacy Monitor API stopped")


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(connections_router)
app.include_router(delivery_router)
app.include_router(alerts_router)
app.include_router(block_requests_router)
app.include_router(developer_router)
app.include_router(integration_router)

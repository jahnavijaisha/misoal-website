from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import Base, engine
from app.database.migrations import upgrade_activity_events, upgrade_detection_ml_fields, upgrade_detection_results, upgrade_service_identifier
from app import models  # Register model metadata before creating tables.
from app.logging_config import configure_logging
from app.middleware import RequestIdMiddleware
from app.routes import detections_router, events_router, health_router, services_router

logger = logging.getLogger("privacy_shield")


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging(settings.log_level)
    settings.require_jwt_secret()
    settings.require_registration_key()
    Base.metadata.create_all(bind=engine)
    upgrade_service_identifier()
    upgrade_activity_events()
    upgrade_detection_results()
    upgrade_detection_ml_fields()
    logger.info("Privacy Shield API started", extra={"environment": settings.environment})
    yield
    logger.info("Privacy Shield API stopped")


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(RequestIdMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=[], allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type", "X-Registration-Key", "X-Monitor-Shared-Key", "X-Request-ID"])
app.include_router(health_router)
app.include_router(services_router)
app.include_router(events_router)
app.include_router(detections_router)

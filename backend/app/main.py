from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import Base, engine
from app.database.migrations import ensure_auth_schema
from app.database.seed import seed_database
from app.database.session import SessionLocal
from app.logging import configure_logging, get_logger
from app.middleware import RequestContextMiddleware, SecurityHeadersMiddleware
from app.middleware.privacy_shield import create_privacy_shield_inspector
from app import models  # Ensure SQLAlchemy model metadata is registered before create_all.
from app.routes import auth_router, posts_router, profiles_router, users_router
from app.services.auth_service import purge_expired_tokens

logger = get_logger("misoal.application")
privacy_shield_inspector = create_privacy_shield_inspector()


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging(settings.log_level)
    settings.require_jwt_secret()
    Base.metadata.create_all(bind=engine)
    ensure_auth_schema(engine)
    if settings.seed_database:
        with SessionLocal() as db:
            seed_database(db)
    with SessionLocal() as db:
        purged_tokens = purge_expired_tokens(db)
    logger.info("application_started", extra={"event": "application_started", "fields": {"environment": settings.environment, "privacy_shield_enabled": settings.privacy_shield_enabled, "expired_tokens_purged": purged_tokens}})
    if settings.privacy_shield_enabled:
        logger.warning("privacy_shield_provider_unconfigured", extra={"event": "privacy_shield_provider_unconfigured", "fields": {"privacy_shield_enabled": True}})
    try:
        yield
    finally:
        privacy_shield_inspector.close()
    logger.info("application_stopped", extra={"event": "application_stopped", "fields": {"environment": settings.environment}})


app = FastAPI(title=settings.app_name, version="0.4.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestContextMiddleware, inspector=privacy_shield_inspector)

app.include_router(auth_router)
app.include_router(posts_router)
app.include_router(profiles_router)
app.include_router(users_router)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}

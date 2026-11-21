from .events import router as events_router
from .detections import router as detections_router
from .health import router as health_router
from .services import router as services_router

__all__ = ["detections_router", "events_router", "health_router", "services_router"]

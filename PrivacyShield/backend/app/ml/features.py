"""Privacy-minimal, point-in-time features derived from existing activity events."""

from datetime import datetime, timedelta, timezone
from typing import Iterable

FEATURE_NAMES = (
    "requests_last_60s",
    "same_resource_last_300s",
    "events_last_10s",
    "unique_resource_ratio_last_60s",
    "authenticated_fraction_last_60s",
)
MAX_FEATURE_EVENTS = 500


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def extract_event_features(event, recent_events: Iterable) -> list[float]:
    """Build a fixed numeric vector using only same-service events known by event receipt time."""
    anchor = _utc(getattr(event, "received_at", None)) or _utc(getattr(event, "occurred_at", None))
    if anchor is None:
        raise ValueError("event must have a received_at or occurred_at timestamp")
    service_id = event.service_id
    by_id = {}
    for item in recent_events:
        if item.service_id != service_id:
            continue
        timestamp = _utc(getattr(item, "received_at", None)) or _utc(getattr(item, "occurred_at", None))
        if timestamp is None or timestamp > anchor or timestamp < anchor - timedelta(seconds=300):
            continue
        by_id[item.id] = (item, timestamp)
    by_id[event.id] = (event, anchor)
    rows = sorted(by_id.values(), key=lambda pair: (pair[1], pair[0].id))[-MAX_FEATURE_EVENTS:]
    last_60 = [item for item, timestamp in rows if timestamp >= anchor - timedelta(seconds=60)]
    last_10 = [item for item, timestamp in rows if timestamp >= anchor - timedelta(seconds=10)]
    last_300_same_resource = [
        item for item, _ in rows
        if item.resource_identifier == event.resource_identifier
    ]
    resources = {item.resource_identifier for item in last_60}
    authenticated = sum(1 for item in last_60 if str(item.authentication_state).lower() in {"authenticated", "true", "yes"})
    count_60 = len(last_60)
    return [
        float(sum(1 for item in last_60 if item.event_type == "http_request")),
        float(len(last_300_same_resource)),
        float(len(last_10)),
        (len(resources) / count_60) if count_60 else 0.0,
        (authenticated / count_60) if count_60 else 0.0,
    ]

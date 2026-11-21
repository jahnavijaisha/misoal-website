"""Small, idempotent schema upgrades for existing Privacy Shield databases."""

from sqlalchemy import String, inspect, text

from app.database.session import engine


def _ensure_index(name: str, table: str, columns: str, *, unique: bool = False) -> None:
    """Create a missing startup index without attaching another Index to ORM metadata."""
    inspector = inspect(engine)
    if table not in inspector.get_table_names():
        return
    if name in {index["name"] for index in inspector.get_indexes(table)}:
        return
    unique_sql = "UNIQUE " if unique else ""
    with engine.begin() as connection:
        connection.execute(text(f"CREATE {unique_sql}INDEX {name} ON {table} ({columns})"))


def upgrade_service_identifier() -> None:
    """Add the unique service identifier to databases created before registration IDs."""
    inspector = inspect(engine)
    if "protected_services" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("protected_services")}
    if "service_identifier" not in columns:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE protected_services ADD COLUMN service_identifier VARCHAR(120)"
            ))
            rows = connection.execute(text(
                "SELECT id FROM protected_services WHERE service_identifier IS NULL"
            )).all()
            for (service_id,) in rows:
                connection.execute(
                    text("UPDATE protected_services SET service_identifier = :identifier WHERE id = :id"),
                    {"identifier": f"legacy-{service_id}", "id": service_id},
                )

    _ensure_index(
        "ix_protected_services_service_identifier", "protected_services", "service_identifier", unique=True
    )


def upgrade_activity_events() -> None:
    """Add event classification and resource fields to existing event tables."""
    inspector = inspect(engine)
    if "activity_events" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("activity_events")}
    with engine.begin() as connection:
        if "event_type" not in columns:
            connection.execute(text(
                "ALTER TABLE activity_events ADD COLUMN event_type VARCHAR(40) DEFAULT 'http_request'"
            ))
        if "resource_identifier" not in columns:
            connection.execute(text(
                "ALTER TABLE activity_events ADD COLUMN resource_identifier VARCHAR(300)"
            ))
            connection.execute(text(
                "UPDATE activity_events SET resource_identifier = endpoint WHERE resource_identifier IS NULL"
            ))

    _ensure_index(
        "ix_activity_events_service_received", "activity_events", "service_id, received_at"
    )
    _ensure_index(
        "ix_activity_events_service_resource_received", "activity_events", "service_id, resource_identifier, received_at"
    )


def upgrade_detection_results() -> None:
    """Add idempotency references to results created before Chunk 7B."""
    inspector = inspect(engine)
    if "detection_results" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("detection_results")}
    if "trigger_event_id" not in columns:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE detection_results ADD COLUMN trigger_event_id VARCHAR(36)"
            ))
    _ensure_index(
        "uq_detection_results_service_trigger_event", "detection_results", "service_id, trigger_event_id", unique=True
    )


def upgrade_detection_ml_fields() -> None:
    inspector = inspect(engine)
    if "detection_results" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("detection_results")}
    float_type = "DOUBLE PRECISION" if engine.dialect.name == "postgresql" else "FLOAT"
    with engine.begin() as connection:
        if "ml_risk_score" not in columns:
            connection.execute(text(f"ALTER TABLE detection_results ADD COLUMN ml_risk_score {float_type}"))
        if "ml_score_status" not in columns:
            status_type = String(16).compile(dialect=engine.dialect)
            connection.execute(text(f"ALTER TABLE detection_results ADD COLUMN ml_score_status {status_type} NOT NULL DEFAULT 'DISABLED'"))
        if "ml_prediction" not in columns:
            connection.execute(text("ALTER TABLE detection_results ADD COLUMN ml_prediction VARCHAR(12)"))
        if "ml_warning_threshold" not in columns:
            connection.execute(text(f"ALTER TABLE detection_results ADD COLUMN ml_warning_threshold {float_type}"))
        if "ml_suspicious_threshold" not in columns:
            connection.execute(text(f"ALTER TABLE detection_results ADD COLUMN ml_suspicious_threshold {float_type}"))

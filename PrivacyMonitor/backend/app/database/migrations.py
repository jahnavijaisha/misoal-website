"""Small idempotent upgrades for existing Privacy Monitor installations."""

from sqlalchemy import Boolean, DateTime, String, false, inspect, text

from app.database.session import engine


def upgrade_user_alert_ignore_fields(target_engine=engine) -> None:
    inspector = inspect(target_engine)
    if "user_alerts" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("user_alerts")}
    boolean_type = Boolean().compile(dialect=target_engine.dialect)
    timestamp_type = DateTime(timezone=True).compile(dialect=target_engine.dialect)
    false_default = false().compile(dialect=target_engine.dialect)
    with target_engine.begin() as connection:
        if "is_ignored" not in columns:
            connection.execute(text(
                f"ALTER TABLE user_alerts ADD COLUMN is_ignored {boolean_type} NOT NULL DEFAULT {false_default}"
            ))
        if "ignored_at" not in columns:
            connection.execute(text(
                f"ALTER TABLE user_alerts ADD COLUMN ignored_at {timestamp_type}"
            ))


def upgrade_block_request_review_fields(target_engine=engine) -> None:
    inspector = inspect(target_engine)
    if "block_requests" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("block_requests")}
    string_type = String(36).compile(dialect=target_engine.dialect)
    status_type = String(32).compile(dialect=target_engine.dialect)
    identifier_type = String(120).compile(dialect=target_engine.dialect)
    timestamp_type = DateTime(timezone=True).compile(dialect=target_engine.dialect)
    with target_engine.begin() as connection:
        if "decision_service_id" not in columns:
            connection.execute(text(f"ALTER TABLE block_requests ADD COLUMN decision_service_id {string_type}"))
        if "decision_at" not in columns:
            connection.execute(text(f"ALTER TABLE block_requests ADD COLUMN decision_at {timestamp_type}"))
        if "decision_reason" not in columns:
            connection.execute(text("ALTER TABLE block_requests ADD COLUMN decision_reason TEXT"))
        if "integration_status" not in columns:
            connection.execute(text(f"ALTER TABLE block_requests ADD COLUMN integration_status {status_type} NOT NULL DEFAULT 'NOT_INTEGRATED'"))


def upgrade_enforcement_contract_fields(target_engine=engine) -> None:
    inspector = inspect(target_engine)
    tables = set(inspector.get_table_names())
    timestamp_type = DateTime(timezone=True).compile(dialect=target_engine.dialect)
    status_type = String(32).compile(dialect=target_engine.dialect)
    identifier_type = String(120).compile(dialect=target_engine.dialect)
    with target_engine.begin() as connection:
        if "enforcement_instructions" in tables:
            columns = {column["name"] for column in inspector.get_columns("enforcement_instructions")}
            if "integration_status" not in columns:
                connection.execute(text(f"ALTER TABLE enforcement_instructions ADD COLUMN integration_status {status_type} NOT NULL DEFAULT 'NOT_INTEGRATED'"))
        if "protection_integrations" in tables:
            columns = {column["name"] for column in inspector.get_columns("protection_integrations")}
            if "service_identifier" not in columns:
                connection.execute(text(f"ALTER TABLE protection_integrations ADD COLUMN service_identifier {identifier_type} NOT NULL DEFAULT ''"))
            if "outcome_public_key" not in columns:
                connection.execute(text("ALTER TABLE protection_integrations ADD COLUMN outcome_public_key TEXT NOT NULL DEFAULT ''"))
        if "enforcement_outcomes" in tables:
            columns = {column["name"] for column in inspector.get_columns("enforcement_outcomes")}
            if "signature" not in columns:
                connection.execute(text("ALTER TABLE enforcement_outcomes ADD COLUMN signature VARCHAR(256) NOT NULL DEFAULT ''"))
        if "user_alerts" in tables:
            columns = {column["name"] for column in inspector.get_columns("user_alerts")}
            if "enforcement_status" not in columns:
                connection.execute(text("ALTER TABLE user_alerts ADD COLUMN enforcement_status VARCHAR(32)"))
            if "enforcement_detail" not in columns:
                connection.execute(text("ALTER TABLE user_alerts ADD COLUMN enforcement_detail VARCHAR(500)"))
            if "enforcement_updated_at" not in columns:
                connection.execute(text(f"ALTER TABLE user_alerts ADD COLUMN enforcement_updated_at {timestamp_type}"))

"""Idempotency checks for startup upgrades against a pre-Chunk 7/11 schema."""
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, inspect, text

class PrivacyShieldMigrationTests(unittest.TestCase):
    def test_legacy_schema_upgrades_add_fields_and_indexes_idempotently(self):
        from app.database import migrations

        engine = create_engine("sqlite+pysqlite:///:memory:")
        try:
            with engine.begin() as connection:
                connection.execute(text("CREATE TABLE protected_services (id VARCHAR(36) PRIMARY KEY)"))
                connection.execute(text("INSERT INTO protected_services (id) VALUES ('legacy-service')"))
                connection.execute(text(
                    "CREATE TABLE activity_events (id VARCHAR(36) PRIMARY KEY, service_id VARCHAR(36), "
                    "endpoint VARCHAR(300), received_at DATETIME)"
                ))
                connection.execute(text(
                    "CREATE TABLE detection_results (id VARCHAR(36) PRIMARY KEY, service_id VARCHAR(36), evaluated_at DATETIME)"
                ))

            with patch.object(migrations, "engine", engine):
                migrations.upgrade_service_identifier()
                migrations.upgrade_activity_events()
                migrations.upgrade_detection_results()
                migrations.upgrade_detection_ml_fields()
                migrations.upgrade_service_identifier()
                migrations.upgrade_activity_events()
                migrations.upgrade_detection_results()
                migrations.upgrade_detection_ml_fields()

            inspector = inspect(engine)
            expected_columns = {
                "protected_services": {"service_identifier"},
                "activity_events": {"event_type", "resource_identifier"},
                "detection_results": {
                    "trigger_event_id", "ml_risk_score", "ml_score_status", "ml_prediction",
                    "ml_warning_threshold", "ml_suspicious_threshold",
                },
            }
            for table, expected in expected_columns.items():
                columns = {column["name"] for column in inspector.get_columns(table)}
                self.assertTrue(expected.issubset(columns), table)
            with engine.connect() as connection:
                self.assertEqual(
                    connection.execute(text("SELECT service_identifier FROM protected_services WHERE id='legacy-service'")).scalar_one(),
                    "legacy-legacy-service",
                )
            self.assertIn("ix_activity_events_service_received", {row["name"] for row in inspector.get_indexes("activity_events")})
            self.assertIn("uq_detection_results_service_trigger_event", {row["name"] for row in inspector.get_indexes("detection_results")})
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()

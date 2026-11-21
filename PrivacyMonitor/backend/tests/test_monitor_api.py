"""Focused Privacy Monitor authentication, consent, and alert-delivery API tests."""
import hashlib
import hmac
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

os.environ.setdefault("JWT_SECRET", "test_privacy_monitor_jwt_secret_over_32_chars")
os.environ.setdefault("PRIVACY_SHIELD_SHARED_SECRET", "test_shared_shield_monitor_secret_over_32_chars")
os.environ.setdefault("INSTRUCTION_SIGNING_SECRET", "test_instruction_signing_secret_over_32_chars")
os.environ.setdefault("LOG_LEVEL", "ERROR")

from fastapi.testclient import TestClient
from mock_protection_adapter import MockProtectionAdapter


class PrivacyMonitorApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_file = Path(tempfile.gettempdir()) / "privacy-monitor-test.db"
        cls.database_file.unlink(missing_ok=True)
        os.environ["DATABASE_URL"] = f"sqlite+pysqlite:///{cls.database_file.as_posix()}"
        from app.main import app
        from app.database import engine
        cls.app = app
        cls.engine = engine

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()
        cls.database_file.unlink(missing_ok=True)

    def setUp(self):
        self.client = TestClient(self.app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)

    def register(self, email: str | None = None):
        response = self.client.post("/v1/auth/register", json={
            "email": email or f"{uuid4().hex}@example.com",
            "password": "correct horse battery staple",
        })
        self.assertEqual(response.status_code, 201, response.text)
        body = response.json()
        return body, {"Authorization": f"Bearer {body['access_token']}"}

    def connect(self, headers, service_identifier=None):
        from unittest.mock import patch
        service_identifier = service_identifier or f"misoal.{uuid4().hex}"
        verified = {"id": str(uuid4()), "identifier": service_identifier, "name": "Misoal"}
        with patch("app.services.connections.verify_registered_service", return_value=verified):
            response = self.client.post("/v1/connections", headers=headers, json={
                "service_identifier": service_identifier,
                "consent": True,
                "consent_version": "v1",
            })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def signed_delivery(self, payload, *, nonce=None, signature_override=None, timestamp=None):
        from app.schemas.connections import SecurityDelivery
        from app.config import settings
        timestamp = timestamp or str(int(__import__("time").time()))
        nonce = nonce or uuid4().hex
        canonical = json.dumps(
            SecurityDelivery.model_validate(payload).model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        message = timestamp.encode("ascii") + b"\n" + nonce.encode("ascii") + b"\n" + canonical
        signature = hmac.new(settings.privacy_shield_shared_secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
        if signature_override is not None:
            signature = signature_override
        headers = {
            "X-Privacy-Shield-Timestamp": timestamp,
            "X-Privacy-Shield-Nonce": nonce,
            "X-Privacy-Shield-Signature": signature,
        }
        return self.client.post("/v1/internal/security-events", headers=headers, json=payload)

    def developer_token(self, service_id, service_identifier):
        from types import SimpleNamespace
        from unittest.mock import patch
        service_response = SimpleNamespace(status_code=200, json=lambda: {
            "service_id": service_id,
            "service_identifier": service_identifier,
            "service_name": service_identifier,
            "status": "active",
            "configuration": {},
        })
        with patch("app.auth.developer.httpx.get", return_value=service_response):
            response = self.client.post("/v1/developer/authenticate", headers={"Authorization": "Bearer verified-shield-service-token"})
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def test_user_registration_login_and_current_user(self):
        body, headers = self.register()
        self.assertNotIn("password_hash", body["user"])
        self.assertEqual(self.client.get("/v1/auth/me", headers=headers).json()["id"], body["user"]["id"])
        login = self.client.post("/v1/auth/login", json={"email": body["user"]["email"], "password": "correct horse battery staple"})
        self.assertEqual(login.status_code, 200)
        self.assertEqual(self.client.post("/v1/auth/login", json={"email": body["user"]["email"], "password": "incorrect password"}).status_code, 401)
        self.assertEqual(self.client.get("/v1/auth/me").status_code, 401)

    def test_logout_revokes_the_current_token_server_side(self):
        _, headers = self.register()
        self.assertEqual(self.client.get("/v1/auth/me", headers=headers).status_code, 200)
        self.assertEqual(self.client.post("/v1/auth/logout", headers=headers).status_code, 204)
        self.assertEqual(self.client.get("/v1/auth/me", headers=headers).status_code, 401)

    def test_frontend_cors_allows_configured_monitor_origin(self):
        from app.config import settings
        response = self.client.options(
            "/v1/auth/login",
            headers={
                "Origin": settings.frontend_origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("access-control-allow-origin"), settings.frontend_origin)
        self.assertNotIn("access-control-allow-credentials", response.headers)

    def test_service_connection_requires_consent_and_is_user_scoped(self):
        _, first_headers = self.register()
        _, second_headers = self.register()
        self.assertEqual(self.client.get("/v1/connections").status_code, 401)
        self.assertEqual(self.client.post("/v1/connections", headers=first_headers, json={"service_identifier": "made.up", "consent": False}).status_code, 422)
        connection = self.connect(first_headers)
        own = self.client.get("/v1/connections", headers=first_headers).json()
        other = self.client.get("/v1/connections", headers=second_headers).json()
        self.assertEqual(len(own), 1)
        self.assertEqual(own[0]["service_id"], connection["service_id"])
        self.assertEqual(other, [])
        self.assertEqual(self.client.delete(f"/v1/connections/{connection['id']}", headers=second_headers).status_code, 404)
        self.assertEqual(self.client.delete(f"/v1/connections/{connection['id']}", headers=first_headers).status_code, 204)
        self.assertEqual(self.client.get("/v1/connections", headers=first_headers).json(), [])

    def test_unregistered_service_cannot_be_connected(self):
        from fastapi import HTTPException
        from unittest.mock import patch
        _, headers = self.register()
        with patch("app.services.connections.verify_registered_service", side_effect=HTTPException(status_code=404, detail="not registered")):
            response = self.client.post("/v1/connections", headers=headers, json={"service_identifier": "not.registered", "consent": True})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.get("/v1/connections", headers=headers).json(), [])

    def test_signed_delivery_creates_one_alert_per_connected_user_and_is_idempotent(self):
        _, first_headers = self.register()
        _, second_headers = self.register()
        connection = self.connect(first_headers)
        source_event_id = str(uuid4())
        payload = {
            "source_event_id": source_event_id,
            "service_identifier": connection["service_identifier"],
            "event_type": "activity_pattern",
            "risk_level": "WARNING",
            "explanation": "Recent activity matched the configured request threshold.",
            "occurred_at": "2026-10-10T10:00:00+00:00",
        }
        invalid = self.signed_delivery(payload, signature_override="0" * 64)
        self.assertEqual(invalid.status_code, 401)

        accepted = self.signed_delivery(payload)
        self.assertEqual(accepted.status_code, 200, accepted.text)
        self.assertEqual(accepted.json()["alerts_created"], 1)
        self.assertFalse(accepted.json()["duplicate"])

        retry = self.signed_delivery(payload)
        self.assertEqual(retry.status_code, 200, retry.text)
        self.assertEqual(retry.json()["security_event_id"], accepted.json()["security_event_id"])
        self.assertEqual(retry.json()["alerts_created"], 0)
        self.assertTrue(retry.json()["duplicate"])

        first_alerts = self.client.get("/v1/alerts", headers=first_headers).json()
        second_alerts = self.client.get("/v1/alerts", headers=second_headers).json()
        self.assertEqual(first_alerts["total"], 1)
        self.assertEqual(second_alerts["items"], [])
        alert = first_alerts["items"][0]
        self.assertEqual(alert["risk_level"], "WARNING")
        self.assertEqual(alert["explanation"], payload["explanation"])
        self.assertFalse(alert["is_read"])
        self.assertEqual(self.client.get(f"/v1/alerts/{alert['id']}", headers=second_headers).status_code, 404)
        self.assertEqual(self.client.post(f"/v1/alerts/{alert['id']}/read", headers=second_headers).status_code, 404)
        read = self.client.post(f"/v1/alerts/{alert['id']}/read", headers=first_headers)
        self.assertEqual(read.status_code, 200)
        self.assertTrue(read.json()["is_read"])

    def test_delivery_rejects_replayed_nonce_and_unverified_service_fields(self):
        body, _ = self.register()
        self.assertEqual(self.client.get("/v1/alerts").status_code, 401)
        connection = self.connect({"Authorization": f"Bearer {body['access_token']}"})
        payload = {
            "source_event_id": str(uuid4()),
            "service_identifier": connection["service_identifier"],
            "event_type": "activity_pattern",
            "risk_level": "SUSPICIOUS",
            "explanation": "Repeated resource access exceeded the configured threshold.",
            "occurred_at": "2026-10-10T10:00:00+00:00",
        }
        nonce = uuid4().hex
        first = self.signed_delivery(payload, nonce=nonce)
        self.assertEqual(first.status_code, 200, first.text)
        replay = self.signed_delivery(payload, nonce=nonce)
        self.assertEqual(replay.status_code, 409)
        extra = self.client.post("/v1/internal/security-events", json={**payload, "user_id": body["user"]["id"]})
        self.assertEqual(extra.status_code, 422)

    def test_delivery_rejects_invalid_signature_and_expired_timestamp_without_side_effects(self):
        _, headers = self.register()
        connection = self.connect(headers)
        payload = {
            "source_event_id": str(uuid4()),
            "service_identifier": connection["service_identifier"],
            "event_type": "activity_pattern",
            "risk_level": "WARNING",
            "explanation": "A configured activity threshold was exceeded.",
            "occurred_at": "2026-10-10T10:00:00Z",
        }
        from app.database import SessionLocal
        from app.models import SecurityEvent
        with SessionLocal() as db:
            prior_event_count = db.query(SecurityEvent).count()
        invalid_signature = self.signed_delivery(payload, signature_override="0" * 64)
        self.assertEqual(invalid_signature.status_code, 401)
        expired_timestamp = self.signed_delivery(
            payload, timestamp=str(int(__import__("time").time()) - 301),
        )
        self.assertEqual(expired_timestamp.status_code, 401)
        self.assertEqual(self.client.get("/v1/alerts", headers=headers).json()["items"], [])
        with SessionLocal() as db:
            self.assertEqual(db.query(SecurityEvent).count(), prior_event_count)

    def test_alert_ignore_and_user_scoped_block_review_requests(self):
        _, owner_headers = self.register()
        _, other_headers = self.register()
        connection = self.connect(owner_headers)
        payload = {
            "source_event_id": str(uuid4()),
            "service_identifier": connection["service_identifier"],
            "event_type": "activity_pattern",
            "risk_level": "WARNING",
            "explanation": "Recent activity exceeded a configured review threshold.",
            "occurred_at": "2026-10-10T10:00:00Z",
        }
        delivery = self.signed_delivery(payload)
        self.assertEqual(delivery.status_code, 200, delivery.text)
        alert = self.client.get("/v1/alerts", headers=owner_headers).json()["items"][0]

        self.assertEqual(self.client.post(f"/v1/alerts/{alert['id']}/ignore").status_code, 401)
        ignored = self.client.post(f"/v1/alerts/{alert['id']}/ignore", headers=owner_headers)
        self.assertEqual(ignored.status_code, 200, ignored.text)
        self.assertTrue(ignored.json()["is_ignored"])
        self.assertEqual(self.client.post(f"/v1/alerts/{alert['id']}/ignore", headers=owner_headers).status_code, 200)
        self.assertEqual(self.client.get("/v1/alerts", headers=owner_headers).json()["total"], 0)
        included = self.client.get("/v1/alerts?include_ignored=true", headers=owner_headers).json()
        self.assertEqual(included["total"], 1)
        self.assertEqual(self.client.post(f"/v1/alerts/{alert['id']}/ignore", headers=other_headers).status_code, 404)

        request_payload = {"alert_id": alert["id"], "reason": "Please review this activity pattern."}
        self.assertEqual(self.client.post("/v1/block-requests", json=request_payload).status_code, 401)
        created = self.client.post("/v1/block-requests", headers=owner_headers, json=request_payload)
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["alert_id"], alert["id"])
        self.assertEqual(created.json()["service_identifier"], connection["service_identifier"])
        self.assertEqual(created.json()["status"], "PENDING_REVIEW")
        self.assertEqual(self.client.post("/v1/block-requests", headers=owner_headers, json=request_payload).status_code, 409)

        owner_requests = self.client.get("/v1/block-requests", headers=owner_headers).json()
        other_requests = self.client.get("/v1/block-requests", headers=other_headers).json()
        self.assertEqual(owner_requests["total"], 1)
        self.assertEqual(owner_requests["items"][0]["status"], "PENDING_REVIEW")
        self.assertEqual(other_requests["items"], [])
        self.assertEqual(self.client.get(f"/v1/block-requests/{created.json()['id']}", headers=other_headers).status_code, 404)
        self.assertEqual(self.client.get(f"/v1/block-requests/{created.json()['id']}", headers=owner_headers).json()["id"], created.json()["id"])
        self.assertEqual(self.client.patch(f"/v1/block-requests/{created.json()['id']}", headers=owner_headers, json={"status": "APPROVED"}).status_code, 405)
        self.assertEqual(self.client.post(f"/v1/block-requests/{created.json()['id']}/approve", headers=owner_headers).status_code, 404)

    def test_existing_alert_table_receives_ignore_columns(self):
        from sqlalchemy import create_engine, inspect, text
        from app.database.migrations import upgrade_user_alert_ignore_fields

        legacy_engine = create_engine("sqlite+pysqlite:///:memory:")
        try:
            with legacy_engine.begin() as connection:
                connection.execute(text("CREATE TABLE user_alerts (id VARCHAR(36) PRIMARY KEY, is_read BOOLEAN NOT NULL DEFAULT 0)"))
                connection.execute(text("INSERT INTO user_alerts (id, is_read) VALUES ('legacy-alert', 0)"))
            upgrade_user_alert_ignore_fields(legacy_engine)
            columns = {column["name"] for column in inspect(legacy_engine).get_columns("user_alerts")}
            self.assertTrue({"is_ignored", "ignored_at"}.issubset(columns))
            with legacy_engine.connect() as connection:
                self.assertFalse(connection.execute(text("SELECT is_ignored FROM user_alerts WHERE id='legacy-alert'")).scalar_one())
        finally:
            legacy_engine.dispose()

    def test_developer_review_auth_ownership_decisions_and_signed_instruction(self):
        from unittest.mock import patch

        _, owner_headers = self.register()
        service_a = self.connect(owner_headers, "service.alpha")
        service_b = self.connect(owner_headers, "service.bravo")
        event_payload = {
            "source_event_id": str(uuid4()),
            "service_identifier": service_a["service_identifier"],
            "event_type": "activity_pattern",
            "risk_level": "SUSPICIOUS",
            "explanation": "Repeated activity exceeded a configured review threshold.",
            "occurred_at": "2026-10-10T10:00:00Z",
        }
        self.assertEqual(self.signed_delivery(event_payload).status_code, 200)
        alert = self.client.get("/v1/alerts", headers=owner_headers).json()["items"][0]
        request = self.client.post("/v1/block-requests", headers=owner_headers, json={
            "alert_id": alert["id"],
            "reason": "Please review this suspicious activity.",
        }).json()

        self.assertEqual(self.client.get("/v1/developer/block-requests").status_code, 401)
        from types import SimpleNamespace
        with patch("app.auth.developer.httpx.get", return_value=SimpleNamespace(status_code=401, json=lambda: {})):
            self.assertEqual(self.client.post("/v1/developer/authenticate", headers={"Authorization": "Bearer invalid-service-token"}).status_code, 401)
        self.assertEqual(self.client.post("/v1/developer/block-requests/anything/decision", headers=owner_headers, json={
            "decision": "APPROVED", "reason": "Looks suspicious enough."
        }).status_code, 401)

        developer_a = self.developer_token(service_a["service_id"], service_a["service_identifier"])
        developer_b = self.developer_token(service_b["service_id"], service_b["service_identifier"])
        def verified_service(identifier):
            record = service_a if identifier == service_a["service_identifier"] else service_b
            return {"id": record["service_id"], "identifier": record["service_identifier"], "name": record["service_name"]}
        with patch("app.auth.developer.verify_registered_service", side_effect=verified_service):
            self.assertEqual(self.client.get("/v1/developer/block-requests", headers=developer_b).json()["total"], 0)
            self.assertEqual(self.client.post(f"/v1/developer/block-requests/{request['id']}/decision", headers=developer_b, json={
                "decision": "APPROVED", "reason": "Not owned by my service."
            }).status_code, 404)
            approved = self.client.post(f"/v1/developer/block-requests/{request['id']}/decision", headers=developer_a, json={
                "decision": "APPROVED", "reason": "Reviewed and approved by service owner."
            })
            self.assertEqual(approved.status_code, 200, approved.text)
            self.assertEqual(approved.json()["status"], "APPROVED")
            self.assertEqual(approved.json()["integration_status"], "NOT_INTEGRATED")
            self.assertIsNotNone(approved.json()["decision_at"])
            self.assertEqual(approved.json()["decision_reason"], "Reviewed and approved by service owner.")
            self.assertEqual(self.client.post(f"/v1/developer/block-requests/{request['id']}/decision", headers=developer_a, json={
                "decision": "REJECTED", "reason": "Decision cannot be changed."
            }).status_code, 409)

            instruction_response = self.client.get(f"/v1/developer/block-requests/{request['id']}/instruction", headers=developer_a)
            self.assertEqual(instruction_response.status_code, 200, instruction_response.text)
            instruction = instruction_response.json()
            self.assertNotIn("execution_status", instruction["instruction"])
            self.assertEqual(instruction["integration_status"], "NOT_INTEGRATED")
            canonical = json.dumps(instruction["instruction"], sort_keys=True, separators=(",", ":")).encode("utf-8")
            expected = hmac.new(os.environ["INSTRUCTION_SIGNING_SECRET"].encode("utf-8"), canonical, hashlib.sha256).hexdigest()
            self.assertTrue(hmac.compare_digest(instruction["signature"], expected))
            self.assertEqual(self.client.get(f"/v1/developer/block-requests/{request['id']}/instruction", headers=developer_b).status_code, 404)

            rejected_event = {**event_payload, "source_event_id": str(uuid4()), "service_identifier": service_b["service_identifier"]}
            self.assertEqual(self.signed_delivery(rejected_event).status_code, 200)
            rejected_alert = next(
                item for item in self.client.get("/v1/alerts", headers=owner_headers).json()["items"]
                if item["service_identifier"] == service_b["service_identifier"]
            )
            rejected_request = self.client.post("/v1/block-requests", headers=owner_headers, json={
                "alert_id": rejected_alert["id"],
                "reason": "Please review the repeated activity.",
            }).json()
            rejected = self.client.post(f"/v1/developer/block-requests/{rejected_request['id']}/decision", headers=developer_b, json={
                "decision": "REJECTED", "reason": "Reviewed; the evidence is insufficient."
            })
            self.assertEqual(rejected.status_code, 200, rejected.text)
            self.assertEqual(rejected.json()["status"], "REJECTED")
            self.assertEqual(rejected.json()["integration_status"], "NOT_INTEGRATED")
            self.assertEqual(self.client.get(f"/v1/developer/block-requests/{rejected_request['id']}/instruction", headers=developer_b).status_code, 404)

    def test_existing_block_request_table_gets_review_fields(self):
        from sqlalchemy import create_engine, inspect, text
        from app.database.migrations import upgrade_block_request_review_fields

        legacy_engine = create_engine("sqlite+pysqlite:///:memory:")
        try:
            with legacy_engine.begin() as connection:
                connection.execute(text("CREATE TABLE block_requests (id VARCHAR(36) PRIMARY KEY)"))
            upgrade_block_request_review_fields(legacy_engine)
            upgrade_block_request_review_fields(legacy_engine)
            columns = {column["name"] for column in inspect(legacy_engine).get_columns("block_requests")}
            self.assertTrue({"decision_service_id", "decision_at", "decision_reason", "integration_status"}.issubset(columns))
        finally:
            legacy_engine.dispose()

    def test_existing_enforcement_tables_receive_contract_fields(self):
        from sqlalchemy import create_engine, inspect, text
        from app.database.migrations import upgrade_enforcement_contract_fields

        legacy_engine = create_engine("sqlite+pysqlite:///:memory:")
        try:
            with legacy_engine.begin() as connection:
                connection.execute(text("CREATE TABLE enforcement_instructions (id VARCHAR(36) PRIMARY KEY)"))
                connection.execute(text("CREATE TABLE user_alerts (id VARCHAR(36) PRIMARY KEY)"))
                connection.execute(text("CREATE TABLE protection_integrations (id VARCHAR(36) PRIMARY KEY)"))
                connection.execute(text("CREATE TABLE enforcement_outcomes (id VARCHAR(36) PRIMARY KEY)"))
            upgrade_enforcement_contract_fields(legacy_engine)
            upgrade_enforcement_contract_fields(legacy_engine)
            expected = {
                "enforcement_instructions": {"integration_status"},
                "user_alerts": {"enforcement_status", "enforcement_detail", "enforcement_updated_at"},
                "protection_integrations": {"service_identifier", "outcome_public_key"},
                "enforcement_outcomes": {"signature"},
            }
            for table, required in expected.items():
                columns = {column["name"] for column in inspect(legacy_engine).get_columns(table)}
                self.assertTrue(required.issubset(columns), table)
        finally:
            legacy_engine.dispose()

    def test_protection_contract_mock_success_failure_replay_and_isolation(self):
        from unittest.mock import patch

        _, user_headers = self.register()
        service_a = self.connect(user_headers, "contract.alpha")
        service_b = self.connect(user_headers, "contract.bravo")
        service_records = {service_a["service_identifier"]: service_a, service_b["service_identifier"]: service_b}

        def verified_service(identifier):
            record = service_records[identifier]
            return {"id": record["service_id"], "identifier": record["service_identifier"], "name": record["service_name"]}

        def signed_request(service, reason):
            event_payload = {
                "source_event_id": str(uuid4()),
                "service_identifier": service["service_identifier"],
                "event_type": "activity_pattern",
                "risk_level": "SUSPICIOUS",
                "explanation": f"Review context for {reason}",
                "occurred_at": "2026-10-10T10:00:00Z",
            }
            delivery = self.signed_delivery(event_payload)
            self.assertEqual(delivery.status_code, 200, delivery.text)
            alert = next(item for item in self.client.get("/v1/alerts", headers=user_headers).json()["items"] if item["service_identifier"] == service["service_identifier"] and item["explanation"] == event_payload["explanation"] and item["security_event_id"])
            response = self.client.post("/v1/block-requests", headers=user_headers, json={"alert_id": alert["id"], "reason": reason})
            self.assertEqual(response.status_code, 201, response.text)
            return alert, response.json()

        alert_a, request_a = signed_request(service_a, "Please review this suspicious pattern.")
        developer_a = self.developer_token(service_a["service_id"], service_a["service_identifier"])
        private_key_a, public_key_a = MockProtectionAdapter.generate_key_pair()
        private_key_b, public_key_b = MockProtectionAdapter.generate_key_pair()
        with patch("app.auth.developer.verify_registered_service", side_effect=verified_service):
            self.assertEqual(self.client.get("/v1/developer/integration-status", headers=developer_a).json()["status"], "NOT_INTEGRATED")
            credentials_a = self.client.post("/v1/developer/integration-credential", headers=developer_a, json={"outcome_public_key": public_key_a})
            self.assertEqual(credentials_a.status_code, 200, credentials_a.text)
            self.assertEqual(self.client.get("/v1/developer/integration-status", headers=developer_a).json()["status"], "NOT_INTEGRATED")
            approved = self.client.post(f"/v1/developer/block-requests/{request_a['id']}/decision", headers=developer_a, json={
                "decision": "APPROVED", "reason": "Approved for the installed component to evaluate."
            })
            self.assertEqual(approved.status_code, 200, approved.text)
            self.assertEqual(approved.json()["integration_status"], "NOT_INTEGRATED")

        developer_b = self.developer_token(service_b["service_id"], service_b["service_identifier"])
        with patch("app.auth.developer.verify_registered_service", side_effect=verified_service):
            credentials_b = self.client.post("/v1/developer/integration-credential", headers=developer_b, json={"outcome_public_key": public_key_b})
            self.assertEqual(credentials_b.status_code, 200, credentials_b.text)
        adapter_b = MockProtectionAdapter(self.client, credentials_b.json()["credential"], service_b["service_id"], os.environ["INSTRUCTION_SIGNING_SECRET"], private_key_b)
        with patch("app.auth.integration.verify_registered_service", side_effect=verified_service):
            self.assertEqual(adapter_b.fetch_instructions().json()["items"], [])
            self.assertEqual(self.client.get("/v1/integration/instructions", headers=user_headers).status_code, 401)

            adapter_a = MockProtectionAdapter(self.client, credentials_a.json()["credential"], service_a["service_id"], os.environ["INSTRUCTION_SIGNING_SECRET"], private_key_a)
            fetched = adapter_a.fetch_instructions()
            self.assertEqual(fetched.status_code, 200, fetched.text)
            items = fetched.json()["items"]
            self.assertEqual(len(items), 1)
            instruction_id = items[0]["instruction_id"]
            self.assertEqual(self.client.get("/v1/block-requests/" + request_a["id"], headers=user_headers).json()["integration_status"], "PENDING")

            foreign = adapter_b.report(instruction_id, outcome_id=str(uuid4()), status="COMPLETED", detail="Unauthorized service report.")
            self.assertEqual(foreign.status_code, 404)
            invalid_signature = adapter_a.report_with_invalid_signature(instruction_id, outcome_id=str(uuid4()), status="COMPLETED", detail="Forged status report.")
            self.assertEqual(invalid_signature.status_code, 401)
            outcome_id = str(uuid4())
            detail = "Mock adapter verified the configured test outcome; no live blocking was performed."
            completed = adapter_a.report(instruction_id, outcome_id=outcome_id, status="COMPLETED", detail=detail)
            self.assertEqual(completed.status_code, 200, completed.text)
            self.assertEqual(completed.json()["status"], "COMPLETED")
            duplicate = adapter_a.report(instruction_id, outcome_id=outcome_id, status="COMPLETED", detail=detail)
            self.assertTrue(duplicate.json()["duplicate"])
            replay = adapter_a.report(instruction_id, outcome_id=outcome_id, status="FAILED", detail="Altered replay payload.")
            self.assertEqual(replay.status_code, 409)
            completed_again = adapter_a.report(instruction_id, outcome_id=str(uuid4()), status="FAILED", detail="Conflicting final status.")
            self.assertEqual(completed_again.status_code, 409)

            updated_alert = self.client.get(f"/v1/alerts/{alert_a['id']}", headers=user_headers).json()
            self.assertEqual(updated_alert["enforcement_status"], "COMPLETED")
            self.assertEqual(updated_alert["enforcement_detail"], detail)
            with patch("app.auth.developer.verify_registered_service", side_effect=verified_service):
                integration_status = self.client.get("/v1/developer/integration-status", headers=developer_a)
            self.assertEqual(integration_status.status_code, 200, integration_status.text)
            self.assertEqual(integration_status.json()["status"], "CONNECTED")

            alert_b, request_b = signed_request(service_a, "Please review this second pattern.")
            with patch("app.auth.developer.verify_registered_service", side_effect=verified_service):
                approved_b = self.client.post(f"/v1/developer/block-requests/{request_b['id']}/decision", headers=developer_a, json={
                    "decision": "APPROVED", "reason": "Approved for the test adapter to report failure."
                })
            self.assertEqual(approved_b.status_code, 200, approved_b.text)
            fetched_retry = adapter_a.fetch_instructions()
            second_instruction = next(item for item in fetched_retry.json()["items"] if item["block_request_id"] == request_b["id"])
            failed = adapter_a.report(second_instruction["instruction_id"], outcome_id=str(uuid4()), status="FAILED", detail="Mock adapter reported a test failure; no live blocking was performed.")
            self.assertEqual(failed.status_code, 200, failed.text)
            self.assertEqual(failed.json()["status"], "FAILED")
            self.assertEqual(self.client.get(f"/v1/alerts/{alert_b['id']}", headers=user_headers).json()["enforcement_status"], "FAILED")

            alert_c, request_c = signed_request(service_a, "Please review this third pattern.")
            with patch("app.auth.developer.verify_registered_service", side_effect=verified_service):
                approved_c = self.client.post(f"/v1/developer/block-requests/{request_c['id']}/decision", headers=developer_a, json={
                    "decision": "APPROVED", "reason": "Approved for a test availability check."
                })
            self.assertEqual(approved_c.status_code, 200, approved_c.text)
            fetched_pending = adapter_a.fetch_instructions()
            third_instruction = next(item for item in fetched_pending.json()["items"] if item["block_request_id"] == request_c["id"])
            from app.database import SessionLocal
            from app.models import ProtectionIntegration
            with SessionLocal() as db:
                row = db.query(ProtectionIntegration).filter_by(service_id=service_a["service_id"]).one()
                row.last_seen_at = datetime.now(timezone.utc) - timedelta(minutes=10)
                db.commit()
            with patch("app.auth.developer.verify_registered_service", side_effect=verified_service):
                unavailable = self.client.get("/v1/developer/integration-status", headers=developer_a)
            self.assertEqual(unavailable.json()["status"], "UNAVAILABLE")
            self.assertEqual(self.client.get(f"/v1/block-requests/{request_c['id']}", headers=user_headers).json()["integration_status"], "UNAVAILABLE")
            self.assertEqual(third_instruction["status"], "APPROVED")

            with patch("app.auth.developer.verify_registered_service", side_effect=verified_service):
                revoked = self.client.delete("/v1/developer/integration-credential", headers=developer_a)
            self.assertEqual(revoked.status_code, 204)
            self.assertEqual(self.client.get("/v1/integration/instructions", headers=adapter_a.headers).status_code, 401)

    def test_developer_only_integration_credentials_are_hashed_and_never_user_accessible(self):
        from unittest.mock import patch

        _, user_headers = self.register()
        service = self.connect(user_headers, "secret-boundary.test")
        developer = self.developer_token(service["service_id"], service["service_identifier"])
        _, public_key = MockProtectionAdapter.generate_key_pair()
        with patch("app.auth.developer.verify_registered_service", return_value={
            "id": service["service_id"],
            "identifier": service["service_identifier"],
            "name": service["service_name"],
        }):
            provisioned = self.client.post(
                "/v1/developer/integration-credential",
                headers=developer,
                json={"outcome_public_key": public_key},
            )
            self.assertEqual(provisioned.status_code, 200, provisioned.text)
            status_response = self.client.get("/v1/developer/integration-status", headers=developer)
        credential = provisioned.json()["credential"]
        self.assertNotIn(credential, status_response.text)
        self.assertNotIn(credential, self.client.get("/v1/connections", headers=user_headers).text)

        from app.database import SessionLocal
        from app.models import ProtectionIntegration
        with SessionLocal() as db:
            stored = db.query(ProtectionIntegration).filter_by(service_id=service["service_id"]).one()
            self.assertNotEqual(stored.credential_hash, credential)
            self.assertEqual(len(stored.credential_hash), 64)

        self.assertEqual(self.client.get("/v1/developer/integration-status", headers=user_headers).status_code, 401)
        self.assertEqual(self.client.post("/v1/developer/integration-credential", headers=user_headers, json={"outcome_public_key": public_key}).status_code, 401)
        self.assertEqual(self.client.delete("/v1/developer/integration-credential", headers=user_headers).status_code, 401)
        self.assertEqual(self.client.get("/v1/integration/status", headers=user_headers).status_code, 401)
        self.assertEqual(self.client.get("/v1/integration/instructions", headers=user_headers).status_code, 401)


if __name__ == "__main__":
    unittest.main()

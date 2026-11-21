"""API integration checks for Privacy Shield registration and event ingestion."""
import os
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

os.environ.setdefault("JWT_SECRET", "test_jwt_secret_that_is_at_least_thirty_two_chars")
os.environ.setdefault("REGISTRATION_KEY", "test_registration_key_that_is_at_least_32_chars")
os.environ.setdefault("PRIVACY_MONITOR_SHARED_SECRET", "test_shared_shield_monitor_secret_over_32_chars")
os.environ.setdefault("LOG_LEVEL", "ERROR")

from fastapi.testclient import TestClient


class PrivacyShieldApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_file = Path(tempfile.gettempdir()) / "privacy-shield-test.db"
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

    def register_and_authenticate(self, configuration=None):
        identifier = f"misoal.test.{uuid4().hex[:8]}"
        registration = self.client.post(
            "/v1/services/register",
            headers={"X-Registration-Key": os.environ["REGISTRATION_KEY"]},
            json={"service_name": "Misoal Test", "service_identifier": identifier, "configuration": configuration or {"event_ingestion": True}},
        )
        self.assertEqual(registration.status_code, 201)
        result = registration.json()
        self.assertNotIn("credential_hash", result)
        self.assertEqual(result["service_identifier"], identifier)
        authentication = self.client.post("/v1/services/authenticate", json={"service_id": result["service_id"], "api_credential": result["api_credential"]})
        self.assertEqual(authentication.status_code, 200)
        return result, {"Authorization": f"Bearer {authentication.json()['access_token']}"}

    def test_registration_authentication_status_event_storage(self):
        service, headers = self.register_and_authenticate()
        status_response = self.client.get("/v1/services/me", headers=headers)
        self.assertEqual(status_response.status_code, 200)
        self.assertEqual(status_response.json()["service_id"], service["service_id"])

        event_response = self.client.post(
            "/v1/events",
            headers=headers,
            json={"endpoint": "/posts", "event_type": "data_access", "resource_identifier": "/posts/42", "occurred_at": "2026-10-04T10:00:00+05:30", "http_method": "GET", "request_id": "req-12345678", "authentication_state": "authenticated", "metadata": {"response_status": 200, "user_agent": "Misoal-Test/1"}},
        )
        self.assertEqual(event_response.status_code, 201)
        self.assertEqual(event_response.json()["service_id"], service["service_id"])
        self.assertEqual(event_response.json()["metadata"]["response_status"], 200)
        self.assertEqual(event_response.json()["event_type"], "data_access")
        self.assertEqual(event_response.json()["resource_identifier"], "/posts/42")

        from app.models import ActivityEvent
        from app.database.session import SessionLocal
        with SessionLocal() as db:
            stored = db.get(ActivityEvent, event_response.json()["event_id"])
            self.assertIsNotNone(stored)
            self.assertEqual(stored.endpoint, "/posts")
            self.assertEqual(stored.resource_identifier, "/posts/42")

        listed = self.client.get("/v1/events", headers=headers)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([item["event_id"] for item in listed.json()], [event_response.json()["event_id"]])

    def test_event_submission_rejects_invalid_bearer_and_payload(self):
        service, headers = self.register_and_authenticate()
        bad_auth = self.client.post("/v1/events", headers={"Authorization": "Bearer invalid"}, json={
            "endpoint": "/posts", "occurred_at": "2026-10-04T10:00:00+00:00", "http_method": "GET", "authentication_state": "unknown"
        })
        self.assertEqual(bad_auth.status_code, 401)

        base = {"endpoint": "/posts", "occurred_at": "2026-10-04T10:00:00+00:00", "http_method": "GET", "authentication_state": "unknown"}
        naive_timestamp = self.client.post("/v1/events", headers=headers, json={**base, "occurred_at": "2026-10-04T10:00:00"})
        self.assertEqual(naive_timestamp.status_code, 422)
        oversized_metadata = self.client.post("/v1/events", headers=headers, json={**base, "metadata": {"user_agent": "x" * 9000}})
        self.assertEqual(oversized_metadata.status_code, 422)
        sensitive_metadata = self.client.post("/v1/events", headers=headers, json={**base, "metadata": {"password": "not accepted"}})
        self.assertEqual(sensitive_metadata.status_code, 422)

    def test_services_only_list_their_own_events(self):
        first, first_headers = self.register_and_authenticate()
        second, second_headers = self.register_and_authenticate()
        payload = {"endpoint": "/private/resource", "occurred_at": "2026-10-04T10:00:00+00:00", "http_method": "GET", "authentication_state": "authenticated"}
        created = self.client.post("/v1/events", headers=first_headers, json=payload)
        self.assertEqual(created.status_code, 201)
        first_events = self.client.get("/v1/events", headers=first_headers).json()
        second_events = self.client.get("/v1/events", headers=second_headers).json()
        self.assertEqual(len(first_events), 1)
        self.assertEqual(first_events[0]["service_id"], first["service_id"])
        self.assertEqual(first_events[0]["event_id"], created.json()["event_id"])
        self.assertEqual(second_events, [])
        self.assertNotEqual(first["service_id"], second["service_id"])

    def test_detection_normal_warning_and_suspicious_results(self):
        config = {"detection": {"request_threshold": 2, "request_window_seconds": 60, "repeat_threshold": 2, "repeat_window_seconds": 300, "rapid_threshold": 100, "rapid_window_seconds": 10}}
        _, headers = self.register_and_authenticate(config)
        def send(resource):
            return self.client.post("/v1/events", headers=headers, json={
                "endpoint": resource, "resource_identifier": resource, "occurred_at": "2026-10-04T10:00:00+00:00",
                "http_method": "GET", "authentication_state": "authenticated",
            })

        first = send("/resource/a")
        self.assertEqual(first.status_code, 201)
        normal = self.client.get("/v1/detections/latest", headers=headers).json()
        self.assertEqual(normal["risk_level"], "NORMAL")
        self.assertEqual(normal["triggering_reasons"], [])

        second = send("/resource/b")
        self.assertEqual(second.status_code, 201)
        warning = self.client.get("/v1/detections/latest", headers=headers).json()
        self.assertEqual(warning["risk_level"], "WARNING")
        self.assertEqual(warning["triggering_reasons"][0]["code"], "excessive_requests")
        self.assertTrue(set(warning["event_references"]).issubset({first.json()["event_id"], second.json()["event_id"]}))

        third = send("/resource/a")
        self.assertEqual(third.status_code, 201)
        suspicious = self.client.get("/v1/detections/latest", headers=headers).json()
        self.assertEqual(suspicious["risk_level"], "SUSPICIOUS")
        self.assertEqual({reason["code"] for reason in suspicious["triggering_reasons"]}, {"excessive_requests", "repeated_resource_access"})

    def test_detection_rules_are_service_specific(self):
        strict, strict_headers = self.register_and_authenticate({"detection": {"request_threshold": 2, "rapid_threshold": 100}})
        relaxed, relaxed_headers = self.register_and_authenticate({"detection": {"request_threshold": 100, "rapid_threshold": 100}})
        payload = {"endpoint": "/separate", "occurred_at": "2026-10-04T10:00:00+00:00", "http_method": "GET", "authentication_state": "unknown"}
        for _ in range(2):
            self.assertEqual(self.client.post("/v1/events", headers=strict_headers, json=payload).status_code, 201)
            self.assertEqual(self.client.post("/v1/events", headers=relaxed_headers, json=payload).status_code, 201)
        strict_result = self.client.get("/v1/detections/latest", headers=strict_headers).json()
        relaxed_result = self.client.get("/v1/detections/latest", headers=relaxed_headers).json()
        self.assertEqual(strict_result["service_id"], strict["service_id"])
        self.assertEqual(strict_result["risk_level"], "WARNING")
        self.assertEqual(relaxed_result["service_id"], relaxed["service_id"])
        self.assertEqual(relaxed_result["risk_level"], "NORMAL")

    def test_authenticated_evaluation_is_idempotent_paginated_and_service_scoped(self):
        first, first_headers = self.register_and_authenticate()
        second, second_headers = self.register_and_authenticate()
        payload = {"endpoint": "/retry", "occurred_at": "2026-10-04T10:00:00+00:00", "http_method": "GET", "authentication_state": "unknown"}
        submitted = self.client.post("/v1/events", headers=first_headers, json=payload)
        self.assertEqual(submitted.status_code, 201)
        event_id = submitted.json()["event_id"]

        self.assertEqual(self.client.post("/v1/detections/evaluate", json={"event_id": event_id}).status_code, 401)
        self.assertEqual(self.client.post("/v1/detections/evaluate", headers={"Authorization": "Bearer invalid"}, json={"event_id": event_id}).status_code, 401)
        self.assertEqual(self.client.get("/v1/detections").status_code, 401)
        self.assertEqual(self.client.post("/v1/detections/evaluate", headers=second_headers, json={"event_id": event_id}).status_code, 404)

        first_evaluation = self.client.post("/v1/detections/evaluate", headers=first_headers, json={"event_id": event_id})
        retry_evaluation = self.client.post("/v1/detections/evaluate", headers=first_headers, json={"event_id": event_id})
        self.assertEqual(first_evaluation.status_code, 200)
        self.assertEqual(retry_evaluation.status_code, 200)
        self.assertEqual(first_evaluation.json()["id"], retry_evaluation.json()["id"])
        self.assertEqual(first_evaluation.json()["trigger_event_id"], event_id)
        self.assertIsInstance(first_evaluation.json()["triggering_reasons"], list)

        self.client.post("/v1/events", headers=first_headers, json={**payload, "endpoint": "/second"})
        first_page = self.client.get("/v1/detections?limit=1&offset=0", headers=first_headers).json()
        second_page = self.client.get("/v1/detections?limit=1&offset=1", headers=first_headers).json()
        other_page = self.client.get("/v1/detections", headers=second_headers).json()
        self.assertEqual(first_page["total"], 2)
        self.assertEqual(first_page["limit"], 1)
        self.assertEqual(first_page["offset"], 0)
        self.assertEqual(len(first_page["items"]), 1)
        self.assertEqual(len(second_page["items"]), 1)
        self.assertNotEqual(first_page["items"][0]["id"], second_page["items"][0]["id"])
        self.assertTrue(all(item["service_id"] == first["service_id"] for page in (first_page, second_page) for item in page["items"]))
        self.assertEqual(other_page["total"], 0)
        self.assertEqual(other_page["items"], [])
        self.assertNotEqual(first["service_id"], second["service_id"])

    def test_informational_ml_prediction_and_evidence_remain_separate_from_rules(self):
        from unittest.mock import patch

        _, headers = self.register_and_authenticate({"detection": {
            "request_threshold": 100,
            "repeat_threshold": 100,
            "rapid_threshold": 100,
            "ml_warning_threshold": 0.5,
            "ml_suspicious_threshold": 0.9,
        }})
        event_payload = {"endpoint": "/ml-information-only", "occurred_at": "2026-10-27T10:00:00Z", "http_method": "GET", "authentication_state": "unknown"}
        with patch("app.services.detection.get_informational_ml_assessment", return_value=(1.4, "AVAILABLE", "SUSPICIOUS", 0.5, 0.9)):
            submitted = self.client.post("/v1/events", headers=headers, json=event_payload)
        self.assertEqual(submitted.status_code, 201, submitted.text)
        result = self.client.get("/v1/detections/latest", headers=headers).json()
        self.assertEqual(result["risk_level"], "NORMAL")
        self.assertEqual(result["triggering_reasons"], [])
        self.assertEqual(result["ml_decision_score"], 1.4)
        self.assertEqual(result["ml_score_kind"], "UNCALIBRATED_DECISION_MARGIN")
        self.assertEqual(result["ml_prediction"], "SUSPICIOUS")
        self.assertEqual(result["ml_warning_threshold"], 0.5)
        self.assertEqual(result["ml_suspicious_threshold"], 0.9)
        self.assertEqual(result["ml_score_status"], "AVAILABLE")

    def test_ml_failure_falls_back_to_rule_result_without_interrupting_event_submission(self):
        from unittest.mock import patch

        _, headers = self.register_and_authenticate({"detection": {
            "request_threshold": 1, "repeat_threshold": 100, "rapid_threshold": 100,
        }})
        event_payload = {"endpoint": "/ml-failure-fallback", "occurred_at": "2026-10-27T10:00:00Z", "http_method": "GET", "authentication_state": "unknown"}
        with patch("app.services.detection.get_informational_ml_assessment", side_effect=RuntimeError("optional model failed")):
            submitted = self.client.post("/v1/events", headers=headers, json=event_payload)
        self.assertEqual(submitted.status_code, 201, submitted.text)
        result = self.client.get("/v1/detections/latest", headers=headers).json()
        self.assertEqual(result["risk_level"], "WARNING")
        self.assertEqual(result["triggering_reasons"][0]["code"], "excessive_requests")
        self.assertEqual(result["ml_score_status"], "UNAVAILABLE")
        self.assertIsNone(result["ml_prediction"])
        self.assertIsNone(result["ml_decision_score"])

    def test_registration_key_and_metadata_are_validated(self):
        denied = self.client.post("/v1/services/register", json={"service_name": "No key", "service_identifier": "no-key"})
        self.assertEqual(denied.status_code, 401)
        service, headers = self.register_and_authenticate()
        legacy_event = self.client.post("/v1/events", headers=headers, json={
            "endpoint": "/legacy-sdk", "occurred_at": "2026-10-04T10:00:00+00:00", "http_method": "GET", "authentication_state": "unknown"
        })
        self.assertEqual(legacy_event.status_code, 201)
        self.assertEqual(legacy_event.json()["event_type"], "http_request")
        self.assertEqual(legacy_event.json()["resource_identifier"], "/legacy-sdk")
        bad_event = self.client.post("/v1/events", headers=headers, json={"endpoint": "/posts?email=user@example.com", "occurred_at": "2026-10-04T10:00:00+00:00", "http_method": "GET", "authentication_state": "unknown", "metadata": {"email": "user@example.com"}})
        self.assertEqual(bad_event.status_code, 422)
        self.assertEqual(self.client.get("/v1/services/me").status_code, 401)

    def test_credentials_are_hashed_and_invalid_credential_is_rejected(self):
        service, headers = self.register_and_authenticate()
        from app.database.session import SessionLocal
        from app.models import ProtectedService
        with SessionLocal() as db:
            stored = db.get(ProtectedService, service["service_id"])
            self.assertIsNotNone(stored)
            self.assertNotEqual(stored.credential_hash, service["api_credential"])
            self.assertEqual(stored.status, "active")

        invalid = self.client.post("/v1/services/authenticate", json={"service_id": service["service_id"], "api_credential": "x" * 48})
        self.assertEqual(invalid.status_code, 401)
        valid = self.client.post("/v1/services/authenticate", json={"service_id": service["service_id"], "api_credential": service["api_credential"]})
        self.assertEqual(valid.status_code, 200)
        status_response = self.client.get("/v1/services/me", headers=headers)
        self.assertEqual(status_response.json()["service_identifier"], service["service_identifier"])

    def test_duplicate_service_identifier_is_rejected(self):
        service, headers = self.register_and_authenticate()
        duplicate = self.client.post(
            "/v1/services/register",
            headers={"X-Registration-Key": os.environ["REGISTRATION_KEY"]},
            json={"service_name": "Another service", "service_identifier": service["service_identifier"]},
        )
        self.assertEqual(duplicate.status_code, 409)

    def test_privacy_monitor_directory_requires_shared_secret_and_only_returns_active_services(self):
        service, _ = self.register_and_authenticate()
        path = f"/v1/services/directory/{service['service_identifier']}"
        self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(self.client.get(path, headers={"X-Monitor-Shared-Key": "wrong"}).status_code, 401)
        verified = self.client.get(path, headers={"X-Monitor-Shared-Key": os.environ["PRIVACY_MONITOR_SHARED_SECRET"]})
        self.assertEqual(verified.status_code, 200)
        self.assertEqual(verified.json()["service_id"], service["service_id"])
        self.assertNotIn("credential_hash", verified.json())
        missing = self.client.get("/v1/services/directory/not-registered", headers={"X-Monitor-Shared-Key": os.environ["PRIVACY_MONITOR_SHARED_SECRET"]})
        self.assertEqual(missing.status_code, 404)

    def test_monitor_delivery_failure_does_not_break_event_submission(self):
        from unittest.mock import patch
        import httpx
        config = {"detection": {"request_threshold": 1, "repeat_threshold": 100, "rapid_threshold": 100}}
        _, headers = self.register_and_authenticate(config)
        payload = {"endpoint": "/outage-test", "occurred_at": "2026-10-10T10:00:00+00:00", "http_method": "GET", "authentication_state": "unknown"}
        with patch("app.services.alert_delivery.settings.privacy_monitor_enabled", True), patch(
            "app.services.alert_delivery.settings.privacy_monitor_shared_secret", os.environ["PRIVACY_MONITOR_SHARED_SECRET"]
        ), patch("app.services.alert_delivery.httpx.post", side_effect=httpx.ConnectError("Monitor unavailable")):
            response = self.client.post("/v1/events", headers=headers, json=payload)
        self.assertEqual(response.status_code, 201)

    def test_monitor_delivery_normalizes_naive_detection_timestamp_to_utc(self):
        from datetime import datetime
        from unittest.mock import patch
        from app.models import DetectionResult, ProtectedService

        service = ProtectedService(service_identifier="misoal.timestamp.test", service_name="Misoal Test")
        result = DetectionResult(
            id=str(uuid4()),
            risk_level="WARNING",
            triggering_reasons=[{"code": "excessive_requests", "observed": 2, "threshold": 1, "window_seconds": 60}],
            evaluated_at=datetime(2026, 10, 10, 5, 0, 0),
        )
        captured = {}

        def accept_delivery(url, *, json, headers, timeout):
            captured["payload"] = json
            return type("Response", (), {"raise_for_status": lambda self: None})()

        with patch("app.services.alert_delivery.settings.privacy_monitor_enabled", True), patch(
            "app.services.alert_delivery.settings.privacy_monitor_shared_secret", os.environ["PRIVACY_MONITOR_SHARED_SECRET"]
        ), patch("app.services.alert_delivery.httpx.post", side_effect=accept_delivery):
            from app.services.alert_delivery import deliver_detection_alert
            self.assertTrue(deliver_detection_alert(service, result))

        self.assertTrue(captured["payload"]["occurred_at"].endswith("Z"))


if __name__ == "__main__":
    unittest.main()

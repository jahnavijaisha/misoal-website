"""Focused checks for Misoal's optional, fail-open Privacy Shield adapter."""
import unittest
import os
import sys
import tempfile
from pathlib import Path
import types
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", f"sqlite+pysqlite:///{(Path(tempfile.gettempdir()) / 'misoal-test-social.db').as_posix()}")
os.environ.setdefault("JWT_SECRET", "test_secret_that_is_longer_than_thirty_two_characters")

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.config import settings
from app.middleware.privacy_shield import (
    NoOpPrivacyShieldInspector, RequestInspectionContext, SdkPrivacyShieldInspector,
    create_privacy_shield_inspector,
)
from app.middleware.request_context import RequestContextMiddleware


class CaptureClient:
    def __init__(self):
        self.submissions = []

    def submit_event(self, **event):
        self.submissions.append(event)
        return {"event_id": "captured"}

    def close(self):
        return None


class PrivacyShieldIntegrationTests(unittest.TestCase):
    def test_integration_is_optional_and_only_constructs_sdk_with_complete_configuration(self):
        with patch.object(settings, "privacy_shield_enabled", False):
            self.assertIsInstance(create_privacy_shield_inspector(), NoOpPrivacyShieldInspector)

        with patch.object(settings, "privacy_shield_enabled", True), \
             patch.object(settings, "privacy_shield_url", ""), \
             patch.object(settings, "privacy_shield_service_id", ""), \
             patch.object(settings, "privacy_shield_api_credential", ""):
            self.assertIsInstance(create_privacy_shield_inspector(), NoOpPrivacyShieldInspector)

        created = []

        class FakeSdkClient(CaptureClient):
            def __init__(self, *arguments):
                super().__init__()
                created.append(arguments)

        with patch.object(settings, "privacy_shield_enabled", True), \
             patch.object(settings, "privacy_shield_url", "https://shield.example"), \
             patch.object(settings, "privacy_shield_service_id", "service-id"), \
             patch.object(settings, "privacy_shield_api_credential", "secret-from-env"), \
             patch.dict(sys.modules, {"privacy_shield_sdk": types.SimpleNamespace(PrivacyShieldClient=FakeSdkClient)}):
            inspector = create_privacy_shield_inspector()
        self.assertIsInstance(inspector, SdkPrivacyShieldInspector)
        self.assertEqual(created, [("https://shield.example", "service-id", "secret-from-env")])

    def test_misoal_middleware_sends_route_template_and_minimal_request_metadata(self):
        client = CaptureClient()
        app = FastAPI()
        app.add_middleware(RequestContextMiddleware, inspector=SdkPrivacyShieldInspector(client))

        @app.get("/profile/{profile_id}")
        def profile(profile_id: int, request: Request):
            request.state.authentication_state = "authenticated"
            return {"profile_id": profile_id}

        with TestClient(app) as test_client:
            response = test_client.get("/profile/42", headers={"X-Request-ID": "integration-request-1", "User-Agent": "Misoal-Test"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(client.submissions), 1)
        event = client.submissions[0]
        self.assertEqual(event["endpoint"], "/profile/{profile_id}")
        self.assertEqual(event["method"], "GET")
        self.assertEqual(event["authentication_state"], "authenticated")
        self.assertEqual(event["request_id"], "integration-request-1")
        self.assertEqual(event["user_agent"], "Misoal-Test")
        self.assertEqual(event["metadata"]["response_status"], 200)
        self.assertNotIn("42", event["endpoint"])
        self.assertFalse({"body", "cookie", "authorization", "client_ip", "query"} & set(event))

    def test_shield_failure_does_not_change_host_response(self):
        class FailingInspector:
            async def inspect(self, context: RequestInspectionContext) -> None:
                raise TimeoutError("Shield unavailable")

        app = FastAPI()
        app.add_middleware(RequestContextMiddleware, inspector=FailingInspector())

        @app.get("/health")
        def health():
            return {"status": "ok"}

        with TestClient(app) as test_client:
            response = test_client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})


if __name__ == "__main__":
    unittest.main()

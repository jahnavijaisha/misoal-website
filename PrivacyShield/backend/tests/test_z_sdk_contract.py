"""Contract test that exercises the packaged SDK's documented REST calls."""
import sys
import unittest
import os
import json
import tempfile
from uuid import uuid4
from pathlib import Path

os.environ.setdefault("DATABASE_URL", f"sqlite+pysqlite:///{(Path(tempfile.gettempdir()) / 'privacy-shield-test.db').as_posix()}")
os.environ.setdefault("JWT_SECRET", "test_jwt_secret_that_is_at_least_thirty_two_chars")
os.environ.setdefault("REGISTRATION_KEY", "test_registration_key_that_is_at_least_32_chars")
os.environ.setdefault("PRIVACY_MONITOR_SHARED_SECRET", "test_shared_shield_monitor_secret_over_32_chars")

import httpx
from fastapi.testclient import TestClient

SDK_ROOT = Path(__file__).resolve().parents[2] / "sdk"
sys.path.insert(0, str(SDK_ROOT))

from app.schemas.events import ActivityEventCreate
from app.main import app
from app.database.session import engine
from privacy_shield_sdk import PrivacyShieldClient


class ShieldTestClientTransport(httpx.BaseTransport):
    """Bridge the SDK's real HTTP client to the Privacy Shield ASGI test app."""

    def __init__(self, test_client: TestClient):
        self.test_client = test_client
        self.event_payload = None

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        path = request.url.raw_path.decode("ascii")
        if path == "/v1/events":
            content = request.read()
            self.event_payload = json.loads(content)
            ActivityEventCreate.model_validate(self.event_payload)
        else:
            content = request.read()
        response = self.test_client.request(
            request.method, path, headers=dict(request.headers), content=content
        )
        return httpx.Response(
            response.status_code, headers=response.headers, content=response.content, request=request
        )


class PrivacyShieldSdkContractTests(unittest.TestCase):
    def test_sdk_authenticates_and_submits_a_valid_minimal_event_to_shield_api(self):
        with TestClient(app) as shield_api:
            registered = shield_api.post(
                "/v1/services/register",
                headers={"X-Registration-Key": os.environ["REGISTRATION_KEY"]},
                json={
                    "service_name": "SDK Contract Test",
                    "service_identifier": f"sdk.test.{uuid4().hex[:12]}",
                    "configuration": {"event_ingestion": True},
                },
            )
            self.assertEqual(registered.status_code, 201, registered.text)
            data = registered.json()
            transport = ShieldTestClientTransport(shield_api)
            sdk = PrivacyShieldClient(
                "http://privacy-shield.test", data["service_id"], data["api_credential"],
                transport=transport,
            )
            try:
                result = sdk.submit_event(
                    endpoint="/posts/{post_id}", method="GET", authentication_state="unknown",
                    request_id="sdk-test-request", user_agent="Misoal-Test/1",
                )
                self.assertTrue(result["event_id"])
                listed = shield_api.get(
                    "/v1/events", headers={"Authorization": f"Bearer {sdk._access_token}"}
                )
                self.assertEqual(listed.status_code, 200, listed.text)
                self.assertEqual(len(listed.json()), 1)
            finally:
                sdk.close()
        parsed = ActivityEventCreate.model_validate(transport.event_payload)
        self.assertEqual(parsed.endpoint, "/posts/{post_id}")
        self.assertEqual(parsed.authentication_state, "unknown")
        self.assertEqual(parsed.request_id, "sdk-test-request")
        self.assertEqual(parsed.metadata["user_agent"], "Misoal-Test/1")
        self.assertNotIn("authorization", listed.text.lower())
        engine.dispose()


if __name__ == "__main__":
    unittest.main()

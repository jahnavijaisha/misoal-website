"""Cross-service test of detection, consented alerts, review, and signed adapter results.

Both backends run as separate local API processes. The protection adapter is the
repository's test-only mock; it verifies the instruction but never blocks traffic.
"""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from uuid import uuid4

import httpx

from mock_protection_adapter import MockProtectionAdapter


ROOT = Path(__file__).resolve().parents[3]
MONITOR_BACKEND = ROOT / "PrivacyMonitor" / "backend"
SHIELD_BACKEND = ROOT / "PrivacyShield" / "backend"
TEST_DEPS = MONITOR_BACKEND / ".test-deps"
GLOBAL_SITE_PACKAGES = Path(sys.base_prefix) / "Lib" / "site-packages"


def _free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def _start_api(backend: Path, port: int, env: dict[str, str]) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "error"],
        cwd=backend,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _wait_for_api(process: subprocess.Popen, url: str) -> None:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"API exited before becoming ready (exit code {process.returncode})")
        try:
            if httpx.get(url + "/health", timeout=0.5).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    raise RuntimeError("API did not become ready within 20 seconds")


def _stop_api(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


class FullWorkflowIntegrationTests(unittest.TestCase):
    def test_event_to_alert_review_and_verified_adapter_result(self):
        monitor_port, shield_port = _free_port(), _free_port()
        monitor_url = f"http://127.0.0.1:{monitor_port}"
        shield_url = f"http://127.0.0.1:{shield_port}"
        shared_secret = "integration_shared_secret_0123456789abcdef"
        registration_key = "integration_registration_key_0123456789abcdef"
        instruction_secret = "integration_instruction_secret_0123456789abcdef"
        jwt_secret = "integration_jwt_secret_0123456789abcdef"
        processes: list[subprocess.Popen] = []

        with tempfile.TemporaryDirectory(prefix="misoal-workflow-", ignore_cleanup_errors=True) as directory:
            work = Path(directory)
            monitor_env = os.environ.copy()
            monitor_env.update({
                "PYTHONPATH": os.pathsep.join(map(str, [path for path in [TEST_DEPS, GLOBAL_SITE_PACKAGES, MONITOR_BACKEND] if path.exists()])),
                "DATABASE_URL": f"sqlite+pysqlite:///{(work / 'monitor.db').as_posix()}",
                "JWT_SECRET": jwt_secret,
                "PRIVACY_SHIELD_URL": shield_url,
                "PRIVACY_SHIELD_SHARED_SECRET": shared_secret,
                "INSTRUCTION_SIGNING_SECRET": instruction_secret,
                "LOG_LEVEL": "ERROR",
            })
            shield_env = os.environ.copy()
            shield_env.update({
                "PYTHONPATH": os.pathsep.join(map(str, [TEST_DEPS, SHIELD_BACKEND])),
                "DATABASE_URL": f"sqlite+pysqlite:///{(work / 'shield.db').as_posix()}",
                "JWT_SECRET": jwt_secret,
                "REGISTRATION_KEY": registration_key,
                "PRIVACY_MONITOR_ENABLED": "true",
                "PRIVACY_MONITOR_URL": monitor_url,
                "PRIVACY_MONITOR_SHARED_SECRET": shared_secret,
                "LOG_LEVEL": "ERROR",
            })
            try:
                monitor_process = _start_api(MONITOR_BACKEND, monitor_port, monitor_env)
                processes.append(monitor_process)
                _wait_for_api(monitor_process, monitor_url)
                shield_process = _start_api(SHIELD_BACKEND, shield_port, shield_env)
                processes.append(shield_process)
                _wait_for_api(shield_process, shield_url)

                with httpx.Client(base_url=monitor_url, timeout=5) as monitor, httpx.Client(base_url=shield_url, timeout=5) as shield:
                    service_id, service_headers = self._register_service(shield, registration_key, "workflow.alpha")
                    other_service_id, other_service_headers = self._register_service(shield, registration_key, "workflow.bravo")
                    user_a, headers_a = self._register_user(monitor, "owner")
                    _, headers_b = self._register_user(monitor, "unconnected")
                    connection = monitor.post("/v1/connections", headers=headers_a, json={
                        "service_identifier": "workflow.alpha", "consent": True, "consent_version": "12B-test",
                    })
                    self.assertEqual(connection.status_code, 201, connection.text)
                    self.assertEqual(connection.json()["service_id"], service_id)
                    self.assertEqual(monitor.get("/v1/connections", headers=headers_b).json(), [])

                    previous_alert_ids = self._alert_ids(monitor, headers_a)
                    ignored_event = self._submit_detected_event(shield, service_headers, "/ignored")
                    ignored_alert = self._wait_for_alert(monitor, headers_a, previous_alert_ids, ignored_event["event_id"])
                    self.assertEqual(ignored_alert["risk_level"], "WARNING")
                    self.assertEqual(monitor.get("/v1/alerts", headers=headers_b).json()["items"], [])
                    self.assertEqual(monitor.get(f"/v1/alerts/{ignored_alert['id']}", headers=headers_b).status_code, 404)
                    ignored = monitor.post(f"/v1/alerts/{ignored_alert['id']}/ignore", headers=headers_a)
                    self.assertEqual(ignored.status_code, 200, ignored.text)
                    self.assertTrue(ignored.json()["is_ignored"])
                    self.assertEqual(monitor.get("/v1/alerts", headers=headers_a).json()["total"], 0)
                    self.assertEqual(monitor.get("/v1/alerts?include_ignored=true", headers=headers_a).json()["total"], 1)

                    previous_alert_ids = self._alert_ids(monitor, headers_a)
                    event = self._submit_detected_event(shield, service_headers, "/review-request")
                    alert = self._wait_for_alert(monitor, headers_a, previous_alert_ids, event["event_id"])
                    self.assertIn(alert["risk_level"], {"WARNING", "SUSPICIOUS"})
                    self.assertIn("high request volume", alert["explanation"])
                    request_response = monitor.post("/v1/block-requests", headers=headers_a, json={
                        "alert_id": alert["id"], "reason": "Please review this detected activity.",
                    })
                    self.assertEqual(request_response.status_code, 201, request_response.text)
                    request = request_response.json()
                    self.assertEqual(request["status"], "PENDING_REVIEW")
                    self.assertEqual(request["integration_status"], "NOT_INTEGRATED")
                    self.assertEqual(monitor.post("/v1/block-requests", headers=headers_b, json={"alert_id": alert["id"], "reason": "Cross-user"}).status_code, 404)
                    self.assertEqual(monitor.get(f"/v1/block-requests/{request['id']}", headers=headers_b).status_code, 404)

                    # Ordinary users cannot inspect or operate developer controls.
                    self.assertEqual(monitor.get("/v1/developer/block-requests", headers=headers_a).status_code, 401)
                    self.assertEqual(monitor.post(f"/v1/developer/block-requests/{request['id']}/decision", headers=headers_a, json={
                        "decision": "APPROVED", "reason": "User cannot approve.",
                    }).status_code, 401)
                    self.assertEqual(monitor.get("/v1/integration/instructions", headers=headers_a).status_code, 401)

                    developer_a = self._developer_token(shield, monitor, service_headers)
                    developer_b = self._developer_token(shield, monitor, other_service_headers)
                    self.assertEqual(monitor.get("/v1/developer/block-requests", headers=developer_a).json()["total"], 1)
                    self.assertEqual(monitor.get("/v1/developer/block-requests", headers=developer_b).json()["total"], 0)
                    self.assertEqual(monitor.post(f"/v1/developer/block-requests/{request['id']}/decision", headers=developer_b, json={
                        "decision": "APPROVED", "reason": "Other service cannot decide.",
                    }).status_code, 404)
                    self.assertEqual(monitor.get("/v1/developer/integration-status", headers=developer_a).json()["status"], "NOT_INTEGRATED")

                    approved = monitor.post(f"/v1/developer/block-requests/{request['id']}/decision", headers=developer_a, json={
                        "decision": "APPROVED", "reason": "Reviewed by the registered service developer.",
                    })
                    self.assertEqual(approved.status_code, 200, approved.text)
                    self.assertEqual(approved.json()["status"], "APPROVED")
                    self.assertEqual(approved.json()["integration_status"], "NOT_INTEGRATED")
                    current_status = monitor.get(f"/v1/block-requests/{request['id']}", headers=headers_a).json()
                    self.assertEqual(current_status["status"], "APPROVED")
                    self.assertEqual(current_status["integration_status"], "NOT_INTEGRATED")
                    self.assertIsNone(monitor.get(f"/v1/alerts/{alert['id']}", headers=headers_a).json()["enforcement_status"])
                    instruction_response = monitor.get(f"/v1/developer/block-requests/{request['id']}/instruction", headers=developer_a)
                    self.assertEqual(instruction_response.status_code, 200, instruction_response.text)
                    instruction = instruction_response.json()
                    self.assertEqual(instruction["integration_status"], "NOT_INTEGRATED")
                    self.assertEqual(monitor.get(f"/v1/developer/block-requests/{request['id']}/instruction", headers=developer_b).status_code, 404)
                    self.assertEqual(monitor.get(f"/v1/developer/block-requests/{request['id']}/instruction", headers=headers_a).status_code, 401)
                    self.assertEqual(monitor.post(
                        f"/v1/integration/instructions/{instruction['instruction_id']}/outcomes",
                        headers=headers_a,
                        json={"outcome_id": str(uuid4()), "status": "COMPLETED", "detail": "User cannot report enforcement.", "signature": "x" * 96},
                    ).status_code, 401)

                    # A second request follows the rejection path and never receives an instruction.
                    previous_alert_ids = self._alert_ids(monitor, headers_a)
                    reject_event = self._submit_detected_event(shield, service_headers, "/reject-request")
                    reject_alert = self._wait_for_alert(monitor, headers_a, previous_alert_ids, reject_event["event_id"])
                    reject_request = monitor.post("/v1/block-requests", headers=headers_a, json={
                        "alert_id": reject_alert["id"], "reason": "Please review this separate event.",
                    }).json()
                    rejected = monitor.post(f"/v1/developer/block-requests/{reject_request['id']}/decision", headers=developer_a, json={
                        "decision": "REJECTED", "reason": "The reviewed evidence is insufficient.",
                    })
                    self.assertEqual(rejected.status_code, 200, rejected.text)
                    self.assertEqual(rejected.json()["status"], "REJECTED")
                    self.assertEqual(rejected.json()["integration_status"], "NOT_INTEGRATED")
                    self.assertEqual(monitor.get(f"/v1/developer/block-requests/{reject_request['id']}/instruction", headers=developer_a).status_code, 404)
                    self.assertEqual(monitor.get(f"/v1/block-requests/{reject_request['id']}", headers=headers_a).json()["status"], "REJECTED")

                    private_key_a, public_key_a = MockProtectionAdapter.generate_key_pair()
                    credentials_a = monitor.post("/v1/developer/integration-credential", headers=developer_a, json={"outcome_public_key": public_key_a})
                    self.assertEqual(credentials_a.status_code, 200, credentials_a.text)
                    private_key_b, public_key_b = MockProtectionAdapter.generate_key_pair()
                    credentials_b = monitor.post("/v1/developer/integration-credential", headers=developer_b, json={"outcome_public_key": public_key_b})
                    self.assertEqual(credentials_b.status_code, 200, credentials_b.text)
                    adapter_a = MockProtectionAdapter(monitor, credentials_a.json()["credential"], service_id, instruction_secret, private_key_a)
                    adapter_b = MockProtectionAdapter(monitor, credentials_b.json()["credential"], other_service_id, instruction_secret, private_key_b)

                    fetched = adapter_a.fetch_instructions()
                    self.assertEqual(fetched.status_code, 200, fetched.text)
                    approved_instruction = next(item for item in fetched.json()["items"] if item["block_request_id"] == request["id"])
                    self.assertEqual(adapter_b.fetch_instructions().json()["items"], [])
                    self.assertEqual(adapter_b.report(approved_instruction["instruction_id"], outcome_id=str(uuid4()), status="FAILED", detail="Cross-service report rejected.").status_code, 404)
                    self.assertEqual(adapter_a.report_with_invalid_signature(approved_instruction["instruction_id"], outcome_id=str(uuid4()), status="FAILED", detail="Forged result.").status_code, 401)

                    failure_detail = "Test adapter verified the signed instruction; host enforcement is unavailable and no block occurred."
                    failed_outcome = adapter_a.report(
                        approved_instruction["instruction_id"], outcome_id=str(uuid4()),
                        status="FAILED", detail=failure_detail,
                    )
                    self.assertEqual(failed_outcome.status_code, 200, failed_outcome.text)
                    self.assertEqual(failed_outcome.json()["status"], "FAILED")
                    self.assertEqual(monitor.get(f"/v1/block-requests/{request['id']}", headers=headers_a).json()["integration_status"], "FAILED")
                    updated_alert = monitor.get(f"/v1/alerts/{alert['id']}", headers=headers_a).json()
                    self.assertEqual(updated_alert["enforcement_status"], "FAILED")
                    self.assertEqual(updated_alert["enforcement_detail"], failure_detail)
                    self.assertEqual(monitor.get("/v1/developer/integration-status", headers=developer_a).json()["status"], "CONNECTED")
            finally:
                for process in reversed(processes):
                    _stop_api(process)

    @staticmethod
    def _register_service(shield: httpx.Client, registration_key: str, identifier: str):
        response = shield.post("/v1/services/register", headers={"X-Registration-Key": registration_key}, json={
            "service_name": identifier,
            "service_identifier": identifier,
            "configuration": {"event_ingestion": True, "detection": {
                "request_threshold": 1, "request_window_seconds": 60,
                "repeat_threshold": 100, "rapid_threshold": 100,
            }},
        })
        if response.status_code != 201:
            raise AssertionError(f"Shield service registration failed: {response.status_code} {response.text}")
        data = response.json()
        authenticated = shield.post("/v1/services/authenticate", json={
            "service_id": data["service_id"], "api_credential": data["api_credential"],
        })
        if authenticated.status_code != 200:
            raise AssertionError(f"Shield service authentication failed: {authenticated.status_code} {authenticated.text}")
        return data["service_id"], {"Authorization": f"Bearer {authenticated.json()['access_token']}"}

    @staticmethod
    def _register_user(monitor: httpx.Client, suffix: str):
        response = monitor.post("/v1/auth/register", json={
            "email": f"{suffix}-{uuid4().hex}@example.com",
            "password": "correct horse battery staple",
        })
        if response.status_code != 201:
            raise AssertionError(f"Monitor user registration failed: {response.status_code} {response.text}")
        return response.json()["user"], {"Authorization": f"Bearer {response.json()['access_token']}"}

    @staticmethod
    def _submit_detected_event(shield: httpx.Client, headers: dict[str, str], endpoint: str) -> dict:
        response = shield.post("/v1/events", headers=headers, json={
            "endpoint": endpoint,
            "occurred_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "http_method": "GET",
            "authentication_state": "unauthenticated",
            "request_id": f"workflow-{uuid4().hex[:16]}",
            "metadata": {"client_type": "integration-test"},
        })
        if response.status_code != 201:
            raise AssertionError(f"Shield event submission failed: {response.status_code} {response.text}")
        result = shield.get("/v1/detections/latest", headers=headers)
        if result.status_code != 200 or result.json()["risk_level"] not in {"WARNING", "SUSPICIOUS"} or not result.json()["triggering_reasons"]:
            raise AssertionError(f"Expected a rule-based detection, got {result.status_code} {result.text}")
        return {"event_id": response.json()["event_id"], "detection": result.json()}

    @staticmethod
    def _alert_ids(monitor: httpx.Client, headers: dict[str, str]) -> set[str]:
        response = monitor.get("/v1/alerts?include_ignored=true", headers=headers)
        if response.status_code != 200:
            raise AssertionError(f"Monitor alert listing failed: {response.status_code} {response.text}")
        return {item["id"] for item in response.json()["items"]}

    @staticmethod
    def _wait_for_alert(monitor: httpx.Client, headers: dict[str, str], previous_ids: set[str], event_id: str) -> dict:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            response = monitor.get("/v1/alerts?include_ignored=true", headers=headers)
            if response.status_code == 200:
                for alert in response.json()["items"]:
                    if alert["id"] not in previous_ids and alert["service_identifier"] == "workflow.alpha":
                        return alert
            time.sleep(0.05)
        raise AssertionError(f"No delivered alert appeared for Shield event {event_id}")

    @staticmethod
    def _developer_token(shield: httpx.Client, monitor: httpx.Client, service_headers: dict[str, str]):
        identity = shield.get("/v1/services/me", headers=service_headers)
        if identity.status_code != 200:
            raise AssertionError(f"Shield service status failed: {identity.status_code} {identity.text}")
        exchanged = monitor.post("/v1/developer/authenticate", headers=service_headers)
        if exchanged.status_code != 200:
            raise AssertionError(f"Developer token exchange failed: {exchanged.status_code} {exchanged.text}")
        return {"Authorization": f"Bearer {exchanged.json()['access_token']}"}


if __name__ == "__main__":
    unittest.main()

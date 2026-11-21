"""Test-only adapter contract client. It verifies signatures and reports fixtures; it never blocks."""

import hashlib
import hmac
import json
import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


class MockProtectionAdapter:
    def __init__(self, client, credential: str, service_id: str, signing_secret: str, outcome_private_key: Ed25519PrivateKey):
        self.client = client
        self.credential = credential
        self.service_id = service_id
        self.signing_secret = signing_secret
        self.outcome_private_key = outcome_private_key
        self.headers = {"Authorization": f"Bearer {credential}"}

    @staticmethod
    def generate_key_pair():
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("ascii")
        return private_key, public_key

    def fetch_instructions(self):
        response = self.client.get("/v1/integration/instructions", headers=self.headers)
        if response.status_code != 200:
            return response
        for item in response.json()["items"]:
            if item["instruction"].get("service_id") != self.service_id:
                raise AssertionError("Instruction was not scoped to this test service")
            canonical = json.dumps(item["instruction"], sort_keys=True, separators=(",", ":")).encode("utf-8")
            expected = hmac.new(self.signing_secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(item["signature"], expected):
                raise AssertionError("Instruction signature did not verify")
        return response

    def report(self, instruction_id: str, *, outcome_id: str, status: str, detail: str):
        signed_payload = {
            "instruction_id": instruction_id,
            "service_id": self.service_id,
            "outcome_id": outcome_id,
            "status": status,
            "detail": detail,
        }
        canonical = json.dumps(signed_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        signature = base64.b64encode(self.outcome_private_key.sign(canonical)).decode("ascii")
        return self.client.post(
            f"/v1/integration/instructions/{instruction_id}/outcomes",
            headers=self.headers,
            json={"outcome_id": outcome_id, "status": status, "detail": detail, "signature": signature},
        )

    def report_with_invalid_signature(self, instruction_id: str, *, outcome_id: str, status: str, detail: str):
        return self.client.post(
            f"/v1/integration/instructions/{instruction_id}/outcomes",
            headers=self.headers,
            json={"outcome_id": outcome_id, "status": status, "detail": detail, "signature": base64.b64encode(b"x" * 64).decode("ascii")},
        )

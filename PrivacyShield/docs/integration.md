# Integrating an application with Privacy Shield

Privacy Shield is an independent service. Participating applications use HTTPS and the SDK or the REST API. Credentials belong in the application's secret manager, never in source control or browser code.

## 1. Configure and start the service

Use PostgreSQL and provide these values to the Privacy Shield backend:

- `DATABASE_URL`
- `JWT_SECRET`: unique random secret of at least 32 characters
- `REGISTRATION_KEY`: separate unique random secret of at least 32 characters
- `ACCESS_TOKEN_MINUTES` (short-lived service tokens; default 15)

Run from `PrivacyShield/backend`:

```powershell
Copy-Item .env.example .env
# Edit .env with real values, then:
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8100
```

Deploy behind HTTPS before connecting any non-local application. The registration key is an operator credential and should only be used by a trusted provisioning process.

## 2. Register a participating service

Registration is restricted by the operator's `REGISTRATION_KEY`. Supply a unique, stable `service_identifier` (lowercase letters, digits, dots, underscores, or hyphens); the value is normalized to lowercase. The response contains a generated `service_id` and `api_credential`. The credential is returned once; store it securely. Privacy Shield stores only an Argon2 hash.

```http
POST /v1/services/register
X-Registration-Key: <operator registration key>
Content-Type: application/json

{"service_name":"Misoal","service_identifier":"misoal.production","configuration":{"event_ingestion":true}}
```

Configuration is service-owned JSON and must not contain user data or secrets. Keep it small. Do not expose the registration key to Misoal's web frontend.

## 3. Authenticate and check integration status

Exchange the service ID and API credential for a short-lived bearer token:

```http
POST /v1/services/authenticate
Content-Type: application/json

{"service_id":"<service id>","api_credential":"<service API credential>"}
```

Use the token with `GET /v1/services/me` to confirm the service is active and read its current configuration. Refresh it by authenticating again after expiry.

## 4. Detection results

Each accepted activity event is evaluated by the rule-based detection service. Defaults can be set with the `DETECTION_*` environment variables in `PrivacyShield/backend/.env.example`; a participating service can override them in its registration `configuration.detection` object using `request_threshold`, `request_window_seconds`, `repeat_threshold`, `repeat_window_seconds`, `rapid_threshold`, and `rapid_window_seconds`. Windows are bounded to 24 hours and thresholds to 100,000. `GET /v1/detections/latest` returns that service's latest `NORMAL`, `WARNING`, or `SUSPICIOUS` result, including reason codes and bounded event references. Results are informational only; they do not block requests.

## 5. Submit an activity event

Send only request metadata the application needs to share. Event payloads deliberately reject query strings and restrict metadata keys to `user_agent`, `content_type`, `response_status`, `duration_ms`, and `client_type`. Never send request bodies, cookies, authorization headers, email addresses, IP addresses, passwords, or tokens.

```http
POST /v1/events
Authorization: Bearer <short-lived service token>
Content-Type: application/json

{
  "endpoint":"/posts",
  "event_type":"http_request",
  "resource_identifier":"/posts",
  "occurred_at":"2026-10-04T10:00:00+05:30",
  "http_method":"GET",
  "request_id":"<application request ID>",
  "authentication_state":"authenticated",
  "metadata":{"response_status":200,"client_type":"web"}
}
```

`event_type` may be `http_request`, `authentication`, `data_access`, or `other`. `resource_identifier` must be a path without query strings or fragments; it defaults to `endpoint` for older SDK clients. The optional metadata object is capped at 8 KiB and accepts only the documented, non-sensitive fields. `GET /v1/events` returns at most 100 events belonging to the authenticated service; service identity is derived from its bearer token, never from request input. Event ingestion stores an initial detection evaluation. An authorized service can retry it idempotently with `POST /v1/detections/evaluate` and `{"event_id":"<its event ID>"}`. `GET /v1/detections?limit=50&offset=0` returns a paginated result envelope (`items`, `total`, `limit`, `offset`); only results owned by the authenticated service are included. Each result includes `NORMAL`, `WARNING`, or `SUSPICIOUS` and reason codes with observed counts, configured thresholds, and windows.

## Python SDK / FastAPI integration

Install the SDK from the local `PrivacyShield/sdk` directory during development. For Misoal, run `pip install -e ../PrivacyShield/sdk` from the repository's `backend` directory. At runtime, load credentials from environment variables or a secret manager.

```python
import os
from privacy_shield_sdk import PrivacyShieldClient, PrivacyShieldMiddleware

shield = PrivacyShieldClient(
    os.environ["PRIVACY_SHIELD_URL"],
    os.environ["PRIVACY_SHIELD_SERVICE_ID"],
    os.environ["PRIVACY_SHIELD_API_CREDENTIAL"],
)

# Only add/enable when the operator has opted in. Submission is fail-open:
# a Shield outage does not fail the host application's response.
app.add_middleware(
    PrivacyShieldMiddleware,
    client=shield,
    enabled=os.getenv("PRIVACY_SHIELD_ENABLED", "false").lower() == "true",
)
```

The middleware observes the completed route template (for example `/posts/{post_id}`), method, request ID, bounded user-agent, and authentication state, then submits the event. It never reads the body, query string, cookies, or authorization token. A future Shield analysis provider can be added inside this independent service without adding calls to each participating application's social routes.

## Optional Misoal integration

Misoal remains independent of Privacy Shield and telemetry is disabled by default. To opt in, first register Misoal with Privacy Shield using the protected registration endpoint above. Keep the returned service ID and API credential in `backend/.env`, then install the local SDK and set:

```powershell
cd backend
pip install -e ../PrivacyShield/sdk
# In backend/.env:
# PRIVACY_SHIELD_ENABLED=true
# PRIVACY_SHIELD_URL=http://127.0.0.1:8100
# PRIVACY_SHIELD_SERVICE_ID=<registered service ID>
# PRIVACY_SHIELD_API_CREDENTIAL=<registered service credential>
```

Restart Misoal after changing environment settings. Its request-context middleware sends only the matched route template, method, request ID, timestamp, authentication state, bounded user-agent, response status and duration. It never sends request bodies, cookies, authorization values, query strings, or client IPs. Telemetry runs after the Misoal response is produced, and SDK/network failures are logged while leaving that response intact. If the optional SDK or credentials are missing, the integration stays inactive and Misoal continues normally. Set `PRIVACY_SHIELD_ENABLED=false` to disable it.

To deliver alerts, separately configure Privacy Shield's optional Monitor sender and the matching Monitor verifier secret as described in [PrivacyMonitor/README.md](../../PrivacyMonitor/README.md). Users connect only registered services in Monitor. Review requests reach the registered website developer's authenticated API; only that developer can approve or reject. The telemetry SDK installed here only submits events. It is not the future protection SDK: no installed component retrieves enforcement instructions or blocks requests, and Misoal remains usable without either integration.

## Local verification

From `PrivacyShield/backend`, install `requirements-dev.txt`, set the backend directory as `PYTHONPATH`, and run `python -m unittest discover -s tests -v`. This includes the SDK-to-API contract test. To check Misoal independently, run the same command from `backend` with its directory as `PYTHONPATH`; no Privacy Shield server is needed. The repository's end-to-end event → detection → alert → review → signed mock result scenario runs from `PrivacyMonitor/backend` with `python -m unittest discover -s tests -p test_full_workflow_integration.py -v`.

## REST endpoints

| Endpoint | Authentication | Purpose |
| --- | --- | --- |
| `GET /health` | None | Liveness check. |
| `POST /v1/services/register` | Registration key | Register a service; returns its generated credential once. |
| `POST /v1/services/authenticate` | Service ID + API credential | Obtain a short-lived bearer token. |
| `GET /v1/services/me` | Service bearer token | Integration status and configuration. |
| `POST /v1/events` | Service bearer token | Store one activity event. |
| `GET /v1/events` | Service bearer token | List only the authenticated service's events (up to 100). |
| `GET /v1/detections/latest` | Service bearer token | Read the authenticated service's latest stored detection result. |
| `POST /v1/detections/evaluate` | Service bearer token | Submit `{"event_id":"..."}` to evaluate one of the authenticated service's event IDs; retries return the same result. |
| `GET /v1/detections?limit=50&offset=0` | Service bearer token | Paginated detection results belonging only to the authenticated service. |

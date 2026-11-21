# Project State

## Completed

- Misoal social platform remains in place; Privacy Shield is a separate optional service.
- Privacy Shield Chunk 6A: protected-service registration, hashed service credentials, authentication, and integration status.
- Privacy Shield Chunk 6B: authenticated activity-event submission and service-scoped event listing.
- Privacy Shield Chunk 7A: configurable, bounded rule-based detection for request volume, repeated resources, and rapid activity. Results are stored as NORMAL, WARNING, or SUSPICIOUS; no enforcement is performed.
- Privacy Shield Chunk 7B: authenticated evaluation retries and paginated, service-scoped detection result retrieval. Re-evaluating the same event returns its existing result.
- Privacy Shield Chunk 7B verification: authenticated `POST /v1/detections/evaluate` and paginated `GET /v1/detections` are covered by tests for invalid authentication, duplicate evaluation, event ownership, and pagination.
- Misoal remains independent of Privacy Shield and usable while it is unavailable when integration is disabled.
- Audit fixes: Misoal browser authentication now uses an HttpOnly, SameSite=Strict cookie, with the Secure flag enabled by default outside development; cross-origin cookie mutations are rejected and tokens are no longer returned in auth JSON. Privacy Monitor now revokes its bearer token on server-side logout. Public Misoal feed/profile/comment/follower/following lists are bounded and paginated with UI load-more controls. Removed the Google Fonts network dependency and corrected the root README's stale Monitor UI description.
- Privacy Monitor Chunk 8A: separate user registration/login/current-user API, securely hashed passwords, consent-verified connected services, and per-user connection isolation.
- Privacy Monitor Chunk 8B: signed server-to-server delivery from Privacy Shield, timestamp/nonce replay protection, idempotent security-event and alert persistence, readable alerts, per-user access isolation, and read-state updates. Delivery is optional and fail-open for Privacy Shield.
- Privacy Monitor Chunk 8C: authenticated alert-ignore action and user-scoped block-review request creation/list/detail APIs. Requests are unique per user-alert, require an active consented connection, start at `PENDING_REVIEW`, and cannot be approved, rejected, or executed by users. Ignore-column upgrade is idempotent for existing databases.
- Privacy Monitor Chunk 9A: created a separate React/Vite UI for account registration/login, connected service management, alert review/read/ignore, review-request submission and status tracking. The UI has loading, empty and error states, uses tab-scoped session storage for its bearer token, and contains no approval/rejection or direct enforcement controls. Added exact-origin backend CORS configuration for the UI.
- Privacy Monitor Chunk 9B: verified the authentication, service connection, alert, ignore, block-review-request, and status endpoints against the UI's API client. Existing backend tests confirm per-user data isolation and that ordinary users have no request approval/status mutation endpoints. Fixed UI copy that implied a review request was delivered to a website; requests are stored in Monitor only because developer notification is not implemented.
- Privacy Monitor Chunk 10A: added separate `/v1/developer` authentication and service-scoped block-request review APIs. Developers exchange an active Privacy Shield service token for a short-lived Monitor developer token; service status and service-ID ownership are rechecked on each operation. Developers can list their service's requests and approve/reject pending requests with a recorded service ID, timestamp, and reason. Approval creates an HMAC-signed instruction; its execution status is `NOT_INTEGRATED`. No request execution/blocking endpoint or user-facing developer controls were added.
- Privacy Monitor Chunk 10B: documented an authenticated host-adapter contract. Developers provision/rotate a per-service adapter credential and register its Ed25519 public key. The adapter can poll only its service's approved, HMAC-authenticated instructions and submit signed `COMPLETED`/`FAILED` receipts. Monitor verifies registered service ownership, instruction signature, decision state, Ed25519 result signature, idempotency key and replay consistency. Verified outcomes are audited and reflected on the existing user alert and request status; Monitor reports `PENDING`, `UNAVAILABLE`, or `NOT_INTEGRATED` when appropriate. Monitor UI distinguishes approval from integration state and displays reported results. Added a test-only mock adapter; no SDK or real blocking was implemented.
- Privacy Shield Chunk 11A: added an optional scikit-learn LogisticRegression pipeline for an informational ML score, separate from rule `risk_level`. Features use bounded, point-in-time, same-service event aggregates and exclude raw resource strings/IP addresses. ML is disabled by default and reports `DISABLED`/`UNAVAILABLE` without interrupting rules. No labelled dataset exists, so the training workflow explicitly uses synthetic session scenarios and a group-separated train/test split; its metrics are synthetic-only and not production evidence. No approval, instruction, or enforcement path consumes the ML score.
- Privacy Shield Chunk 11B: made synthetic training reproducible through explicit seed/data/split CLI options and configurable local artifact output (`--output` or `DETECTION_ML_MODEL_PATH`). Artifacts now record seed, synthetic class counts, split details, and held-out metrics; local writes use atomic replacement. Evaluation includes accuracy, class-1 precision/recall/F1, balanced accuracy, confusion matrix, and class counts. Data is balanced by construction and explicitly documented as synthetic and unrepresentative; no real-world detection claim is made. ML stays informational only.
- Privacy Shield Chunk 11C: integrated optional model output as separate `ml_decision_score`, `ml_prediction`, status, and persisted threshold fields alongside existing rule `risk_level`/`triggering_reasons`. The model now uses the raw, uncalibrated decision margin, explicitly identified as such rather than a probability. Environment and per-service thresholds classify only the separate ML prediction; rule results and alert/enforcement authorization are unchanged. Model/config/scoring failures fall back to rule-only results, so event submission continues. Existing result databases gain the new fields through an idempotent startup migration.
- Chunk 12A: connected Misoal's existing request-context middleware to the optional Privacy Shield telemetry SDK using server-side environment settings. It sends route templates, method, request ID, time, verified/unknown/unauthenticated state, bounded user-agent, status and duration only; it sends no body, query string, cookies, auth values or client IP. The default is disabled, missing credentials/SDK leave a no-op integration, and submission errors cannot fail Misoal requests. Corrected SDK auth-state mapping to match the Shield API. Fixed Shield startup index migrations so repeated lifespans do not attach duplicate indexes to ORM metadata. Existing Privacy Shield→Monitor signed delivery, Monitor consent, developer-only decisions and the future enforcement contract remain separate components; telemetry SDK is not an enforcement SDK.
- Chunk 12B: added a cross-service workflow test that starts Privacy Shield and Privacy Monitor as separate local API processes and exercises their documented REST interfaces. It registers two services and a consenting user, submits events through Shield rule detection, verifies signed alert delivery and isolation, exercises ignore and block-review branches, exchanges a registered service token for developer controls, verifies service ownership and request decisions, and checks signed instruction retrieval/result reporting via the test-only mock adapter. Approval stays `NOT_INTEGRATED`; a signed mock `FAILED` result updates Monitor user status to `FAILED`. No real host SDK or blocking is introduced.
- Chunk 12C: reviewed authentication, developer authorization, service ownership/isolation, explicit consent, request validation, replay protection, secret handling, failure paths, ML/rule separation and enforcement boundaries across Misoal, Shield and Monitor. No reproducible application security defect was found. Added Monitor regressions for forged/expired signed deliveries (no event or alert side effects) and developer-only adapter credentials (hashed at rest, excluded from user responses and inaccessible to ordinary users). Confirmed ordinary users cannot reach developer controls or submit enforcement outcomes; approval remains separate from verified completion, detection/ML do not enforce, and Misoal/Shield remain available when optional integrations fail.
- Chunk 12 final verification: reran all backend suites, built both React frontends, ran the focused SDK-to-Shield API contract test, and reviewed database configuration, startup upgrades, environment templates, and setup instructions. Added SQLite legacy-schema migration regression tests for Misoal and Privacy Shield; Monitor's existing-schema migration tests also pass. Updated component READMEs and the root setup guide to match pnpm lockfiles and current component boundaries. No application defect was reproduced; documentation calls out non-versioned startup migrations, PostgreSQL testing gaps, deployment requirements, and remaining host enforcement work.
- Setup and API instructions: [PrivacyShield/README.md](PrivacyShield/README.md) and [PrivacyMonitor/README.md](PrivacyMonitor/README.md).

## Verification

- Privacy Shield backend: 12 tests passed (registration/authentication/status, event validation/persistence, detection behavior, service-specific rules, evaluation idempotency/pagination/isolation, authenticated service directory, fail-open delivery, and timestamp serialization).
- Privacy Monitor backend: 8 tests passed (registration/login/current user, password hash handling, consent, service verification, user-scoped connections and alerts, signed delivery, replay rejection, duplicate delivery, ignore action, block-request ownership/deduplication/status, existing-schema upgrade, and configured CORS preflight).
- Misoal backend after audit fixes: 5 tests passed in the earlier verification run, including HttpOnly cookie issuance/no token in JSON, same-origin CORS and logout revocation, existing social flows, and bounded/paginated public posts, profiles, comments, and follower lists.
- Privacy Monitor backend after audit fixes: 9 tests passed in the earlier verification run, including server-side logout revocation and the existing account, consent, alert, delivery, isolation, and block-request checks.
- Previous audit-turn verification: both frontend production builds passed. Backend tests could not be rerun in that turn because the project virtualenvs pointed to an unavailable Python installation; Chunk 10A backend tests passed below using the bundled Python runtime and existing local test dependencies.
- Privacy Monitor Chunk 10A targeted verification: all 11 backend `unittest` tests passed, including developer-token exchange, ordinary-user rejection, cross-service isolation, approval/rejection transitions, signed instruction verification, and idempotent upgrade of existing block-request tables.
- Privacy Monitor Chunk 10B verification: all 13 backend `unittest` tests passed, including approval/rejection, no-integration and stale-unavailable states, signed instruction retrieval, Ed25519 outcome verification, successful mock completion, mock failure, altered replay rejection, service isolation, alert updates, credential revocation, and idempotent legacy-schema upgrades. Privacy Monitor frontend production build passed after displaying review and integration status separately and verified outcomes on alerts.
- Privacy Shield Chunk 11A verification: all 19 backend `unittest` tests passed, including feature window/service/time filtering, grouped split isolation, model artifact validation, missing/disabled-model fallback, and confirmation that a high ML score does not change rule risk. Python compile checks passed. The Privacy Shield production model was not trained because optional scikit-learn is not installed in this environment; the documented training command and optional requirements file are provided.
- Privacy Shield Chunk 11B verification: all 8 ML tests passed, covering repeatable training with deterministic test doubles, group-separated held-out evaluation, reported class-aware metrics, local atomic artifact creation and loader compatibility, plus invalid training/split/metric/output inputs. The full Privacy Shield backend suite passed (21 tests), and Python compilation passed. The optional scikit-learn package is not installed in this environment, so a real scikit-learn fit and artifact serialization were not run.
- Privacy Shield Chunk 11C verification: all 8 focused ML tests passed, including raw-margin thresholding, optional model loading, disabled/unavailable behavior, and reproducible synthetic training. Three targeted API tests passed for separate rule/ML assessments, rule-only risk/evidence, and event-submission fallback after an ML exception. The full Privacy Shield backend suite passed (22 tests), and Python compilation passed. Existing databases use an idempotent migration for persisted ML predictions and thresholds.
- Chunk 11 verification: re-ran the complete Privacy Shield backend suite (22 tests) and Python compilation after reviewing feature processing, training/evaluation, model loading, API integration, and rule fallback. Confirmed in code that optional ML status and predictions are not read by Monitor approval or enforcement flows; alert eligibility is based on the rule risk level. Added an explicit ML disable-and-restart instruction to Privacy Shield documentation. Optional scikit-learn remains absent, so real estimator fit/serialization was not verified.
- Chunk 12A verification: Misoal backend suite passed (8 tests), including optional SDK configuration, route-template event metadata and fail-open behavior. Privacy Shield backend suite passed (23 tests), including an SDK registration/authentication/event-submission flow against the live in-process Shield REST API. Privacy Monitor backend suite passed (13 tests), including service consent, signed event delivery, service/developer authorization, decision and adapter-contract checks. Python compilation passed for the changed Misoal, Shield and test modules. Runs used temporary SQLite databases and local test credentials.
- Chunk 12B verification: full backend suites passed: Misoal (8 tests), Privacy Shield (23 tests), Privacy Monitor (14 tests). The new cross-service workflow test used separate Shield and Monitor Uvicorn processes and temporary SQLite databases. It covered registration/authentication, consent and recipient isolation, event detection/alert delivery, alert ignore, request ownership, user denial of developer/adapter actions, service-scoped developer approve/reject, `NOT_INTEGRATED` after approval, instruction signature checks, cross-service and invalid-signature result rejection, and user status update after the mock adapter's signed `FAILED` outcome. No actual blocking was run. Python compilation is covered by successful test imports; PostgreSQL was not exercised.
- Chunk 12C verification: Misoal backend suite passed (8 tests), Privacy Shield backend suite passed (23 tests), and Privacy Monitor suite passed (16 tests, including the cross-service workflow and two added regressions). Verified user/developer separation, service ownership, consented alert recipients, malformed and expired signed deliveries, duplicate/replayed requests and outcomes, hashed credentials, and fail-closed authorization with fail-open optional integrations. Detection rules remain the alert basis; ML stays informational. With Monitor unavailable, Shield event submission still succeeds; with Shield unavailable, Misoal responses still succeed. Tests used local APIs and temporary SQLite; PostgreSQL and a real enforcement SDK were not exercised.
- Chunk 12 final verification: Misoal backend 9/9, Privacy Shield backend 24/24 (including SDK contract and legacy-schema migration checks), Privacy Monitor backend 16/16 (including existing-schema migration checks and separate-process end-to-end integration); both Vite production builds passed with Vite 8.3.4. Rechecked `DATABASE_URL` requirements for each API, individual `.env.example` files, PostgreSQL connection driver declarations, `create_all` plus idempotent startup-upgrade code, component ports, and local startup instructions. Migration tests use SQLite; PostgreSQL deployment was not available. No frontend unit-test command is defined; frontend verification was production builds. The focused SDK contract test passed against the in-process Shield API; no live external service was used.
- Live integration: one controlled WARNING detection delivered one alert to a consented user; retry created no duplicate; another authenticated user received `404` on the alert. Registration, login, connection and alert APIs were exercised.
- Outage verification: with Monitor stopped, Privacy Shield event submission still returned `201`, and Misoal's backend suite passed with its optional Shield integration disabled.
- Misoal backend: 3 tests passed with Privacy Shield disabled.
- Privacy Monitor UI: production Vite build passed using the bundled pnpm runtime (Vite 8.3.4); Node syntax check for the API client passed.
- Privacy Monitor Chunk 9B: all 8 backend API tests passed, covering login/current-user authentication, consent and registered-service verification, alert viewing/ignoring and isolation, request creation/status/isolation, and rejection of user approval/status mutation attempts. The production UI build passed after the copy correction.
- Privacy Monitor backend Python compilation checks passed for changed backend/test files.
- Tests used temporary SQLite databases; PostgreSQL deployment configuration was not exercised during this verification.

## Known issues

- No installable protection SDK is present and no live service outcome was verified. Only a test mock reported outcomes; no scraper was blocked. A future host-side component must be installed and verify enforcement before production requests can be marked `COMPLETED`.
- The optional ML training workflow uses balanced synthetic labels only. No labelled production dataset, genuinely trained artifact, or production evaluation exists; ML remains disabled unless an operator installs the optional dependency, trains a trusted artifact, and configures it. Synthetic held-out metrics do not establish real-world scraper-detection performance.
- Misoal-to-Shield remains disabled unless the operator registers the service, installs the optional local SDK, and configures its server-side credentials. No live cross-service deployment credentials were available; Misoal→SDK behavior and SDK→Shield REST behavior were tested separately. Scraper-specific classification is not present (Shield's existing rules are generic anomaly heuristics).
- The enforcement SDK/middleware remains future work. The installed `PrivacyShield/sdk` package is telemetry-only; no website currently retrieves instructions and verifies actual blocking.
- The 12B cross-service enforcement result used the Monitor test mock and reports `FAILED` because no host enforcement component is installed. No live scraper or service was blocked, and no production enforcement result was verified.
- UI behavior was not manually exercised in a real browser session because the listed computer-use skill file was unavailable. PostgreSQL deployment behavior remains unverified; existing backend tests use SQLite.
- The Monitor migration added here upgrades the new ignore columns, but the three services do not yet share a versioned Alembic migration system.

## Next

- Next: Chunk 13, pending authorization. Do not use informational ML scores for approval or enforcement, and do not claim live enforcement without a verified installed host component.

## Local testing instructions (Windows PowerShell)

### Current checkout requirements

- Misoal API environment: `backend/.env`; Privacy Shield API environment: `PrivacyShield/backend/.env`; Privacy Monitor API environment: `PrivacyMonitor/backend/.env`. None of these files is currently present. Copy each adjacent `.env.example` and replace all placeholder values before starting its API. Keep the resulting `.env` files private and out of source control.
- Misoal and Privacy Monitor Python virtual environments are present at `backend/.venv` and `PrivacyMonitor/backend/.venv`. Privacy Shield has no separate virtual environment in this checkout; the existing Monitor environment was used successfully for its tests because its installed packages cover Shield's base requirements. For a clean setup, install Python 3.10+ and create a separate Shield environment with `py -3 -m venv .venv`, then install `requirements.txt` from `PrivacyShield/backend`.
- Both frontends have `node_modules` and checked-in `pnpm-lock.yaml`; use `pnpm install --frozen-lockfile` if dependencies need restoring. The package manifests do not define frontend unit-test scripts; `pnpm build` is the available frontend check.
- Docker, `psql`, and a PostgreSQL command-line client were not found on PATH in the inspected environment. A live PostgreSQL service could not be confirmed, and the APIs have not been started against PostgreSQL here. Install/start PostgreSQL or Docker Desktop before running the APIs. The repository compose file only creates the `misoal` database; create `privacy_shield` and `privacy_monitor` separately.
- Frontend `.env` files are optional for local defaults: Misoal points to `http://localhost:8000`; Monitor points to `http://localhost:8200`.

### Prepare PostgreSQL and application configuration

From the repository root, copy and edit the Compose environment, start the local PostgreSQL container, and create the other component databases once:

```powershell
Set-Location C:\Users\jahna\Documents\misoal-website
Copy-Item .env.example .env
notepad .env
docker compose up -d db
docker compose exec db psql -U YOUR_POSTGRES_USER -d postgres -c "CREATE DATABASE privacy_shield;"
docker compose exec db psql -U YOUR_POSTGRES_USER -d postgres -c "CREATE DATABASE privacy_monitor;"
```

Replace `YOUR_POSTGRES_USER` in the database commands with the `POSTGRES_USER` set in root `.env`. Copy and edit the backend settings:

```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item PrivacyShield\backend\.env.example PrivacyShield\backend\.env
Copy-Item PrivacyMonitor\backend\.env.example PrivacyMonitor\backend\.env
notepad backend\.env
notepad PrivacyShield\backend\.env
notepad PrivacyMonitor\backend\.env
```

Set each `DATABASE_URL` to its own database (`misoal`, `privacy_shield`, or `privacy_monitor`) using the local PostgreSQL username/password. Set a different random secret of 32+ characters for Misoal `JWT_SECRET`, Shield `JWT_SECRET` and `REGISTRATION_KEY`, and Monitor `JWT_SECRET` and `INSTRUCTION_SIGNING_SECRET`. For the integrated Shield-to-Monitor alert flow, set Monitor's `PRIVACY_SHIELD_SHARED_SECRET` and Shield's `PRIVACY_MONITOR_SHARED_SECRET` to the same private random value, then set Shield `PRIVACY_MONITOR_ENABLED=true`. Shield works on its own with that integration disabled. Monitor can start while Shield is unavailable, but service connection/developer authentication will require Shield to be reachable. Misoal remains independent with `PRIVACY_SHIELD_ENABLED=false` (the default).

### Start components in separate PowerShell terminals

Start the database first. Each API loads `.env` from its own backend directory, creates missing tables, and applies its existing idempotent startup upgrades.

**Misoal API** (repository root is `C:\Users\jahna\Documents\misoal-website`):

```powershell
Set-Location C:\Users\jahna\Documents\misoal-website\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

**Misoal frontend:**

```powershell
Set-Location C:\Users\jahna\Documents\misoal-website\frontend
pnpm install --frozen-lockfile
pnpm dev
```

**Privacy Shield API:**

```powershell
Set-Location C:\Users\jahna\Documents\misoal-website\PrivacyShield\backend
..\..\PrivacyMonitor\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8100
```

This uses the existing compatible Python environment in this checkout. For a separate Shield environment, create `.venv` with `py -3 -m venv .venv`, install `pip install -r requirements.txt`, then run `..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8100` from the Shield backend directory.

**Privacy Monitor API:**

```powershell
Set-Location C:\Users\jahna\Documents\misoal-website\PrivacyMonitor\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8200
```

**Privacy Monitor frontend:**

```powershell
Set-Location C:\Users\jahna\Documents\misoal-website\PrivacyMonitor\frontend
pnpm install --frozen-lockfile
pnpm dev
```

The Monitor-to-Shield shared key must match in both backend `.env` files for consented connections and signed alert delivery. Misoal telemetry to Shield is a separate opt-in: register Misoal through Shield, install the optional SDK from Misoal's backend with `..\PrivacyShield\sdk` as the editable package path, then configure Misoal `PRIVACY_SHIELD_ENABLED=true`, `PRIVACY_SHIELD_URL`, `PRIVACY_SHIELD_SERVICE_ID`, and `PRIVACY_SHIELD_API_CREDENTIAL`. Leave it disabled to run Misoal alone.

### Local URLs

| Component | Local URL | Notes |
| --- | --- | --- |
| Misoal frontend | `http://localhost:5173` | React/Vite; API URL defaults to port 8000. |
| Misoal API | `http://localhost:8000` | Health: `/health`; interactive API docs: `/docs`. |
| Privacy Shield API | `http://127.0.0.1:8100` | Health: `/health`; interactive API docs: `/docs`. |
| Privacy Monitor API | `http://127.0.0.1:8200` | Health: `/health`; interactive API docs: `/docs`. |
| Privacy Monitor UI | `http://localhost:5174` | Vite pins this development port; backend `FRONTEND_ORIGIN` must match. |
| PostgreSQL | `localhost:5432` | Local development only; credentials are in root `.env`. |

### Run tests

Use separate terminals from each directory. Misoal and Monitor use their existing virtual environments. Shield's SDK API-contract test is included in its full backend suite:

```powershell
Set-Location C:\Users\jahna\Documents\misoal-website\backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

Set-Location C:\Users\jahna\Documents\misoal-website\PrivacyShield\backend
..\..\PrivacyMonitor\backend\.venv\Scripts\python.exe -m unittest discover -s tests -v

Set-Location C:\Users\jahna\Documents\misoal-website\PrivacyMonitor\backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The Monitor suite includes the cross-service integration test and starts local Shield and Monitor API processes with temporary SQLite databases. To build each UI, run `pnpm build` from its frontend directory. PostgreSQL integration still requires a separate live local/deployed database; these tests do not verify PostgreSQL operations or production deployment.

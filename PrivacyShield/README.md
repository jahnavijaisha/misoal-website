# Privacy Shield Core API

Privacy Shield is a standalone, modular service for application registration and privacy-minimal activity-event ingestion. It has its own backend, database models, credentials, and SDK. It does not depend on Misoal.

The core stores service registrations and activity metadata and evaluates configurable request-volume, repeated-resource, and rapid-activity rules. These rule results remain informational and continue to work without optional dependencies. An optional scikit-learn model can add a separate informational risk score; it never changes rule risk levels, approves requests, issues enforcement instructions, or blocks requests. The project has no labelled production dataset, so the included training workflow uses synthetic scenarios only.

## Structure

```text
PrivacyShield/
├── backend/
│   ├── app/
│   │   ├── auth/
│   │   ├── config/
│   │   ├── database/
│   │   ├── logging_config.py
│   │   ├── middleware/
│   │   ├── ml/             # Optional feature extraction/model loading/training
│   │   ├── models/
│   │   ├── routes/
│   │   ├── schemas/
│   │   └── services/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── sdk/privacy_shield_sdk/
└── docs/integration.md
```

## Run locally

Install PostgreSQL and create a database named `privacy_shield`, or point `DATABASE_URL` at another PostgreSQL database. Then, from this directory:

```powershell
cd backend
Copy-Item .env.example .env
# Set DATABASE_URL, JWT_SECRET, and REGISTRATION_KEY to real values.
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8100
```

The service creates its tables at startup and applies small idempotent upgrades for earlier event, service, detection, and ML columns/indexes. These upgrades are not a versioned Alembic migration history; take backups and rehearse schema updates before deploying. API docs are available at `http://localhost:8100/docs` for local development. Use HTTPS when deployed outside localhost. Keep registration and service credentials server-side.

## Optional informational ML score

ML is disabled by default. The activity feature processor uses only existing event fields and bounded same-service history: request counts over 10/60 seconds, repeated-resource count over 300 seconds, unique-resource ratio and authenticated fraction. It uses neither IP address nor raw resource strings as model features. Detection responses keep rule evidence (`risk_level`, `triggering_reasons`) separate from ML fields (`ml_decision_score`, `ml_prediction`, `ml_score_status`). The numeric ML value is an uncalibrated decision margin, labeled `UNCALIBRATED_DECISION_MARGIN`; it is not a probability. Rule `risk_level` and its reasons remain authoritative for rule-based detection and are not changed by ML.

Decision-margin thresholds can be set in environment variables `DETECTION_ML_WARNING_THRESHOLD` / `DETECTION_ML_SUSPICIOUS_THRESHOLD` (defaults `0.0` / `1.0`) or per service in `configuration.detection.ml_warning_threshold` / `ml_suspicious_threshold`. The warning threshold must be less than the suspicious threshold. Results persist the thresholds used with the informational `ml_prediction`. These predictions do not approve block requests, create enforcement instructions, or block anything. Only authorized website developers approve requests; an installed future SDK performs enforcement. A missing, invalid, or failing optional model leaves rule evaluation and event submission available and reports ML as `UNAVAILABLE`.

There are no labelled production examples in this repository. To build the demonstration artifact, install the optional dependency and train on generated synthetic scenarios. The default seed, group count, rows per group, and held-out fraction are fixed for reproducibility; override them explicitly when needed:

```powershell
cd backend
pip install -r requirements-ml.txt
$env:DETECTION_ML_MODEL_PATH = "app/ml/artifacts/activity_risk.joblib"
python -m app.ml.training
# Optional: choose an explicit local path and reproducibility settings.
python -m app.ml.training --output app/ml/artifacts/activity_risk.joblib --seed 20261027 --groups 240 --rows-per-group 4 --test-fraction 0.25
$env:DETECTION_ML_ENABLED = "true"
```

To disable ML at any time, set `DETECTION_ML_ENABLED=false` in `backend/.env` (or unset it, since the default is false) and restart the Privacy Shield API. Rule-based detection remains enabled. The optional dependency and model artifact may remain installed; neither is loaded for scoring while ML is disabled.

The generator creates balanced class labels by design (equal numbers of normal-like and repetitive-like synthetic sessions); this is not representative of real services, where suspicious events may be rare and labels may be noisy or incomplete. Synthetic features follow hand-authored ranges and are not validated against real scraper activity, users, or enforcement outcomes. The trainer reports held-out accuracy, class-1 precision/recall/F1, balanced accuracy, confusion matrix and class counts. Grouped train/test separation keeps each synthetic session entirely on one side of the split. These held-out synthetic metrics describe only this generated dataset; they do not prove real-world scraping detection performance or probability calibration. A useful real-world model requires consented, carefully reviewed labelled data, representative time/service separation, class-imbalance analysis, and independent evaluation. No credentials, raw resource identifiers, or unnecessary personal data are included in the generated training set or artifact metadata. The artifact is written to a configurable local path using an atomic replacement. Do not use this artifact to make access, approval, or enforcement decisions. Only load trusted artifacts from a controlled local path because joblib artifacts use Python object serialization. If ML is disabled, dependencies are missing, an artifact is missing/invalid, or scoring fails, the API reports the ML score as unavailable/disabled and rule-based detection continues normally.

## Verify

```powershell
cd backend
pip install -r requirements-dev.txt
$env:PYTHONPATH = (Get-Location).Path
python -m unittest discover -s tests -v
```

The integration guide covers service registration, authentication, status checks, event submission, and optional FastAPI SDK middleware.

## Deployment and remaining work

Use separate PostgreSQL databases for Shield and Monitor, HTTPS, private unique credentials, backups, and an operator-managed migration/rollback process. PostgreSQL deployment, external TLS termination, and production load have not been verified. Detection rules and optional synthetic-data ML are informational only; ML is disabled by default and does not approve or enforce requests. `PrivacyShield/sdk` only submits telemetry. No installable host enforcement SDK is present, and no scraper has been blocked. See [Privacy Monitor deployment notes](../PrivacyMonitor/README.md#deployment-and-remaining-work) for developer review and the separate adapter contract.

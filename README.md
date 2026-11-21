# Misoal — Social Platform

Misoal is a FastAPI, PostgreSQL, and React mini social platform. Chunk 5 retains accounts and social features while adding a clean, privacy-ready request-processing foundation.

## Request processing and Privacy Shield readiness

Every request follows this path:

```text
Request → request-context middleware → optional future Privacy Shield inspector → API route → response
```

Misoal can optionally send minimal request telemetry to the standalone Privacy Shield API through its local Python SDK integration; the feature is disabled by default and Misoal runs independently when Shield is absent. Privacy Monitor remains a separate service for accounts, consented connections, alerts, ignored alerts, and stored block-review requests. Registered service developers review requests through a separate authenticated API; the user interface has no developer controls. A documented, authenticated, signed-result contract exists for a future host adapter, but no adapter is installed and no blocking occurs in Misoal, Privacy Shield, or Privacy Monitor. Set `PRIVACY_SHIELD_ENABLED=false` to disable telemetry.

The request middleware produces a generated or validated `X-Request-ID`, includes it on the response, and emits structured JSON logs. It records only timestamp, method, path (not query string), response status, duration, authentication state, request ID, and a capped User-Agent. It never logs bodies, bearer tokens, email addresses, client IPs, or search terms.

The backend is separated into `auth`, `config`, `database`, `logging`, `middleware`, `models`, `routes`, `schemas`, and `services`.

## Social features

- Authenticated users can like/unlike posts; the database prevents duplicate likes.
- Public comment reading; authenticated users can add comments and delete only their own.
- Authenticated users can follow/unfollow other users; the database prevents duplicates and self-follows.
- Profiles show posts, follower/following totals, and follow controls where applicable.
- Explore combines recent posts and discoverable users.
- The navigation search supports partial usernames and names.

## What changed

- Argon2id password hashes; passwords are never persisted or returned as plain text.
- Short-lived JWTs in `HttpOnly`, `SameSite=Strict` authentication cookies signed with `JWT_SECRET` (the cookie's `Secure` flag defaults on outside development).
- Server-side token records so `POST /auth/logout` revokes the current JWT immediately.
- Registration, login, logout, session restoration, and own-profile editing.
- Authenticated users can create posts and manage their own profile.

## Setup

Create the local PostgreSQL container and the two additional databases used by the separate Privacy Shield and Privacy Monitor services. The compose file creates `misoal` automatically; replace the example credentials in the root `.env` first.

```powershell
Copy-Item .env.example .env
# Edit .env with a local PostgreSQL user/password before starting the container.
docker compose up -d db
docker compose exec db psql -U YOUR_POSTGRES_USER -d postgres -c "CREATE DATABASE privacy_shield;"
docker compose exec db psql -U YOUR_POSTGRES_USER -d postgres -c "CREATE DATABASE privacy_monitor;"
```

Never use the example credentials in a deployed environment. Create the Misoal backend environment file:

```powershell
Copy-Item backend\.env.example backend\.env
```

Set a real database URL and a unique random secret of at least 32 characters:

```text
DATABASE_URL=postgresql+psycopg://YOUR_POSTGRES_USER:YOUR_POSTGRES_PASSWORD@localhost:5432/misoal
JWT_SECRET=your_unique_random_secret_of_at_least_32_characters
ACCESS_TOKEN_MINUTES=60
ENVIRONMENT=development
AUTH_COOKIE_SECURE=false
LOG_LEVEL=INFO
PRIVACY_SHIELD_ENABLED=false
```

Never commit `backend/.env`. Existing Chunk 2 databases receive the nullable `password_hash` column at startup; sample users remain public seed accounts and cannot log in without a registered account.

## Run

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

In a second terminal, install the locked frontend dependencies and start the UI:

```powershell
cd frontend
pnpm install --frozen-lockfile
pnpm dev
```

Open `http://localhost:5173`.

## API

| Endpoint | Access | Purpose |
| --- | --- | --- |
| `POST /auth/register` | Public | Register and receive an HttpOnly authentication cookie. |
| `POST /auth/login` | Public | Log in with username or email and receive an HttpOnly authentication cookie. |
| `POST /auth/logout` | Auth cookie | Revoke the current token and clear the cookie. |
| `GET /auth/me` | Auth cookie | Restore the signed-in user. |
| `GET /posts?limit=20&offset=0` | Public | Read a bounded feed page (maximum 100). |
| `POST /posts` | Auth cookie | Publish as the signed-in user. |
| `GET /profile/{id}?limit=20&offset=0` | Public | Read a public profile and a bounded post page; email stays private. |
| `GET /profile/me?limit=20&offset=0` | Auth cookie | Read the signed-in user’s profile and a bounded post page. |
| `PUT /profile/me` | Auth cookie | Update name, bio, location, or profile picture. |
| `POST /posts/{id}/like` | Auth cookie | Like a post. |
| `DELETE /posts/{id}/like` | Auth cookie | Remove the caller's like. |
| `GET /posts/{id}/comments?limit=20&offset=0` | Public | View a bounded page of a post's comments. |
| `POST /posts/{id}/comments` | Auth cookie | Add a comment. |
| `DELETE /posts/comments/{id}` | Auth cookie | Delete the caller's comment. |
| `POST /users/{id}/follow` | Auth cookie | Follow a user. |
| `DELETE /users/{id}/follow` | Auth cookie | Unfollow a user. |
| `GET /users/{id}/followers?limit=20&offset=0` | Public | View a bounded followers page. |
| `GET /users/{id}/following?limit=20&offset=0` | Public | View a bounded following page. |
| `GET /explore` | Public | Recent posts and discoverable users. |
| `GET /users/search?q=term` | Public | Search users by name or username. |

Example registration:

```powershell
$webSession = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$account = Invoke-RestMethod http://localhost:8000/auth/register -Method Post -WebSession $webSession -ContentType 'application/json' -Body '{"name":"Asha Rao","username":"asharao","email":"asha@example.com","password":"use a long unique password"}'
Invoke-RestMethod http://localhost:8000/auth/me -WebSession $webSession
Invoke-RestMethod http://localhost:8000/posts -Method Post -WebSession $webSession -ContentType 'application/json' -Body '{"text":"Hello from my account"}'
Invoke-RestMethod http://localhost:8000/auth/logout -Method Post -WebSession $webSession
```

## Verification

Install the development test requirements, then run the repeatable backend suite:

```powershell
cd backend
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

The suite runs against a temporary SQLite database and verifies:

1. Unauthenticated post creation returned `401`.
2. Registration returned `201`; login and `/auth/me` returned `200`.
3. Authenticated profile retrieval, profile editing, and post creation succeeded.
4. Logout returned `204`; the revoked token then returned `401`.
5. Existing public feed and public profile behavior remains available.
6. Like/unlike, duplicate-like rejection, comment creation, owner-only comment deletion, follow/unfollow, duplicate-follow rejection, follower listing, search, and Explore all passed.
7. Whitespace-only names are rejected during registration.
8. Request IDs and defensive response headers are verified; structured request logging is active.

Chunk 5 covers the Misoal social website and its optional request telemetry foundation. Privacy Shield and Privacy Monitor are separate later components; the installed Shield SDK is telemetry-only. Real scraper blocking and a host-side enforcement SDK remain unimplemented.

## Separate Privacy Shield and Privacy Monitor services

Privacy Shield and Privacy Monitor have separate databases and environment files. Follow [Privacy Shield setup](PrivacyShield/README.md) and [Privacy Monitor setup](PrivacyMonitor/README.md) from their own backend directories. For local event-to-alert delivery, start Privacy Monitor before Privacy Shield and configure matching `PRIVACY_SHIELD_SHARED_SECRET` / `PRIVACY_MONITOR_SHARED_SECRET` values. Misoal telemetry is optional; register Misoal as a Shield service, install the local SDK with `pip install -e ../PrivacyShield/sdk` from `backend`, and configure its server-side credentials only when opting in. These components are not required to run the Misoal website.

## Deployment limits and remaining work

The local compose file is for development. Production deployment requires managed PostgreSQL databases, private network access, TLS, unique secrets from a secret manager, backups, monitoring, and an operator-managed schema migration/rollback process. The applications currently create ORM tables and apply small idempotent startup upgrades; they do not use a versioned Alembic migration history. PostgreSQL deployment and migration behavior have not been verified in this environment.

The end-to-end test uses separate local API processes and a test-only adapter. No installable enforcement SDK exists, no live host integration was tested, and no scraper was blocked. Privacy Shield's rules and optional synthetic-data ML are informational; ML is disabled by default and does not authorize or enforce actions. These test/build results do not establish production readiness.

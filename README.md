# LinkedIn Post Scheduler

A lightweight Python application for composing and scheduling LinkedIn member posts.

## Current implementation status

The first application implementation is on the `feature/initial-implementation` branch. It includes a FastAPI web application, SQLite/SQLAlchemy persistence, a background scheduler, LinkedIn OAuth routes, encrypted token storage, a Posts API client, retry handling, a simple browser interface, and an initial automated test suite.

**Verification status (2026-12-08):** The application has been run locally on Windows 11 with Python 3.13.5. The homepage, health endpoint, Swagger UI and OpenAPI schema returned HTTP 200. The local pytest suite passed 15 tests with one Starlette/HTTPX deprecation warning. GitHub Actions run #39 also completed successfully. Real LinkedIn OAuth and publishing remain unverified.

See [Local Verification Record](docs/LOCAL_VERIFICATION.md) for detailed evidence.

## Features

- LinkedIn 3-legged OAuth authorization-code flow with single-use, expiring state.
- Server-side token exchange and encrypted access-token persistence.
- Create, list and cancel scheduled posts.
- UTC-normalized schedule timestamps.
- Background worker with an atomic database claim before publication.
- Bounded exponential retries for explicit HTTP 429 and 5xx responses.
- Conservative handling of network timeouts and missing provider IDs: ambiguous requests are held for reconciliation rather than blindly resent.
- Post states: `scheduled`, `processing`, `published`, and `failed`.
- Attempt history and operational logging.
- Responsive browser interface and JSON API.
- Pytest suite and GitHub Actions workflow.

## Technology

- Python 3.11+
- FastAPI and Uvicorn
- SQLite and SQLAlchemy 2
- APScheduler 3
- HTTPX
- Fernet authenticated encryption
- Jinja2

## Quick start (Windows PowerShell)

1. Install Python 3.11 or newer and Git.
2. Clone the repository and switch to the implementation branch:

   ```powershell
   git clone https://github.com/AbhishekRam7370/linkedin-post-scheduler.git
   cd linkedin-post-scheduler
   git checkout feature/initial-implementation
   ```

3. Create and activate a virtual environment:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. Create your local configuration:

   ```powershell
   Copy-Item .env.example .env
   ```

   Generate a session secret and a Fernet key in a Python terminal:

   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

   Put the first value in `APP_SECRET_KEY` and the second in `TOKEN_ENCRYPTION_KEY` in `.env`. Keep this file private and never commit it.

5. Run the application:

   ```powershell
   uvicorn app.main:app --reload
   ```

6. Open http://127.0.0.1:8000.

## LinkedIn Developer configuration

Create a LinkedIn Developer application and configure the exact redirect URI shown by `LINKEDIN_REDIRECT_URI`. Set:

- `LINKEDIN_CLIENT_ID`
- `LINKEDIN_CLIENT_SECRET`
- `LINKEDIN_REDIRECT_URI`
- `LINKEDIN_VERSION` to a currently supported monthly API version
- `LINKEDIN_SCOPES` to the scopes actually granted to the app

The default scope string is `openid profile w_member_social`; LinkedIn must grant the corresponding products and permissions. Do not assume member-posting access is automatically available. LinkedIn's standard 3-legged OAuth documentation requires a registered HTTPS callback URL. For local development, expose the local app through an HTTPS development tunnel and register that exact HTTPS callback URL; plain http://127.0.0.1 is not the documented web-app callback pattern. Set SESSION_HTTPS_ONLY=true when using the HTTPS tunnel.

## API overview

- `GET /health` — process health.
- `GET /api/status` — local configuration readiness (does not verify provider access).
- `POST /api/posts` — schedule a post; requires a connected LinkedIn session.
- `GET /api/posts` — list the current member's posts.
- `POST /api/posts/{id}/cancel` — cancel a post that is still scheduled.
- `GET /oauth/login` and `GET /oauth/callback` — LinkedIn OAuth flow.

Interactive API documentation is available at `/docs`.

## Retry and duplicate-publication semantics

The worker claims a scheduled database row using a conditional state update before sending the request. This prevents two workers from claiming the same row at the same time.

The application retries explicit HTTP 429 and 5xx responses with bounded exponential delays. A timeout or network failure can occur after LinkedIn has accepted a request but before the application receives its response. Such an outcome is kept in `processing` with a reconciliation message instead of being blindly retried. This is intentionally conservative: local locking cannot guarantee exactly-once publication at a remote service.

## Run tests

```powershell
pytest -q
```

The GitHub Actions workflow runs this suite for pushes to `main` and `feature/**`, and for pull requests.

## Security notes

- Never commit `.env`, database files, real tokens, client secrets, or encryption keys.
- Use HTTPS for shared/deployed callbacks and secure cookies in HTTPS deployments.
- The app does not assume refresh-token eligibility; reauthorization may be required when a token expires.
- Configure a currently supported LinkedIn API version before attempting to publish.
- Review logs and database files before sharing a demo.

## Known limitations before a live demo

- LinkedIn Developer product access and `w_member_social` approval are external prerequisites.
- The configured API version must be checked against LinkedIn's current supported versions.
- Ambiguous publish outcomes require manual reconciliation; no provider-side idempotency guarantee is assumed.
- The current worker is designed for a small single-instance assignment demo, not multi-host production deployment.
- Local Windows startup and test execution were verified on 2026-12-08. Real LinkedIn OAuth and publishing remain outstanding.

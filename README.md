# LinkedIn Post Scheduler

A Python application assignment for scheduling LinkedIn member posts.

> **Current status:** Planning and documentation baseline only. Application functionality has not yet been implemented or verified.

## Assignment scope

The application is intended to let an authenticated LinkedIn member compose a post, choose a publication date and time, save the scheduled post, and publish it through a background worker when it becomes due.

The implementation must satisfy the original assignment brief, including:

- LinkedIn OAuth authentication.
- Post content and scheduled date/time input.
- Persistent database storage.
- Background publishing at the scheduled time.
- Secure access-token storage.
- Retry handling with increasing delays.
- Duplicate-publication protection.
- Error handling and useful logs.
- Post lifecycle states: `scheduled`, `processing`, `published`, and `failed`.

## Proposed implementation direction

A deliberately lightweight Python stack is proposed for evaluation:

- FastAPI for the HTTP application.
- SQLite for a local, easy-to-run database.
- SQLAlchemy for persistence.
- APScheduler for an application-owned scheduling/worker process.
- HTTPX for outbound LinkedIn API requests.
- python-dotenv for local configuration.
- cryptography for protecting stored credentials.

These are proposals, not implemented dependencies. The final choices should be confirmed against the assignment brief and explained by the candidate.

## Documentation

- [Project plan](docs/PROJECT_PLAN.md)
- [Architecture overview](docs/ARCHITECTURE.md)
- [Database design](docs/DATABASE_DESIGN.md)
- [Windows 11 development setup](docs/DEVELOPMENT_SETUP.md)
- [Proposed project structure](docs/PROJECT_STRUCTURE.md)
- [Security and configuration guide](docs/SECURITY_AND_CONFIGURATION.md)
- [M1 post management API contract](docs/M1_API_CONTRACT.md)
- [M2 LinkedIn OAuth guide](docs/M2_LINKEDIN_OAUTH.md)
- [M3 scheduler and publishing guide](docs/M3_SCHEDULER_AND_PUBLISHING.md)
- [M4 reliability and retry guide](docs/M4_RELIABILITY_AND_RETRIES.md)
- [M5 verification and handover guide](docs/M5_VERIFICATION_AND_HANDOVER.md)

## Local setup

See [Windows 11 development setup](docs/DEVELOPMENT_SETUP.md) for candidate-run environment preparation, repository setup, virtual-environment instructions, dependency installation guidance, and secret-handling rules. These steps have not been verified on the candidate's computer; no working installation or live demo is claimed at this stage.

## Security notes

- Never commit OAuth client secrets, access tokens, encryption keys, database files containing real user data, or local environment files.
- Keep a local environment file out of version control and provide a safe example configuration without real credentials.
- Use the minimum LinkedIn permissions required by the approved API flow.
- Treat a network timeout after a publish request as an uncertain outcome; blindly retrying can create a duplicate post.

## Development and verification status

All application source code and implementation tests must be written independently by the candidate in accordance with the HR assignment's rules. Features should only be marked complete after implementation and evidence-based verification.

| Area | Status |
|---|---|
| Planning and milestone documentation | Prepared; candidate review pending |
| Application implementation | Not started |
| LinkedIn OAuth | Not started |
| Scheduling and persistence | Not started |
| Retry and duplicate protection | Not started |
| Automated/manual verification | Not started |
| Live demo | Not available |

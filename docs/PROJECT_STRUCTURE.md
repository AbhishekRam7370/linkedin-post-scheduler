# Proposed Project Structure

This document proposes a maintainable layout for the LinkedIn Post Scheduler assignment. It is a design guide, not a claim that these directories or files already exist.

The candidate should keep the implementation proportionate to the assignment. Avoid adding layers or infrastructure that do not solve a demonstrated requirement.

## Proposed layout

```text
linkedin-post-scheduler/
├── app/
│   ├── __init__.py
│   ├── main.py                 # Application entry point
│   ├── api/                    # HTTP endpoints and request/response handling
│   ├── core/                   # Configuration, logging, shared application concerns
│   ├── database/               # Engine/session setup and persistence configuration
│   ├── models/                 # Database entities
│   ├── schemas/                 # Input/output validation models
│   ├── services/                # Post, OAuth, and publishing business workflows
│   └── worker/                  # Due-post selection and scheduled execution
├── tests/                       # Candidate-authored tests
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DATABASE_DESIGN.md
│   ├── DEVELOPMENT_SETUP.md
│   ├── PROJECT_PLAN.md
│   ├── PROJECT_STRUCTURE.md
│   └── SECURITY_AND_CONFIGURATION.md
├── .env.example                 # Safe placeholders only
├── .gitignore
├── requirements.txt
└── README.md
```

## Responsibility boundaries

| Area | Responsibility | Design note |
|---|---|---|
| API | Accept and validate user requests | Keep HTTP concerns separate from publishing logic |
| Models | Represent persisted records | Keep database state explicit |
| Schemas | Validate incoming and outgoing data | Do not expose stored credentials |
| Services | Enforce scheduling and post workflow rules | Centralise business decisions |
| Worker | Find and claim due work | Treat concurrency and restart recovery as first-class concerns |
| Core/configuration | Load settings and initialise logging | Never hardcode secrets |
| Tests | Verify behaviour and failure cases | Tests must be authored and run by the candidate |

## Important design decisions for the candidate

1. **One process or separate processes:** For a small local assignment, a single application-owned scheduler may be enough. Explain how it starts and stops. If a separate worker is chosen, document how both processes share the database safely.
2. **Database choice:** SQLite is convenient for a local demonstration. Explain its write/concurrency limits and avoid implying it is automatically suitable for multi-instance production deployment.
3. **Time handling:** Store scheduled timestamps consistently (prefer UTC in persistence) and convert user input using an explicit timezone policy.
4. **Configuration:** Load environment-specific settings from environment variables. Keep secrets out of the repository.
5. **Separation of concerns:** The API should not block while waiting for a future scheduled publication. The worker owns due-post execution.
6. **Failure visibility:** Persist attempt history and a safe error summary. Logs must not contain tokens or authorization headers.

## Keep the implementation lean

Do not add Redis, Celery, Docker, Kubernetes, a frontend framework, or a distributed queue unless the assignment requirements or a demonstrated limitation justify them. A small, explainable solution is preferable to infrastructure the candidate cannot confidently defend.

## Candidate review checklist

- [ ] Confirm each proposed module has a clear responsibility.
- [ ] Remove folders that are not needed by the actual design.
- [ ] Decide whether the scheduler runs in the API process or a separate worker.
- [ ] Explain how concurrent claims are prevented.
- [ ] Explain how a restart recovers due or in-progress work.
- [ ] Ensure API responses never include access tokens or client secrets.
- [ ] Update this document if the implemented structure differs.

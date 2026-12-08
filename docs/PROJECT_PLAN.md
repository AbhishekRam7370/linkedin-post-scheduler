# Project Plan and Milestone Checklist

This tracker distinguishes source implementation, automated CI evidence, local verification, and external LinkedIn approval. A green test suite does not prove live provider access or a production deployment.

## Milestone 0 — Assignment baseline and repository setup

- [x] Confirm repository and default branch.
- [x] Record the original assignment scope.
- [x] Prepare architecture, database, security, and setup documentation.
- [x] Add Python dependencies, environment template, and Git ignore rules.
- [x] Candidate pulls the implementation branch and verifies the setup on Windows.
- [x] Candidate generates private session/encryption keys and verifies they are not committed.
- [x] Candidate confirms local application startup and browser access.

**Status:** Repository setup, Windows dependency installation, application startup and browser access verified on 2026-12-08.

## Milestone 1 — Persistence and post-management API

- [x] Add SQLAlchemy models for scheduled posts, LinkedIn credentials, and publish attempts.
- [x] Add SQLite database initialization.
- [x] Add create/list/cancel post endpoints.
- [x] Validate future scheduling times and reject blank content.
- [x] Restrict post access to the member identity in the server-side session.
- [x] Add health and configuration-status endpoints.
- [x] Add automated API tests.

**Evidence:** [GitHub Actions run #39](https://github.com/AbhishekRam7370/linkedin-post-scheduler/actions/runs/48089665161) completed successfully. Windows local verification also passed 15 tests; authenticated end-to-end persistence remains pending.

## Milestone 2 — LinkedIn OAuth and credential security

- [x] Add 3-legged OAuth authorization and callback routes.
- [x] Generate short-lived OAuth state and enforce server-side, atomic single-use consumption bound to the initiating browser session.
- [x] Exchange authorization codes server-side.
- [x] Retrieve the member subject through LinkedIn OpenID Connect userinfo.
- [x] Encrypt access tokens with Fernet before database persistence.
- [x] Keep secrets in environment configuration and ignore local .env files.
- [x] Require a registered HTTPS redirect URI in the application configuration.
- [ ] Configure a real LinkedIn Developer App and HTTPS development callback.
- [ ] Verify the app has the required OpenID and member-posting scopes.
- [ ] Complete a real OAuth round trip and confirm protected credential persistence.
- [ ] Demonstrate reconnect behaviour after token expiry/revocation.

**Status:** OAuth implementation is present; provider approval, real credentials, and a real authorization round trip are not verified. Programmatic refresh-token eligibility is not assumed.

## Milestone 3 — Scheduling and background publishing

- [x] Add an APScheduler background worker.
- [x] Query due posts and atomically claim each row before network I/O.
- [x] Add a LinkedIn Posts API client with versioned request headers.
- [x] Persist successful provider IDs and publication timestamps.
- [x] Persist publish attempts and failure metadata.
- [ ] Verify a scheduled post is not published early in a local worker run.
- [ ] Verify worker restart/recovery behaviour.
- [ ] Verify a real member post after LinkedIn grants the required access.

**Status:** Core worker and API client are implemented. Real LinkedIn publishing and end-to-end timing remain unverified.

## Milestone 4 — Reliability and duplicate protection

- [x] Classify explicit HTTP 429 and 5xx responses as retryable.
- [x] Add bounded exponential retry delays.
- [x] Persist attempt count and next retry time.
- [x] Use a conditional database state update to prevent two workers from claiming the same scheduled row.
- [x] Hold ambiguous network outcomes for reconciliation instead of blindly resending.
- [x] Add automated tests for successful provider response handling, HTTP 429 retry classification, worker publication, retry scheduling, uncertain outcomes, concurrent claims, and single-use OAuth state under concurrency.
- [ ] Add a deterministic concurrent-worker claim test.
- [ ] Verify retry exhaustion and permanent provider errors.
- [ ] Define and demonstrate the manual reconciliation procedure for uncertain remote outcomes.

**Status:** Existing retry, conditional-claim, ambiguous-outcome and mocked concurrency tests pass. Permanent-error classification, retry-exhaustion verification, crash recovery and manual reconciliation remain outstanding. Exactly-once publication is not claimed.

## Milestone 5 — Verification, documentation, and handover

- [x] Add a pytest suite and GitHub Actions workflow.
- [x] Document Windows setup, environment variables, API routes, and limitations in README.
- [x] Add an initial responsive browser interface.
- [x] Confirm a successful GitHub Actions run with 15 passing tests (run #39).
- [ ] Remove or resolve remaining deprecation warnings where practical.
- [x] Verify local installation and startup on the candidate's Windows computer.
- [ ] Complete a real LinkedIn OAuth and publishing demonstration if access is granted.
- [ ] Review the complete implementation and explain its trade-offs before submission.

**Status:** CI and local Windows setup are verified. Real LinkedIn integration, final security review and demonstration evidence remain pending.

## Definition of done

The project is ready for handover only after the candidate has pulled the branch, run it locally, reviewed the code, and can explain the OAuth, database, scheduler, retry, and duplicate-risk decisions. A green CI run is useful evidence but does not replace local or provider verification.

## Local Windows verification update — 2026-12-08

This addendum supersedes earlier statements that local Windows startup had not been verified.

- M0: Windows setup, dependency installation, application startup and homepage access verified.
- M1: Database initialization and unauthenticated access protection verified; real authenticated persistence remains pending.
- M2: Real LinkedIn OAuth remains pending.
- M3: Mocked worker tests pass; real publishing and future-post timing verification remain pending.
- M4: Existing retry, uncertain-outcome and concurrency tests pass, but permanent-error handling and crash recovery remain incomplete.
- M5: Local pytest result is 15 passed with one Starlette/HTTPX deprecation warning. GitHub Actions run #39 completed successfully.

Detailed evidence and limitations are recorded in [LOCAL_VERIFICATION.md](LOCAL_VERIFICATION.md).

# Project Plan and Milestone Checklist

This plan is a work tracker for the assignment. A checklist item is not complete merely because it is documented; completion requires candidate implementation and verification.

## Milestone 0 — Assignment baseline and repository setup

- [x] Confirm repository and default branch.
- [x] Record assignment scope and current implementation status.
- [x] Draft architecture and database-design documents.
- [x] Document the proposed project structure and module responsibilities.
- [x] Document Windows setup, environment configuration, and repository security practices.
- [ ] Candidate reviews this plan against the original HR assignment PDF and confirms the requirements match the supplied assignment.
- [ ] Candidate creates the local Python environment and initial project structure.
- [ ] Candidate adds dependency and configuration files.
- [ ] Candidate verifies the application starts locally.
- [ ] Candidate adds safe configuration examples and confirms secrets are excluded from Git.

**Acceptance evidence:** candidate-verified repository tree, dependency list, safe example configuration, successful local startup instructions, and candidate explanation of the chosen structure. The remote documentation is prepared; local setup and application startup remain unverified.

## Milestone 1 — Persistence and post-management API

**Documentation prepared:** [M1 API contract](M1_API_CONTRACT.md) and [database design](DATABASE_DESIGN.md). Implementation and candidate-run verification remain pending.

- [ ] Implement the database schema and persistence layer.
- [ ] Support creating a post with content and a future scheduled date/time.
- [ ] Validate required content and reject invalid/past scheduling times.
- [ ] Provide a way to list and inspect saved posts and their statuses.
- [ ] Persist state changes across application restarts.
- [ ] Handle database errors without losing or misreporting post state.

**Acceptance evidence:** candidate-run tests or reproducible manual checks for valid input, invalid input, persistence, and state retrieval.

## Milestone 2 — LinkedIn OAuth and credential security

**Documentation prepared:** [M2 OAuth guide](M2_LINKEDIN_OAUTH.md) and [security guide](SECURITY_AND_CONFIGURATION.md). Implementation and provider access verification remain pending.

- [ ] Implement the approved LinkedIn OAuth flow.
- [ ] Validate OAuth state and handle authorization errors.
- [ ] Request only the permissions required for the member-posting use case.
- [ ] Store credentials securely; do not store plaintext tokens.
- [ ] Keep client secrets and encryption keys outside source control.
- [ ] Handle expired, revoked, or unavailable credentials clearly.

**Acceptance evidence:** candidate-run OAuth walkthrough, redacted logs/configuration, and explanation of token protection and permission choices.

## Milestone 3 — Scheduling and background publishing

**Documentation prepared:** [M3 scheduler and publishing guide](M3_SCHEDULER_AND_PUBLISHING.md). Implementation and live API verification remain pending.

- [ ] Implement an application-owned scheduler/worker.
- [ ] Select due posts safely and claim work before publishing.
- [ ] Transition post states through `scheduled`, `processing`, and terminal states.
- [ ] Publish through the currently supported LinkedIn API.
- [ ] Persist the LinkedIn response identifier when available.
- [ ] Ensure the scheduler/worker can recover safely after a restart.

**Acceptance evidence:** a controlled test with a due post, a future post, a worker restart, and a successful LinkedIn test publication where API access permits.

## Milestone 4 — Reliability and duplicate protection

**Documentation prepared:** [M4 reliability and retry guide](M4_RELIABILITY_AND_RETRIES.md). Implementation and failure/concurrency verification remain pending.

- [ ] Define retryable versus non-retryable failures.
- [ ] Implement bounded retries with increasing delays.
- [ ] Record attempt count, next retry time, and a useful failure reason.
- [ ] Prevent multiple workers from claiming the same scheduled record concurrently.
- [ ] Handle uncertain publish outcomes (for example, a request timeout after LinkedIn may have accepted the post) without blindly creating a second publication.
- [ ] Make state transitions and logs auditable.

**Acceptance evidence:** candidate-run checks for transient failure, permanent failure, retry exhaustion, concurrent worker claims, and uncertain publication outcome.

## Milestone 5 — Verification, documentation, and handover

**Documentation prepared:** [M5 verification and handover guide](M5_VERIFICATION_AND_HANDOVER.md). Candidate-run test results, clean setup, and demo evidence remain pending.

- [ ] Run and record the candidate-authored test suite.
- [ ] Verify setup from a clean local environment.
- [ ] Complete README installation and run instructions.
- [ ] Document database schema and architecture.
- [ ] Document OAuth setup and required LinkedIn developer configuration.
- [ ] Document known limitations and operational/security considerations.
- [ ] Prepare a short demo walkthrough or recording if permitted.

**Acceptance evidence:** clean setup, test results, complete documentation, and a demo that does not expose secrets.

## Definition of done

A milestone is complete only when its acceptance evidence exists, the candidate can explain the implementation, and the result has been reviewed against the original assignment. Planning documents and GitHub issues do not count as implementation evidence.

## Suggested development order

Build and verify the smallest end-to-end vertical slice first: save a scheduled post, have a worker claim it when due, attempt publication, and persist the result. Then harden OAuth, retries, concurrency, and failure recovery without claiming guarantees the LinkedIn API does not provide.

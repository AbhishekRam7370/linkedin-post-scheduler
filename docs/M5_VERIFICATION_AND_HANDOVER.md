# M5 — Verification, Demo and Technical Handover

> This is a candidate-run checklist and interview preparation guide. It contains no test implementation and makes no claim that the application currently runs.

## 1. Clean-environment verification

Before handover, the candidate should verify the project from a clean clone or clean virtual environment, following the final README instructions.

Record:
- Python and dependency versions.
- Operating system and relevant environment details.
- Exact setup and startup commands.
- Database initialisation/migration command and result.
- Application health/startup result.
- Test command, pass/fail/skip counts, and known limitations.
- LinkedIn app product access and the exact scope granted (never record secret values).
- Whether a real publication demo was possible.

Do not report a test as passing unless it was run and its output was inspected. Do not claim LinkedIn integration works based only on mocked HTTP responses.

## 2. Functional verification matrix

| Area | Evidence to capture |
|---|---|
| Setup | Successful clean setup and documented dependency install |
| Post CRUD | Create, list and retrieve records; invalid payload handling |
| Persistence | Records remain after application restart |
| Time handling | Timezone-aware future/past/invalid timestamp behaviour |
| OAuth | State validation, callback success/error, granted scope and expiry handling |
| Token security | Encrypted-at-rest evidence and redacted configuration/logs |
| Scheduler | Future post not early; due post claimed and processed |
| LinkedIn API | Actual provider response and post identifier, if app access allows |
| Retry | Transient/permanent classification and bounded backoff |
| Concurrency | Two workers competing for one due post |
| Recovery | Restart during claim and ambiguous request outcome |
| Privacy | No secrets in repository, responses, logs, screenshots or demo |

Use candidate-authored tests and controlled manual checks. Redact all personal data and credentials from evidence.

## 3. Demo walkthrough (approximately 5–7 minutes)

1. Explain the assignment and the architecture in one minute.
2. Show local setup, configuration placeholders and how secrets are kept outside Git.
3. Start the API and show its health response.
4. Create a scheduled post with a future time and show it persisted as `scheduled`.
5. Show list/detail retrieval and validation of an invalid request.
6. Explain OAuth consent and token protection. Demonstrate the real flow only if LinkedIn app access is approved; otherwise clearly show the documented blocker.
7. Explain how the worker claims a due post and what a confirmed publish response means.
8. Demonstrate retry/failure handling using a safe controlled scenario.
9. Explain the timeout-after-dispatch ambiguity and why exactly-once publication is not promised.
10. Finish with test results, limitations and next steps.

Never show secrets, access tokens, authorization codes, raw environment files, or private user data on screen.

## 4. Interview explanation prompts

The candidate should be able to explain in their own words:
- Why the application owns the scheduler instead of LinkedIn.
- Why the API returns a persisted scheduled record rather than waiting for its publication time.
- How a database transaction and atomic claim prevent two local workers from processing one row.
- Why the remote publish request is made outside a long-running database transaction.
- How OAuth state mitigates callback CSRF.
- Why tokens are encrypted and why the key must be stored separately.
- Which LinkedIn product access and permission are required for member posting.
- Why the API version header must be maintained.
- Which failures are retryable and how backoff is bounded.
- Why a timeout after request dispatch is ambiguous and cannot safely be retried blindly.
- What the application does after a process crash.
- What is not implemented or not verified.

Do not memorise claims you cannot demonstrate. Explain trade-offs and limitations honestly.

## 5. Final repository hygiene

- [ ] README setup steps match commands verified from a clean environment.
- [ ] Architecture and database docs match the implementation, not just the initial proposal.
- [ ] Dependency versions are recorded and reproducible.
- [ ] No real secrets, local database files, logs or personal data are committed.
- [ ] Safe example configuration matches actual setting names.
- [ ] Git working tree and staged changes are reviewed before commit.
- [ ] Test results and limitations are accurately reported.
- [ ] Demo recording/screenshots are redacted.
- [ ] Each milestone is marked complete only when its acceptance evidence exists.

## 6. Final handover template

Fill this in only after running the project:

- Environment:
- Setup command and result:
- Startup command and result:
- Database initialisation result:
- Test command:
- Test summary:
- LinkedIn app access and granted permission:
- OAuth verification:
- Publication verification:
- Known limitations:
- Security review:
- Demo link/location:
- Commit or pull-request references:

## 7. Definition of handover

The assignment is ready for handover when a reviewer can clone it, follow the verified setup instructions, understand the architecture and schema, run the candidate-authored checks, and see an honest account of LinkedIn access limitations and delivery semantics. A polished README does not substitute for working software.

# M1 — Post Management API Contract

> Design contract only. No API routes, database models, migrations, or tests are implemented by this document. The candidate must author the application code and verify the behaviour independently.

## 1. M1 scope

M1 establishes the local persistence and post-management boundary before LinkedIn OAuth or background publication is introduced.

M1 should support:

- Creating a scheduled post with non-empty content and a future timestamp.
- Persisting the post and its initial `scheduled` state.
- Listing saved posts and retrieving one post by its identifier.
- Returning the persisted lifecycle status without allowing clients to set arbitrary internal states.
- Preserving records across application restarts.

Publishing to LinkedIn, OAuth, worker execution, retries, and encryption implementation belong to later milestones. M1 must not claim that a post is published.

## 2. Suggested HTTP surface

The candidate may choose equivalent route names, but should keep the contract consistent and documented.

| Method | Suggested path | Purpose | Expected success |
|---|---|---|---|
| POST | `/posts` | Create a scheduled post | `201 Created` |
| GET | `/posts` | List saved posts, newest first or by documented ordering | `200 OK` |
| GET | `/posts/{post_id}` | Retrieve one saved post | `200 OK` |
| GET | `/health` | Basic process/health check, if required | `200 OK` |

A missing post should return `404 Not Found`. Invalid request data should return a consistent validation response (commonly `422 Unprocessable Entity` in FastAPI). Database failures should produce a safe server error and a useful internal log entry, not a fabricated success response.

## 3. Create request

Illustrative request shape:

```json
{
  "content": "A candidate-authored LinkedIn post.",
  "scheduled_at": "2027-01-15T10:30:00+05:30"
}
```

Contract rules:

- `content` is required and must not be empty or whitespace-only.
- Preserve meaningful user-entered text; do not silently replace it.
- Define and enforce a maximum content length based on verified current platform/API constraints. Do not invent a limit.
- `scheduled_at` is required and must include an unambiguous timezone offset, or the API must document another explicit timezone policy.
- Reject malformed timestamps and timestamps that are in the past at the point of validation.
- Normalize the stored instant to UTC.
- The client must not supply `id`, `status`, `attempt_count`, `linkedin_post_id`, `published_at`, or internal error fields.

## 4. Create response

Illustrative response shape:

```json
{
  "id": 123,
  "content": "A candidate-authored LinkedIn post.",
  "scheduled_at": "2027-01-15T05:00:00Z",
  "status": "scheduled",
  "created_at": "2026-12-08T08:00:00Z",
  "updated_at": "2026-12-08T08:00:00Z"
}
```

The example identifier and timestamps are illustrative only. The actual response must use values returned from the database. Never return access tokens, client secrets, encryption keys, or credential ciphertext.

## 5. List and retrieve behaviour

- List only records the application is authorised to expose.
- Use a deterministic ordering, such as scheduled time then identifier, and document it.
- Consider pagination if the list can grow; do not fetch an unbounded collection by default.
- A detail response should use the same public field contract as the list response.
- Do not expose raw database exceptions or internal stack traces to clients.
- Do not claim that a post was sent to LinkedIn in M1. At this milestone, `scheduled` means persisted and awaiting later worker processing.

## 6. Lifecycle ownership

For M1, the server owns initial status assignment:

| Event | State |
|---|---|
| Post successfully saved | `scheduled` |
| Post selected for future worker execution (later milestone) | `processing` |
| Provider publication confirmed and result persisted (later milestone) | `published` |
| Permanent failure or retry exhaustion (later milestone) | `failed` |

Clients must not be able to set `processing`, `published`, or `failed` through the M1 create request. Later status changes must be driven by trusted application workflows.

## 7. Persistence and transaction expectations

- A successful create response is returned only after the database transaction commits.
- If persistence fails, do not return a successful post response.
- Use the selected ORM/database layer's parameterised operations.
- Apply the primary key and indexes justified by the database design.
- Keep database session/connection lifecycle explicit and bounded to each request or unit of work.
- Do not hold a database transaction open while waiting for future scheduled time or external network calls.
- Ensure timestamps are timezone-aware at the application boundary.

## 8. Error contract

Use a consistent, documented error shape. For example:

```json
{
  "detail": "scheduled_at must be in the future"
}
```

Expected categories:

| Condition | Suggested HTTP status | Notes |
|---|---:|---|
| Invalid or missing content | 422 | Validation error |
| Invalid or past schedule time | 422 | Validation error |
| Unknown post identifier | 404 | Not found |
| Database unavailable or transaction failure | 500 or 503 | Safe message; detailed server-side log |
| Unexpected application error | 500 | Never expose stack trace or secrets |

The candidate should align exact status codes and response bodies with the chosen framework and explain the decision.

## 9. M1 candidate verification checklist

These are acceptance scenarios, not AI-authored tests. The candidate should write and run their own checks.

- [ ] Valid post request returns a new identifier and `scheduled` status.
- [ ] Empty and whitespace-only content is rejected.
- [ ] Missing, malformed, timezone-naive (if disallowed), and past timestamps are rejected.
- [ ] A valid timezone-aware timestamp is stored and returned consistently.
- [ ] A created post can be retrieved by identifier.
- [ ] List endpoint returns persisted records in documented order.
- [ ] Unknown identifiers return not found.
- [ ] Client-supplied internal status/metadata cannot override server-owned values.
- [ ] Data remains available after application restart.
- [ ] Simulated database failure does not return a false success.
- [ ] API responses and logs contain no credentials or secret material.

Record actual commands, outputs, and limitations in the project tracker only after personally running them.

## 10. M1 exit criteria

M1 is complete only when candidate-authored persistence/API code exists, the database schema is applied through the chosen setup process, the scenarios above have been independently verified, and the candidate can explain request validation, transaction boundaries, timestamp handling, and status ownership.

This document alone does not satisfy M1 implementation or acceptance.

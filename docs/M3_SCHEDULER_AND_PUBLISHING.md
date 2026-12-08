# M3 — Scheduling and Background Publishing

> Design and acceptance guide only. No scheduler, worker, LinkedIn request, or publishing behaviour is implemented or verified.

## 1. Responsibility

The application owns scheduling. LinkedIn receives a create-post request when the application's worker decides a post is due; the application must not assume LinkedIn will hold a future post for this assignment.

A lightweight local prototype can use one application-owned scheduler process. Keep the API request path separate from waiting for future publication. If the scheduler is embedded in the API process, document its startup/shutdown lifecycle and prevent accidental multiple scheduler instances during development.

## 2. Candidate workflow

1. Query for posts whose status is `scheduled` and whose `scheduled_at` is due, or whose retry time is due under the later M4 policy.
2. Claim one eligible post with a database-atomic conditional update/transaction. A read followed by an unconditional update is not a safe claim.
3. Commit the claim and processing metadata before network I/O.
4. Create a durable publish-attempt record.
5. Load and decrypt the authorised member's token only for the outbound request.
6. Send the request to the currently supported LinkedIn Posts API.
7. Classify the provider response and persist the attempt outcome.
8. On confirmed acceptance, save the returned provider post identifier when available, set `published`, and record `published_at`.
9. On a known permanent failure, set `failed`. On a retryable failure, defer to M4 policy.
10. If the outcome is unknown, do not immediately send the same create request again; record the uncertainty for reconciliation.

## 3. LinkedIn Posts API integration notes

The current Posts API documentation describes the create endpoint as `POST https://api.linkedin.com/rest/posts`. It requires:
- `Authorization: Bearer ...`
- `Content-Type: application/json`
- `X-Restli-Protocol-Version: 2.0.0`
- `Linkedin-Version: YYYYMM`, using a currently supported version.

For a member-authored post, the author must represent the authenticated member in the format required by the current schema. The Posts API permission table identifies `w_member_social` for posting on behalf of an authenticated member. Do not copy an organization URN example into a member-posting request.

On successful create, the API documentation describes a `201` response and an `x-restli-id` response header containing the created post identifier. Treat the response as provider-specific and validate it before persisting.

The API version shown in a documentation URL is not a permanent constant. Before implementation and each release, check LinkedIn's current version/migration guidance and use a version that has not been sunset.

Official reference: [LinkedIn Posts API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api?view=li-lms-2026-09).

## 4. State transitions

| Current state | Event | Next state |
|---|---|---|
| `scheduled` | Atomic worker claim succeeds | `processing` |
| `processing` | Provider confirms post creation and result commits | `published` |
| `processing` | Known permanent error | `failed` |
| `processing` | Known retryable error and retry budget remains | `scheduled` with future `next_attempt_at` |
| `processing` | Remote outcome cannot be determined | Keep a recoverable processing/uncertain record and require reconciliation; do not blindly retry |
| `processing` | Worker crashes before request is sent | Recover only after determining the request was not dispatched |

The assignment's four public states should remain understandable. Store uncertainty as attempt metadata (and, if needed, a separate internal outcome/reconciliation flag) rather than falsely marking an unconfirmed post as published or failed.

## 5. Restart and process lifecycle

- Persist every claim before network I/O.
- Record a processing-start timestamp and, for a multi-worker design, a lease/owner identifier and lease expiry.
- On startup, inspect stale processing records.
- Do not automatically requeue every stale processing record: the previous worker may have sent the request before crashing.
- Distinguish a safely reclaimable job from an ambiguous remote outcome.
- Make scheduler startup idempotent within the process; ensure reloaders or multiple server workers do not create duplicate schedulers.
- Shut down cleanly and allow in-flight work to reach a recorded outcome where practical.

## 6. M3 acceptance checklist

Candidate-authored verification:
- [ ] Future posts are not processed early.
- [ ] Due posts can be claimed and processed.
- [ ] Two worker attempts cannot both successfully claim the same row.
- [ ] A successful provider response is persisted with provider ID and `published` state.
- [ ] Known permanent failure is recorded as `failed`.
- [ ] A worker restart does not silently lose scheduled posts.
- [ ] Stale processing records are handled according to whether dispatch is known or uncertain.
- [ ] API requests use the currently supported version and required headers.
- [ ] Tokens and post content are not leaked into logs.
- [ ] LinkedIn publication is demonstrated only if the app has actual permission and member consent.

## 7. Delivery guarantee

A database claim prevents duplicate local work; it cannot guarantee exactly-once publication at a remote service. A request can be accepted by LinkedIn while its response is lost. Explain this limitation honestly in the README and interview. Do not claim provider-side idempotency unless LinkedIn documents it for this operation and the implementation uses it.

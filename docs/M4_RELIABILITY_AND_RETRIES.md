# M4 — Reliability, Retries and Duplicate Protection

> Reliability design only. No retry loop, locking strategy, recovery process, or failure test is implemented or verified by this document.

## 1. Failure categories

Classify outcomes using the actual HTTP response, provider error body and transport exception. Do not retry every error.

| Category | Examples | Suggested handling |
|---|---|---|
| Confirmed success | Provider returns documented success and post ID | Persist ID and mark `published` |
| Permanent request error | Invalid payload, unsupported field, malformed author | Mark `failed`; fix data/configuration |
| Authentication/permission error | Expired/revoked token, missing product permission | Stop automatic retries; require reconnect or access correction |
| Rate limit | Provider rate-limit response | Respect documented retry guidance/headers; schedule bounded retry |
| Transient provider error | Temporary server-side failure | Bounded retry with increasing delay |
| Network failure before dispatch is known | Connection could not be established before request transmission | Retry only when transport semantics establish request was not sent |
| Ambiguous result | Timeout/reset after request may have reached LinkedIn | Mark attempt outcome `uncertain`; reconcile before any resend |

Do not classify solely by status code without considering provider-specific error details and whether the request could have been processed.

## 2. Bounded exponential backoff

A simple policy to evaluate and justify is:

`delay = min(max_delay, base_delay × 2^(attempt_number - 1)) + jitter`

Choose and document the base delay, maximum delay, maximum attempt count, and jitter range. These are application policy values, not LinkedIn guarantees. Respect any provider-supplied retry guidance where applicable. Avoid retry storms by adding bounded random jitter.

- Increment the attempt count only when an actual publish attempt is made.
- Persist the attempt before/with the work lifecycle so a crash does not erase history.
- Persist `next_attempt_at`; do not rely only on an in-memory sleep.
- Stop after the configured retry budget and mark the post `failed` with a sanitised reason.
- Do not automatically retry invalid content, invalid permissions, or other known permanent errors.

## 3. Local duplicate-claim protection

A worker should claim a row using one atomic database operation or transaction that checks eligibility and changes state only if the row is still eligible. The claim should include a lease/owner token or equivalent when multiple processes are supported.

A plain sequence of "select due rows" then "update row" without a conditional claim is race-prone.

The candidate must account for the selected database's concurrency semantics. SQLite is suitable for a simple local prototype but has write-concurrency limits; avoid implying it provides the same multi-worker behaviour as a production database without evidence.

## 4. Remote duplicate-publication risk

There are two distinct problems:

1. **Local duplicate claim:** multiple workers try to process one database row.
2. **Ambiguous external outcome:** LinkedIn may accept a create request, but the response may be lost before the application records success.

Solving the first does not solve the second. Unless the current LinkedIn API explicitly documents an idempotency key or another safe deduplication facility for post creation, do not invent one and do not promise exactly-once delivery.

For an ambiguous outcome:
- Record an `uncertain` attempt result and diagnostic metadata without storing secrets.
- Do not immediately retry the create request.
- Reconcile using a documented provider read capability only if the app has the required permission and the result can be reliably matched.
- If automated reconciliation is unavailable or inconclusive, surface the record for manual review.
- Explain the remaining duplicate risk in the project limitations.

## 5. Crash recovery

Persist enough information to decide what can be safely recovered:
- claim/lease identifier and expiry;
- processing start time;
- attempt start and finish time;
- whether the outbound request was dispatched, if that can be known;
- provider response ID when received;
- outcome category and sanitised error.

After a worker crash:
- A record claimed but definitely not dispatched may be eligible for safe requeue after lease expiry.
- A record whose request may have been dispatched is ambiguous; do not automatically send another create request.
- A record with confirmed provider success but failed local commit needs reconciliation, not blind republishing.

## 6. Audit and observability

Record structured events with post ID, attempt number, transition, elapsed time, outcome category and correlation identifier. Never log bearer tokens, client secrets, encryption keys, authorization codes, or full authorization headers. Avoid logging complete post text unless strictly required.

Use consistent state-transition rules so a late response from an old worker cannot overwrite a newer decision. Where leases are used, validate lease ownership before committing a result.

## 7. M4 candidate verification checklist

Candidate-authored scenarios:
- [ ] Transient failure retries with increasing bounded delays.
- [ ] Permanent content/auth/permission errors do not retry indefinitely.
- [ ] Retry budget exhaustion transitions to `failed`.
- [ ] Provider retry guidance is handled when applicable.
- [ ] Concurrent workers cannot both claim the same post.
- [ ] Expired lease recovery does not resend a possibly dispatched request.
- [ ] Simulated timeout-after-dispatch is recorded as uncertain and is not blindly retried.
- [ ] Confirmed success is not republished after a worker restart.
- [ ] Logs are useful but contain no secrets.
- [ ] All attempts and state transitions can be explained from persisted records.

## 8. Exit criteria

M4 is complete only after the candidate demonstrates retry classification, bounded persisted backoff, concurrent-claim protection, crash recovery and an explicit ambiguous-outcome policy. A checklist or design document is not implementation evidence.

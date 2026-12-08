# Proposed Database Design

> Conceptual schema only. It is not an applied migration or a verified implementation. The candidate should adapt it to the ORM and database actually selected.

## 1. scheduled_posts

| Column | Suggested type | Purpose |
|---|---|---|
| id | Integer / UUID, primary key | Internal post identifier |
| content | Text, not null | Text to publish |
| scheduled_at | Timestamp with timezone, not null | Intended publication instant |
| status | String / enum, not null | `scheduled`, `processing`, `published`, or `failed` |
| attempt_count | Integer, default 0 | Number of publish attempts |
| next_attempt_at | Timestamp with timezone, nullable | Earliest retry time after a retryable failure |
| linkedin_post_id | String, nullable | Provider identifier returned after successful publication, if supplied |
| last_error | Text, nullable | Sanitized summary of the latest failure |
| created_at | Timestamp, not null | Record creation time |
| updated_at | Timestamp, not null | Last state/record update time |
| processing_started_at | Timestamp with timezone, nullable | Helps detect work interrupted by a crash |
| published_at | Timestamp with timezone, nullable | Time successful publication was recorded |

Recommended indexes:
- `(status, scheduled_at)` for due scheduled posts.
- `(status, next_attempt_at)` for posts awaiting retry.
- Unique primary key on `id`.

## 2. linkedin_credentials

| Column | Suggested type | Purpose |
|---|---|---|
| id | Integer / UUID, primary key | Credential record identifier |
| member_subject | String, not null | LinkedIn member identifier or stable subject reference |
| access_token_ciphertext | Text / binary, not null | Encrypted access token |
| expires_at | Timestamp with timezone, nullable | Known expiry time, if provided |
| scopes | Text / JSON, nullable | Granted scopes for diagnostics |
| created_at | Timestamp, not null | Record creation time |
| updated_at | Timestamp, not null | Last credential update |

Security requirements:
- Encrypt the token before storing it.
- Keep the encryption key in environment/deployment secret configuration, never in the database beside the ciphertext or in Git.
- Do not store client secrets in this table.
- Avoid returning ciphertext or plaintext tokens through API responses or logs.
- If the assignment only supports one local member account, explain that assumption and avoid overengineering multi-tenancy.

## 3. publish_attempts (recommended)

| Column | Suggested type | Purpose |
|---|---|---|
| id | Integer / UUID, primary key | Attempt identifier |
| post_id | Foreign key to scheduled_posts.id | Post being published |
| attempt_number | Integer, not null | Sequential attempt number |
| started_at | Timestamp with timezone, not null | Attempt start |
| finished_at | Timestamp with timezone, nullable | Attempt completion |
| outcome | String, not null | success, retryable_error, permanent_error, or uncertain |
| http_status | Integer, nullable | Provider HTTP status, if available |
| error_summary | Text, nullable | Sanitized error detail |

Recommended constraint: unique `(post_id, attempt_number)`.

## State and transaction guidance

1. Create the post in `scheduled` state.
2. When due, claim it using an atomic database operation that only succeeds if it is still eligible.
3. Commit the claim before making the external network request; do not hold a database transaction open during a slow API call.
4. Record the attempt and its outcome.
5. On confirmed success, persist the provider identifier (if available) and set `published`.
6. On retryable failure, keep the record eligible for retry and set `next_attempt_at` according to the bounded backoff policy.
7. On permanent failure or retry exhaustion, set `failed`.
8. Treat a timeout with unknown provider outcome separately from a confirmed failure.

## Time handling

Store timestamps as timezone-aware instants, preferably normalized to UTC. Convert user-entered local times using an explicit timezone. Reject ambiguous or nonexistent local times unless the UI/API has a documented disambiguation policy. Display timestamps in the user's chosen timezone.

## Scope note

This schema is intentionally small and suitable for an assignment prototype. It does not imply that migrations, encryption, constraints, indexes, or state transitions have been implemented.

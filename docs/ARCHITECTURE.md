# Architecture Overview

> This is a proposed design, not a description of implemented or verified components. Adjust it when the candidate makes and tests the actual design decisions.

## High-level components

1. **Web/API layer** — accepts user actions, validates post content and schedule times, and exposes post status.
2. **Persistence layer** — stores posts, scheduling metadata, publication attempts, and protected credentials.
3. **Scheduler/worker** — periodically finds due work, claims a post, and invokes the publishing service.
4. **LinkedIn integration** — performs the OAuth exchange and sends versioned requests to LinkedIn's supported Posts API.
5. **Credential protection** — encrypts sensitive tokens before persistence and obtains encryption material from deployment configuration, not source code.
6. **Logging and error handling** — records operational events without logging access tokens, client secrets, or full sensitive payloads.

## Conceptual flow

```mermaid
flowchart TD
    U[User] --> API[FastAPI application]
    API --> AUTH[LinkedIn OAuth integration]
    AUTH --> VAULT[Protected token storage]
    API --> DB[(Database)]
    API -->|Create scheduled post| DB
    WORKER[Scheduler / background worker] -->|Find due posts| DB
    WORKER -->|Claim post| DB
    WORKER --> PUB[LinkedIn publishing service]
    VAULT --> PUB
    PUB --> LI[LinkedIn Posts API]
    PUB -->|Result / error| DB
    API -->|Read status| DB
    WORKER --> LOG[Structured application logs]
    API --> LOG
```

## Post lifecycle

- `scheduled`: post is saved and waiting for its scheduled time.
- `processing`: a worker has claimed the post and is attempting publication.
- `published`: LinkedIn accepted the publication request and the application recorded the successful response.
- `failed`: the application stopped retrying or determined the failure is not retryable.

A post should not be moved to `published` merely because a request was sent. The application must evaluate and persist the API response.

## Scheduling and concurrency

The scheduler is application-owned; LinkedIn does not schedule a post on behalf of this application. The worker should claim a due record using a database-safe conditional state transition or equivalent transaction so two worker processes cannot both act on the same row.

A local single-process scheduler may be sufficient for a small assignment demo. If multiple application/worker processes are introduced, the candidate must explain how they coordinate and why the chosen database locking/claim strategy is safe.

## Retry and delivery semantics

Retries should be bounded and use increasing delays. Retry only failures classified as transient. Authentication/permission errors, invalid content, and other permanent errors should be surfaced rather than retried indefinitely.

There is an important distributed-systems limitation: if LinkedIn accepts a post but the response is lost, the application may not know whether publication occurred. A local database lock prevents concurrent workers from claiming one row, but does not by itself guarantee exactly-once publication at LinkedIn. The candidate should record uncertain outcomes and avoid blindly resending them. Only claim provider-side idempotency if the currently documented LinkedIn API explicitly supports it for this operation.

## Security boundaries

- OAuth state must be validated to protect the authorization callback.
- Request only the currently required member-posting permission.
- Protect tokens at rest and keep encryption keys outside the repository.
- Redact authorization headers, tokens, client secrets, and sensitive post content from logs.
- Use HTTPS for deployed callback and application endpoints.
- Do not commit real credentials or production user data.

## Operational questions to resolve during implementation

- Does the worker run in the same process as the API or as a separate process?
- How are due posts claimed atomically?
- What happens to a post left in `processing` after a process crash?
- How is an ambiguous publish timeout represented and reconciled?
- How are token expiry and revocation handled?
- What is the maximum retry count and delay policy, and how is it justified?

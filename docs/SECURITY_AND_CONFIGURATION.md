# Security and Configuration Guide

This document records security requirements and candidate decisions for the assignment. It does not implement security controls or certify the application as secure.

## 1. Configuration principles

- Read configuration from environment variables or a local, untracked environment file.
- Keep configuration parsing in one well-defined application boundary.
- Validate required settings at startup and fail with a clear, non-secret error when required values are missing.
- Use separate credentials for local development and any permitted demonstration environment.
- Do not commit a real `.env`, client secret, access token, refresh token, encryption key, or password.

A safe `.env.example` should contain only the variable names and explanatory placeholders required by the candidate's implementation. Do not put real credentials or realistic-looking secrets in it.

## 2. Suggested configuration categories

The final names and required/optional status must match the candidate's implementation.

| Category | Example purpose | Handling |
|---|---|---|
| Application | Environment name, debug mode | Debug mode off for any shared demo |
| Database | Local database URL/path | Keep private data out of committed database files |
| LinkedIn OAuth | Client ID and client secret | Secret values supplied only through local configuration |
| OAuth callback | Registered redirect URI | Must exactly match the value configured with LinkedIn |
| Token protection | Encryption key or key reference | Keep outside source control; restrict access |
| Scheduling | Poll interval, retry limits | Validate numeric ranges and document defaults |
| Logging | Log level and output destination | Never log secrets or full authorization headers |

## 3. LinkedIn OAuth security checklist

The candidate must verify the currently supported LinkedIn developer documentation and the app's actual product access before choosing scopes or endpoints.

- [ ] Register the application and configure the exact redirect URI.
- [ ] Use an unpredictable OAuth `state` value and validate it on callback.
- [ ] Reject callbacks with missing, mismatched, expired, or reused state.
- [ ] Request only the permissions actually needed for the assignment.
- [ ] Validate OAuth errors and handle user cancellation.
- [ ] Do not place client secrets or access tokens in browser-visible responses.
- [ ] Avoid logging authorization codes, access tokens, refresh tokens, or HTTP authorization headers.
- [ ] Define how tokens are encrypted at rest and how the encryption key is protected.
- [ ] Handle expiry, revocation, and re-authorization without exposing credentials.
- [ ] Confirm the exact LinkedIn API version, request headers, endpoint, and permission requirements against official current documentation before implementation.

Do not assume that a LinkedIn app automatically has access to member-posting permissions. Product access and approval may constrain the demonstration.

## 4. Token storage

A token should not be stored in plaintext in a database, source file, issue, log, or screenshot.

The candidate should be able to explain:

- Which encryption mechanism is used.
- Where the encryption key is stored and how it is loaded.
- Which code paths can decrypt a token.
- How key loss or rotation is handled.
- How tokens are deleted or invalidated when access is revoked.

Encryption is only useful if the key is protected separately from the encrypted data. Do not commit the key beside the database.

## 5. Web/API input protections

- Validate post text for required content and documented platform limits.
- Validate scheduled timestamps and reject invalid or past times according to a clear policy.
- Do not trust client-provided user IDs, post states, or publication results.
- Use parameterised database operations through the chosen ORM/database layer.
- Apply reasonable request size limits and handle malformed input.
- Return safe error messages; keep internal exception details in controlled logs.
- Restrict CORS and debug features if a browser client is introduced.

## 6. Publishing and duplicate risk

Preventing two workers from selecting the same database row is not the same as guaranteeing exactly-once publication at LinkedIn.

A network timeout can happen after the remote platform accepted a post but before the application received the response. The candidate should distinguish:

1. **Claim duplication:** Two local workers attempt the same scheduled record.
2. **Request retry duplication:** The application resends a publish request whose first outcome is unknown.
3. **Remote duplication:** The platform receives and publishes more than one create request.

Use a durable claim/lease or equivalent concurrency control for local work. For uncertain remote outcomes, do not blindly retry a create request. Record the outcome as uncertain, reconcile where supported, and explain any remaining limitation. Do not claim exactly-once delivery unless the platform provides and the implementation uses a documented idempotency mechanism.

## 7. Logging and privacy

Log operational events such as post ID, state transition, attempt number, elapsed time, and a sanitised error category. Avoid logging:

- OAuth client secrets or access/refresh tokens.
- Authorization headers or callback query strings containing codes.
- Encryption keys.
- Full personal data or post content unless strictly needed and explicitly justified.

Keep logs useful for debugging but safe to share during review.

## 8. Repository hygiene

Before every commit:

- [ ] Confirm `.env` is ignored.
- [ ] Confirm the safe example file contains placeholders only.
- [ ] Inspect staged files and diffs.
- [ ] Search changed files for accidental credentials.
- [ ] Keep local database files and generated logs out of commits unless a deliberate, sanitised fixture is needed.

If a real secret is exposed, revoke or rotate it immediately. Removing it from the latest version does not undo the exposure in Git history.

## 9. Candidate security review evidence

The candidate should record only evidence they have personally verified:

- Redacted configuration example.
- Reviewed ignore rules and staged Git diff.
- Explanation of token encryption and key separation.
- OAuth state-validation walkthrough.
- Sanitised logs from success and failure paths.
- Explanation of concurrency and uncertain publish outcomes.

This checklist is not a security audit or a guarantee of production readiness.

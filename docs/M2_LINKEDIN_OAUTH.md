# M2 — LinkedIn OAuth and Credential Security

> Implementation guide only. No OAuth route, token exchange, encryption, or LinkedIn connection has been implemented or tested. The candidate must write and verify the application code.

## 1. Scope and access prerequisite

Use LinkedIn's **3-legged OAuth authorization-code flow** because the application publishes on behalf of a signed-in member. A LinkedIn Developer application and access to the relevant product/permission are prerequisites. Do not assume approval is automatic.

For a member-authored post, LinkedIn's Posts API documentation identifies `w_member_social` as the permission to post on behalf of an authenticated member. Request only permissions actually required and shown as available for the registered app. Do not request organization permissions unless the assignment explicitly expands to company-page posting.

Official references:
- [LinkedIn Authorization Code Flow (3-legged OAuth)](https://learn.microsoft.com/en-us/linkedin/shared/authentication/authorization-code-flow)
- [LinkedIn Posts API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api?view=li-lms-2026-09)
- [LinkedIn OAuth authentication overview](https://learn.microsoft.com/en-us/linkedin/shared/authentication/authentication)

Verify these pages and the app's Developer Portal access again immediately before implementation; API versions, product access and permissions can change.

## 2. Expected authorization sequence

1. Register the app in LinkedIn Developer Portal and configure the exact callback URL.
2. Generate a cryptographically unpredictable, single-use `state` value and bind it to the user's browser session.
3. Redirect the browser to LinkedIn's authorization endpoint with response type `code`, client ID, exact redirect URI, state, and approved scope(s).
4. On callback, handle provider error/cancellation first. Compare returned state with the stored value using a safe comparison and reject missing, mismatched, expired or already-used state.
5. Exchange the short-lived authorization code server-to-server at LinkedIn's token endpoint using form-encoded parameters. Never expose the client secret to browser code.
6. Validate the token response, granted scope and expiry metadata; do not assume optional fields are present.
7. Encrypt the access token before database persistence. Store expiry and granted scopes as metadata where appropriate.
8. Redirect to a safe application page without putting codes or tokens in the URL.

LinkedIn's current documentation describes the authorization URL as `https://www.linkedin.com/oauth/v2/authorization` and the token exchange URL as `https://www.linkedin.com/oauth/v2/accessToken`. Use the official docs for exact parameters and current requirements.

## 3. State and callback protections

- Use high-entropy random state, not a predictable user ID or timestamp.
- Store state server-side or in a protected, integrity-checked session with a short expiry.
- Make state single-use; consume it after successful validation.
- Bind the callback to the initiating browser/session.
- Reject callbacks with absent, altered, expired or replayed state.
- Do not log authorization codes or callback query strings.
- Validate and safely handle `error` and `error_description` callbacks.
- Keep redirect URI exact and consistent between Developer Portal, authorization request and token exchange.

## 4. Token lifecycle and storage

- Encrypt tokens at rest using a well-reviewed authenticated-encryption mechanism; do not design a home-grown cipher.
- Store the encryption key separately from the database and repository, through local secret configuration for development and a proper secret store for deployment.
- Restrict decryption to the smallest code path that needs to call LinkedIn.
- Never return token values or ciphertext from post-management endpoints.
- Record token expiry based on the provider response, not a hardcoded assumption.
- Handle expiry, revocation, invalid-token responses and reauthorization explicitly.
- Do not assume every app is eligible for programmatic refresh tokens. LinkedIn documentation says refresh-token availability is limited to selected partners; verify actual app eligibility before designing around it.
- Plan for tokens of at least 1,000 characters as LinkedIn's OAuth documentation recommends accommodating token growth.
- Define key rotation and what happens if the encryption key is lost.

## 5. Suggested internal boundaries

Keep OAuth responsibilities separate from post CRUD and publishing:
- Authorization-start operation: creates state and returns/redirects to provider authorization URL.
- Callback operation: validates state and exchanges the code.
- Credential service: encrypts, stores, retrieves and deletes credential material.
- LinkedIn client: attaches the bearer token only to server-side requests.
- Post API: never accepts tokens or secrets from ordinary post payloads.

These are responsibilities, not prescribed filenames or source code.

## 6. M2 acceptance checklist

Candidate-authored verification scenarios:
- [ ] Authorization URL contains only configured client ID, exact callback, approved scopes and generated state.
- [ ] Missing, mismatched, expired and reused state are rejected.
- [ ] User cancellation/provider errors are handled without storing credentials.
- [ ] Valid callback exchanges code server-side and handles token errors.
- [ ] Granted scopes and expiry are interpreted from actual provider response.
- [ ] Token ciphertext is persisted; plaintext token is not stored in the database.
- [ ] Encryption key is not stored beside ciphertext or committed to Git.
- [ ] API responses, logs, exceptions and screenshots do not expose secrets.
- [ ] Expired/revoked token produces a clear reconnect path.
- [ ] A successful authorization is verified with a permitted minimal LinkedIn API call, where app access allows it.

## 7. Exit criteria and limitations

M2 is complete only after the candidate demonstrates an actual permitted OAuth round trip, state validation, protected token persistence and safe failure handling. If LinkedIn product access is not approved, document the blocker and demonstrate the OAuth-independent application paths without claiming LinkedIn integration works.

**Official documentation:** [Authorization Code Flow](https://learn.microsoft.com/en-us/linkedin/shared/authentication/authorization-code-flow) · [Posts API permissions](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api?view=li-lms-2026-09)

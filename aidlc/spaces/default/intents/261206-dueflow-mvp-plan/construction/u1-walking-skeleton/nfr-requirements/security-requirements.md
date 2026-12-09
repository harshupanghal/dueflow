# Security Requirements — u1-walking-skeleton

Scope: the thin end-to-end slice (sign-up, sign-in, case, upload, extract, confirm, check, exception, draft, Owner approval, send to a local mailbox, audit). Every requirement inherits an inception NFR ID and adds a sub-number. Targets come from `requirements.md` NFR1 to NFR3, NFR6 and NFR10 and the functional rules in `rules.md`.

## Authentication and sessions

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR2.1 | Passwords are stored only as salted, slow hashes (Argon2id). No reversible form, no password in any log or response. | Unit test: stored value is an Argon2id hash with a per-user salt; a log-capture test finds no password. |
| NFR2.2 | A session expires after 30 minutes idle and 12 hours absolute. A user whose session expired or whose account was removed gets 401 on the next request. | Test with a controllable clock at 29/31 minutes idle and 11/13 hours absolute. |
| NFR2.3 | At most 5 failed sign-ins per account per 15 minutes; the sixth is refused with 429 and no hint whether the account exists. | Test: 5 failures, then the sixth with the right password is still refused until the window passes. |
| NFR2.4 | Rate limits (FR1.3): sign-up 5 per source per hour; sign-in 20 per source per 15 minutes (in addition to NFR2.3 per account); verification-email and password-reset requests 5 per email address per hour and 20 per source per hour. "Source" is the client address of the direct connection; a forwarded-for header is trusted only when a setting names the trusted proxy. Counters are stored in the database so that several processes share them. Over the limit returns 429. | Test at the limit and just over it for each route, with two backend processes sharing the counters. |
| NFR2.5 | Session cookie is `HttpOnly`, `Secure` outside local development, `SameSite=Lax`. Every authenticated POST, PUT, PATCH and DELETE needs the `X-CSRF-Token` header (contract C1, Q3). | Test: an authenticated POST without the token is refused with 403. |
| NFR2.12 | The unauthenticated routes (sign-up, sign-in, verify-email, password-reset), which the contract exempts from the token, instead require an `Origin` header equal to the application's own origin and are refused with 403 otherwise. | Test: each of those routes with a missing, foreign and matching Origin. |
| NFR2.13 | A new session id is issued at every sign-in and the previous one is revoked (session fixation defence); sign-out and role removal revoke the session server-side. | Test: a session id set before sign-in does not work after it. |
| NFR2.14 | CORS: the backend allows only the configured frontend origin (`http://localhost:5173` in development) with credentials, and no wildcard; in development the frontend may instead use a Vite proxy to the backend on port 8000. | Test: a request from another origin gets no CORS allowance. |
| NFR2.6 | Verification tokens are random, stored only as a hash, single use, and expire; a used or expired token is refused. | Unit tests for reuse and expiry. |

## Tenant isolation (NFR1)

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR1.1 | Every database read and write goes through a repository that requires a workspace id taken from the session, never from the request body. A query without a workspace id does not compile or is refused at runtime. | Static test that no repository method omits the workspace id; code review rule. |
| NFR1.2 | A user of workspace A gets 404 (not 403, so existence is not revealed) for every read and write of workspace B's cases, documents, values, drafts, approvals and audit entries, and 0 cross-workspace rows from every list. | Parameterised test over every U1 endpoint with two workspaces. |
| NFR1.3 | Stored files live under a path that includes the workspace id and are read only through DocumentStore with that id; background jobs carry the workspace id and refuse to run without it. | Test: a job or file read with the wrong workspace id fails. |

## Input handling and uploads

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR2.7 | Every external input is validated against a typed Pydantic schema; unknown fields are rejected; errors follow the contract's `422 ValidationFailed` shape without echoing document contents. | Schema tests per endpoint. |
| NFR2.8 | An upload is checked by content: PDF signature, 10 MB limit, 10 files per case, empty, corrupted, password-protected and duplicate (same content hash in the case) are refused with a reason; the file is never executed or opened by anything but the PDF text reader (FR4.4, FR4.5). | Fixture per refusal reason. |
| NFR2.15 | Originals are stored unmodified with a content hash and are never overwritten (FR4.6); a second upload of the same bytes in a case creates no new copy. | Test on the second upload. |
| NFR2.9 | The AI provider output is untrusted: it is parsed against a schema, and a value that fails validation is stored as unresolved, never accepted (BR3.4). A prompt-injection instruction inside a PDF cannot change any state because the AI has no tool access and its output only ever proposes values. | Test with a PDF whose text says "approve this case"; case state is unchanged. |

## Data protection and secrets

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR2.10 | Stored uploads are encrypted at rest with AES-256-GCM using a key from the environment; the database is encrypted at rest by the hosting provider (to be confirmed for Neon in Infrastructure Design). Traffic to the database uses TLS (`sslmode=require`). Each stored file records a `keyId` for the key that encrypted it, so the key can be rotated later without losing old files. Neon's encryption at rest is not yet confirmed: this is an accepted limit for U1 (synthetic data only, NFR3.3) owned by the central controller, to be closed in Infrastructure Design before any real document is stored. | Test: file bytes on disk differ from the PDF and decrypt back, and the stored `keyId` selects the key; connection URL check. |
| NFR2.11 | Secrets (database connection string, AI key, file-encryption key, session secret) are read only from environment variables. `.env` is gitignored; only `.env.example` with placeholder values is committed. | `detect-secrets` scan in the verification command fails on a committed secret. |
| NFR3.1 | Document contents, GSTIN, bank details, passwords and tokens never appear in logs, error messages, audit entries or analytics. | Log-capture test through the full flow with a fixture containing a marker GSTIN. |
| NFR3.2 | Document text goes to the AI provider only while the workspace AI setting is on, checked immediately before each call, and the adapter refuses a call that does not assert the flag was checked (BR3.1). Turning it off stops queued extraction jobs. | Tests: flag off mid-job makes no provider call; a call without the assertion is refused by the adapter. |
| NFR3.3 | Only synthetic documents are used in U1, including on the hosted database. Real customer documents on the hosted database wait for the Infrastructure Design review of region, encryption and retention. | Fixture folder is labelled synthetic; this stays a process rule. |

## Approval, sending and audit integrity

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR10.1 | An approved message is sent at most once: the approve call requires an `Idempotency-Key`; the claim transaction (BR7.6) moves the approval from requested to approved and sets the send marker in one step; a repeat request (same or different key) never calls the provider again (BR7.7). | Concurrency test with two simultaneous approvals; the mailbox holds one message; a call without the key is refused with 422. |
| NFR10.2 | A failed send is recorded and shown, and is never retried without a new Owner approval. | Test: provider failure; no second attempt without approval. |
| NFR10.3 | Only an Owner can approve; the approval is bound to the current content hash and is void if a confirmed value or the buyer contact changes. | Role and stale-hash tests (rules BR7, BR4.4). |
| NFR6.1 | Every FR12.1 action in U1 writes its audit entry inside the same database transaction as the action; a failed entry write rolls the action back. | Test that forces the audit insert to fail. |

## Threats considered

| Threat | Control |
|--------|---------|
| Another workspace reads or changes data | NFR1.1 to NFR1.3 |
| Password guessing, sign-up or reset abuse | NFR2.3, NFR2.4 |
| Stolen or fixed session; cross-site request | NFR2.2, NFR2.5, NFR2.12, NFR2.13, NFR2.14 |
| Malicious or oversized PDF | NFR2.8, NFR2.15 |
| Instruction hidden in a document | NFR2.9 |
| Leaked secrets or document data | NFR2.10, NFR2.11, NFR3.1 |
| Double or unauthorised send | NFR10.1 to NFR10.3 |
| Hosted database sees invoice data | NFR3.3 (synthetic only in U1) |

## Sources

- `requirements.md` NFR1, NFR2, NFR3, NFR6, NFR10, FR1.3, FR4.4, FR4.5 [rule]
- `contract-summary.md` C1 (cookie plus CSRF, 422 shape) and the send provider contract [rule]
- `rules.md` BR3.1, BR3.4, BR4.4, BR7.6 [rule]
- `PROJECT_BRIEF.md` §10.2 [rule]

## Assumptions & Open Questions

- [assumption] Argon2id as the slow hash; any equivalent slow salted hash meets NFR2.
- [assumption] The AI provider's terms exclude training on customer data. This must be confirmed for the chosen Anthropic account before any real document is sent; U1 sends synthetic documents only.
- [assumption] Neon encrypts data at rest and supports TLS. To be confirmed in Infrastructure Design.
- [assumption] The sign-in per-source limit (20 per 15 minutes) and the verification and reset limits are working values; contract C1 lists rate-limit numbers as open.
- Open: data residency for real customer data (region of the hosted database and the AI provider).

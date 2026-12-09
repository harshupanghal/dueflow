# Security Design — u1-walking-skeleton

How each security requirement in `nfr-requirements/security-requirements.md` is met. This is design, not code: patterns, boundaries and decisions only. Names such as `WorkspaceScope` are logical and become modules in Code Generation.

## Decisions

| ID | Decision | Alternatives rejected | Why |
|----|----------|----------------------|-----|
| SD-1 | Tenant isolation by application-level scoping in one repository layer, proved by an automated two-workspace test matrix. PostgreSQL row-level security is not used in U1. | Row-level security from day one. | RLS needs a per-request database setting and complicates pooled connections (including Neon's pooler). It is a good second layer, so it is flagged for Infrastructure Design, which decides before real customer data is stored. Reversible: adding RLS later changes no API. |
| SD-2 | Server-side sessions in a `session` table (hashed id), not signed cookies or JWTs. | JWT in a cookie. | Idle expiry, revocation at sign-out and role removal, and a new id at sign-in are simple with a row; a JWT cannot be revoked before it expires. |
| SD-3 | Development uses a Vite proxy, so the browser sees one origin (`http://localhost:5173`) and `/v1` is forwarded to port 8000. CORS is still configured with an explicit allow-list. | Cross-origin calls with wildcard CORS. | Same-origin cookies and an exact Origin check, with no wildcard anywhere. |
| SD-4 | Rate limiting uses fixed windows kept in a database table. | In-memory limiter; Redis. | Several processes share the counters (NFR2.4) without a new service. A fixed window allows a short burst across a window edge (at most twice the limit); accepted for U1 and tightened with the U2 sign-in hardening. |

## Request pipeline

Every request passes the same ordered steps. A refusal at any step ends the request with the contract error shape and no document content.

```mermaid
flowchart LR
  A[Request id] --> B[Session load, if a cookie is present]
  B --> C[Origin check or CSRF check]
  C --> D[Source rate limit]
  D --> E[Schema validation]
  E --> F[Authorize role]
  F --> G[Service in one transaction, account and address rate limits]
  G --> H[Audit entry, same transaction]
```

Text fallback: request id, session load when a cookie is present, then the Origin check (unauthenticated routes) or the CSRF check (authenticated routes, which needs the session), the per-source rate limit, schema validation, the role check, then the service call inside one database transaction that also writes the audit entry. Limits keyed by the account or the email address need the validated body, so they run inside the service, before any password or token work.

## Authentication and sessions (NFR2.1 to NFR2.6, NFR2.12 to NFR2.14)

- **Password hash (NFR2.1).** Argon2id through `argon2-cffi` with its recommended low-memory profile, per-user random salt stored inside the hash string. When the email is unknown, a dummy verification runs so the response time does not reveal whether the account exists. No password ever reaches a log, an audit entry or a response.
- **Session (NFR2.2, NFR2.13).** At sign-in a random 256-bit id is issued; only its SHA-256 hash is stored with `idle_expires_at` (30 minutes, pushed forward on use, at most once a minute to avoid a write per request) and `absolute_expires_at` (12 hours, fixed). Any earlier session id is revoked at sign-in, and sign-out or removing a user revokes their rows. A missing, expired or revoked session gives 401.
- **Cookie (NFR2.5).** `dueflow_session`, `HttpOnly`, `SameSite=Lax`, `Secure` unless the setting `ENVIRONMENT=local`.
- **CSRF (NFR2.5).** A per-session random token is stored as a hash, returned in the `Me` body, and required in `X-CSRF-Token` on every authenticated POST, PUT, PATCH and DELETE; compared in constant time.
- **Origin check on pre-session routes (NFR2.12).** Sign-up, sign-in, verify-email and password-reset carry no session, so they require an `Origin` header exactly equal to a configured allowed origin (the same-origin case in SD-3) and otherwise get 403.
- **CORS (NFR2.14).** An allow-list of exact origins with credentials; no wildcard. Empty by default because the Vite proxy makes calls same-origin.
- **Verification tokens (NFR2.6).** 256-bit random, only the hash stored, single use, 24-hour expiry; a used or expired token is refused with one generic message.
- **Rate limits (NFR2.3, NFR2.4).** A `rate_counter` row per (hashed key, window start). The count is incremented with one `INSERT ... ON CONFLICT DO UPDATE ... RETURNING`, so concurrent processes cannot undercount. Keys: account (failed sign-ins, 5 per 15 minutes), source (sign-up 5 per hour, sign-in 20 per 15 minutes, verification-email and reset requests 20 per hour), address (verification-email and reset requests, 5 per hour). Sign-up, verification-email and reset requests always answer 202 with the same body and the same limits whether or not the address has an account, so none of them reveals that an account exists. Source is the direct client address unless a setting names a trusted proxy. The account counter counts attempts for unknown email addresses exactly as for known ones, so the moment the 429 begins does not reveal whether an account exists. The sixth failed sign-in is refused with 429 even when the password is right. The enumeration test covers sign-in, sign-up, verification-email and reset requests with a known and an unknown address and compares status, body and the point at which 429 starts. Old windows are deleted by the worker's housekeeping pass.

## Tenant isolation (NFR1.1 to NFR1.3)

- A `WorkspaceScope` value is built once per request from the session (never from the body, query or path) and is the only way to obtain a repository. Every repository method takes its workspace id from the scope and adds it to the query; there is no method that reads a tenant-owned table without it.
- A record of another workspace is "not found" (404), so existence is not revealed.
- Files sit under `<root>/<workspaceId>/<caseId>/<documentId>`; `DocumentStore` accepts only a scope and a document id, never a raw path.
- Every background job row carries `workspace_id` and the worker builds the scope from it; a job without one is refused and logged as an error.
- **Proof (NFR1.2):** a parameterised test iterates over the route table, so a new U1 endpoint without an isolation case fails the suite. A static test fails if a repository method has no scope parameter.

## Input handling and uploads (NFR2.7 to NFR2.9, NFR2.15)

- **Schemas (NFR2.7).** Every request body, query and path parameter has a Pydantic model with `extra="forbid"`; errors use the contract's `422 ValidationFailed` shape built from field names only, never echoing submitted text.
- **Upload pipeline (NFR2.8).** Stream to a temporary file counting bytes, stop at the limit plus one byte (10 MB), then in order: PDF signature check, parse with `pypdf` (refuse encrypted, corrupted, zero-page or no-text-layer files; refuse more than 20 pages, a U1 working limit), SHA-256, duplicate check inside the case, file-count check (10), then encrypt and store. The count and duplicate checks run only after the Case row is locked for the rest of the transaction, so two concurrent uploads to one case are serialized and cannot both pass them; the database also enforces a unique constraint on `(case_id, content_hash)` as the final guard. The file is never executed and only `pypdf` reads it.
- **Originals (NFR2.15).** Stored once, unmodified, with the hash; a second upload of the same bytes in a case is refused as a duplicate, so nothing is overwritten.
- **Prompt injection (NFR2.9).** The adapter gives the model the document text inside a clearly delimited data block with an instruction that it is data, requests a strict JSON schema, gives it no tools and no way to change state, and parses the reply with the schema. A value outside the schema is stored as unresolved (BR3.4). The only outcome of a hostile document is a wrong proposed value, which a human must still confirm (FR7); this is why confirmation is mandatory for money-affecting values.

## Data protection and secrets (NFR2.10, NFR2.11, NFR3.1 to NFR3.3)

- **File encryption (NFR2.10).** AES-256-GCM through `cryptography` with a fresh random 96-bit nonce per file from the operating system's random source (random nonces stay safe up to about four billion files per key; key rotation by `keyId` keeps U1 far below that). Each file is stored as `keyId | nonce | ciphertext+tag`, with the workspace id and document id as additional authenticated data, so a file copied into another workspace's folder fails to decrypt. Keys come from environment settings keyed by `keyId` (`FILE_KEY_<id>`); the current id is `FILE_KEY_CURRENT`. Rotation means adding a key and changing the current id; old files keep working.
- **Database in transit and at rest.** Connection strings require TLS (`sslmode=require`). Encryption at rest on Neon is the accepted limit recorded in the requirements (owner: central controller; closed in Infrastructure Design).
- **Settings and secrets (NFR2.11).** One settings object (`pydantic-settings`) reads environment variables. Secret fields use a secret type whose text form is masked, so logging the settings object never prints them. `.env` is gitignored; `.env.example` holds placeholders; `detect-secrets` runs in the verification command.
- **No contents in logs (NFR3.1).** Logging is deny-by-default: the logger accepts only an allow-list of field names (request id, route name, status, duration, ids, counts, error kind). Request and response bodies, headers, extracted text and email bodies are never passed to it. Audit details hold ids, field keys and hashes, not values or text.
- **AI gate (NFR3.2).** The adapter's only entry point requires a single-use `AiGateProof`. The gate module issues one by reading the workspace flag immediately before each provider attempt, including each retry (see the reliability design); the proof expires after 10 seconds and the adapter consumes it, so a call without a fresh proof raises. An import-boundary test makes the gate module the only issuer and the Extraction service the only importer of the adapter. Turning the flag off makes the worker fail queued jobs for that workspace (reason `ai_processing_off`) before any provider call.
- **Synthetic data only (NFR3.3).** The fixture folder is labelled synthetic. The app refuses to start against a hosted (non-local) database unless the environment explicitly sets `DATA_CLASS=synthetic`, which makes the person starting it acknowledge that only synthetic documents may be used there; no setting for real data exists in U1. This is an acknowledgement gate, not a detector of real documents: the control is the process rule that real documents wait for Infrastructure Design.

## Approval, sending and audit integrity (NFR10.1 to NFR10.3, NFR6.1)

- **Binding (NFR10.3).** The server computes `contentHash` = SHA-256 of a canonical JSON of the draft subject, body, the chosen contact's address, the cited exception ids and `caseContentVersion`. Approve recomputes it and compares with the request's hash and the stored hash; any mismatch is `hash_mismatch` (409). Only the Owner role may approve (authorize step).
- **Once only (NFR10.1).** `approve` requires an `Idempotency-Key` header (422 without). The claim transaction inserts the key row (unique per approval), moves the approval requested to approved by compare-and-set, and sets the send marker to pending; it commits before any provider call. Repeats return the stored first result or `approval_already_used`.
- **Failed sends (NFR10.2).** A failed attempt records `failed`, returns the case to checks-complete and needs a new approval.
- **Audit (NFR6.1).** `AuditRecorder.record` takes the open transaction as a required argument and writes inside it; services receive the recorder only together with the transaction object, so an audit entry cannot be written outside one. If the insert fails, the transaction rolls back and the action fails. A test forces the insert to fail.

## Security headers

Authenticated API responses carry `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`. Content-Security-Policy and other browser headers belong to whatever serves the built frontend and are set in Infrastructure Design.

## Sources

- `security-requirements.md` NFR1.1 to NFR1.3, NFR2.1 to NFR2.15, NFR3.1 to NFR3.3, NFR6.1, NFR10.1 to NFR10.3 [rule]
- `rules.md` BR1, BR2.3, BR3.1, BR3.4, BR7.6, BR7.7, BR10.1 [rule]
- `contract-summary.md` C1 (cookie, CSRF, Origin rule, error shapes) [rule]

## Assumptions & Open Questions

- [assumption] Argon2 parameters follow the library's recommended profile; they are tuned on the target host in Infrastructure Design.
- [assumption] The 20-page limit, 24-hour verification token life and one-minute session-touch interval are working values chosen here.
- Open: row-level security as a second isolation layer (SD-1), decided in Infrastructure Design.
- Open: whether the pooled Neon endpoint is used later for the API is decided in Infrastructure Design; U1 uses the direct endpoint for both processes.

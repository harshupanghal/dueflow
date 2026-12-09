# DueFlow MVP: Units of Work

Fifteen Units. Deployment (Q2 A): one backend application whose components are separate code modules, plus one separate frontend application; the contract between them is the only link (NFR8). Skeleton (Q3 A): U1 is the first Unit and runs the whole thin path. Unit names are fixed here; the order in which they are built is chosen in Delivery Planning, which this plan skips, so the order follows the dependency graph and your approvals in Construction.

## Unit table

| Unit ID | Directory | Kind | Size | Deployment | Components built or extended |
|---|---|---|---|---|---|
| U1 | u1-walking-skeleton | service | L | backend + frontend scaffold | thin versions of IdentityWorkspace, Case, DocumentStore, Extraction, ValidationRules, DraftApproval, EmailDelivery, AuditRetention |
| U2 | u2-identity-workspace | service | M | backend module | IdentityWorkspace |
| U3 | u3-audit-log | service | S | backend module | AuditRetention |
| U4 | u4-case-intake | service | M | backend module | Case (buyers, contacts, cases, replies), DocumentStore |
| U5 | u5-extraction | service | L | backend module | Extraction |
| U6 | u6-value-review | service | M | backend module | ValueReview |
| U7 | u7-validation-rules | library | M | backend module | ValidationRules |
| U8 | u8-exceptions-diagnosis | service | M | backend module | ExceptionDiagnosis |
| U9 | u9-email-delivery | service | M | backend module | EmailDelivery (including the sweeper) |
| U10 | u10-draft-approval | service | M | backend module | DraftApproval |
| U11 | u11-case-lifecycle-retention | service | L | backend module | Case lifecycle actions (accept, close, reopen, delete, owner resolution), Retention |
| U12 | u12-web-app-core | ui | L | frontend application | screens S1-S4a, S9-S11 |
| U13 | u13-web-review-approval | ui | L | frontend application | screens S5-S8 |
| U14 | u14-fixtures | spec | M | files in the repository | synthetic invoice packs and ground truth |
| U15 | u15-evaluation-harness | library | M | test tooling | evaluation harness and reports |

## Unit definitions

### U1 u1-walking-skeleton (service, L)
- **Description:** The thinnest working end-to-end slice, as the practices require. Creates the repository layout (separate frontend and backend), the API contract skeleton, local run and test commands, and a thin version of each piece on the path.
- **Responsibilities:** sign up and sign in with email and password (verification may use the local test mailbox); create a case; upload one clean PDF; run AI extraction on it (one provider call, one schema) with evidence; confirm values; run one deterministic check (PO against invoice quantity); create a draft; Owner approval; send into a local test mailbox; an audit entry for each step. Screens: sign-in, case page with upload, values, one check, one approval, in minimal form.
- **Boundaries:** it implements only that path. Google sign-in, invites, rate limits, line matching, other checks, retention, evaluation and the full interface are other Units. No real mail provider and no real customer document.
- **Case interface owned by U1:** besides the thin state moves on the path, U1 creates the Case operations that later Units call: request a transition, set the send marker (guarded by contentVersion), record the send outcome (sent, failed, unknown), list markers older than a timeout, and look up a saved BuyerContact. U1 includes simple versions and test doubles so U9 and U10 can be built without U11. U11 completes the remaining transitions (accept, close, reopen, request acceptance, deletion, Owner resolution of unknown sends); it does not change these signatures.
- **Preconditions:** the technology stack, the fresh-checkout install, run, lint, type-check and test commands, and the Construction Verification Command are approved first (NFR Requirements, Infrastructure Design, and your approval of the contracts). Code Generation does not start before that. To keep the slice small, the AI provider call sits behind an adapter with a recorded response used in tests, and email verification uses the local test mailbox.
- **Shared files (central controller only):** the backend wiring and router registry, the API contract files and generated types, the database migration folder layout, the workspace-context and permission hooks, the audit-write interface, the shared test helpers, and the frontend shell and route registry. U1 defines each as an add-only registration point: a later Unit adds its own file in its own module and one registration line, and never edits another Unit's file. A change to a shared file or to a contract is requested from the central controller, who makes or approves it before parallel work continues.
- **Implementation notes:** every later Unit extends modules that U1 created; workers must not edit U1's files outside their own component module or the registration points above. Tests for the check and the approval rule are written first.
- **Verification:** the Construction Verification Command, chosen with you before U1 is built, must run this whole path against the local test mailbox.

### U2 u2-identity-workspace (service, M)
- **Responsibilities:** Google sign-in, account linking after verification, password reset, session limits, rate limits, invites, roles, remove or demote with the last-Owner rule, AI processing setting with consent record, permission checks for every Owner-only action, workspace context for every request.
- **Notes:** tenant isolation tests (NFR1) start here and grow with each Unit.

### U3 u3-audit-log (service, S)
- **Responsibilities:** append-only audit store, entries in the same transaction as the action (ADR-011), Owner-only read with the authorized context, filters, no document contents.

### U4 u4-case-intake (service, M)
- **Responsibilities:** buyers and saved contacts, cases with PO reference, timeline events, buyer replies (text), upload rules (types by content, 10 MB, 10 files, duplicates, corrupted, password-protected), original storage with hash, document types, API-layer order for document changes (Case first, then DocumentStore).

### U5 u5-extraction (service, L)
- **Responsibilities:** versioned extraction schema, English and Hindi documents, evidence per value (document, page, quote, confidence), unresolved handling, AI processing off means no call, cost per run, buyer reply classification proposal.

### U6 u6-value-review (service, M)
- **Responsibilities:** confirmed values and corrections with history, money-affecting rules, bulk confirm at 0.90 or higher, line matching with manual path when AI is off, version checks for edit conflicts, readiness for checks, blocked-check message listing unconfirmed fields.

### U7 u7-validation-rules (library, M)
- **Responsibilities:** the full versioned rule set with exact decimals and one rounding rule, dates, partial delivery and similar flagged cases, cannot-determine results, stale detection from contentVersion. Pure code, 100% coverage.

### U8 u8-exceptions-diagnosis (service, M)
- **Responsibilities:** exceptions from check results, cited explanation statements (an uncited statement is dropped), cannot-determine and not-verified handling, AI-off behavior.

### U9 u9-email-delivery (service, M)
- **Responsibilities:** snapshot-based send with hash recheck, Owner check, saved-contact check, write-ahead pending attempt, at-most-once per approval, failure and unknown states, the 10-minute sweeper, mail provider adapter (a local test mailbox is the default). Uses the Case marker and BuyerContact operations created in U1 and U4 and does not define them.

### U10 u10-draft-approval (service, M)
- **Responsibilities:** drafts from confirmed exceptions with citations (template when AI is off), recipient proposal, Owner approval bound to hash and contentVersion, warnings that block or inform, rejection with reason, calls to EmailDelivery, marker updates.

### U11 u11-case-lifecycle-retention (service, L)
- **Responsibilities:** the remaining case state machine rows and refusals, accept, close, reopen, delete with confirmations, request acceptance, Owner resolution of unknown sends, the 90-day job, ordered idempotent purge across all components, deletion records.
- **Notes:** depends on every case-scoped Unit because it purges their data, and on U2 (permission checks for Owner-only actions) and U3 (deletion records). It completes the Case transitions that U1 did not create and keeps the signatures U1 defined.

### U12 u12-web-app-core (ui, L)
- **Responsibilities:** S1 sign-in and sign-up, S2 cases, S3 new case, S4 documents, S4a case actions, S9 timeline, S10 settings (users, buyers and contacts, AI processing), S11 audit log; global states; responsive behavior of those screens; keyboard and WCAG checks for them.

### U13 u13-web-review-approval (ui, L)
- **Responsibilities:** S5 review values with two panes, S5a line matching, S6 checks and exceptions, S7 drafts, S8 approvals; blocked and stale states; responsive behavior and accessibility of those screens.

### U14 u14-fixtures (spec, M)
- **Responsibilities:** 8 to 12 synthetic packs with human-written ground truth, covering the listed scenarios and Hindi text; rules for adding redacted real documents with written permission, stored outside the repository history.

### U15 u15-evaluation-harness (library, M)
- **Responsibilities:** run packs through extraction and diagnosis, report critical-field accuracy, exception precision and recall, evidence coverage, abstention, cost and time; Hindi reported separately; results kept apart from coverage.

## Sources

- `components.md`, `decisions.md` (ADR-001, ADR-007, ADR-009, ADR-011), `requirements.md`, `mockups.md`, `interaction-spec.md`.
- `team-practices.md` (walking skeleton, worktree per Unit), `units-generation-questions.md` [Q1]-[Q3].

## Assumptions & Open Questions

- [assumption] The contract (next stage) is approved before any Unit that calls it; U12 and U13 are built against the contract with a mock server, so they do not depend on backend Units.
- [assumption] Unit sizes are rough (S, M, L) and not schedule estimates.
- [assumption] Delivery Planning is skipped in this plan, so the central controller chooses the build order and the worker for each Unit in Construction from the dependency graph and records it; no other artifact does.
- Open: the Construction Verification Command for U1 is decided with the stack, before U1 is built.

# DueFlow Repository Audit — Vision Alignment & Architecture

**Date:** 2026-12-19 · **Type:** Read-only repository audit · **No application code, migrations, or dependencies were changed.**

**Trigger:** `DueFlow_Product_Strategy_and_Roadmap_Updated.docx` (supplied by the user; not in Git per `docs/context/source/README.md` convention) reframes DueFlow's long-term vision as an "AI-powered MSME Operations Intelligence Platform" — an intelligence/coordination layer above existing business systems, expanding from invoice exception resolution into payment reconciliation, procurement, order/fulfilment, inventory signals, compliance readiness, and cross-business intelligence. Section F.1 of that document ("Immediate next development sequence") opens with: *"Audit the current DueFlow implementation against the existing brief... Do not redesign working foundations without evidence."* This document is that audit.

**Method:** direct reading of the approved AI-DLC records (`aidlc/spaces/default/intents/261206-dueflow-mvp-plan/`), `AGENTS.md`, `docs/STATUS.md`, and four parallel read-only code-exploration passes over `backend/app/` covering (1) domain model/DB schema/provenance, (2) document ingestion & AI extraction, (3) exception lifecycle & approval workflow, (4) multi-tenancy/RBAC/security. Every claim below cites a file and, where practical, a line number.

Classification key: **Already implemented** · **Partially implemented** · **Missing** · **Needs refactoring** · **Requires product validation**.

---

## 1. Executive assessment

DueFlow has built a **complete, well-architected MVP of exactly one wedge** — PO-backed invoice exception resolution — that maps almost 1:1 onto its own approved 11-component domain design (`aidlc/.../inception/domain-design/components.md`) and satisfies essentially all of its own approved requirements (`requirements.md` FR1–FR15, NFR1–NFR13). 32 commits, 29 database tables, 44 API endpoints, a FastAPI backend with 11 domain packages, a React/TypeScript frontend with matching screens, and a strict layering/structure-check regime (`AGENTS.md`, `scripts/structure_check.py`) all point to disciplined, non-rushed engineering.

The gap is **not architecture quality — it is breadth and two specific unfinished generalizations that the strategy document itself names as prerequisites for the next module.** Concretely:

1. The **Exception** entity (`CaseException`) has no category beyond the fixed rule ID, no severity, no uncertainty score, no status, no resolution outcome, and a `likely_owner` field that is a hardcoded placeholder string (`"to be determined"`) — never a real owner. The strategy document's own roadmap item F.1 #23 calls for exactly this generalization *before* building the next module.
2. There is **no canonical, cross-entity event timeline or unified provenance model** (F.1 #24). Provenance exists today in three different, independently-evolved shapes (typed columns on `ExtractedValue`; ad hoc JSON on `ExplanationStatement`; ad hoc JSON on `Draft`), and the event log is split into two parallel, separately-written stores (`AuditEntry` for compliance/audit; `TimelineEvent`, case-scoped only, for case history) that a test does not cross-check against each other.
3. The MVP's **own acceptance gate is unmeasured**: NFR4 ("95% exact accuracy on clean critical fields, 90% exception precision, 100% evidence coverage... all five gates must be met before the MVP is accepted") has no evaluation harness built (`docs/STATUS.md`: *"Evaluation of the synthetic packs (FR14.3, NFR4) — Not built; no accuracy figures exist"*), and all 10 synthetic fixture packs are `review-pending` with no named sign-off (`AGENTS.md` Fixtures section).

None of this calls for a rewrite. The existing component boundaries, security model, and deterministic/AI separation are sound and directly reusable for the next module (payment reconciliation, per the strategy document's own sequencing). The recommended path is a small, additive extension — not a redesign.

---

## 2. Existing implementation inventory

### 2.1 Backend domain packages → approved components (1:1 mapping confirmed)

| Approved component (`components.md`) | Code package | Status |
|---|---|---|
| IdentityWorkspace | `backend/app/identity/*`, `platform/authz.py`, `platform/context.py` | **Already implemented** |
| Case | `backend/app/case/*` | **Already implemented** |
| DocumentStore | `backend/app/documents/*` | **Already implemented** |
| Extraction | `backend/app/extraction/*` | **Already implemented** |
| ValueReview | `backend/app/values/*` | **Already implemented** |
| ValidationRules | `backend/app/rules/*` | **Already implemented** |
| ExceptionDiagnosis | `backend/app/exceptions/*` | **Partially implemented** (see §5.3) |
| DraftApproval | `backend/app/approval/*` | **Already implemented** |
| EmailDelivery | `backend/app/delivery/*` | **Already implemented** |
| AuditRetention | `backend/app/audit/*`, `platform/retention_models.py` | **Already implemented** |
| Retention | `backend/app/lifecycle/*` | **Already implemented** |

### 2.2 API surface (44 endpoints, `backend/app/routers_registry.py`)

Buyers/contacts/cases/timeline (`case/router.py`), document upload/download/buyer-email (`documents/router.py`), extraction trigger (`extraction/router.py`), value review/line matches (`values/router.py`), checks/exceptions (`rules/router.py`), drafts/approvals (`approval/router.py`), buyer replies (`extraction/reply_router.py`), audit log (`identity/audit_router.py`), lifecycle actions/deletion (`lifecycle/router.py`), identity/members (`identity/router.py`, `identity/members_router.py`), jobs (`platform/jobs_router.py`). This is a materially complete implementation of FR1–FR13, FR15.

### 2.3 Database schema — 29 tables (`backend/app/platform/models/`, `match_models.py`, `reply_models.py`, `reset_models.py`, `retention_models.py`, `invite_models.py`)

`Workspace, AppUser, VerificationToken, Session, RateCounter, AuditEntry, Buyer, BuyerContact, Case, TimelineEvent, Document, Job, RuleSet, CheckRun, CheckResult, CaseException, ExplanationStatement, ExtractionRun, ExtractedValue, ConfirmedValue, ValueChange, Draft, ApprovalRequest, SendAttempt, LineMatch, Reply, PasswordResetToken, DeletionRecord, Invite`. Schema evolution across `migrations/versions/0001`–`0008` is consistently additive (new tables or constraint relaxations only) — a healthy pattern worth continuing rather than disrupting.

### 2.4 Frontend

React/TS screens matching Units U12/U13's screen list (`LandingPage, LoginPage, SignupPage, VerifyPage, ResetPage, JoinPage, CasesPage, CasePage, ApprovalsPage, TeamPage, AuditPage`), feature folders for `case`, `cases`, `approvals`, `audit`, `team`, a generated typed API client (`frontend/src/api/schema.ts`, generated from `docs/contracts/openapi.json`, never hand-edited per `AGENTS.md`). **Already implemented.**

### 2.5 Explicitly not built or not proven (confirmed against `docs/STATUS.md` and code)

| Item | Evidence | Classification |
|---|---|---|
| AI-quality evaluation harness (FR14.3/NFR4) | `docs/STATUS.md`: "Not built; no accuracy figures exist" | **Missing** |
| Fixture pack sign-off (FR14.4) | `AGENTS.md`: "All 10 packs are currently review-pending... none counted as usable until a named person signs off" | **Requires product validation** |
| Google sign-in (FR1.2) | `docs/STATUS.md`: waits for client ID + dependency approval | **Missing** (known, deferred) |
| Message attachments (FR10.3) | `docs/STATUS.md`: SMTP sender refuses if any appear | **Missing** (known, deferred) |
| Independent code/security review | `docs/STATUS.md`: "Not run on the quick-build work" | **Requires product validation** |
| Production deployment (HTTPS, backups, monitoring) | `docs/STATUS.md`: "Local only" | **Missing** (explicitly out of current scope) |

---

## 3. Current architecture and domain model

### 3.1 Layering (enforced, not just documented)

`AGENTS.md` defines a strict backend layering (`router.py` → `service.py` → `policy.py`/`rules/` → `platform/`) with explicit "must not" rules (e.g. routers must not import SQLAlchemy; policy/rules must not do I/O), and `scripts/structure_check.py` enforces file-size limits, layer boundaries, and import-cycle freedom against a baseline. This is **already implemented** and is a genuine asset: any new module (e.g. Payment Intelligence) has a proven, enforced template to follow.

### 3.2 Tenancy

Single-level tenancy: `Workspace` (`backend/app/platform/models/identity.py:24-47`) is the only tenant boundary — no separate Organisation. Every business table carries `workspace_id`. Isolation is enforced by convention (`ScopedRepository`/`scoped()` in `platform/db.py:72-113`, plus hand-written `WHERE workspace_id == ctx.workspace_id` predicates at each query site) rather than by a database-level mechanism (no Postgres row-level security, no SQLAlchemy global filter). This satisfies NFR1 as written and is tested (isolation tests exist per Unit U2's notes), but it is a **convention-based** guarantee, not a structural one — worth flagging as the isolation pattern grows across more modules.

### 3.3 Evidence/provenance (three divergent shapes — **needs refactoring**)

- `ExtractedValue` (`platform/models/extraction.py:46-69`): typed columns — `source_document_id`, `page`, `quoted_text`, `confidence` (0–1, DB-constrained). Values are only stored if their quoted text is found verbatim on the cited page (`extraction/validate.py:26-48`) — a genuine evidence-grounding check, matching the vision's "evidence before explanation" principle well. One schema field, `location` (a sub-page pointer), exists but is hardcoded to `None` at its only write site (`extraction/service.py:135`) — dead/unused today.
- `ExplanationStatement.source_refs` (`platform/models/checks.py:97-106`): an untyped JSON array, DB-constrained to be non-empty.
- `Draft.citations` (`platform/models/approval.py:31`): another untyped JSON array, independently shaped.

No shared `SourceReference` entity or value-object is reused across these three. This matches the vision document's own target description almost word for word ("every imported or extracted value should retain provenance... do not create a generic, untyped blob") — it names the gap that exists today.

### 3.4 Exception & event model (**needs refactoring** — the central finding of this audit)

`CaseException` (`platform/models/checks.py:79-94`) is 1:1 (`unique=True` FK) with a single `CheckResult` row — it cannot exist independently of a rule check, and has fields `issue, compared_values, unknowns, not_verified, likely_owner, next_step` only. There is no `severity`, no `uncertainty`/confidence, no `status`, and no `resolution outcome`. `likely_owner` is hardcoded to the literal string `"to be determined"` at creation (`exceptions/service.py:94`) — never computed, never editable.

Events are split across two independently-written tables:
- `AuditEntry` (`audit/recorder.py`): a closed, append-only, ids-and-outcome-only log for compliance/audit display (FR12). Deliberately has no free-text summary.
- `TimelineEvent` (`platform/models/cases.py:98-132`): case-scoped only, a fixed 14-value enum, free-text `summary` (≤200 chars). Buyer-reply events exist here with **no equivalent audit action** (confirms `docs/STATUS.md`: "Buyer replies appear in case history but not in the audit log").

Neither is a general-purpose, cross-entity "canonical event timeline" as the vision document's Shared Platform Foundation (§D) describes.

### 3.5 Case state machine — one concrete test gap (**needs refactoring**, cheap to fix)

`case/transitions.py` defines the authoritative `REQUESTABLE` transition table (BR/FR11.4). `case/allowed.py` independently maintains a *second*, hand-written `_BY_STATE` dict for UI `allowedActions`, and **imports nothing from `transitions.py`**. No test in the repository cross-checks the two tables against each other (`tests/u1/case/test_directory_api.py` hardcodes expectations instead). This is a direct, narrow violation of the project's own written rule in `AGENTS.md`: *"Case state transitions \| `case/transitions.py` \| ...the allowed-actions table must be derived from or tested against it."* Low effort, high signal-to-noise fix; unrelated to the vision-alignment work but worth a line item.

---

## 4. Product vision alignment assessment

Mapping the current implementation against the strategy document's own "intelligence maturity ladder" (Addendum §C):

| Maturity level | Target capability | DueFlow today |
|---|---|---|
| 1. Understand | Extract structured fields w/ source references, confidence, correction UI | **Already implemented** — `ExtractedValue` + `ConfirmedValue`/`ValueChange` correction history |
| 2. Connect | Resolve entities, link records across systems | **Partially implemented** — only within one case (`LineMatch` links PO/invoice/delivery lines; `Case`↔`Buyer` composite FK enforces tenant-consistent linking); no cross-case or cross-document entity resolution exists |
| 3. Validate | Deterministic rules, versioned, testable | **Already implemented** — 12 fixed rule IDs, `RULE_SET_VERSION="full-2"`, pure functions, no I/O, no AI (`rules/full_checks.py`) |
| 4. Detect | Exception taxonomy, severity policy, low false-positive rate | **Partially implemented** — detection works; taxonomy/severity fields are absent (§3.4) |
| 5. Recommend | Grounded recommendations, uncertainty handling, user feedback | **Partially implemented** — `next_step`/citations exist; `likely_owner` is a placeholder, not grounded |
| 6. Coordinate | Permissions, audit log, idempotency, approval workflow | **Already implemented**, and strong — content-hash-bound approval (ADR-009), idempotency key + atomic claim (`approval/approve.py:190-228`), write-ahead `SendAttempt` uniqueness, 10-minute sweeper for lost outcomes (`delivery/send_once.py`) |
| 7. Optimise | History-driven prioritisation, validated accuracy | **Missing** — no evaluation harness exists yet (prerequisite per NFR4), so there is no measured baseline to optimise from |

The vision document's own Product Promise table (§A.1) and Product Principles (§B — "Overlay don't replace," "Evidence before explanation," "Known vs unknown," "Deterministic where correctness matters," "AI where context is messy," "Human authority") are **already substantially honored** by the current implementation:

- AI is only ever used for extraction/classification/drafting, never for money/date arithmetic (confirmed: zero `tool`/`agent`/`function_call` hits in `app/rules`; all arithmetic is `Decimal`/stdlib `date`).
- Every AI call is a single fixed prompt-in/JSON-out call — no agentic tool-use anywhere in the codebase (confirmed by grep across `app/extraction`).
- Unverified buyer-side status is explicitly labeled "not verified" rather than invented (`not_verified` field, `exceptions/service.py:30`), matching the vision's "Known versus unknown" principle precisely.
- No automatic outbound message is possible — send requires Owner approval, content-hash binding, and at-most-once delivery (NFR10).
- The model is given no tools and a documented "treat document text as data, not instructions" system-prompt defense against prompt injection (`extraction/provider.py:143-146`) — a reasonable, if not structural, mitigation matching §G.2 of the vision document.

This is a notably faithful implementation of the stated AI principles — stronger alignment than the entity/event-model gaps might suggest at first glance.

---

## 5. Missing capabilities and architectural gaps

### 5.1 Canonical business graph — largely absent beyond the current wedge

Per the vision's suggested domain model expansion (§D.1): `Organisation/Tenant` (have `Workspace` only, no separate org layer), `Customer/Supplier` (have `Buyer` only — no Supplier entity at all, since DueFlow only ever models the *supplier's own* outgoing invoices), `Item/Product` (line references are free-text strings, not FK'd to a catalog), `PurchaseOrder`/`Invoice`/`Delivery`/`Payment` as distinct rows (all currently collapsed into a single `Case` + at-most-one-`Document`-per-type — a hard `unique(case_id, document_type)` constraint means **a case cannot hold more than one PO or more than one invoice document**), `SalesOrder`, generalized `Communication`, `Task`/`Recommendation`, `Connector`/`IntegrationRun` — **all Missing**. This is expected and correct for the current, intentionally narrow MVP scope (`requirements.md` §4 Constraints explicitly excludes ERP/Tally/GST/WhatsApp integrations and multi-document cases) — it becomes relevant only as each future module is actually built, not now.

### 5.2 Duplicate / partial / split / revised record handling — narrow, by design

`LineMatch` supports at most one invoice line and one delivery line per PO line (manual, human-confirmed, not automatic). `REVIEW_PARTIAL_DELIVERY`/`REVIEW_PARTIAL_PAYMENT` exist only as rule-outcome labels requiring human review — no structured partial-amount ledger. No duplicate/merge detection beyond same-case content-hash uniqueness (doesn't catch the same invoice uploaded into two different cases). **Missing**, but explicitly scoped out by `requirements.md` FR8.6 ("the system does not decide them") — correctly deferred, not an oversight.

### 5.3 Exception model generalization — the key gap (see §3.4)

**Needs refactoring.** This is the one gap the strategy document explicitly calls out as a prerequisite (F.1 #23) and the one with the clearest, most bounded fix (additive columns + service logic, no redesign).

### 5.4 Canonical event timeline / provenance unification — the second key gap (see §3.3–3.4)

**Needs refactoring**, per F.1 #24. Larger surface area than §5.3 (6+ write call-sites across `case/service.py`, `case/directory.py`, `case/replies.py`, `approval/drafts.py`, `approval/approve.py`, `approval/review.py`), and entangled with a real design decision (keep `TimelineEvent` case-scoped and add a separate generic table later vs. generalize now) that should be made deliberately, not implicitly.

### 5.5 AI/LLM integration gaps relative to the vision's own stated target state

- **No task-specific prompts**: one `SYSTEM_PROMPT` (`extraction/provider.py:143-160`) is reused for all five document types; field-key lists per type are clauses inside that one prompt rather than separate, independently-versioned prompts. **Needs refactoring** if/when a new document type (e.g. a bank statement for payment reconciliation) is added — not urgent today.
- **No prompt versioning or template files**: prompts are inline Python string literals with no changelog; only the JSON *output* schema (`SCHEMA_VERSION="1"`) and the rule set (`RULE_SET_VERSION="full-2"`) are versioned. **Missing**, low urgency at current single-prompt scale.
- **No model routing/fallback**: `build_extractor()` picks one provider (Anthropic or Gemini) once per process from one global env setting; a failed call does not fall back to the other provider. **Missing**, low urgency for a single-workspace pilot; becomes relevant at multi-tenant scale.
- **No tool-boundary abstraction**: there is no agentic/tool-calling mechanism anywhere (confirmed absent by grep), so there is also no "read-only vs. consequential tool" separation the vision's §G.1 describes — because no tool abstraction exists yet to separate. **Missing**, and correctly so: the vision document itself says not to make an agent the owner of business truth, and today nothing does.

### 5.6 Evaluation harness (NFR4) — **Missing**, highest-priority gap for credibility

No accuracy/precision/evidence-coverage/abstention measurement exists (`docs/STATUS.md`). The MVP's own acceptance gate cannot currently be claimed as met. `fixture_checks/` (schema/structural validators for the golden-set packs themselves) are built and tested — but that is distinct from, and does not substitute for, the NFR4 accuracy-measurement harness (FR14.3/U15), which does not exist.

### 5.7 Security/tenancy — solid, with named gaps appropriate to current scale

**Already implemented** and strong: Argon2id password hashing with timing-safe dummy-hash comparison, hashed single-use tokens for verification/reset/invites, session cookie (httponly/secure/samesite, idle+absolute expiry), CSRF via keyed HMAC, AES-256-GCM encryption at rest with workspace+document AAD and key rotation, env-var-only secrets (`SecretStr` typed, hard startup failure if missing), structurally constrained append-only audit log, DB-backed rate limiting on the auth surface.

Named gaps, all appropriately out of scope for a single-workspace pilot and explicitly excluded by `requirements.md`: no DB-enforced tenant isolation (RLS) — convention-based only; default-allow RBAC (only a fixed `OWNER_ONLY_ACTIONS` set is gated; most routes rely on authentication + session-derived scoping rather than an explicit per-resource check); no connector/OAuth concept anywhere (no ERP/bank/mailbox connector code exists — correct, since `requirements.md` §4 explicitly excludes these); no general-API rate limiting (only the auth surface is limited). **Requires product validation** before any of these become "needs refactoring" — they are deliberate MVP trade-offs, not defects, given the stated single-tenant-pilot scope.

---

## 6. Reusable components versus components needing modification

### 6.1 Directly reusable as-is (strong foundation; copy the pattern for new modules)

- **DocumentStore** (`documents/*`) — generic upload/validate/hash/encrypt pipeline; works for any future document type without modification.
- **Extraction provider abstraction** (`extraction/provider.py` `AiExtractor` Protocol + `HostedExtractor` + `validate.py` grounding check) — directly reusable for a new document type (e.g. bank statements for payment reconciliation); just add a `document_type`, field keys, and extend the one shared prompt or add a new one.
- **ValidationRules pattern** (`rules/check_run.py` + pure rule functions, versioned rule set, staleness-by-`contentVersion`) — a proven, directly reusable template for a Payment-matching rule set.
- **Approval + EmailDelivery** (content-hash binding, idempotency key + atomic claim, write-ahead uniqueness, sweeper) — the single most mature piece of the system; reusable as the pattern for any future "approve, then take one external action exactly once" workflow, though currently hard-wired to `Case`/`Draft`/email specifically (a thin generalization, not a rewrite, if a second approval-gated action type is ever needed).
- **IdentityWorkspace/authz/tenancy pattern** — reusable for every new table; just remember `workspace_id` + `scoped()` (already a documented, tested convention).
- **Audit log** (`audit/recorder.py`) — reusable; register new action names per module into the closed `AUDIT_ACTIONS` vocabulary.
- **Structure/layering enforcement** (`scripts/structure_check.py`, `AGENTS.md` layer table) — reusable governance for every new module.

### 6.2 Needs modification (additive, bounded — do not redesign wholesale)

- **`CaseException`** — add `category`/`severity`/`uncertainty`/`status`/`resolution_outcome` columns and a real owner-assignment mechanism (§3.4, §5.3). Additive migration in the same style as `0001`–`0008`.
- **Provenance shapes** — converge `ExplanationStatement.source_refs` and `Draft.citations` toward the same typed pattern `ExtractedValue` already uses, rather than three divergent shapes (§3.3).
- **Event timeline** — explicit decision needed: keep `TimelineEvent` case-scoped (fine while only `Case` exists) or generalize now ahead of the first cross-entity module (Payment). Lean toward deciding this *with* the Exception-model change, since the strategy document groups them (F.1 #23–24) and Payment Intelligence (F.1 #25) explicitly says it will "reuse invoice, customer, document, event and exception entities."
- **`case/allowed.py`** — derive from or test against `case/transitions.py` per the project's own rule (§3.5). Narrow, cheap, unrelated to the vision work but worth bundling.

### 6.3 Requires product validation before any engineering decision

- Whether payment reconciliation is actually the right next module (the strategy document's own roadmap rule: "each phase must prove a customer problem and data-access path before the next module is built" — F.1 #26 calls for design-partner interviews first).
- NFR4 gate thresholds and fixture-pack sign-off, once the evaluation harness exists and real/permissioned data is available.
- Whether the single global AI provider/model configuration remains adequate once more than one pilot workspace is active concurrently.

---

## 7. Recommended target architecture

**Keep the modular monolith.** The vision document's own architecture guidance (§G) explicitly says: *"avoid splitting into microservices until scaling, team ownership or independent deployment requires it."* DueFlow's current 11-component/package layering, enforced by `scripts/structure_check.py`, already matches this guidance closely — there is no concrete problem (per this audit) that a rewrite or microservice split would solve.

Recommended **incremental, additive** extensions, in the order the strategy document itself prescribes (F.1):

1. Generalize `CaseException` (§5.3/§6.2) — additive columns, update `exceptions/service.py` and `exceptions/wording.py`, update the frontend `ChecksPanel`/`ExceptionsPanel`/`CheckSummary` components that render exception fields.
2. Decide and implement the event-timeline/provenance strategy (§5.4/§6.2) — either converge the provenance JSON shapes now, or explicitly defer full event-timeline generalization until Payment Intelligence actually needs it (a legitimate "don't redesign without a concrete problem" call either way — make the decision explicit rather than letting it default).
3. Build the NFR4 evaluation harness (U15) and get the fixture packs signed off (§5.6) — this is independent of #1–#2 and can run in parallel; it is the MVP's own unmet acceptance gate.
4. Only then: Payment Intelligence as the first adjacent module (§8), reusing the now-generalized Exception/Event shapes per the strategy document's own stated intent.

No new services, no RAG, no agentic tool-calling, and no new integrations are recommended at this stage — all are explicitly deferred in both the original requirements (`requirements.md` §4 Constraints) and the strategy addendum's own phase-gating rule ("expand only when repeated customer pain, permissioned data access, measurable outcome and a credible payer are demonstrated" — §L Decision record).

---

## 8. Prioritised development roadmap

| Priority | Item | Why now | Rough shape |
|---|---|---|---|
| 1 | Generalize `CaseException` (category, severity, uncertainty, status, resolution, real owner) | Strategy doc's own F.1 #23; cheapest, most contained of the two named gaps; unblocks a trustworthy exception model before any new module copies today's placeholder pattern | Additive migration + service + frontend display changes |
| 2 | Build the NFR4 evaluation harness (U15) + sign off fixture packs | The MVP's own acceptance gate has never been measured; independent of #1, can run in parallel | New `backend/app/evals`-style module per the original suggested repo structure; no schema change |
| 3 | Decide + implement event-timeline/provenance strategy | Strategy doc's F.1 #24; needed before Payment Intelligence per F.1 #25's own stated reuse intent | Either a converged provenance shape now, or an explicit, documented decision to defer full generalization |
| 4 | Fix `case/allowed.py`/`transitions.py` test gap | Already a written project rule, currently unmet; cheap | One test file, no production code change |
| 5 | Design-partner interviews / data-access validation for Payment Intelligence | Strategy doc's own phase-gate rule — "prove a customer problem and data-access path before the next module is built" | Product/validation work, not engineering |
| 6 | Payment Intelligence (first adjacent module) | Strategy doc's explicit "first adjacent expansion" | New domain design pass — new `Payment`/`BankTransaction` entities, CSV/bank-statement ingestion, reconciliation rules reusing the `ValidationRules` pattern |
| 7+ | Procurement, Order/Fulfilment, Inventory signals, Compliance readiness, Cross-business intelligence | Strategy doc's longer-term sequence, each gated by evidence | Out of scope for near-term planning |

---

## 9. Dependencies and implementation risks

- **Coverage/structure discipline must hold.** `backend/coverage-floor-modules.txt` names `case/transitions.py` and `approval/approve.py`/`binding.py`/`delivery/send_once.py` among the modules requiring 100% coverage — any exception-model or approval-adjacent change must keep this floor and `scripts/structure_check.py` clean; the project rule explicitly forbids editing the baseline to make a check pass.
- **Contract change discipline.** Adding fields to `CaseException` will very likely change the `GET /cases/{id}/exceptions` response shape in `docs/contracts/openapi.json` — per `AGENTS.md`, this needs "an explicit decision update from the central controller first," plus regenerating `docs/contracts/openapi.json` and `frontend/src/api/schema.ts` together with that decision.
- **No real accuracy numbers exist yet.** Until the evaluation harness (item 2) is built, any claim about extraction/exception quality is unproven — this should be built before any customer-facing accuracy claim, per the project's own evidence-before-explanation principle.
- **Fixture packs are unsigned.** All 10 are `review-pending`; per the project's own rule, none count as usable evidence until a named person signs off.
- **Single global AI provider/model configuration.** Not urgent today (one pilot workspace), but becomes a real constraint once multiple concurrently-active pilot workspaces need different cost/latency/model tradeoffs — worth tracking, not acting on now.
- **Payment Intelligence is a bigger lift than items 1–4.** It needs genuinely new entities (`Payment`, `BankTransaction`), new ingestion (bank statement/CSV import — currently undesigned), and new matching rules — this is net-new domain design work, not a small extension, and should go through a proper domain-design pass rather than an ad hoc Factory job.
- **Process note:** since 2026-12-11 this project's development runs through the Software Factory, not active AI-DLC stage execution (`.claude/CLAUDE.md`: "AI-DLC is paused"). The approved AI-DLC records under `aidlc/` remain the reference design; any of the above should go through whichever process the user currently wants to use (see §10).

---

## 10. Recommended next AI-DLC development units

The project is currently in **Factory mode**, not active AI-DLC stage execution — this section names the next unit of *work* in Units-of-Work vocabulary for continuity with the approved design, but execution could run either as a new AI-DLC Unit (if this is judged architecturally significant enough to warrant a domain-design/contract-design pass) or as Factory job cards against the existing units (`ExceptionDiagnosis` extends `U8`, evaluation harness is `U15`). **This choice is the user's to make — the audit does not assume it.**

In Units-of-Work terms, the next units are:

- **Extend U8 (`u8-exceptions-diagnosis`)**: generalize `CaseException` with category/severity/uncertainty/status/resolution/real-owner fields. Touches `exceptions/service.py`, `exceptions/wording.py`, `platform/models/checks.py` (new migration), the `GET .../exceptions` contract, and the frontend `ChecksPanel`/`ExceptionsPanel`/`CheckSummary`.
- **Build U15 (`u15-evaluation-harness`)**: was defined in the original Units-of-Work plan but never built (confirmed by `docs/STATUS.md`). This is unfinished *existing* scope, not new scope — it was always Must per `requirements.md` FR14.3/NFR4.
- **A small, unnumbered addition**: converge provenance shapes and/or decide the event-timeline strategy — likely folded into the U8 extension above rather than a standalone unit, given the shared root cause (§5.3/§5.4).
- **Not yet a unit**: Payment Intelligence has no existing Unit ID — it would need a new domain-design pass (new entities, new contract surface) before unit definition, consistent with the strategy document's own gating rule that it must be validated with design partners first.

---

## Smallest valuable next implementation milestone

**Generalize the `CaseException` entity** (roadmap priority 1, above).

**Why this one, first:**
- It is the strategy document's own explicitly named next step (F.1 #23), stated to come *before* the event-timeline work (#24) and *before* any new module (#25).
- It is the most contained of the two named gaps: one table, one service module, a handful of frontend components — versus the event-timeline generalization's 6+ write call-sites across `case/` and `approval/`.
- It fixes a concrete, demonstrable defect (`likely_owner` is a literal hardcoded string today, not a real value) rather than a hypothetical future need — satisfying the project's own "do not redesign without evidence" and "no premature abstraction" rules.
- It directly de-risks the next module: Payment Intelligence's own description (F.1 #25) says it will "reuse invoice, customer, document, event and exception entities" — building on today's placeholder-owner, status-less exception model would propagate the gap rather than close it.

**Expected deliverables:**
1. An additive migration (`0009_...`) adding `category`, `severity`, `uncertainty` (or a confidence/basis field), `status`, `resolution_outcome`, and a real `owner` mechanism to `CaseException` (or a clearly justified alternative shape, decided with the user).
2. Updated `exceptions/service.py` / `exceptions/wording.py` to populate these fields meaningfully (replacing the hardcoded `"to be determined"` owner) and `rules/full_checks.py` output mapped to a real category/severity where that mapping is unambiguous.
3. Updated OpenAPI contract (`docs/contracts/openapi.json`, regenerated via `scripts/gen_api_types.sh`) and the frontend `ChecksPanel`/`ExceptionsPanel`/`CheckSummary` components to display the new fields.
4. Tests: unit tests for the new field population logic; an update (or addition) to the coverage-floor-protected areas if the change touches them; no reduction of the existing 80%/100% coverage floors.
5. A short decision note for the user: whether `likely_owner` should become a structured owner-assignment (e.g. a role/person reference) or remain a richer free-text field — this is a product decision, not an engineering one, and should be made explicitly rather than inferred.

**Acceptance criteria:**
- `CaseException` rows created by `exceptions/service.py` carry a real category (not just the implicit `rule_id`), a severity, an explicit uncertainty/basis indicator, a status, and — when resolved — a resolution outcome.
- `likely_owner` is never the literal string `"to be determined"` for a newly created exception; it reflects either a real assignment or an explicit, distinct "unassigned" state.
- `scripts/structure_check.py` reports 0 new violations; existing coverage floors (80% overall, 100% on `backend/coverage-floor-modules.txt`) are maintained.
- `bash scripts/gen_api_types.sh --check` passes (contract and generated types are in sync).
- `bash scripts/verify.sh` passes end to end.
- The change is reviewed and approved by the user before merge, per the project's existing contract-change governance (`AGENTS.md`).

---

*This audit presents findings and a recommendation only. Per the user's explicit instruction, no files were modified, no migrations were created, no dependencies were installed, and no implementation has begun. Awaiting explicit approval before any change.*

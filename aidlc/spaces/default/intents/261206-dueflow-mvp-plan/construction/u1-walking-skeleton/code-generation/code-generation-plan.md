# Code Generation Plan — u1-walking-skeleton

## Summary

- Builds: the walking skeleton: a FastAPI backend (API and worker), a React frontend scaffold, and `scripts/verify.sh` that runs the whole sign-up to approved-send path on synthetic PDFs
- Touches: `backend/`, `frontend/`, `infra/docker-compose.test.yml`, `scripts/`, `.github/workflows/ci.yml` (written, inactive until a repository exists), `.env.example` files, `docs/contracts/` generated OpenAPI
- Tests: about 110 backend tests (unit, integration on a real PostgreSQL, one end-to-end API test, a 20-run latency check) and about 25 frontend tests, written test-first for the money, date and approval rules; Part G (Steps 28 to 33) adds fixes and tests for the five review concerns R-01 to R-05, the two Major ones first
- Adds: 6 data-model elements no requirement asks for (`workspace.next_case_seq`, `job.worker_id`, `job.lease_expires_at`, `job.attempts`, `document.key_id`, `document.nonce`); see Assumptions

## Inputs and rules this plan follows

- Design: `functional-spec.md` (W1 to W13), `rules.md` (BR1.1 to BR10.4), `entities.md` (23 entities), `contract-summary.md` (C1 to C9), the approved NFR design (SD-1 to SD-4, PD-1, PD-3, RD-1, RD-3, RD-4) and `infrastructure-specification.md` / `cicd-pipeline.md`.
- Testing contract: custom. Tests first for the deterministic rules (quantity canonical form and comparison, the check rule, the approval hash and binding, the send-once claim, the case state machine, validation); tests right after implementation for every other layer. Coverage: 80% overall, 100% line and branch on the money, date and approval modules (named in step 3). No threshold is ever lowered.
- Project rules: frontend and backend separate and linked only by the OpenAPI contract; typed schemas; no business rules in the interface; no secrets, `.env` or real documents committed; every new dependency is in the list below with its reason.
- Order: each numbered step finishes (code and its tests) before the next starts. A step marked **[T-first]** writes its failing tests before its code.

## Dependencies added (need and trade-off)

| Dependency | Why it is needed | Trade-off |
|---|---|---|
| FastAPI, Pydantic v2, uvicorn | typed API and automatic OpenAPI (NFR8.2) | approved in NFR Requirements |
| SQLAlchemy 2, Alembic, psycopg 3 | transactions, compare-and-set, migrations on PostgreSQL | approved; heavier than raw SQL but gives migrations and typed models |
| argon2-cffi | Argon2id password hashing (NFR2.1) | approved; native build wheel |
| pypdf | page count, encrypted-PDF detection, text for the adapter (BR2.3) | approved; pure Python, text-layer PDFs only |
| cryptography | AES-256-GCM file encryption (NFR2.10) | approved |
| anthropic | AI provider behind `AiExtractor` | approved; used only by the live demo, never by tests |
| structlog | JSON logs with an allow-list (NFR12.1) | approved; small |
| pytest, pytest-cov, httpx, ruff, mypy, pip-audit, detect-secrets | tests, lint, types, audit, secret scan | approved dev tools |
| React 18, Vite, TypeScript, React Router, openapi-typescript | separate URL per page, typed client | approved |
| vitest, Testing Library, eslint (+jsx-a11y), prettier | frontend tests and lint | approved |

No other dependency, service or agent is added. Docker is already required for the test database.

## Plan steps

### Part A: Structure and runner

- [ ] **Step 1: Project structure and configuration skeleton.** Create `backend/` (`pyproject.toml`, `app/` with component packages `identity`, `case`, `documents`, `extraction`, `values`, `rules`, `exceptions`, `approval`, `delivery`, `audit`, `platform`, registration points `app/routers_registry.py`, `app/migrations/` layout, settings module `app/settings.py`), `frontend/` (Vite app, `src/routes/registry.ts`), `infra/docker-compose.test.yml` (PostgreSQL 16, port 5433, tmpfs), `.gitignore` additions (`.env`, `backend/.data/`, `backend/.mailbox/`, `node_modules`), `backend/.env.example`, `frontend/.env.example`. Settings: `DATABASE_URL`, `DATA_CLASS`, `FILE_KEY_CURRENT`, `FILE_KEY_<id>`, `SESSION_SECRET`, `AI_API_KEY`, `DOCUMENT_ROOT`, `MAILBOX_ROOT`, `APP_ORIGIN`. Startup refuses a missing required setting and refuses a non-local `DATABASE_URL` unless `DATA_CLASS=synthetic` (NFR3.3). Implements NFR8.1, NFR9.1 to NFR9.4, NFR3.3.
- [ ] **Step 2: Bootstrap the test runner and record the command.** Configure pytest (`backend/pyproject.toml`: markers, `--strict-markers`, branch coverage on, `fail_under` not set in the unit command), a database fixture that creates a clean schema on the Docker PostgreSQL at port 5433, vitest config, and one smoke test per side that passes. Record the exact commands in `unit-test-instructions.md`. Implements NFR9.2.
- [ ] **Step 3: Coverage mechanism for the 100% modules.** Write `backend/coverage-floor-modules.txt` listing the money, date and approval modules (`app/rules/quantity.py`, `app/rules/po_invoice_quantity.py`, `app/approval/binding.py`, `app/approval/approve.py`, `app/delivery/send_once.py`, `app/case/transitions.py`) owned by the central controller, and the two scripts `scripts/coverage_floor.sh` (per-module `coverage report --include … --fail-under=100` with branch coverage) and the reviewed `scripts/audit-allowlist.txt`. Implements NFR7.3 and the pending review points on the secret scan and audit wrapper (a baseline-comparing `scripts/secret_scan.py` that fails on a new finding and skips gitignored paths; `scripts/pip_audit_gate.py` that reads the JSON and fails on findings with a fix not in the allow-list). **[T-first]** for both wrapper scripts (their tests live in `backend/tests/u1/scripts/`).

### Part B: Platform (shared, add-only registration points)

- [ ] **Step 4: Database layer and migrations (data model).** SQLAlchemy models and the first Alembic migration for every table in `entities.md`: `workspace`, `app_user`, `verification_token`, `session`, `buyer`, `buyer_contact`, `case`, `timeline_event`, `document`, `job`, `extraction_run`, `extracted_value`, `confirmed_value`, `value_change`, `rule_set`, `check_run`, `check_result`, `case_exception`, `explanation_statement`, `draft`, `approval_request`, `send_attempt`, `audit_entry`, plus `rate_counter` (SD-4). Each column, type, unique key and check constraint from `entities.md` is created (for example `unique(workspace_id, case_number)`, `unique(case_id, content_hash)`, `unique(approval_id)` on `send_attempt`, `check (send_marker = 'none' or state = 'awaiting-approval')`), with `workspace_id` leading every tenant index. `audit_entry` gets no update or delete grant path in code (BR10.3). Seeds `rule_set` `skeleton-1`. Tests: constraint tests against the Docker database (each unique and check constraint rejects a bad row). Implements the entity model, NFR1.1, NFR9.5, BR10.3. Test migration up, down, up.
- [ ] **Step 5: Request pipeline and workspace scope.** `platform`: request id middleware, error envelope (`code`, `message`, `details`, `requestId`; no stack traces), `WorkspaceContext` built from the session, `WorkspaceScope` repository base that filters every query by `workspace_id`, `authorize(context, action)` as the single permission function (BR1.7), structlog JSON logger with an allow-list of fields, `GET /health`. Tests: other-workspace id answers 404 on a generic scoped read, log lines hold no unlisted field. Implements BR1.6, BR1.7, NFR1.1 to NFR1.3, NFR12.1, NFR12.3, NFR12.4.
- [ ] **Step 6: Audit write and timeline.** `audit.record(context, action, case_id, outcome, ref)` writing in the caller's transaction, the fixed action list of BR10.4, an allow-list guard against text fields (BR10.2), and a test-only reader. Tests: audit fails the action when its write fails; a scan of entries finds no marker text. Implements BR10.1 to BR10.4, NFR6.1, NFR6.3.

### Part C: Deterministic rules (tests first)

- [ ] **Step 7: Quantity value type. [T-first]** `app/rules/quantity.py`: parse and canonical form of a quantity (1 to 12 integer digits, at most 3 fraction digits, no sign, no leading zeros, trailing fraction zeros removed), exact `Decimal` arithmetic, difference as signed string. Write the failing tests first (valid, zero, 12 digits, 13 digits, 4 fraction digits, negative, leading zeros, exponent, NaN, equal values with different spellings hash equally), then the code. Implements BR4.2, BR5.2, NFR7.1, NFR7.2.
- [ ] **Step 8: Check rule and check run. [T-first]** `app/rules/po_invoice_quantity.py` and `app/rules/check_run.py`: pass, fail with `difference`, `cannot-determine`, `inputsHash` from the sorted confirmed inputs, determinism test (run twice equal), refusal listing unconfirmed fields and unmatched lines (BR5.1), stale derived from `contentVersion` (BR5.4), single transaction storing run, results, exceptions and the move to checks-complete with the version check (BR5.5). Tests first for every case, including a property-style test of 200 random decimal pairs against `Decimal`. Implements BR5.1 to BR5.5, FR8.1.
- [ ] **Step 9: Case state machine and operations. [T-first]** `app/case/transitions.py` and `app/case/service.py`: transition table of `functional-spec.md`, `requestTransition` with `expectedCaseVersion`, `registerDocumentChange`, `bumpContentVersion`, `setSendMarker`, `recordSendOutcome`, `listStaleMarkers`, `lookupSavedContact`, refused lifecycle actions (BR9.1), version and contentVersion rules, timeline and audit in the same transaction. Tests first: every allowed transition, every refused one (table driven), version conflict, marker rules BR9.4 and BR9.5, `listStaleMarkers` age filter. Implements BR9.1 to BR9.6, BR8.4, BR2.5, BR4.4.
- [ ] **Step 10: Approval binding and send-once claim. [T-first]** `app/approval/binding.py` (canonical text and SHA-256 `contentHash`, BR7.4), `app/approval/approve.py` (the claim transaction T1: Owner, Idempotency-Key, status, hash, contentVersion, check-run freshness, cited values confirmed, saved contact, address check, compare-and-set requested to approved, marker pending, body digest; repeat of the same key returns the first result; a different key loses with `approval_already_used`), `app/delivery/send_once.py` (write-ahead `pending` attempt, unique per approval, hash recheck, Owner and saved-contact check, provider call outside any transaction, T2 outcome sent, failed or unknown; never retried). Tests first: tampered subject, changed contact, stale content, double click, two concurrent approvals (real threads on the Docker database, exactly one wins), provider timeout gives `unknown` and no second send, a crash between T1 and the attempt leaves the marker pending and `listStaleMarkers` returns it. Implements BR7.4 to BR7.9, BR8.1 to BR8.3, NFR10.1 to NFR10.6, FR10.4.

### Part D: Remaining backend (tests right after implementation)

- [ ] **Step 11: Identity and workspace.** `identity` module: sign-up (202 for any address state), Argon2id hash, verification token hash and single use, sign-in (401 identical for unknown and wrong, 403 unverified), server-side session with hashed id, 30 minute idle and 12 hour absolute expiry, new id at each sign-in, `GET /me` with CSRF token, CSRF check on authenticated mutating routes and Origin check on pre-session routes, fixed-window `rate_counter` use for sign-in and sign-up, AI processing setting with consent record. Verification mail through `MailProvider`. Tests: sign-up, verify, sign-in, unverified, wrong password, reused token, expired session, CSRF missing, origin mismatch, non-Owner AI setting 403 with audit. Implements BR1.1 to BR1.8, NFR2.1 to NFR2.6, NFR2.12 to NFR2.14, FR1.1, FR5.1.
- [ ] **Step 12: Buyers, contacts and cases.** `case` module routes: `POST /buyers`, `POST /buyers/{id}/contacts`, `POST /cases`, `GET /cases`, `GET /cases/{id}` (with `allowedActions`, timeline, contentVersion), the case number sequence per workspace, paging. Tests: create, duplicate contact 409, other-workspace buyer 404, number sequence under two concurrent creates. Implements BR2.1, BR2.2, FR4.1, NFR1.4, NFR5.2.
- [ ] **Step 13: File store, upload and download.** `documents` module: `DocumentStore` interface, local encrypted implementation (AES-256-GCM, random 96-bit nonce, `key_id`, authenticated data workspace id and document id), upload of PDFs with limits and per-file reasons (207), content hash, case-row lock, duplicate and count checks, rename before commit, orphan sweep function for the worker, `GET /documents/{id}` with audit. Tests: each refusal reason, partial acceptance, encrypted bytes differ from the original, wrong workspace 404, key rotation reads an old `key_id`, tampered ciphertext fails. Implements BR2.3, BR2.4, BR2.6, NFR2.8, NFR2.10, NFR2.15, NFR5.3.
- [ ] **Step 14: Jobs and worker.** `platform/jobs.py` and `worker.py`: `job` claim with `FOR UPDATE SKIP LOCKED`, five slots, lease of 5 minutes with abandon at 4.5 minutes, guarded final commit, lease sweep failing stuck jobs, heartbeat log line, `GET /jobs/{id}`. Tests on the Docker database: two workers never claim the same job, an expired lease fails the job with `lease_expired`, a late finisher cannot overwrite. Implements NFR5.6, NFR5.7, NFR12.4.
- [ ] **Step 15: AI adapter and extraction.** `extraction` module: `AiExtractor` interface, Anthropic implementation (single call per document, 60 s timeout, two retries with backoff and jitter, no tools, gate proof checked before every call), a recorded-response implementation used by tests and the verification command, schema version 1 validation, `unresolved` handling, `POST /cases/{id}/extractions` (flag check, one running job per case, documents present), values stored with source, cost on the run, move to values-review. Tests: flag off makes no provider call, invalid output stores nothing, timeout fails the job, unresolved value has no guess, recorded response end to end, logs hold no document text. Implements BR3.1 to BR3.5, FR6.1, FR5.2, NFR3.1, NFR3.2, NFR4.1, NFR12.2.
- [ ] **Step 16: Value review.** `values` module: `GET /cases/{id}/values`, `PUT /cases/{id}/values/{fieldKey}` (confirm, correct, enter; valueVersion check; canonical quantity; `ValueChange` row; `bumpContentVersion`), readiness rule BR4.5. Tests: confirm, correct, enter for unresolved, stale version 409 with current value, idempotent confirm raises nothing, readiness only when all quantities are confirmed and lines match. Implements BR4.1 to BR4.5, FR7.2 (thin).
- [ ] **Step 17: Exceptions.** `exceptions` module: exception and cited statement built from the fixed template, statement dropped when a source is missing, `notVerified` contains `buyer-receipt-status`, `GET /cases/{id}/exceptions`. Tests: one exception per non-pass result, hand-typed value gives an unknown not a statement, no statement without a source. Implements BR6.1 to BR6.3, FR9 (thin).
- [ ] **Step 18: Drafts and approval routes.** `approval` module routes: create draft, edit draft (voids open request), request approval, preview, approve (Idempotency-Key header), reject. Uses Step 10 code. Tests: Owner-only, reject returns to checks-complete, edit voids the approval, contact choice rules, address-check warning. Implements BR7.1 to BR7.3, BR7.5, BR7.8, FR10.3.
- [ ] **Step 19: Mail provider and test mailbox.** `delivery` module: `MailProvider` interface, file-based test mailbox (one file per message under `MAILBOX_ROOT`, written atomically), a failing and a hanging double for tests, wiring so the verification mail and the approved message use it. Tests: message file content, failure gives `failed`, timeout gives `unknown`. Implements BR8.5, NFR10.6.
- [ ] **Step 20: API contract and generated types.** Assemble the router registry, export OpenAPI to `docs/contracts/openapi.json`, add `scripts/gen_api_types.sh` producing `frontend/src/api/schema.ts`, and a contract test comparing every route and error code with `contract-summary.md` (C1 to C9). Implements NFR8.2, C1 to C9.

### Part E: Frontend scaffold

- [ ] **Step 21: Frontend shell and routes.** React Router with one URL per page (`/signup`, `/verify`, `/login`, `/cases`, `/cases/:caseId`), the route registry, typed API client over the generated types, CSRF header, error envelope handling (401, 403, 404, 409, 429, 5xx plain messages, typed input kept, buttons disabled while a request runs), `data-testid` on every interactive element. No business rules. Tests: client adds CSRF, each error status shows its message, route registry renders. Implements NFR8.1, NFR8.3, S1 (minimal).
- [ ] **Step 22: Screens.** Sign-up and sign-in, verification page, case page (buyer and contact quick-add, new case, PO and invoice upload, job progress polling), values panel (source quote, page, confidence or "unresolved", status badge, confirm and correct), check panel (run, blocked list, pass or fail rows, stale marker), approval panel (statements with citations, draft edit, request approval, Owner preview with recipient and address-check tick, approve with an Idempotency-Key created when the panel opens, reject). Every button follows `allowedActions`. Tests per panel: renders states, disables during request, never shows an unconfirmed value as confirmed, shows "unresolved" not a guess, Approve hidden for non-Owner. Implements FR15.2, FR15.3, FR6.3 (interface side).

### Part F: Verification and documents

- [ ] **Step 23: Synthetic fixtures and recorded response.** Two single-page synthetic PDFs (PO quantity 100 line L1, invoice quantity 120 line L1) under `data/fixtures/u1/` generated by a checked-in script (no real customer data), and the recorded provider response JSON. Implements the verification path inputs.
- [ ] **Step 24: End-to-end API test.** One test following W1 to W11 and the verification path of `functional-spec.md` through the real API, worker, Docker database, recorded provider and the file mailbox: verification mail read from the mailbox, check fails with difference 20, one exception with a cited statement, approve, message in the mailbox, case `sent`, second approve with the same key returns the first result with no second message, audit entries for the actions used and none holding document text, zero messages sent before approval. Also the 20-run case-detail latency check (p95 under 500 ms), no 5xx in the flow, worker heartbeat line, and the reduced volume test (`-m volume` for the full run). Implements the skeleton verification and NFR5.1, NFR5.2, NFR5.5, NFR3.1, NFR4.2.
- [ ] **Step 25: `scripts/verify.sh` and CI workflow.** The 15-stage script of `cicd-pipeline.md` in the approved order (Docker check, test database up and always down, backend install, secret scan, ruff, mypy strict, migrations up-down-up, pytest with `--cov --cov-fail-under=80`, per-module 100% floor, dependency audit, frontend install, API types check, eslint and prettier and tsc, vitest, vite build), failing on the first error with the stage name; `--volume` option; `.github/workflows/ci.yml` calling it (committed but inert until the repository exists). Tests: `scripts/verify.sh --self-test` fails with a clear message when Docker is missing. Implements NFR9.2, NFR7.3, NFR8.2.
- [ ] **Step 26: Documentation.** `README.md` is not touched; `backend/README.md` and `frontend/README.md` are not created. Fresh-checkout commands go into `code-summary.md`, and the controller is proposed the values for the `## Fresh checkout and validation commands` section of `.claude/CLAUDE.md` (not edited by this work). Inline docstrings on public module functions; API docs come from OpenAPI.
- [ ] **Step 27: Run everything and write the Step 5 files.** Run the unit-scoped commands, then `scripts/verify.sh`; write `code-summary.md`, `source-manifest.json` and `traceability.json` (`aidlc engine sensor-traceability --stage code-generation --output-path <path> --write-upstream`).

### Part G: Changes requested at the first review (R-01 to R-05)

The person asked for all five open review concerns to be fixed, the two Major ones first. Each step explains the issue, corrects it, adds tests and runs the checks; no target, threshold or test is weakened. No new data-model element.

- [x] **Step 28: R-01 (Major) start-extraction guards. [T-first]** In `app/extraction/service.py` `start_extraction`: refuse unless the case state is `documents-ready` and both a PO and an invoice are present (refusal reason `documents_missing`, BR3.2); when a job is already active for the case, return that job instead of raising `extraction_running`. Failing tests first: case in `checks-complete` or `approved` is refused and makes no provider call; missing PO; missing invoice; second start returns the first job. Implements BR3.2.
- [x] **Step 29: R-02 (Major) whole-token quote match. [T-first]** In `_validate`: the raw value must appear in the cited quote as a whole number token (no adjacent digit, no adjacent decimal point, thousands commas handled), otherwise the value is stored `unresolved`. Failing tests first: `10` against "Quantity 100", `1` against `11`, `5` against `2025`, plus positive cases (`100`, `1,000`, `12.5`). Implements BR3.3 and the traceable-claim rule of `.claude/CLAUDE.md`.
- [x] **Step 30: R-03 (Minor) omitted required fields.** After validation, every required catalogue key the provider omitted is stored `unresolved` (omitted `po.poReference`, an omitted line). Tests: omitted key and omitted line each produce an unresolved row; no guessed value. Implements BR3.4.
- [x] **Step 31: R-04 (Minor) send snapshot attachments.** Build `MessageSnapshot` attachments from the draft's `attachment_document_ids` with their content hashes so the claim hash and the send hash agree; a draft with an attachment id that cannot be resolved fails closed. Tests: draft with attachments gives equal claim and send hashes; unresolved attachment is refused. Implements BR7.4.
- [x] **Step 32: R-05 (Minor) tenant filter.** `_upsert_confirmed` reads the ConfirmedValue through `scoped()` (workspace filter). Test: a lookup with another workspace's case id finds nothing. Implements NFR1.1.
- [x] **Step 33: Verify and report with evidence.** Run the unit-scoped commands, the 100% floor script and `scripts/verify.sh`; update `code-summary.md` and `traceability.json` (keep every row `OK` with an existing target); report per finding the cause, the fix, the tests and the run output. Do not go on to Build and Test before the changes are reviewed.

## Story and requirement traceability

No user stories exist in this plan; the base is the requirement and rule ids.

| Step | Implements |
|---|---|
| 1, 2, 3 | NFR8.1, NFR9.1 to NFR9.4, NFR7.3, NFR3.3 |
| 4 | entity model, NFR1.1, NFR9.5, BR10.3 |
| 5, 6 | BR1.6, BR1.7, BR10.1 to BR10.4, NFR1.x, NFR6.x, NFR12.x |
| 7, 8 | BR4.2, BR5.1 to BR5.5, FR8.1, NFR7.1, NFR7.2 |
| 9 | BR9.1 to BR9.6, BR8.4, BR2.5, BR4.4 |
| 10 | BR7.4 to BR7.9, BR8.1 to BR8.3, FR10.4, NFR10.x |
| 11 | BR1.1 to BR1.8, FR1.1, FR5.1, NFR2.x |
| 12, 13 | BR2.1 to BR2.6, FR4.1, NFR2.8, NFR2.10, NFR5.3 |
| 14, 15 | BR3.1 to BR3.5, FR6.1, FR5.2, NFR3.x, NFR4.1, NFR5.6, NFR5.7 |
| 16, 17 | BR4.x, BR6.x, FR7.2, FR9.x (thin) |
| 18, 19 | BR7.1 to BR7.3, BR7.5, BR7.8, FR10.3, BR8.5 |
| 20 to 22 | NFR8.2, NFR8.3, C1 to C9, FR15.2, FR15.3 |
| 23 to 25 | verification path, NFR5.1, NFR5.2, NFR5.5, NFR9.2 |

## Assumptions

- [assumption] `workspace.next_case_seq` (integer, default 1): needed by Step 12 to give each workspace its own `C-0001` style case number without a race; the contract needs the number, nothing upstream names the counter.
- [assumption] `job.worker_id`, `job.lease_expires_at`, `job.attempts` (Step 14): needed for the lease and guarded final commit of the NFR design (NFR5.7); `entities.md` lists the Job without them.
- [assumption] `document.key_id` and `document.nonce` (Step 13): needed to decrypt a file after key rotation (NFR2.10); `entities.md` leaves encryption metadata out.
- [assumption] The `rate_counter` table (Step 4) comes from NFR design SD-4 and is used by sign-in and sign-up in U1; U2 adds the other limits.
- [assumption] Folder names `backend/.data/documents/` and `backend/.mailbox/` are settings with these defaults.

## Sources

- `functional-spec.md`, `rules.md`, `entities.md` [rule]
- `contract-summary.md` C1 to C9 [rule]
- NFR design files and `infrastructure-specification.md`, `cicd-pipeline.md` [rule]
- `team.md` Testing Posture and `project.md` rules [rule]

## Testing Contract

```json
{
  "version": 1,
  "methodology": "custom",
  "source": "team",
  "ordering": "Write tests first for the deterministic rules (money, dates, validation, approvals), and write tests right after implementation for every other layer.",
  "scope": "classic",
  "test_strategy": "standard",
  "project_type": "greenfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "- **Methodology**: custom\n- **Ordering**: Write tests first for the deterministic rules (money, dates, validation, approvals), and write tests right after implementation for every other layer.\n- **Methodology evidence**: The user chose the mixed approach (Q3 A). No code exists yet (greenfield). `.claude/CLAUDE.md` requires deterministic financial and date code and tests with every behavior change.\n- Coverage floor before merge: 80% line coverage overall and 100% on the money, date and approval rules (Q4 A).\n- AI evaluation results against the golden set are reported separately and never replace coverage."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "custom",
    "runner_step": "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
      "Custom ordering - Write tests first for the deterministic rules (money, dates, validation, approvals), and write tests right after implementation for every other layer.",
      "Implementation and tests - preserve that exact ordering; do not convert it to layer-local TDD.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:9efa75d31873039470ebb433d8581757ac035c9a8ce08e99b956c4f20d5d9885",
  "contract_sha256": "sha256:76501edeb8fa01f567c6d4cf37505d2c3d4f679829ede95dfa21eae5893f3629"
}
```

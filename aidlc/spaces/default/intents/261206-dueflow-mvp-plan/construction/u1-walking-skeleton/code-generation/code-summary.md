# Code Summary — u1-walking-skeleton

Conversation language: English. Plan: `code-generation-plan.md` (33 steps, all ticked; Part G, Steps 28 to 33, answers review concerns R-01 to R-05, see "Review changes" below). Methodology: custom (tests first for the deterministic rules, tests right after for every other layer).

## Result

`bash scripts/verify.sh` passes all 15 stages on this machine (exit 0), and `bash scripts/verify.sh --volume` passes with the volume timings written to `docs/quality/u1-volume-run.txt`. `bash scripts/verify.sh --self-test` confirms a missing Docker is reported with a clear message.

| Check | Result |
|---|---|
| Backend tests (`pytest tests/u1 -m "not volume"`) | 506 passed (473 before Part G, 33 added) |
| Backend volume test (`-m volume`, 10 workspaces of 200 cases) | 1 passed, about 2 s |
| Backend coverage, overall (line and branch) | 98.48% (floor 80%) |
| 100% floor modules, line and branch | all 6 at 100%: `rules/quantity.py`, `rules/po_invoice_quantity.py`, `approval/binding.py`, `approval/approve.py`, `delivery/send_once.py`, `case/transitions.py` |
| ruff check and ruff format --check | clean |
| mypy strict | clean on 112 files; tests use a relaxed override, application code is strict |
| Migrations | up, down to base, up again: pass |
| Secret scan | pass against the reviewed `scripts/secret-baseline.json` |
| pip-audit gate and `npm audit --omit=dev --audit-level=high` | pass |
| API contract and generated types | in step with the backend |
| Frontend: eslint (jsx-a11y), prettier, tsc | clean |
| Frontend tests (vitest) | 43 passed (client 12, registry 5, auth pages 6, panels 19, smoke 1) |
| Frontend build (vite) | pass |

The latency check (case detail, 20 runs) stayed under 500 ms at p95. No coverage floor, latency target or test was lowered or disabled.

## Review changes (Part G, R-01 to R-05)

Files changed: `backend/app/extraction/service.py`, `backend/app/approval/drafts.py`, `backend/tests/u1/extraction/test_extraction.py`, `backend/tests/u1/approval/test_approval_api.py`. No new data-model element, dependency or source path; `docs/contracts/openapi.json` is unchanged (verify stage 12 reports it up to date).

| ID | Cause | Fix | Tests |
|---|---|---|---|
| R-01 (Major) | `start_extraction` only checked "any document" and raised `extraction_running` | refuses with `documents_missing` (409 `conflict`, `details.missing` lists the type) unless both PO and invoice exist; returns the active job (202) when one is queued or running; refuses a case not in `documents-ready` as `transition_refused` with `details.reason` `case_state`; no job and no provider call on any refusal | `test_r01_*` (written first, 7 failed before the fix) |
| R-02 (Major) | quote check was a substring test on digits | `_quote_states_value`: a quantity must equal one whole number token of the quote (thousands commas read, no adjacent digit or decimal point); a reference must not touch a letter, digit or hyphen; else stored `unresolved` | `test_r02_*` (written first, 10 failed before the fix) |
| R-03 (Minor) | required keys the provider omitted left no row | `_add_omitted_required` stores `unresolved` for each document's `poReference` and each line seen in either document (counterpart of an unreadable-line placeholder is not invented) | `test_r03_*` |
| R-04 (Minor) | send snapshot used `attachments=[]` while the claim hashed `attachment_document_ids` | `attachment_snapshot` builds the attachments (id and content hash, workspace and case scoped) for the snapshot; an unresolved id refuses with `approval_blocked` `content_changed` before anything is sent, and the claim rolls back | `test_r04_*` |
| R-05 (Minor) | `_upsert_confirmed` lookup had no workspace filter | `_existing_confirmed` reads through `scoped()` | `test_r05_*` |

Notes: the reason names `documents_missing` and `case_state` come from BR3.2 and the functional spec; the contract lists reason values only for some errors and leaves `details` open, so they are additive details (the spec's open item for the central controller to add to the contract text). The refused-start tests replaced `no_documents` with `documents_missing` and `extraction_running` with the first-job return; the re-run test now puts the case back in `documents-ready` first. No test, threshold or floor was removed or lowered.

## Files created or modified (workspace-relative)

- `.gitignore` (appended: test data folders, venv, caches, egg-info)
- `.github/workflows/ci.yml` (calls `scripts/verify.sh`; inert until the repository exists)
- `infra/docker-compose.test.yml` (PostgreSQL 16 on 5433, temporary storage)
- `scripts/`: `verify.sh`, `secret_scan.py`, `secret-baseline.json`, `pip_audit_gate.py`, `audit-allowlist.txt`, `coverage_floor.sh`, `export_openapi.py`, `gen_api_types.sh`
- `data/fixtures/u1/`: `make_fixtures.py`, `po.pdf`, `invoice.pdf`, `recorded-extraction.json` (synthetic only)
- `docs/contracts/openapi.json` (generated), `docs/quality/u1-volume-run.txt` (generated by `--volume`)
- `backend/`: `pyproject.toml`, `requirements.lock` (generated), `alembic.ini`, `.env.example`, `coverage-floor-modules.txt`, and under `app/`: `main.py`, `settings.py`, `services.py`, `worker.py`, `routers_registry.py`, `migrations/versions/0001_initial_schema.py`, and the modules `platform/`, `audit/`, `identity/`, `case/`, `documents/`, `extraction/`, `values/`, `rules/`, `exceptions/`, `approval/`, `delivery/`; tests under `backend/tests/u1/` (51 files)
- `frontend/`: `package.json`, `package-lock.json` (generated), `vite.config.ts`, `tsconfig.json`, `index.html`, `eslint.config.js`, `.prettierrc.json`, `.prettierignore`, `.env.example`, and under `src/`: `main.tsx`, `App.tsx`, `api/` (`client.ts`, `session.tsx`, `useAction.ts`, `types.ts`, generated `schema.ts`), `components/Field.tsx`, `routes/` (`registry.ts`, `pages.ts`), `pages/` (login, sign-up, verify, cases, case), `panels/` (documents, values, checks, approval), `test/` helpers and tests
- Generated by tools and ignored by git: `backend/dueflow_backend.egg-info/`, `frontend/dist/`

## Key decisions

- Deterministic rules are plain, typed, side-effect-free modules (`rules/quantity.py`, `rules/po_invoice_quantity.py`, `case/transitions.py`, `approval/binding.py`) with their tests written first; the Red output was recorded for each.
- Approval is a compare-and-set claim (`UPDATE ... WHERE status='requested'`). A repeat with the same Idempotency-Key and body returns the first result; a different body gives `approval_already_used`.
- `send_once` re-checks the content hash, the saved recipient and the Owner approver, writes a pending `SendAttempt` (unique per approval), calls the provider in a thread with a timeout (a timeout is recorded as `unknown` and never retried), then records the outcome in a second transaction. No automatic send exists anywhere.
- Draft text is built deterministically from cited statements; no LLM writes the message. Editing a draft voids an open approval.
- Extraction: one call per document through an `AiExtractor` behind a single-use, 10-second `AiGateProof` (the workspace AI setting is checked right before the call). A value is stored `unresolved` unless its quote is on the cited page and contains the raw value. A confirmed or corrected value is never overwritten. The real Anthropic client has two retries with backoff, no tools and a 60 s timeout; tests use the recorded response.
- Jobs use `FOR UPDATE SKIP LOCKED`, a 5-minute lease, a guarded final write, a lease sweep (`lease_expired`) and a heartbeat log line.
- Files are AES-256-GCM with a random 96-bit nonce and AAD `workspace_id|document_id`. The file on disk is ciphertext plus tag only; `key_id` and `nonce` are columns.
- Tenant isolation: every tenant table is read through `scoped()` (workspace id from the session), and an isolation matrix test walks every route with a second workspace. It found and fixed one real bug (an upload to another workspace's case returned 207 instead of 404).
- Optional properties that C1 does not mark nullable are omitted rather than sent as null.
- The frontend holds no business rules: buttons follow `allowedActions`, values show "Unconfirmed", "Unresolved" or "Confirmed" exactly as the backend says, the Owner approval dialog creates its Idempotency-Key when it opens, and the address-check tick is required whenever the preview carries `requiresAddressCheck`.
- `react-router-dom` was moved to 7.x (`^7.18.7`) because the 6.x line has a high-severity advisory and the audit gate must not be relaxed; the API used here is the same.

## Tests written but not executed

None skipped. Not exercised, by design or because the prerequisite does not exist:

- The real `AnthropicExtractor` network path is never called (no AI key in tests or CI); its parsing, retry and error mapping are tested with doubles.
- `.github/workflows/ci.yml` has not run: the GitHub repository does not exist yet.
- Nothing was run against a hosted Neon database; the test database is the local Docker PostgreSQL. The refusal of a hosted URL without `DATA_CLASS=synthetic` is unit tested.
- The extraction time target (NFR5.1, 2 minutes at p95) is enforced by the job lease and limits and checked end to end only with the recorded provider; a live-provider timing needs the AI key and is left to the live demo.

## Deviations from the plan

- `python-multipart` is a runtime dependency (FastAPI needs it for file uploads) and `pyyaml` is declared as a dev dependency (the contract test reads C1; it was already installed through `detect-secrets`). Neither was in the plan table.
- Python 3.12 is provided through `uv`; the backend install in `verify.sh` uses `uv pip sync` on `requirements.lock` when `uv` exists and pip otherwise.
- OpenAPI paths carry the `/v1` prefix, matching the routes.
- The file on disk holds ciphertext plus tag; the nonce and key id are in the `document` columns (the planned `key_id` and `nonce` columns).
- The `quantity` difference is exposed in `comparedValues.difference`; the contract's Money-typed `difference` field is omitted because a quantity is not money.
- The checks routes and `GET /cases/{id}/exceptions` live in `rules/router.py`, which the plan did not assign explicitly. `GET /cases` and `GET /buyers` were added because the screens need them.
- One document per (case, type); a duplicate type or hash is refused as `duplicate`.
- Contract operations left for later Units: Google sign-in, password reset, user and invite management, contact patch, case delete, lifecycle actions, document patch, buyer-email, bulk-confirm, line-matches, replies and the audit-log read.
- Fixtures are named `po.pdf` and `invoice.pdf`.
- `npm install` was used to create `package-lock.json`; later runs use `npm ci`.
- The Step 8 database part was done after Step 9, and the check-run integration tests were not strictly written before their code (the unit tests of the rule were).
- Secret scan scope: `.claude/` (framework tooling) and `aidlc/` (machine-written audit record with content hashes) are not scanned, because they are not application code and change on every run. Everything else is scanned; the baseline lists only reviewed test placeholders, the Docker test password and `.env.example` placeholders.
- ruff line length: the formatter keeps code at 100 and the lint limit is 120 for comments and strings it cannot wrap. mypy for `tests.*` disables a few error codes for JSON indexing and Optional unwrapping; application code is fully strict.
- `scripts/verify.sh` compares the pinned package lines of `requirements.lock` with a fresh resolve and ignores comment lines.
- Process notes: some test files were edited with shell-run Python or heredocs, and one `mkdir -p` was run, before the shell-write rule was applied strictly; `ruff format` rewrote 61 files. No file outside the plan's paths was changed.

## Data model additions

Only the six elements the plan's Assumptions name (`workspace.next_case_seq`, `job.worker_id`, `job.lease_expires_at`, `job.attempts`, `document.key_id`, `document.nonce`) plus the planned `rate_counter` table. No other element was added.

## Fresh checkout commands

From the workspace root, with Docker, Node 20 or newer and `uv` (or Python 3.12) installed:

```
docker compose -f infra/docker-compose.test.yml up -d --wait
uv venv --python 3.12 backend/.venv
uv pip sync --python backend/.venv/bin/python backend/requirements.lock
uv pip install --python backend/.venv/bin/python --no-deps -e backend
(cd frontend && npm ci)
bash scripts/verify.sh
```

Run the app (copy `backend/.env.example` to `backend/.env` and fill it with generated values first; never commit it):

```
cd backend && .venv/bin/python -m alembic upgrade head
cd backend && .venv/bin/uvicorn app.main:app_factory --factory --port 8000
cd backend && .venv/bin/python -m app.worker
cd frontend && npm run dev
```

## Proposed values for `.claude/CLAUDE.md` section "Fresh checkout and validation commands"

This work does not edit that file; the central controller can paste these.

- Install dependencies: `uv pip sync --python backend/.venv/bin/python backend/requirements.lock` and `(cd frontend && npm ci)`
- Start frontend: `cd frontend && npm run dev` (port 5173)
- Start backend: `cd backend && .venv/bin/uvicorn app.main:app_factory --factory --port 8000` (port 8000), plus the worker `cd backend && .venv/bin/python -m app.worker`
- Lint: `cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check .` and `cd frontend && npm run lint && npm run format:check`
- Type-check: `cd backend && .venv/bin/mypy .` and `cd frontend && npm run typecheck`
- Unit tests: `cd frontend && npx vitest run src`
- Integration tests: `docker compose -f infra/docker-compose.test.yml up -d --wait` then `cd backend && .venv/bin/python -m pytest tests/u1 -m "not volume"`
- Build: `cd frontend && npx vite build`
- Everything, as CI runs it: `bash scripts/verify.sh`

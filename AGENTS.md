# AGENTS.md: DueFlow

Instructions for every agent and developer in this repository, including the Software Factory agents (`spec-writer`, `builder`, `reviewer-*`, `approver`). Governance, approval rules and AI-DLC process live in `.claude/CLAUDE.md`; read it first and follow it. This file holds the commands, structure and conventions. If the two ever disagree on a **command**, this file wins; on **scope, approvals or governance**, `.claude/CLAUDE.md` wins.

Status key used below: **[verified]** means the command was run in this repository on 2026-12-09 and worked. **[environment]** means it depends on something this repository cannot supply (a real database, secrets, a tool you must install). Nothing here is documented from memory.

## What this is

DueFlow reads supplier invoice packs (PO, invoice, delivery challan, GRN, emails), extracts values with evidence, runs deterministic checks, explains exceptions and prepares a draft message. Every money-affecting value, outbound message and sensitive case-state change needs human approval. Business context: `docs/context/PROJECT_BRIEF.md`.

## Layout

```
backend/                 Python 3.12 API and worker (FastAPI, SQLAlchemy, Alembic, PostgreSQL)
  app/                   application code, one folder per domain (approval, audit, case, compliance,
                         delivery, documents, exceptions, extraction, fulfilment, identity,
                         insights, inventory, knowledge, payments, platform, procurement,
                         rules, signals, values)
  app/migrations/        Alembic migrations (script_location in backend/alembic.ini)
  fixture_checks/        validators for the golden-set fixtures (never imported by app/)
  evals/                 NFR4/FR14.3 evaluation harness over the golden packs (never imported by
                         app/; needs a real AI_API_KEY, so it is not part of verify.sh or CI)
  tests/                 u1/ (walking skeleton), fixtures_packs/ (fixture checks), evals/ (harness)
  requirements.lock      pinned dependencies (see "Dependencies")
frontend/                React 18, TypeScript, Vite, Vitest (separate from the backend)
  src/api/               typed client; schema.ts is GENERATED from docs/contracts/openapi.json
data/fixtures/           synthetic documents only (see "Fixtures")
docs/contracts/          openapi.json, the committed API contract (generated, do not hand-edit)
docs/context/            the project brief (Markdown); docs/quality/ procedures and evidence
                         (requirements, architecture decisions and unit designs are AI-DLC records: see README.md)
infra/                   docker-compose.test.yml (test database), docker-compose.demo.yml (local
                         demo database), start-prod.sh (the production image's entrypoint)
scripts/                 verify.sh, structure_check.py (+ baseline, exceptions) and their helpers
factory/                 Software Factory: backlog, dashboard, tools/ (guard script), tests/ (jobs/ is gitignored)
aidlc/                   AI-DLC records, audit log and memory. Governance files: see the rules below
.claude/                 AI-DLC framework, agents, skills, project instructions
Dockerfile               production image (frontend build + backend); see docs/deploy.md
render.yaml              Render blueprint; see docs/deploy.md
infra/terraform, infra/server, .github/workflows/release.yml   AWS server, its services, releases; see docs/deploy-aws.md
```

Frontend and backend stay separate. They talk only through the API contract.

## Set up a fresh checkout

Prerequisites **[verified]**: Docker with a running daemon, Node 20 or newer, `uv` (or Python 3.12). The checked machine had Node 24 and uv 0.13. Reading scanned pages and images also needs the system programs `tesseract` (English and Hindi data) and `pdftoppm`: `sudo apt-get install tesseract-ocr tesseract-ocr-hin poppler-utils`. Without them text PDFs still work and a scan fails with `ocr_unavailable`.

```bash
# backend (verified: this is what scripts/verify.sh stage 3 runs)
uv venv --python 3.12 backend/.venv
uv pip sync --python backend/.venv/bin/python backend/requirements.lock
uv pip install --python backend/.venv/bin/python --no-deps -e backend

# frontend [verified]
cd frontend && npm ci --no-audit --no-fund
```

A new worktree has neither `backend/.venv` nor `frontend/node_modules` (both are gitignored). Run both blocks in it before anything else.

## Run locally

The app needs a PostgreSQL database and a handful of settings. For local work use the throwaway test database; do not point a local run at a real database.

```bash
docker compose -f infra/docker-compose.test.yml up -d --wait     # PostgreSQL 16 on 127.0.0.1:5433 [verified]
export TEST_DB_PASSWORD="$(sed -n 's/.*POSTGRES_PASSWORD: //p' infra/docker-compose.test.yml)"   # throwaway value, read from the compose file
export DATABASE_URL="postgresql+psycopg://dueflow:${TEST_DB_PASSWORD}@127.0.0.1:5433/dueflow_test"
export ENVIRONMENT=local FILE_KEY_CURRENT=k1
export SESSION_SECRET="$(head -c 24 /dev/urandom | base64)"
export FILE_KEY_k1="$(head -c 32 /dev/urandom | base64)"
export APP_ORIGIN=http://localhost:5173 DOCUMENT_ROOT=backend/.data/documents MAILBOX_ROOT=backend/.mailbox
cd backend && .venv/bin/python -m alembic upgrade head          # migrations [verified]
.venv/bin/python -m uvicorn app.main:app_factory --factory --port 8000   # API [verified: /health and /docs return 200]
.venv/bin/python -m app.worker                                   # background worker [verified: starts, heartbeats]
cd ../frontend && npm run dev                                    # http://localhost:5173 [verified]
docker compose -f infra/docker-compose.test.yml down            # stop the database when finished
```

- The Vite dev server proxies `/v1` to `VITE_API_PROXY_TARGET` (default `http://localhost:8000`). An unauthenticated `GET /v1/me` through port 5173 returns 401, which shows the proxy works.
- `npm run dev` is pinned to port 5173 with `--strictPort`. To use another port (Factory worktrees must): `cd frontend && npx vite --port <port> --strictPort` **[verified]**; the command-line port overrides the config.
- Migration down and up: `alembic downgrade base` then `alembic upgrade head` **[verified]** as part of `verify.sh` stage 7.
- **[environment]** A hosted database (Neon) needs `DATABASE_URL` with `sslmode=require` and `DATA_CLASS=synthetic`; the app refuses a non-local database without it. Copy `backend/.env.example` to `backend/.env` (never commit it). `AI_API_KEY` is only for the live demo; tests and CI never use it. These paths were not run here.

### Demo run

`bash scripts/demo.sh` starts a persistent demo database (port 5434, `infra/docker-compose.demo.yml`), the API, the worker and the web app, reading AI and SMTP settings from `backend/.env`. Test and verify runs use the other database (port 5433) and never touch demo data. With `SMTP_HOST` set, email is really sent, to any address (the script does not forward `RESEND_API_KEY`; that is for the hosted app). Mail failures log a `mail_reason`; `docs/deploy.md` "Email" says what each one means. `GOOGLE_CLIENT_ID` in `backend/.env` turns on Google sign-in; the script gives the same value to the web app as `VITE_GOOGLE_CLIENT_ID`. See `docs/deploy.md`.

## Verify (the single definition of "the build is good")

```bash
bash scripts/verify.sh          # all stages, stops at the first failure [verified: exit 0, 2026-12-11]
bash scripts/verify.sh --self-test   # checks the missing-Docker message
```

It runs, in order: prerequisites, test database up, backend install, secret scan, ruff, mypy strict, migrations up-down-up, backend tests (80% overall), 100% floor on the modules in `backend/coverage-floor-modules.txt`, backend dependency audit, frontend install, frontend audit, API contract and type check, frontend lint/format/type-check, frontend tests, frontend build. CI (`.github/workflows/ci.yml`) runs this same script. It starts and stops the test database itself, so **do not run it while another run or the test database is using port 5433**.

Individual checks, each **[verified]** on 2026-12-09:

| Purpose | Command (run from the repository root) |
|---|---|
| Backend lint | `cd backend && .venv/bin/python -m ruff check --config pyproject.toml .` |
| Backend format check | `cd backend && .venv/bin/python -m ruff format --config pyproject.toml --check .` |
| Backend type-check | `cd backend && .venv/bin/python -m mypy .` |
| Backend tests with coverage | `cd backend && .venv/bin/python -m pytest tests/u1 tests/fixtures_packs tests/evals -q --cov=app --cov=fixture_checks --cov=evals --cov-branch --cov-report= --cov-fail-under=80 -m "not volume"` (needs the test database up) **[verified 2026-12-19]** |
| Fixture checks only | `cd backend && .venv/bin/python -m pytest tests/fixtures_packs -q --no-cov -m "not volume"` |
| Evaluation harness (NFR4/FR14.3) | `cd backend && .venv/bin/python -m evals.cli` **[environment]**: needs a real `AI_API_KEY` (never used by tests or CI) and the fixture packs signed off (`data/fixtures/packs/README.md`); not run here. `tests/evals` tests the harness itself with a recorded provider, not a real one. |
| 100% coverage floor | `PYTHON=backend/.venv/bin/python bash scripts/coverage_floor.sh` (after the coverage run above) |
| Secret scan | `backend/.venv/bin/python scripts/secret_scan.py` |
| Frontend lint | `cd frontend && npm run lint` |
| Frontend format check | `cd frontend && npm run format:check` (the fixer `npm run format` exists in `package.json` but was not run) |
| Frontend type-check | `cd frontend && npm run typecheck` |
| Frontend tests | `cd frontend && npm run test` (scoped: `npx vitest run src/<file>.test.tsx`) |
| Frontend build | `cd frontend && npm run build` |
| Contract and types up to date | `bash scripts/gen_api_types.sh --check` |
| Structure check (sizes, layer boundaries) | `python3 scripts/structure_check.py` (exit 1 on any new violation; baseline in `scripts/structure-baseline.json`) |
| Structure check tests | `backend/.venv/bin/python -m pytest scripts/tests -q` (40 tests on synthetic trees; not part of `verify.sh`) |
| Factory guard tests | `backend/.venv/bin/python -m pytest factory/tests -q` (38 tests, disposable repositories, no database; not part of `verify.sh` yet) |

Run a scoped test during work and the full set before you finish. Never lower a threshold, skip a stage or edit a test so it passes. The volume test (`-m volume`, `verify.sh --volume`) was not run in this setup.

## API contract and generated types

`docs/contracts/openapi.json` is generated from the backend, and `frontend/src/api/schema.ts` is generated from it. Never edit either by hand.

```bash
bash scripts/gen_api_types.sh          # regenerate both [verified in --check mode]
bash scripts/gen_api_types.sh --check  # fail if either is stale [verified: both up to date]
```

Changing an approved contract needs an explicit decision update from the central controller first (`.claude/CLAUDE.md`). A backend change that alters the OpenAPI output must come with the regenerated files and the decision reference.

## Fixtures

All fixtures are invented. Every document says `SYNTHETIC SAMPLE - NOT A REAL DOCUMENT`. Never add a real document, customer name, bank detail or personal data (`docs/quality/real-documents-procedure.md`).

```bash
backend/.venv/bin/python data/fixtures/packs/tools/generate.py --out <empty-or-scratch-folder>   # [verified]
```

Regenerating into a scratch folder gave output byte-identical to the committed `data/fixtures/packs/` (10 packs). Regenerate only when a task says so, commit the output with it, and note that a changed pack needs a person's new review. All 10 packs are currently `review-pending`; the evaluation harness counts none as usable until a named person signs off. Validate with the fixture checks command above (247 passed, 1 skipped when verified).

## Dependencies

- Backend: pinned in `backend/requirements.lock`, installed with `uv pip sync`. Regenerate with `uv pip compile backend/pyproject.toml --extra dev --extra fixtures --python 3.12 --upgrade -o backend/requirements.lock`. Without `--upgrade`, `uv` keeps the old pins and changes only comments. A lock change is a dependency change: explain it and get approval.
- Frontend: `frontend/package-lock.json`, installed with `npm ci`.
- Do not add a dependency, service, MCP server or agent without explaining the need and the trade-off (`.claude/CLAUDE.md`).
- Known follow-up: `verify.sh` stage 3 fails whenever any transitive dependency publishes a new release, and the fix command it prints does not fix it. Not yet changed.

## Structure rules

These are binding for every builder, reviewer and developer. They exist so DueFlow keeps a deliberate structure instead of drifting as code is generated. `python3 scripts/structure_check.py` enforces the measurable ones **[verified]**; reviewers enforce the rest.

### Backend layers (`backend/app/`)

| Layer | Lives in | May do | Must not |
|---|---|---|---|
| HTTP | `<domain>/router.py` | parse and validate the request, call one service function, shape the response | import `sqlalchemy` or `app.platform.models`; hold business rules; run queries |
| Use cases | `<domain>/service.py` (split into `queries.py` / `views.py` past about 250 lines) | open or join the unit of work, call policy, repositories and providers, write the audit entry | import `fastapi`; know about HTTP |
| Pure rules | `<domain>/policy.py`, `transitions.py`, `rules/` | decide: states, permissions, money, dates, validation | import `sqlalchemy`, `fastapi`, `app.platform.db` or `app.platform.models`; do I/O |
| Persistence | `platform/models.py`, `platform/db.py`, migrations | map and store | contain business decisions |
| Infrastructure | `platform/` | db, errors, logging, request pipeline, context, rate limits, jobs | import any domain package (`case`, `identity`, `approval`, ...) |
| Providers | `delivery/`, `extraction/provider.py`, `documents/store.py`, `documents/s3_store.py` | talk to mail, AI, file storage behind an interface | be called from routers |

Dependencies point downward: router → service → policy/persistence → platform. Domain packages must not form an import cycle (checked, including lazy imports).

### Frontend layers (`frontend/src/`)

```
api/          the only code that calls fetch (api/client.ts), plus session, useResource, usePolling, useCan; generated schema.ts
theme/        design tokens and the MUI theme
components/   shared, feature-agnostic UI: StatusChip, ConfirmDialog, LiveRegion, ErrorMessage, DataRegion, Records, PageTabs, SidePanel, SectionHeader
features/<f>/ one folder per feature (auth, cases, case, timeline, settings, audit): its components, hooks and tests
pages/        thin route targets that compose a feature; no logic
routes/       the route registry
```
`layouts/` does not exist; the shells live in `components/`. Dependencies point downward: pages → features → components → api/theme. `components/`, `api/` and `theme/` never import `features/`, `pages/` or `layouts/`. A feature never imports another feature; shared code moves to `components/` or `api/`.

### One owner per shared behaviour

Add to the owner; never write a second copy. A copy of a rule in another place is a defect even when it is "just a few lines".

| Behaviour | Owner | Notes |
|---|---|---|
| Who may do what | `platform/authz.py` (one action list), refused and audited by `audit/gate.py` (`authorize`) | the UI never infers permission from `role` or `state`; it uses `allowedActions` and `useCan` |
| One address, several workspaces | `identity/accounts.py` | the only code that reads or changes memberships, passwords and the verified state by address, under a lock on the address |
| Erasing a deleted workspace | `lifecycle/erase.py` | finds the tables from the models; a new table needs a `workspace_id` or a foreign key to a table that has one |
| Accounts outside DueFlow | `connections/service.py` (add, remove, use), `connections/vault.py` (sealing keys), `connections/calls.py` (the calls) | one file per provider beside them; what a provider says is never repeated |
| Rows from an outside account | `imports/` | shown and chosen by a person, then through the import that files use; no second way in |
| Reading an address a person typed | `sources/fetch.py` | the only code that opens a link given by a person; public https addresses only, each redirect checked |
| Case state transitions | `case/transitions.py` | pure; the allowed-actions table must be derived from or tested against it |
| Audit entries | `audit/recorder.py` (`record`) | every state change and refusal; a new action goes in `audit/areas.py` too, a new kind of record in `audit/subjects.py` |
| Errors | `platform/errors.py` (one envelope); frontend `api/client.ts` (`messageFor`) | raise the helper, never a bare `HTTPException` |
| Validation of external input | pydantic request schemas at the router; domain checks in `policy`/`rules` | |
| Transactions | opened at the edge (router or worker) and passed down as a `Session`; a service opens its own only when a refusal must be kept (see `authorize`) | |
| API calls from the browser | `api/client.ts` | no `fetch` elsewhere; no per-component retry loops |
| Loading, error and empty UI | `api/useResource`, `api/usePolling`, shared `DataRegion` / `ErrorMessage` | |
| Google's scripts | `components/googleIdentity.ts` | sign-in and `components/googleDrive.ts`; `PAGE_POLICY` in `app/main.py` names what they may load |
| Files and documents | `documents/store.py`, `documents/pdf_check.py` | get the store from `documents/open_store.py`: S3 or a folder, as the settings say |
| Page parts, add forms, headings | `components/PageTabs`, `SidePanel`, `SectionHeader` | no card boxes; an add form opens in the side panel |
| Lists of records | `components/Records` (search, parts, sort, pages) over `DataTable`; `RowLink` opens the row | few columns; detail goes in the record or a side panel |
| Icons | `components/Icon` | the only file that imports `@phosphor-icons/react`, one icon at a time |
| Amounts on screen | `components/money.ts` | commas only; the backend calculates |
| Status chips, colours, spacing | `theme/` and `components/StatusChip` | no inline `style={{}}` blocks |

### File size limits

| File | Limit |
|---|---|
| Page (`pages/`, `*Page.tsx`) | 120 lines |
| UI component (`.tsx`) | 200 lines |
| Any other source file (Python and TypeScript) | 300 lines |
| Tests, migrations, generated files (`api/schema.ts`) | exempt |

### Existing debt and exceptions

- Existing violations are recorded in `scripts/structure-baseline.json`. A baselined file passes only while it is unchanged. **A file you modify, and any new file, must comply.** Never edit the baseline by hand to make a check pass; it is regenerated (`--write-baseline`) only when a person approves it.
- The same applies to boundary violations, inline `style={{}}` blocks and role checks in the UI: existing ones are accepted only in files you do not touch; a file you modify must have none.
- An exception is an entry in `scripts/structure-exceptions.json` with `rule`, `path`, `reason` and `approvedBy`. An entry without a reason or approver is invalid. Builders may *propose* an exception in `build.md`; only a person approves it. Do not refactor unrelated code to dodge a limit, and do not split a file into meaningless pieces.
- Do not create an abstraction for a few repeated lines. An abstraction needs a named responsibility and at least two real users.

### File ownership in factory jobs

A task card lists its owned files. Edit only those. A shared file (`package.json`, theme, shared components, route registry, `verify.sh`) has one owning task; anyone else who needs a change writes a rework note. Two jobs never edit the same file.

## Code conventions

- Python: ruff (line length 100, rules `E F I B UP S FBT003`), mypy strict, typed request and response schemas validate all external input.
- TypeScript: ESLint (with jsx-a11y), Prettier, strict `tsc`.
- Deterministic code for money and dates; never in prompts or UI. Match the style of neighbouring files; add or update tests with every behaviour change.
- Never commit `.env`, secrets, `backend/.data/`, `backend/.mailbox/`, real documents, or build output.

## Git and worktrees

- `main` is the base; factory jobs integrate into `aidlc/<unit>`. No remote is configured yet. Commit messages are short, one line, conventional style (for example `chore: establish DueFlow project baseline`).
- Stage explicit paths, never `git add -A`. Leave the tree clean when you finish.
- Parallel work uses one Git worktree and one branch each, one bounded task per worker, and no two workers edit the same file. The controller resolves conflicts.
- Original binary documents (`.docx`) are intentionally not in Git (`docs/context/source/README.md`).

## Software Factory

Entry point: the `/factory` skill (`.claude/skills/factory/SKILL.md`). Pipeline: `spec-writer`, then `builder`, then four reviewers in parallel (`reviewer-code`, `reviewer-security`, `reviewer-ux`, `reviewer-ui`), then `approver`. Each agent writes exactly one file in `factory/jobs/<job-id>/` (job state is gitignored runtime state).

Rules for every factory agent:

1. **Never modify `aidlc/` or `.claude/`.** Those hold governance records, the audit log and the factory's own definitions. Report a needed change in `build.md` or your review file instead.
2. Work only in your job's worktree and on the files your task owns. Do not touch the main checkout or another job's files.
3. Builders: the task card's acceptance criteria are your test plan. Run `python3 scripts/structure_check.py` before you finish; it must report 0 new violations. If a limit cannot be met, propose an exception in `build.md` and stop; do not edit the baseline or exceptions files. Record the command and result for each in `build.md`. Run the checks in the table above for the area you changed. Lint only files you changed and never run a repo-wide `--fix`.
4. Reviewers: enforce the structure rules above (layer placement, one owner per behaviour, file ownership, size) in addition to correctness; a new duplicate of an existing rule is `CHANGES`. Write `VERDICT: PASS` or `VERDICT: CHANGES` as the first line, and only block on real problems in this change.
5. Approver: escalate to a human for changes to authentication or identity, new dependencies, CI or build scripts, database schema, outbound email, or any decision that is really a product decision.
6. Rework is bounded: at most 2 builder resumes (3 review rounds), then the job goes to a human.
7. **Merging.** Jobs integrate only into their unit branch `aidlc/<unit>`, never `main`, and only through `python3 factory/tools/factory_guard.py --repo . integrate --job <id>` (squash commit, SHA recorded in `integration.json`). Do not run `git merge`, `checkout`, `reset` or `push` for a job. The guard refuses a missing or `main` target, anything but four `VERDICT: PASS` files in the final round plus an `APPROVE` decision, conflicts, a dirty worktree, and any diff under `aidlc/`, `.claude/` or `factory/`. AI-DLC verifies the unit branch, accepts the unit and merges it to `main`. Details: `.claude/skills/factory/SKILL.md`.
8. Worktrees: `../dueflow-factory/<job-id>` on branch `factory/<job-id>`. Ports: builder `5100 + 10n`, UX reviewer `5101 + 10n`, UI reviewer `5102 + 10n`, where `n` is the job number; start Vite on that port as shown above.
9. **Test database.** Compose names its project after the folder (`infra`) in every worktree and the port 5433 is fixed, so concurrent runs share one container. This was reproduced: with two overlapping jobs, one job's `down` stopped the other's database. Any command that starts the test database must run under the lock: `python3 factory/tools/factory_guard.py --repo . db-lock --holder <job-id> -- bash scripts/verify.sh`. With the lock the same overlapping run finished cleanly. Database jobs are therefore serialised, not parallel; frontend-only commands need no lock. A database per job is a later improvement.
10. **[environment]** Builders and the UX and UI reviewers look at pages with the `agent-browser` CLI. It was installed on the checked machine on 2026-12-11 (headless use there needs `--args --no-sandbox`). Where it is missing, say in your file that the page was not viewed rather than claiming it was.

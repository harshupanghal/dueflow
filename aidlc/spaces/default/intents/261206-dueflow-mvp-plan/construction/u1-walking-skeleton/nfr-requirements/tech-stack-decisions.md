# Technology Stack Decisions — u1-walking-skeleton

Decided with you in the questions file (Q1 to Q6). Each new dependency has its need and trade-off stated, as the project rules require. Versions are pinned when Code Generation creates the lock files.

## Requirements this stack must meet

| ID | Requirement | Check |
|----|-------------|-------|
| NFR8.1 | The frontend and backend are two separate applications in separate folders (`backend/`, `frontend/`) with their own dependencies, built and tested separately. | Each runs its own lint, type-check and tests without the other running. |
| NFR8.2 | They communicate only through the versioned `/v1` REST API described by OpenAPI (contract C1). The frontend's API types are generated from the backend's OpenAPI document; a hand-written copy of a schema in the frontend is not allowed. | The verification command regenerates the types and fails on a difference. |
| NFR8.3 | Business rules (money, dates, state transitions, validation, approval) exist only in the backend. The frontend formats and displays what the API returns. | Review rule; frontend tests contain no rule assertions. |
| NFR9.1 | A fresh checkout can install, run, lint, type-check and test both applications with documented commands, without manual setup beyond the listed prerequisites. | A clean clone runs the verification command successfully. |
| NFR9.2 | One command, `scripts/verify.sh`, is the Construction Verification Command (Q5 A). It first starts the Docker test database on port 5433 and fails fast with a clear message if Docker is unavailable, and stops it at the end. It runs, in order: `detect-secrets` scan; backend lint, type-check and tests (including the API-level end-to-end test of the whole walking-skeleton flow with the recorded AI response and a file-based test mailbox, and the coverage floors of NFR7.3); OpenAPI type regeneration check; frontend lint, type-check, tests and build. It exits non-zero on the first failure. | Runs green on the finished skeleton; this is what you approve at the skeleton checkpoint. |
| NFR7.1 | All money and quantity values use `Decimal` (decimal strings in the API), never binary floating point. U1 handles quantities only, in the canonical decimal form of BR4.2; money arithmetic arrives in a later Unit under one documented rounding rule (round half up to 2 decimal places, working value to be confirmed there). | Ruff rule banning `float` in the rule modules, plus unit tests. |
| NFR7.2 | The deterministic rule modules (validation, money, dates, approval and state transitions) contain no I/O and no AI call. | Import-boundary test. |
| NFR7.3 | Coverage floors: 80% line coverage overall, and 100% line and branch coverage on the modules `validation_rules`, `money`, `dates` and `draft_approval` (the money, date and approval rules). `pytest --cov-fail-under=80` enforces the overall floor; a second `coverage report --include=<those modules> --fail-under=100` step in `scripts/verify.sh` enforces the per-module floor. | The verification command fails if either is below its floor. |
| NFR11.1 | U1 accessibility floor: every form control has a label, and sign-in, upload and approve are operable by keyboard alone. Full WCAG 2.1 AA checks (contrast) are set in the frontend Units. | `eslint-plugin-jsx-a11y` passes; component tests use role and label queries. |
| NFR9.3 | Fixed ports: backend 8000, frontend 5173, test database 5433. | Configured in one place per application. |
| NFR9.4 | The fresh-checkout section of `.claude/CLAUDE.md` is filled with the real commands once Code Generation has tested them; it is a controller-owned file, so the change is proposed to the central controller. | Commands in the file match `scripts/verify.sh` and the READMEs. |

## Choices

| Area | Choice | Why | Alternatives rejected |
|------|--------|-----|-----------------------|
| Backend language and framework | Python 3.12, FastAPI, Pydantic v2 | Typed schemas for every input (rule), OpenAPI generated for C1, `Decimal` for exact money, strong PDF and AI libraries (Q1 A). | TypeScript on Node: one language, but exact decimal money needs an extra library. |
| Database access | SQLAlchemy 2 and Alembic | Explicit transactions for the send claim (BR7.6), versioned migrations (NFR9.5). | Raw SQL: more repeated code, weaker typing. A heavier ORM adds nothing here. |
| Database | PostgreSQL. The running app uses Neon (your key, from an environment variable, synthetic data only in U1). Automated tests use PostgreSQL in local Docker on port 5433 (Q3). | Same engine in both, so the transaction and isolation tests are real; tests stay fast, offline and free of shared state. Neon is a hosted third party, so real customer data waits for the Infrastructure Design review of region, encryption and retention (NFR3.3). | SQLite: tests would have to be redone on another engine later. Neon for tests: needs network and a branch per run. |
| Password hashing | `argon2-cffi` (Argon2id) | Salted slow hash required by NFR2.1; well-reviewed library. | Writing our own: forbidden by good practice. bcrypt: acceptable but older. |
| PDF text | `pypdf` | Reads text-layer PDFs, detects encrypted and corrupted files (NFR2.8); small and pure Python. OCR for scans is a later Unit (Q4 A). | A full OCR stack now: heavy, not needed for U1's text PDFs. |
| File encryption | `cryptography` (AES-256-GCM) | Encrypts stored uploads at rest (NFR2.10). | Relying on disk encryption only: not testable and not portable. |
| AI | `anthropic` SDK behind one adapter interface (`AiExtractor`); tests use a recorded response (Q4 A) | One provider first; the interface keeps rules out of prompts and lets later Units add providers. | A provider-neutral layer with a second stub now: more work, no U1 benefit. |
| Background work | A `Job` table claimed with `SELECT ... FOR UPDATE SKIP LOCKED` by a worker process in the same codebase | Meets contract Q2 (job id with polling) with no new service; claims are safe with two workers (NFR5.6). | Celery with Redis: two more services for a few jobs a day. |
| Email in U1 | A `MailProvider` interface with a file-based test mailbox (writes each message to `backend/.mailbox/`, gitignored) | The skeleton needs a place to see the sent message; no extra service. A real provider arrives in a later Unit. | Mailpit in Docker: another container for the same result. |
| File storage | Local disk behind `DocumentStore`, encrypted (NFR2.10) | Enough for U1; object storage later without touching rules. | Object storage now: needs an account and an infrastructure design. |
| Backend tooling | `pytest`, `pytest-cov`, `ruff` (lint and format), `mypy --strict`, `httpx` test client, `pip-audit`, `detect-secrets` (secret scan; a Python dev dependency, so no extra binary) | Standard formatter, linter and type checker per language (team practice); coverage floors enforced by `--cov-fail-under` plus a per-module check for money, date and approval modules. | None needed. |
| Frontend | React 18, Vite, TypeScript (strict), React Router (one URL per page, client-side routing) (Q2 A and your navigation answer) | No server-side layer, so rules cannot drift into the frontend (NFR8.3); each function has its own URL with back button and bookmarks. | Next.js: its server layer invites business logic into the frontend. A multi-page full-reload build: re-fetches the session on every page, more setup. |
| Frontend API types | `openapi-typescript` | Generated from the backend OpenAPI; enforces NFR8.2. | Hand-written types: can drift from the contract. |
| Frontend tooling | `vitest`, `@testing-library/react`, `eslint` with `eslint-plugin-jsx-a11y`, `prettier` | Standard test, lint and format tools for the language. | None needed. |
| Test database runner | Docker Compose with one `postgres` service for tests | One command brings up the same engine in CI and locally. | Testcontainers: another library for the same effect. |

## Needs on your machine

Python 3.12, Node 20 or later, Docker, an Anthropic API key (only for the live demo, not for tests), and your Neon connection string in a local `.env` file that is never committed. Please do not paste either key into this chat.

## Sources

- `requirements.md` NFR2, NFR3, NFR7, NFR8, NFR9 [rule]
- `contract-summary.md` Q1 to Q3 transport answers, C9 and C10 adapters [rule]
- Questions file answers Q1 to Q6 [Q1] [Q2] [Q3] [Q4] [Q5] [Q6]
- `evidence.md` unaffirmed stack preference (React or Next, Python, Neon) [rule]

## Assumptions & Open Questions

- [assumption] Library choices other than the framework names you approved (`argon2-cffi`, `pypdf`, `cryptography`, SQLAlchemy, Alembic, `openapi-typescript`) are standard picks; say if you want any swapped.
- [assumption] Neon supports `SKIP LOCKED` and TLS as standard PostgreSQL does.
- Open: hosting, region, backup and the AI provider's data terms are decided in Infrastructure Design.

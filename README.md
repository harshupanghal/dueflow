# DueFlow

Supplier invoice readiness and exception resolution. DueFlow reads a supplier's invoice pack (PO, invoice, delivery challan, GRN, buyer emails), extracts values with source evidence, runs deterministic checks, explains what blocks acceptance, and prepares a draft message. A person approves every money-affecting value, every outbound message and every sensitive case-state change. Business context: [`docs/context/PROJECT_BRIEF.md`](docs/context/PROJECT_BRIEF.md).

## Status

| Unit | What | State |
|---|---|---|
| U1 | Walking skeleton: sign in, upload a case, extract, one check, one approval (backend and a basic UI) | Built and verified |
| U14 | Synthetic fixtures: 10 invented invoice packs and their checks | Built; every pack is `review-pending` until a person signs it off |
| U12 | Web app core (MUI interface, screens S1 to S4a and S9 to S11) | Design done; code plan awaiting approval; not started |
| U2 to U11, U13, U15 | Identity, audit log, intake, extraction, validation rules, review, exceptions, email, approval, lifecycle, evaluation | Designed in the unit plan; not built |

## Known limitations

- Case lifecycle actions `accept`, `close`, `reopen` and `resolve-send` are refused until U11.
- Only the case, documents, values, checks and approval panels exist, in a plain unstyled interface.
- Extraction is tested against a recorded response; the live AI provider path has not been verified.
- No cloud deployment is defined yet: the app runs locally and in CI (the browser reaches the API through the Vite dev proxy).
- No real customer documents are used anywhere; see `docs/quality/real-documents-procedure.md`.

## Run it

Commands are verified and kept in one place: [`AGENTS.md`](AGENTS.md) (setup, run, database, tests, contract workflow). One-line check of the whole build: `bash scripts/verify.sh` (needs Docker, Node 20+, `uv`).

## Layout

```
backend/    Python 3.12 API and worker (FastAPI, SQLAlchemy, Alembic, PostgreSQL), one package per domain
frontend/   React, TypeScript, Vite; talks to the backend only through the API contract
data/       synthetic fixtures
docs/       context/ brief, contracts/ generated OpenAPI file, quality/ procedures and evidence
infra/      test database definition
scripts/    verify.sh, structure check and helpers
factory/    Software Factory: guard script, tests, backlog
aidlc/      AI-DLC records: requirements, design, decisions, audit log
.claude/    AI-DLC framework, factory agents and skills, project instructions
```

Layer rules, file-size limits and one-owner-per-behaviour rules are in `AGENTS.md` under "Structure rules" and are checked by `python3 scripts/structure_check.py`.

## Where the approved documents are

Requirements, design and decisions are AI-DLC records, kept once and not copied into `docs/`. `<record>` is `aidlc/spaces/default/intents/261206-dueflow-mvp-plan/`.

| Need | Location |
|---|---|
| Requirements and acceptance criteria | `<record>/inception/requirements-analysis/requirements.md` |
| Domain design, components, decisions | `<record>/inception/domain-design/` |
| API contract (summary; generated file is `docs/contracts/openapi.json`) | `<record>/inception/contract-design/contract-summary.md` |
| Units and their order | `<record>/inception/units-generation/unit-of-work.md` |
| UI mockups, interaction spec, design system | `<record>/inception/refined-mockups/` |
| Per-unit functional, NFR and infrastructure design | `<record>/construction/<unit>/` |
| Decisions and approvals over time | `<record>/audit/` |

## How work is done

- **AI-DLC** governs the lifecycle: requirements, architecture, contracts, plan approval, unit review and the merge to `main`. Instructions: [`.claude/CLAUDE.md`](.claude/CLAUDE.md).
- **Software Factory** implements approved task cards: spec, build in an isolated worktree, four independent reviews, approver, then a guarded squash into the unit branch `aidlc/<unit>`. It never merges to `main` and never edits `aidlc/`. Details: `.claude/skills/factory/SKILL.md`.
- The original proposal `.docx` is not stored in Git; see [`docs/context/source/README.md`](docs/context/source/README.md).

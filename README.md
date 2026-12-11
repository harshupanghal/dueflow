# DueFlow

Supplier invoice readiness and exception resolution. DueFlow reads a supplier's invoice pack (PO, invoice, delivery challan, GRN, buyer emails), extracts values with source evidence, runs deterministic checks, explains what blocks acceptance, and prepares a draft message. A person approves every money-affecting value, every outbound message and every sensitive case-state change. Business context: [`docs/context/PROJECT_BRIEF.md`](docs/context/PROJECT_BRIEF.md).

## Status

A working MVP that runs locally on synthetic data. Accuracy has not been measured and nothing is deployed.
What works, what is missing and what changed from the approved documents: [`docs/STATUS.md`](docs/STATUS.md).
Next tasks: [`factory/backlog.md`](factory/backlog.md).

Demo: `bash scripts/demo.sh`, then http://localhost:5173.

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

- **Software Factory** (current way of working): `/factory next` takes the first task in `factory/backlog.md`, writes a spec, builds in an isolated worktree, runs four independent reviews and an approver, then squashes into the unit branch `aidlc/<unit>`. It never merges to `main`; you do, after checking the branch: `git merge --ff-only aidlc/<unit>`. Details: `.claude/skills/factory/SKILL.md`.
- **AI-DLC** is paused (2026-12-11). Its records under `aidlc/` stay as the approved requirements and design.
- The original proposal `.docx` is not stored in Git; see [`docs/context/source/README.md`](docs/context/source/README.md).

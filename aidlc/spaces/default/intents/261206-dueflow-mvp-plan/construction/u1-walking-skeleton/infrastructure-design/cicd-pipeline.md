# CI/CD Pipeline — u1-walking-skeleton

Per your answers: GitHub Actions is the CI target and its workflow is added once the GitHub repository exists; until then `scripts/verify.sh` runs the same checks locally. There is no deployment stage in U1.

## One check, two places

`scripts/verify.sh` is the single definition of "the build is good" (NFR9.2). The GitHub Actions workflow calls the same script, so a green local run and a green CI run mean the same thing and the two cannot drift.

| Order | Stage | What it does | Gate (fails the run if) |
|-------|-------|--------------|-------------------------|
| 1 | Prerequisites | Checks Docker, Python 3.12, Node 20 are present | Any is missing; the message names which |
| 2 | Test database | Starts PostgreSQL 16 on port 5433 from `infra/docker-compose.test.yml`; stops it at the end even on failure | Container not healthy within 30 seconds |
| 3 | Backend install | Installs from the lock file, including the dev tools (`detect-secrets`, `ruff`, `mypy`, `pytest`, `pip-audit`) | Install fails or the lock file is out of date |
| 4 | Secret scan | `detect-secrets scan --all-files` over the working tree, skipping gitignored paths, so it works before the first commit and also covers untracked files | A secret-like string is found |
| 5 | Backend lint and format | `ruff check` and `ruff format --check` | Any finding |
| 6 | Backend type-check | `mypy --strict` | Any error |
| 7 | Migrations | `alembic upgrade head` on the empty test database, then the downgrade and upgrade check (NFR9.5) | Any migration fails |
| 8 | Backend tests | `pytest --cov --cov-report= --cov-fail-under=80` writes the coverage data and owns the 80% overall floor. Tests include the isolation matrix, the full skeleton flow with the recorded AI response and the file mailbox, the log-content and zero-send checks, the startup refusal of a hosted database URL without `DATA_CLASS=synthetic`, the 20-run case-detail latency check (p95 under 500 ms), a no-5xx assertion over the whole flow, a worker heartbeat check, and the reduced volume test | Any test fails or coverage is under 80% |
| 9 | Per-module coverage floor | `coverage report --include=<money, date and approval modules> --fail-under=100` over the data saved in stage 8 (line and branch) (NFR7.3) | A listed module is under 100% |
| 10 | Dependency audit | `npm audit --omit=dev --audit-level=high` for the frontend (run after stage 11); `pip-audit` for the backend, where any finding that has a fixed version fails unless it is listed in `scripts/audit-allowlist.txt` (a reviewed file owned by the central controller). `pip-audit` has no severity filter, so the backend gate is "fix available" | A finding fails the gate as stated |
| 11 | Frontend install | `npm ci` | Install fails |
| 12 | API contract and types | Generates the OpenAPI file from the backend (backend environment from stage 3) and the frontend types with `openapi-typescript` (installed in stage 11) and compares them with the committed copies (NFR8.2) | The committed files differ |
| 13 | Frontend lint, format, type-check | `eslint` (with `jsx-a11y`), `prettier --check`, `tsc --noEmit` | Any finding |
| 14 | Frontend tests | `vitest` | Any test fails |
| 15 | Frontend build | `vite build` | Build fails |

Stage 10's frontend half runs after stage 11 even though it is numbered above it: the script runs the backend audit at stage 10 and the frontend audit straight after stage 11.

The full-volume test of NFR5.5 is not part of the default run. `scripts/verify.sh --volume` runs `pytest -m volume` and writes its timings to `docs/quality/u1-volume-run.txt`; it is run once before the skeleton checkpoint and the file is attached to the checkpoint summary.

The first failure stops the run with a non-zero exit code and the failing stage's name.

## GitHub Actions workflow (designed now, added when the repository exists)

| Facet | Design |
|-------|--------|
| Trigger | Every pull request to `main` and every push to `main` |
| Job | One job on an Ubuntu runner with Python 3.12 and Node 20 set up; Docker is available on the runner; runs `scripts/verify.sh` |
| Caching | Dependency caches keyed by the lock files; nothing else cached |
| Secrets | None needed for tests. CI generates a throwaway file key and session secret per run. No Neon connection string and no AI key are stored in CI (your Q3 answer), so CI can never touch hosted data or call the provider. |
| Permissions | Read-only repository token; no deployment credentials exist |
| Branch protection (set by you in GitHub) | Require the CI check to pass before merge; squash-merge only, matching the team rule |
| Artifacts | Coverage report and the generated OpenAPI file attached to the run |

## Branches, merges and parallel work

- One `main` branch. Each Bolt works on its own branch in its own Git worktree and is squash-merged into `main` as one commit named by the Bolt slug, after the check passes (team practice).
- Workers never edit the same files at once; the registration points in the shared infrastructure table are add-only.
- The repository has no commits yet; the first commit and the remote are created by the central controller before the first Bolt branch.

## Deployment strategy and rollback

| Topic | Design |
|-------|--------|
| Deployment | None in U1 and none until you ask. The production sketch uses one immutable image for API and worker, rolled out as a rolling replacement. |
| Environment promotion | Local to CI is the only promotion in U1. Staging then production later, with the same image and a manual approval for production (org default). |
| Rollback | Code: redeploy the previous image tag. Database: migrations are forward-only in production; each migration is written so the previous code version still works with the new schema for one release (expand then contract), because a downgrade can lose data. |
| Smoke test after deploy (sketch) | `GET /health`, then sign in and load an empty case list |
| Feature flags | None. The workspace AI setting is a product setting, not a release flag. |

## Secrets in CI and development

| Secret | Development | CI |
|--------|-------------|----|
| Neon connection string | `backend/.env` (gitignored) | Not present |
| AI provider key | `backend/.env` | Not present |
| File-encryption keys and session secret | `backend/.env` with generated values | Generated per run |
| Anything in the repository | `.env.example` with placeholders only; `detect-secrets` blocks a real one | Same scan |

Rotation: a developer-held `.env` is rotated by editing it; file keys rotate by adding a new `keyId` (see the security design). Real rotation policy arrives with a hosted secrets manager.

## Sources

- `tech-stack-decisions.md` NFR9.1 to NFR9.4 and tooling table [rule]
- `team.md` Way of Working, Code Style and Deployment practices [rule]
- Questions file answers Q2 and Q3 [Q2] [Q3]

## Assumptions & Open Questions

- [assumption] The backend audit fails on any finding that has a fixed version (no severity filter exists in `pip-audit`); an unfixable advisory does not block, and a justified exception goes in the allow-list.
- [assumption] A free GitHub-hosted runner with Docker is enough for the skeleton's test run.
- Open: the GitHub repository and its branch protection do not exist yet; the central controller creates them.

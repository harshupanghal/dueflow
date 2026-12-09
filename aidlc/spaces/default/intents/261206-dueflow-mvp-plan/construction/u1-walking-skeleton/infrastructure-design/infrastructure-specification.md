# Infrastructure Specification — u1-walking-skeleton

U1 is built and verified locally and in CI. Per your answers: the local setup is designed in full, GitHub Actions is the CI target, secrets stay in a local `.env`, and staging and production are a labelled sketch only. Nothing is provisioned or deployed.

## Deployment

| Facet | Choice | Rationale |
|-------|--------|-----------|
| Compute model | Three local processes on one machine: backend API (port 8000), worker (same codebase, no port), frontend dev server (port 5173). No containers for the app itself; Docker is used only for the test database. | Simplest thing that runs the skeleton; matches the approved stack (NFR9.3). |
| Networking | The browser talks to `http://localhost:5173`; Vite proxies `/v1` to `http://localhost:8000` so cookies are same-origin (SD-3). The API and worker reach Neon over TLS on the public internet; no inbound ports are opened. | Same-origin cookies and an exact Origin check (NFR2.12, NFR2.14). |
| Storage: database | Neon PostgreSQL for the running app (direct endpoint, `sslmode=require`); Docker PostgreSQL on port 5433 for tests and CI. | Approved in NFR Requirements Q3; direct endpoint per RD-4. |
| Storage: files | A local folder `backend/.data/documents/` (gitignored) holding encrypted originals as `<workspaceId>/<caseId>/<documentId>`. | Behind `DocumentStore`, so object storage replaces it later. |
| Storage: test mailbox | A local folder `backend/.mailbox/` (gitignored), one file per message. | Local test mailbox required by the skeleton (BR8.5). |
| Environments | `local` (Neon plus local files, synthetic data only) and `ci` (Docker database, recorded AI response; no hosted database and no AI provider, package and image registries only). Staging and production: design only (see sketch below). | Your answer to Q4. |
| Infrastructure as code | None in U1. The local pieces are defined by files committed to the repository: `infra/docker-compose.test.yml` (test database), `scripts/verify.sh`, `backend/.env.example` and `frontend/.env.example`. | Nothing to provision; a cloud IaC tool is chosen only when deployment is requested. |
| Resource sizing | Developer laptop; API pool 5 plus 5 overflow, worker pool 6 (at most 16 connections per API and worker pair); test database 1 container. | NFR PD-3; a second worker would need a connection-limit check (see Notes). |
| Cost | Neon plan per your account; AI cost per extraction is logged and stored (NFR12.2). No other cost in U1. | Cost is tracked per case, not estimated here. |

## Infrastructure Services

| Service | Role | Configuration | Notes |
|---------|------|---------------|-------|
| Neon PostgreSQL | Database for the running app | One project, one database, one role for the app; direct endpoint; `sslmode=require`; connection string in `backend/.env` as `DATABASE_URL`; connection retries 3 times over about 10 seconds for cold starts | Hosted third party: synthetic data only until the production checklist below is closed (NFR3.3). Encryption at rest is the accepted limit recorded in NFR2.10. |
| Docker PostgreSQL | Database for tests and CI | `postgres:16` image (major version pinned), one container from `infra/docker-compose.test.yml`, port 5433, tmpfs storage, started and stopped by `scripts/verify.sh`, fails fast if Docker is missing | Same engine and major version as Neon so the transaction and isolation tests are real. |
| Anthropic API | AI provider | Key in `backend/.env` as `AI_API_KEY`; used only by the live demo, never by tests or CI | Document text leaves the machine only when the workspace AI setting is on (NFR3.2). The provider's data terms must be confirmed before real documents (open item). |
| Local file store | Encrypted originals | Folder from setting `DOCUMENT_ROOT`; keys `FILE_KEY_<id>` and `FILE_KEY_CURRENT` in `.env` | Application-level encryption (NFR2.10). |
| Local test mailbox | Mail provider stand-in | Folder from setting `MAILBOX_ROOT` | Replaced by a real mail provider in U9. |
| GitHub Actions | CI | Workflow `.github/workflows/ci.yml`, added when the repository exists | See `cicd-pipeline.md`. |

No cache, queue service, search service, CDN, load balancer or DNS is used in U1 (decisions PD-1 and SC-2).

## Shared Infrastructure

| Shared Resource | Owner Unit | Consumer Units | Access Boundary |
|-----------------|------------|----------------|-----------------|
| PostgreSQL database and migrations folder | U1 | U2 to U15 | Each Unit adds its own migration files; no one edits another Unit's migration (add-only registration) |
| `scripts/verify.sh` and `infra/docker-compose.test.yml` | U1 | U2 to U15 | The central controller owns changes; Units add test targets through the script's registered test folders |
| Settings module and `.env.example` | U1 | U2 to U15 | Add-only: a new setting is added with a placeholder and a default or a startup refusal |
| File store and test mailbox folders | U1 | U3, U4, U9, U11 | Only through `DocumentStore` and `MailProvider` |

## How NFRs map to infrastructure

| Design decision | Infrastructure |
|-----------------|----------------|
| Tenant scoping, files per workspace (NFR1.1 to NFR1.3) | Folder layout under `DOCUMENT_ROOT`; one database, scoping in code |
| TLS, secrets, key rotation (NFR2.10, NFR2.11, NFR3.3) | `sslmode=require` on Neon; `.env` gitignored; `.env.example`; `DATA_CLASS=synthetic` acknowledgement for a hosted database |
| Worker and queue (NFR5.6, NFR5.7) | One worker process; jobs in PostgreSQL; no queue service |
| Migrations (NFR9.5) | `alembic upgrade head` run by the developer and by `scripts/verify.sh` |
| Health (observability) | `GET /health` on port 8000 |

## Accepted limits

| Limit | Owner | Closed by |
|-------|-------|-----------|
| Neon's encryption at rest is not confirmed for U1 (NFR2.10); only synthetic data is stored there | Central controller | Confirmation in the production checklist below, before any real document is stored |
| The Docker test database is unencrypted and temporary | Developer | Not applicable; it holds synthetic test data only |

## Production sketch (not deployed, labelled "when you decide to deploy")

| Topic | Sketch | Decision still open |
|-------|--------|---------------------|
| Compute | API and worker as two container instances from one image; frontend built to static files | Which host; whether to use AWS or another provider |
| Database | Managed PostgreSQL (Neon or equivalent) with backups and point-in-time restore | Region (data residency), encryption at rest confirmation, row-level security as a second isolation layer (SD-1), pooled versus direct endpoint |
| Files | Object storage with server-side encryption; file keys from a secrets manager with rotation | Provider and key management |
| Mail | A real mail provider with a verified sender domain (U9) | Provider and domain |
| AI | Provider terms confirming no training on customer data; limits per workspace | Account and region |
| Secrets | A hosted secrets manager | Provider |
| Edge | TLS termination, security headers including a Content-Security-Policy for the frontend | Host |
| Availability and backup | SLOs and recovery targets set then | Targets |
| Cost | Filled from current pricing pages at that time; not estimated here | Budget |

## Notes

- A second worker process would bring the API and worker pools to 22 connections; set the pool sizes from `.env` against the real Neon plan before running two workers (connection ceiling to confirm).
- The AWS-oriented checks of this stage (Well-Architected pillars, IAM, VPC) do not apply while nothing is deployed; they apply to the production sketch when a provider is chosen.

## Sources

- `logical-components.md`, `security-design.md`, `reliability-design.md`, `scalability-design.md` [rule]
- `components.md` (one backend application, eleven code components; no deployable unit per component) and `functional-spec.md` (the verification path that the local setup must run end to end, W1 to W11) [rule]
- `tech-stack-decisions.md` ports, tooling and Neon decision [rule]
- Questions file answers Q1 to Q4 [Q1] [Q2] [Q3] [Q4]
- `.claude/CLAUDE.md` rule on secrets and dependencies [rule]

## Assumptions & Open Questions

- [assumption] The Neon project is created with PostgreSQL major version 16 to match the pinned test image; the developer checks this when creating the project.
- [assumption] The folder names `backend/.data/documents/` and `backend/.mailbox/` are U1 choices, changeable through settings.
- Open: Neon encryption at rest, region, row-level security and pooled endpoint; AI provider data terms; real mail provider (all in the production sketch).

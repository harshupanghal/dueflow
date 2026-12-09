# Logical Components — u1-walking-skeleton

A component-level view of where the NFR patterns apply, for Infrastructure Design to place on real infrastructure. These are runtime parts, not code modules; the backend's code components (IdentityWorkspace, Case and the rest) live inside the API and worker processes.

## Component inventory

| Component | Kind | What it holds | Pattern applied |
|-----------|------|---------------|-----------------|
| Browser app (`frontend/`) | Static files served on port 5173 in development | Screens only, no rules (NFR8.3) | Vite proxy to the API (SD-3); API types generated from OpenAPI (NFR8.2) |
| API process (`backend/`) | Stateless web process, port 8000 | Routers, services, repositories, adapters | Request pipeline, tenant scope, idempotency, audit in transaction |
| Worker process (`backend/`) | Separate process of the same codebase | Job claim loop, extraction, housekeeping (lease sweep, rate-counter cleanup) | `SKIP LOCKED` claim, lease, 5 job slots |
| PostgreSQL | Neon for the running app, Docker (port 5433) for tests | All tenant data, sessions, rate counters, jobs, audit | Transactions, compare-and-set, TLS, indexes led by `workspace_id` |
| File store | A local folder behind `DocumentStore` | Encrypted originals | AES-256-GCM with `keyId`, path per workspace and case |
| AI provider | External HTTPS service, Anthropic first | Receives document text only when the workspace flag is on | Gate proof, timeout, bounded retries, no tools |
| Mail provider | In U1 a file-based test mailbox folder behind `MailProvider` | Verification mail and the approved message | At-most-once claim, no retry |

## Component diagram

```mermaid
flowchart LR
  B[Browser app] -->|/v1 over Vite proxy| A[API process]
  A --> D[(PostgreSQL)]
  A --> F[File store]
  A -->|enqueue job| D
  W[Worker process] -->|claim and update| D
  W --> F
  W -->|text, flag on| P[AI provider]
  A -->|approved message| M[Mail provider / test mailbox]
```

Text fallback: the browser talks only to the API. The API reads and writes PostgreSQL and the file store and queues jobs in PostgreSQL. The worker takes jobs from PostgreSQL, reads files, and calls the AI provider when the workspace flag is on. Only the API's approve flow calls the mail provider.

## Failure domains and blast radius

| Failure | Who is affected | Contained by |
|---------|-----------------|--------------|
| API process crash | All users until restart; no data lost | Every step is one transaction; stateless, so a restart or a second process recovers |
| Worker crash | Extraction only; sign-in, upload, values, checks, approval keep working | Lease sweep fails stuck jobs (NFR5.7) |
| AI provider outage | Extraction only; manual entry remains | Job failure with reason (NFR4.1) |
| Mail provider outage | Sending only; draft and approval stay | `failed` attempt, new approval required |
| Database outage | Everything | 503 with request id; no partial writes |
| One workspace's bad data or heavy use | That workspace's rows only | Scoped queries and paging; no shared per-tenant state outside counters |
| Leaked file | One file, unreadable without the key; bound to its workspace by the authenticated data | AES-GCM with workspace and document ids as authenticated data |

## Shared resources

| Resource | Shared by | Risk | Control |
|----------|-----------|------|---------|
| PostgreSQL connection limit | API (up to 10) and worker (6) | Exhaustion | Bounded pools (PD-3) |
| `rate_counter` and `job` tables | All workspaces | One workspace crowding another | Per-key counters; job claim in age order; five slots |
| File-key secrets | All workspaces | One key exposes all files | Key rotation by `keyId`; per-tenant keys are a later option |
| AI provider quota | All workspaces | One workspace consuming it | Out of scope for U1; limits arrive with the AI evaluation Unit |

## Sources

- `tech-stack-decisions.md` stack table and ports [rule]
- `security-design.md`, `reliability-design.md`, `scalability-design.md` [rule]
- `components.md` backend component list (single backend application) [rule]

## Assumptions & Open Questions

- [assumption] The API and worker run on one machine in U1; Infrastructure Design decides hosting and whether they split.
- Open: the placement of each component on infrastructure, including where the frontend's built files are served from, is Infrastructure Design's decision.

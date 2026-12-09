# Scalability Design — u1-walking-skeleton

Volume for the MVP: about 10 workspaces, 5 users each, 200 cases per workspace (NFR5.5). The design is "stateless and shareable" so more processes can be added, and nothing more.

## Decisions

| ID | Decision | Alternatives rejected | Why |
|----|----------|----------------------|-----|
| SC-1 | The API process is stateless: sessions, rate counters, jobs and idempotency keys all live in PostgreSQL. | In-memory state; sticky sessions. | Any number of API processes behind any load balancer can serve any request. |
| SC-2 | The worker is a separate process of the same codebase that claims jobs with `SELECT ... FOR UPDATE SKIP LOCKED`, running up to 5 jobs at once with an async semaphore. A second worker process may run beside it. | Celery with Redis; a thread per request. | No new service for a few jobs a day; claims are safe across processes (NFR5.6). |
| SC-3 | Database scaling is vertical only in U1 (a larger Neon or PostgreSQL instance). No partitioning or replicas. | Sharding by workspace; read replicas. | 2,000 cases do not need them. The key already begins with `workspace_id`, so partitioning later is possible. |

## Job claiming (NFR5.6)

```text
claim():  BEGIN
          SELECT id FROM job WHERE state='queued' ORDER BY created_at
              FOR UPDATE SKIP LOCKED LIMIT :free_slots
          UPDATE job SET state='running', lease_expires_at = now()+5min, worker_id=:me
          COMMIT
```

Two workers never get the same row. `free_slots` is 5 minus the jobs this worker is running. The lease and its sweep are in the reliability design.

## Isolation under growth (NFR1.4, NFR5.5)

- Every list endpoint filters by workspace in the SQL and paginates with `limit` (default 50, maximum 100) and a `(created_at, id)` cursor. A page is never filtered after loading, so one large workspace cannot return another's rows or exhaust memory.
- Indexes lead with `workspace_id` on every tenant-owned table.
- **Proof (NFR5.5):** a seeded-data test marked `volume` loads 10 workspaces with 200 cases each (10 files per case on a sample) and times the case page and case list against the performance budgets. A reduced version (2 workspaces, 50 cases each) runs inside `scripts/verify.sh`; the full run is made once before the skeleton checkpoint with `pytest -m volume` and its result is recorded in the checkpoint summary.

## Growth path (designed for, not built)

| When it hurts | Change | What stays the same |
|---------------|--------|---------------------|
| Many concurrent users | Add API processes | No code change (SC-1) |
| Many jobs | Add worker processes, raise slot count | Claim query (SC-2) |
| Large files or many files | Object storage behind `DocumentStore` | Callers see only `DocumentStore` |
| Large tenants | Partition by `workspace_id` | Keys already lead with it |
| Heavy read load | Read replica for list queries | Repositories already separate reads from writes |

## Sources

- `scalability-requirements.md` NFR1.4, NFR5.5, NFR5.6 [rule]
- `contract-summary.md` job id with polling, list pagination open question [rule]
- `PROJECT_BRIEF.md` §6.1 pilot size [rule]

## Assumptions & Open Questions

- [assumption] The default page size 50 and maximum 100 are working values; contract C1 lists them as open and the central controller confirms.

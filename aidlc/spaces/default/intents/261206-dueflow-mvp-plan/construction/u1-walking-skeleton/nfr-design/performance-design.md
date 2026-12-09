# Performance Design — u1-walking-skeleton

Targets are in `performance-requirements.md` (NFR5.1 to NFR5.4). At U1's volume the budgets are met without caching, so none is added.

## Decisions

| ID | Decision | Alternatives rejected | Why |
|----|----------|----------------------|-----|
| PD-1 | No cache layer in U1 (no Redis, no in-process cache). | Cache case reads. | Reads are indexed single-workspace queries well inside the 500 ms budget; a cache adds staleness risk against the "never show an unconfirmed value as confirmed" rule. Revisit only on measured evidence. |
| PD-2 | Extraction runs as a background job; the API only stores the upload, creates the job and answers 202. | Extract inside the upload request. | Upload must return quickly (NFR5.3) and the AI call can take up to 60 seconds. |
| PD-3 | One database connection pool per process: API pool 5 plus 5 overflow, worker pool 6 (5 concurrent jobs plus one for the claim loop); at most 16 connections per API and worker pair, against an assumed ceiling of 20 on the Neon plan (to be confirmed with the real plan; the pool sizes are settings). | Pool per request; unlimited. | Bounded, predictable connections; fits Neon's connection limits. |

## Budgets (NFR5.1 to NFR5.4)

| Path | Budget | Design |
|------|--------|--------|
| Case detail read (NFR5.2) | 500 ms endpoint at p95 for 10 files | One query for the case, one query per child table filtered by `case_id`, loaded together (no per-row queries); composite indexes `(workspace_id, case_id)` on documents, values, jobs, check runs, drafts; the file list holds metadata only, never file bytes. |
| Upload (NFR5.3) | 5 seconds locally | Streamed to a temporary file, hash and parse in one pass, encrypt and write once. PDF parse is capped at 20 pages. |
| Extraction (NFR5.1) | 2 minutes target, 5 minutes hard limit | The pipeline overhead apart from the provider call stays under 5 seconds: read file, decrypt, extract text, call, validate, store. Documents of a case are read one after another (two in U1) because the provider call dominates. |
| Quantity check (NFR5.4) | 100 ms at p95 | A pure function over values already in memory: decimal comparison per matched line; no I/O inside the rule. |

## Lists and pagination

Every list endpoint takes `limit` (default 50, maximum 100) and a cursor on `(created_at, id)`; the filter on workspace is in the SQL (see scalability design).

## Neon behaviour

A hosted Neon database can suspend when idle, so the first query after a pause is slower. Design response: the connection layer retries a failed connection up to 3 times over about 10 seconds (waits of 1, 3 and 6 seconds) and the health check (`GET /health`) can be used to warm it before a demo. Automated tests use local Docker PostgreSQL, so they are not affected. This does not count against the p95 budget, which is judged on a warm database.

## Sources

- `performance-requirements.md` NFR5.1 to NFR5.4 [rule]
- `reliability-requirements.md` timeouts table [rule]
- `functional-spec.md` workflows W5 to W8 [rule]

## Assumptions & Open Questions

- [assumption] Neon's auto-suspend and warm-up behaviour is as described in its public documentation; to be confirmed against the actual project settings.
- [assumption] The 20-page parse cap is not a requirement; it protects NFR5.3 and is a U1 working value.

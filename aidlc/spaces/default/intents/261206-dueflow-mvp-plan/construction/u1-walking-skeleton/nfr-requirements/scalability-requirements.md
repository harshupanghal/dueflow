# Scalability Requirements — u1-walking-skeleton

The MVP serves a few design-partner workspaces (the brief targets 3 to 5 suppliers, 10 to 20 invoices a month each). U1 does not design for more.

| ID | Requirement | Check |
|----|-------------|-------|
| NFR5.5 | The system supports 10 workspaces, 5 users each, 200 cases per workspace and 10 files per case with the performance targets in NFR5.1 and NFR5.2 holding. | A seeded-data test that loads this volume and times the case page and case list. |
| NFR5.6 | One worker process runs up to 5 extraction jobs at the same time, and a second worker process may run beside it, without losing or duplicating a job: a job is claimed with a database lock, so two workers never run the same job. | Concurrency test with two workers and a batch of jobs. |
| NFR1.4 | Scaling does not weaken isolation: every list endpoint is paginated (default 50, maximum 100) and filtered by workspace in the database query, never after loading. | Test that a list from a large workspace never returns another workspace's row and respects the page size. |

## Growth path (not built in U1)

- The background worker is a separate process started by the same codebase, so it can run on its own host later.
- Files sit behind DocumentStore, so object storage replaces local disk without touching business rules.
- A queue service, caching and read replicas are not needed at this volume and are not added (new services need a stated need and trade-off).

## Sources

- `PROJECT_BRIEF.md` §6.1, §13 [rule]
- `requirements.md` NFR5, NFR1 [rule]

## Assumptions & Open Questions

- [assumption] The volume figures above are planning numbers derived from the brief's pilot size, not market facts.

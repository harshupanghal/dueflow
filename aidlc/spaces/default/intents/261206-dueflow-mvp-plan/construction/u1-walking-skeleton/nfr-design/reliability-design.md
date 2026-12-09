# Reliability Design — u1-walking-skeleton

Failure behaviour for the requirements in `reliability-requirements.md`. Timeouts and retries are stated once in that file's table and used unchanged here.

## Decisions

| ID | Decision | Alternatives rejected | Why |
|----|----------|----------------------|-----|
| RD-1 | No circuit breaker in U1. The AI provider call fails fast through its timeout and bounded retries, and the job fails with a reason. | Circuit breaker around the AI adapter. | One provider, a few calls a day, and a human present. A breaker adds state with no benefit at this volume; it is reconsidered when evaluation or batch load exists. |
| RD-2 | Every external effect happens outside a database transaction, after a committing claim step. | Calling the provider inside the transaction. | A long network call must not hold locks, and a rolled-back transaction must not leave a sent email. |
| RD-3 | Migrations are applied by an explicit command (`alembic upgrade head`) run by `scripts/verify.sh` and by the developer, never automatically when the app starts. | Run migrations at app startup. | Two processes starting together must not race on schema changes. |
| RD-4 | The API and the worker both use the direct database endpoint, not a transaction-pooled one. | Pooled endpoint for everything. | `FOR UPDATE SKIP LOCKED` and leases need session behaviour that transaction pooling can disturb. The API and the worker both use the direct endpoint in U1; the pooled endpoint is not used. |

## Transaction boundaries

| Operation | Inside one transaction | Outside |
|-----------|------------------------|---------|
| Upload (W5) | Lock the Case row (`SELECT ... FOR UPDATE`), then file-count check, duplicate check, Case register-document, Document row, audit entry, timeline event | The encrypted file is written to a temporary name and renamed to its final name (derived from a fresh document id) **before** the transaction commits. A crash or rollback after the rename leaves an orphan file; in U1 the worker's housekeeping pass deletes files under the document root that have no row and are older than one hour. A committed row always has its file, so the case page never lists a missing one; if a file is lost or fails to decrypt anyway, reading it returns a typed `file_unreadable` error and the document is flagged, never a silent empty result. |
| Start extraction (W6) | Flag read, job insert, audit entry | None |
| Job step (W6) | Run, values, job result, case move to values-review, audit entry (one commit at the end) | The provider call, before this commit |
| Check run (W8) | Run, results, exceptions, move to checks-complete, audit entry (BR5.5) | None; the rule has no I/O |
| Approve and send (W11) | Claim: idempotency key row, approval requested to approved (compare-and-set), `setSendMarker(pending)`, audit entry | Mail provider call; then a second transaction records the outcome |

## Send at most once (NFR10.1, NFR10.2, NFR10.4 to NFR10.6)

```text
T1 (commit): insert idempotency key; CAS approval requested->approved;
             setSendMarker(pending); write SendAttempt(pending); audit
call mail provider (timeout 30 s, no retry)
T2 (commit): attempt -> sent | failed | unknown; recordSendOutcome; audit
```

- A crash between T1 and T2 leaves marker `pending`: the case shows "send pending", a second approve is refused (`approval_already_used`), and nothing retries. The sweeper that marks it `unknown` and the Owner's resolution are U9 and U11 (accepted gap, NFR10.5; `listStaleMarkers` already finds such cases).
- `failed` returns the case to checks-complete and requires a new approval (NFR10.2). `unknown` is never retried (NFR10.4).
- The mail adapter in U1 writes a file to the test mailbox; if the folder cannot be written it raises a typed `rejected` error, recorded as `failed` (NFR10.6).

## AI extraction failures (NFR4.1)

- **Gate before every call.** The Extraction service obtains a single-use `AiGateProof` from the gate immediately before each provider attempt, including each retry, by reading the workspace flag in a short read-only transaction; the proof expires after 10 seconds and the adapter consumes it. If the flag is off, no call is made and the job fails with reason `ai_processing_off`. A call already in flight when the Owner turns the flag off finishes (at most 60 seconds); this is accepted and stated to the Owner in the setting's confirmation text.
- **Adapter policy:** 60-second timeout per call, up to 2 retries with exponential backoff (1 s, 2 s) and jitter for timeouts and transient errors, none after a `refused` error. A reply that fails the schema is not retried; the document's values are stored unresolved with the reason (BR3.4).
- A failed document makes the job `failed` with a per-file reason; the case stays in documents-ready and manual entry stays possible (FR5.2). No guessed value is ever stored.
- **Zero automatic sends (NFR4.2).** The only code path that calls the mail adapter for a case message is the approve flow; no job, timer or AI result can reach it. A test runs the whole flow and asserts the mailbox is empty until approval. A static test asserts that no module other than DraftApproval and EmailDelivery imports the mail adapter's send function for case messages.

## Job lease and crash recovery (NFR5.7)

- At claim time a job gets `lease_expires_at = now + 5 minutes`, equal to the hard job limit, so a healthy job is never failed early: a job cannot legitimately run longer than the limit.
- The worker's loop begins each pass with a sweep: `UPDATE job SET state='failed', reason='lease_expired' WHERE state='running' AND lease_expires_at < now()`. After the sweep BR3.2 no longer blocks a new extraction on that case.
- A worker also checks its own deadline while running and abandons the job 30 seconds before the lease ends (4.5 minutes), so a sweep cannot catch a healthy finishing job.
- **Guarded finish.** The job's final transaction starts with `UPDATE job SET state='succeeded' WHERE id=:id AND state='running' AND worker_id=:me`; if it updates zero rows (the job was swept or reassigned), the whole transaction rolls back and no value is stored and no case state changes. The same guard applies to the `failed` write.
- **Proof:** claim a job, stop the worker, advance the clock beyond 5 minutes, run the sweep: the job is `failed` and a new extraction can start.

## Concurrent edits (NFR7.4)

Confirmed values carry `valueVersion`; the case carries `version` and `contentVersion`. Every update is `UPDATE ... WHERE id=:id AND version=:expected` and zero rows updated is a 409 `version_conflict` with the current value returned. The rule is applied inside the services, not in the routers, so no path bypasses it.

## Migrations (NFR9.5)

Alembic versioned migrations; each migration runs in one transaction (PostgreSQL supports transactional DDL), so a failing migration leaves the previous version. A test creates an empty database and upgrades to head; a second test checks that downgrade and upgrade of the latest revision both run.

## Health and degradation

- `GET /health` returns up and database reachable (one `SELECT 1`, 2-second limit); it exposes no data.
- AI off or failing: the case continues by manual entry. Mailbox failing: draft stays, send shown failed. Neither blocks sign-in, upload, values or checks.

## Failure-mode checklist (design guide)

| Component | Unavailable | Slow | Corrupted data |
|-----------|-------------|------|----------------|
| Database | API returns 503 with request id; nothing partial because every step is one transaction | Pool waits then 503 at 30 seconds | Constraints and schema checks refuse it |
| AI provider | Job fails with reason; manual path | Timeout 60 s, two retries | Schema check, stored as unresolved |
| Mail provider | Attempt `failed`, new approval needed | 30-second timeout then `unknown` | Not applicable |
| File store | Upload refused; reads fail the request, no data loss | Request timeout | AES-GCM tag fails; file reported unreadable |
| Worker | Jobs wait queued; lease sweep clears stuck jobs on restart | Lease limit | Not applicable |

## Sources

- `reliability-requirements.md` NFR4.1, NFR4.2, NFR5.7, NFR7.4, NFR9.5, NFR10.4 to NFR10.6 [rule]
- `security-requirements.md` NFR10.1, NFR10.2 [rule]
- `rules.md` BR3.2 to BR3.4, BR5.5, BR7.6, BR7.7, BR7.9, BR8.1 to BR8.5 [rule]
- `contract-summary.md` error, timeout and retry table [rule]

## Assumptions & Open Questions

- [assumption] Backoff 1 s then 2 s with jitter is a working value; the contract fixes only the retry count.
- [assumption] The upload's temporary-file-then-rename step is a U1 choice; housekeeping removal of orphan files is added with the retention Unit.
- Open: automatic recovery of a `pending` send marker is U9 and U11 (open item in `rules.md`).

# Reliability Requirements — u1-walking-skeleton

U1 runs locally and in CI only (team practice: no deployment practice yet). Availability and backup targets for a hosted service are set in Infrastructure Design; here are the correctness-under-failure requirements. Timeouts and retries follow the contract's error, timeout and retry table; each number is stated once, here.

## Timeouts and retries (single source)

| Boundary | Timeout | Retries |
|----------|---------|---------|
| AI provider call (read-only extraction) | 60 seconds | up to 2 with backoff; none after a `refused` error |
| Extraction job | 2 minutes target, 5 minutes hard limit | none for a failed job (the user retries by asking again) |
| Approved message to the mail provider | 30 seconds | none |
| System mail (verification, reset) | 30 seconds | up to 3 with backoff |

| ID | Requirement | Check |
|----|-------------|-------|
| NFR5.7 | An extraction job that has run longer than 5 minutes is failed with a reason, including a job left `running` by a crashed worker: each `running` job holds a lease, and the worker's claim sweep fails jobs whose lease expired, so BR3.2 no longer blocks a new extraction on that case. | Test: claim a job, stop the worker, advance the clock 5 minutes, the job is `failed` and a new extraction can start. |
| NFR4.1 | A failing AI provider (timeout, error) or output that fails the schema makes that document's extraction `failed` or its value unresolved with a reason, never a guessed value; the user can enter values by hand and carry on (FR5.2, BR3.4). | Fake provider returning timeout, error and malformed output. |
| NFR4.2 | 0 automatic outbound messages: nothing is sent without an Owner approval for the current content (the NFR4 gate "zero automatic outbound messages"). The accuracy and precision gates of NFR4 are measured on the golden set in a later Unit. | Test over the whole flow: the mailbox is empty until approval. |
| NFR10.4 | The send is at most once and is the only external side effect of approval. The provider call happens outside any database transaction, after the claim transaction commits (BR7.6). | Test: kill the provider call mid-way; the marker stays `pending` and no second send happens. |
| NFR10.5 | A send left `pending` by a crash is visible to the user as pending and is never retried on its own. Automatic recovery is accepted as a gap until Units U9 and U11 (open item in `rules.md`). | Test that a `pending` marker blocks a second approval and shows in the case. |
| NFR10.6 | A failing mail provider (local mailbox unavailable) records `failed` through `Case.recordSendOutcome` and is shown to the user; no retry without a new approval (NFR10.2). | Test with a failing mailbox adapter. |
| NFR7.4 | A confirmed, money-affecting value is never silently overwritten: each change uses a compare-and-set on `Case.version` or `contentVersion`, so two simultaneous edits cannot both succeed; the loser gets 409 and nothing is half-applied. | Concurrency test on value confirmation and on approval. |
| NFR9.5 | A database is created and changed only by versioned migrations applied in order, so a fresh checkout reproduces the schema; a migration that fails leaves the database at its previous version. | Migration test from an empty database to head on the test PostgreSQL. |

## Degradation

- AI off or failing: manual entry continues; no case is blocked by the AI (FR5.2).
- Mailbox failing: the draft stays approved with a failed send shown; the user must approve again to retry (NFR10.2).

## Sources

- `requirements.md` NFR4, NFR7, NFR10, FR5.2 [rule]
- `rules.md` BR3.2 to BR3.4, BR5.5, BR7.6, open item on the marker-pending window [rule]
- `contract-summary.md` error, timeout and retry table [rule]

## Assumptions & Open Questions

- [assumption] The contract's working values (60 seconds, 2 retries, 5-minute limit) are confirmed here for U1 and kept unchanged.
- Open: no availability SLO in U1 (local only); to be set in Infrastructure Design if deployment is requested.

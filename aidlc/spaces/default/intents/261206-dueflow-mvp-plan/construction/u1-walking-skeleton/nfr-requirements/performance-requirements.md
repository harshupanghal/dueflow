# Performance Requirements — u1-walking-skeleton

U1 handles two single-page text PDFs per case. Targets are the inception targets (Q6 A: accepted as they stand). What U1 can prove is stated honestly for each: some targets can only be measured against the real provider and the finished interface, and those are carried forward by name.

| ID | Requirement | U1 proof | Carried forward |
|----|-------------|----------|-----------------|
| NFR5.1 | Extraction for a case of the U1 size finishes within 2 minutes of upload at the 95th percentile. | The 5-minute hard job limit and the lease are enforced (NFR5.7); with a fake provider the pipeline overhead (everything except the provider call) is under 5 seconds per case over 20 runs. | The 2-minute p95 against the real provider is measured on the evaluation set in the AI evaluation Unit (named carry-forward CF-1). |
| NFR5.2 | Showing a case's page takes under 2 seconds at the 95th percentile with 10 files. | The case-detail endpoint answers in under 500 ms at p95 over 20 runs on a 10-file case in the test database. | The full page time in a browser is measured in the frontend Unit (CF-2). |
| NFR5.3 | A file within the 10 MB limit is accepted or refused within 5 seconds on the local machine, and extraction runs as a background job that never blocks the upload response. | Test that the upload returns before the job finishes (job id with polling, contract Q2). | None. |
| NFR5.4 | The deterministic check (`PO_INVOICE_QUANTITY`) over a case makes no network call and runs in under 100 ms at p95 over 100 runs. | Unit test with that numeric threshold. | None. |

## Resource constraints

- One backend process and one worker process on a developer machine, the worker running up to 5 jobs at once (NFR5.6); no queue service.
- The AI call timeout and retry counts are stated once in `reliability-requirements.md`.

## Sources

- `requirements.md` NFR5, FR4.4 [rule] [Q3]
- `functional-spec.md` workflows W4 to W7 [rule]

## Assumptions & Open Questions

- [assumption] The 500 ms endpoint budget and the 5-second pipeline overhead are internal proxies so that NFR5.1 and NFR5.2 have room.

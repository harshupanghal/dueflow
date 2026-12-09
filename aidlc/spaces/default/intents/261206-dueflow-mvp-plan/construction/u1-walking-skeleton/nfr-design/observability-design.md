# Observability Design — u1-walking-skeleton

Design for `observability-requirements.md` (NFR12.1 to NFR12.4, NFR6.3). U1 runs locally, so logs and one health check are enough; dashboards and alerts arrive with deployment.

## Decisions

| ID | Decision | Alternatives rejected | Why |
|----|----------|----------------------|-----|
| OD-1 | Structured JSON logs through `structlog` to standard output, with an allow-list of field names. | Free-text logs; a tracing stack. | Machine-readable, and the allow-list makes "no contents in logs" a property of the logger instead of a habit. Tracing across two processes is not needed at this size. |
| OD-2 | AI cost is stored on the extraction run row and also logged as one line per run. | Logs only. | The cost per case is a business measure (brief §16); a database row can be summed, a log line cannot easily. |

## Logging (NFR12.1)

- **Fields allowed:** `ts`, `level`, `request_id`, `workspace_id`, `user_id`, `job_id`, `route` (the route name, not the URL with ids), `method`, `status`, `duration_ms`, `error_kind`, counts and ids. Anything else is dropped by the logger and a test fails if a new field appears without being added to the list.
- **Never logged:** request or response bodies, headers, cookies, extracted text, quoted source text, email subject and body, GSTIN, bank details, passwords, tokens, keys.
- **Proof:** the full-flow test runs with fixture documents containing a marker string (a fake GSTIN and a marker sentence) and asserts the captured log output contains neither.

## Correlation

- A request id (UUID) is taken from `X-Request-Id` if present and well formed, else generated, put in every log line of the request, returned in the `X-Request-Id` response header and in every error body (NFR12.3).
- When a request creates a job, the id is stored on the job row; the worker logs it as `request_id` for that job, so one extraction can be followed from upload to result.
- Audit entries store the request id as well, linking the business record to the technical log without copying content (NFR6.3).

## AI cost (NFR12.2)

After each document call the Extraction service stores on the extraction run: provider, model, calls made (including retries), input tokens, output tokens and estimated cost in rupees (token counts multiplied by a price table in settings and an exchange rate setting). One log line `ai_call_finished` carries the same numbers and the case id, and nothing from the document. A fake provider in tests returns token counts so the arithmetic is tested.

## Errors (NFR12.3)

All errors return the contract error shape `{code, message, requestId, details?}`. A catch-all handler turns an unexpected exception into a 500 with a generic message and the request id, and logs the exception type and a stack trace to the log only (stack traces contain no request data; locals are not captured).

## Health (NFR12.4)

`GET /health` returns `{status: "ok"}` when the database answers `SELECT 1` within 2 seconds and 503 otherwise. It needs no session and shows no data. The worker writes a heartbeat log line every 30 seconds with its running job count.

## Audit is separate (NFR6.3)

Technical logs may be rotated or dropped; the `audit_entry` table is the business record (FR12.1) and is never fed from logs or used in their place. The two share only the request id.

## Metrics, SLIs and alerting in U1

| SLI | Source | U1 use |
|-----|--------|--------|
| Request error rate | log lines with `status >= 500` over all lines | counted by a script in tests and demos |
| Extraction duration | job start and end times on the job row | feeds CF-1 (real-provider p95) |
| AI cost per case | extraction run rows | reported with the evaluation |

No dashboards or alert rules are built; SLOs and thresholds are defined with the deployment approach in Infrastructure Design.

## Sources

- `observability-requirements.md` NFR12.1 to NFR12.4, NFR6.3 [rule]
- `security-requirements.md` NFR3.1 [rule]
- `PROJECT_BRIEF.md` §16 cost per processed case [rule]

## Assumptions & Open Questions

- [assumption] The price table and exchange rate are settings with working values; the real provider's current prices are entered when the account is set up.
- Open: log shipping, retention of logs and alert thresholds are decided in Infrastructure Design.

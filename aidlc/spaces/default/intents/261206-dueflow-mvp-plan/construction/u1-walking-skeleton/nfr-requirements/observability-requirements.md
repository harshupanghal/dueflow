# Observability Requirements — u1-walking-skeleton

| ID | Requirement | Check |
|----|-------------|-------|
| NFR12.1 | Logs are structured JSON, one line per event, with a request id, workspace id, user id, route, status and duration. They never contain document contents, GSTIN, bank details, email bodies, passwords, tokens or keys (NFR3.1). | Log-capture test through the whole flow with marker values in the fixtures. |
| NFR12.2 | For each extraction the log records provider, model, number of calls, input and output tokens and estimated cost in rupees against the case id, and nothing from the document. | Test with the fake provider returning token counts. |
| NFR12.3 | Errors return the contract error shape with a request id the user can quote; stack traces go to the log only, never to the response. | Test that a forced error shows no trace in the body. |
| NFR12.4 | The backend exposes `GET /health` (process up, database reachable) for local scripts and later hosting; it reveals no data. | Test with the database up and down. |
| NFR6.3 | The audit log is the business record of who did what (FR12.1) and is separate from technical logs; operational logs are never used as audit evidence. | Review rule. |

## Metrics for the skeleton

U1 has one health check and one error counter in the logs (a request log line with status >= 500 is the error rate). Dashboards and alert thresholds are not built; they are defined with the deployment approach in Infrastructure Design.

## Sources

- `requirements.md` NFR12, NFR3, NFR6 [rule]
- `PROJECT_BRIEF.md` §12 (cost per case) [rule]

## Assumptions & Open Questions

- [assumption] Cost in rupees uses a configured exchange rate and price table kept in settings; it is an estimate.

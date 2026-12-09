# Monitoring Design — u1-walking-skeleton

Implements `observability-design.md` for a local setup. There is no monitoring platform in U1; logs go to standard output and the checks below are made by tests and by hand. Dashboards and paging belong to the production sketch.

## Metrics & KPIs

| Metric | Source | Threshold | Why it matters |
|--------|--------|-----------|----------------|
| Request error rate | API log lines with `status >= 500` over all lines | 0 in the verification command's end-to-end run | A 5xx in the skeleton flow is a defect (NFR12.1) |
| Request duration, case detail | `duration_ms` on the case-detail route | p95 under 500 ms over 20 runs | Proxy for NFR5.2 |
| Extraction duration | Job start and finish times | Under the 5-minute hard limit; p95 under 2 minutes on the real provider (carried forward, CF-1) | NFR5.1 and NFR5.7 |
| AI cost per extraction | Extraction run row and `ai_call_finished` log line | Recorded for every run; no threshold in U1 | Unit economics (brief §16, NFR12.2) |
| Jobs failed by lease | Count of jobs with reason `lease_expired` | 0 in a normal run | A non-zero value means a worker died or a job overran |
| Worker heartbeat | Log line every 30 seconds with running job count | Seen within 60 seconds while the worker runs | Shows the worker is alive |
| Rate-limit refusals | 429 count by route | Reported only | Abuse and tuning signal (NFR2.3, NFR2.4) |

## Alerts

| Alert | Condition | Severity | Routes to |
|-------|-----------|----------|-----------|
| None in U1 | No alerting service exists locally | Not applicable | The developer reads logs and the demo output |
| Production sketch: API unhealthy | `/health` fails 3 checks in a row | High | To be chosen with the host |
| Production sketch: worker silent | No heartbeat for 2 minutes | High | To be chosen with the host |
| Production sketch: send pending too long | `listStaleMarkers` returns a case older than the stale limit | High | U9 and U11 |

## SLIs / SLOs

| SLI | SLO target | Measurement window |
|-----|------------|--------------------|
| Case detail read latency | 95% under 2 seconds (page), 95% under 500 ms (endpoint) | The 20-run test in the verification command |
| Extraction finishing time | 95% within 2 minutes | The evaluation set on the real provider (CF-1) |
| Zero automatic outbound messages | 100% | Every end-to-end test run (NFR4.2) |
| Zero document contents in logs | 100% | Every end-to-end test run with marker values (NFR3.1) |

Availability SLOs are not defined for a local setup; they are set with the production sketch.

## Logs & Tracing

| Topic | Design |
|-------|--------|
| Aggregation | Standard output of each process; the developer's terminal. In CI, the job log. No shipping in U1. |
| Format | JSON lines with the allow-listed fields of the observability design |
| Correlation | Request id returned in a response header and error body; stored on jobs and audit entries |
| Tracing | None; the request id is enough across two processes |
| Retention | Terminal scrollback and CI log retention; no personal data is in either |
| Dashboards | None in U1 |

## Sources

- `observability-design.md`, `reliability-design.md`, `performance-design.md` [rule]
- `observability-requirements.md` NFR12.1 to NFR12.4 [rule]

## Assumptions & Open Questions

- [assumption] The three-failed-checks rule and 2-minute silence rule in the production sketch are placeholders to be tuned.
- Open: log shipping, retention period and alert routing are decided with the host.

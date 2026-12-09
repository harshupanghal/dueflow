# Monitoring Design — u12-web-app-core

**Collaborator:** aidlc-aws-platform-agent

A browser application has no monitoring service in the MVP. Nothing sends data from the browser to any collector (NFR3.9: no analytics, no logging of data). What is monitored is the build and the tests, and the backend's own logs cover the API side (U1).

## Metrics and KPIs

| Metric | Source | Threshold | Why it matters |
|--------|--------|-----------|----------------|
| First-load size (sum of gzip chunks for `/login` and `/cases`) | Size script after `vite build` | At most 300 KB | NFR5.3; MUI weight |
| Frontend test count and pass result | `vitest` in `scripts/verify.sh` | All pass | NFR9 |
| `npm audit` high or critical findings | Stage 10 of `scripts/verify.sh` | None | Dependency risk of the MUI family |
| Lint findings (`jsx-a11y`, `react/no-danger`, console ban) | `eslint` | None | NFR11.1, NFR2.12, NFR3.9 |
| Theme contrast pairs below 4.5:1 or 3:1 | Contrast unit test | None | NFR11.3 |

## Alerts

| Alert | Condition | Severity | Routes to |
|-------|-----------|----------|-----------|
| Build fails the size budget | Size script exits non-zero | Blocks merge | CI result on the pull request |
| Audit finding | `npm audit` exits non-zero | Blocks merge | CI result |
| Test or lint failure | Non-zero exit | Blocks merge | CI result |

## SLIs / SLOs

None are set for the frontend in the MVP. The page-time target (2 seconds, 95th percentile, NFR5) is measured on the finished app at Build and Test and reported, not alerted on.

## Logs and tracing

- The browser writes no log of data. The single `debugLog` helper is a no-op in production builds.
- No tracing. A request's identity for the backend log is the backend's own request id (U1); the interface shows the id from an error body when present so a person can quote it.
- No dashboards.

## Sources

- U1 `monitoring-design.md`; `nfr-design/security-design.md`, `performance-design.md`.

## Assumptions & Open Questions

- [assumption] Real-user monitoring is out of scope for the MVP and would need its own privacy review (NFR3).

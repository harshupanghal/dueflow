## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07T00:52:59Z
**Iteration:** 2
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u1-walking-skeleton/infrastructure-design/cicd-pipeline.md > "One check, two places" table, stages 3, 4, 11, 12 | The order cannot run as written. Stage 3 runs `detect-secrets` before stage 4 installs the backend, yet tech-stack-decisions.md says `detect-secrets` is a Python dev dependency. Stage 11 regenerates the frontend types with `openapi-typescript` before stage 12 runs `npm ci`. Stage 11 also needs the backend environment, so it must follow stage 4. Stage 9 reads coverage data that only stage 8 can produce. It is unclear whether `--cov-fail-under=80` belongs to stage 8's pytest run or to stage 9, so a stage 8 failure can be a coverage failure. | Reorder: install the backend first, then the secret scan. Move the frontend install ahead of the type regeneration check. State that stage 8 runs pytest with `--cov`, that stage 9 only evaluates the saved data, and which stage owns the 80% floor. | Resolved (reviewer) |
| R-02 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u1-walking-skeleton/infrastructure-design/traceability.json > upstream_ids | The upstream list has 42 ids. The NFR design list has 45. NFR6.3 and NFR12.1 to NFR12.4 are missing, although monitoring-design.md exists to implement NFR12.1 to NFR12.4 and cites them. Each of the four also lacks a coverage row. | Add NFR6.3 and NFR12.1 to NFR12.4 to upstream_ids. Give each a coverage row: OK pointing at the monitoring-design.md sections, or N/A with a reason. | Resolved (reviewer) |
| R-03 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u1-walking-skeleton/infrastructure-design/infrastructure-specification.md > Deployment table, Environments row vs cicd-pipeline.md > stages 4, 10, 12 | The `ci` environment is described as "no network". CI installs packages, pulls the Docker image, and runs `pip-audit` and `npm audit`, all of which need the network. | Reword to "no hosted database and no AI provider; package registries and the image registry only". | Resolved (reviewer) |
| R-04 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u1-walking-skeleton/infrastructure-design/cicd-pipeline.md > stage 10 and the audit assumption | The audit gate is "high or critical with a fix available". `pip-audit` has no severity filter, and the design names no mechanism for the severity or fix-available filter. | Name the mechanism: for example `npm audit --audit-level=high`, and a pip-audit JSON filter or a documented allow-list. | Resolved (reviewer) |
| R-05 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u1-walking-skeleton/infrastructure-design/cicd-pipeline.md > stages 3 and 8, and traceability.json > NFR3.3 | The skeleton check runs only on the Docker database. Nothing in the pipeline tests the startup refusal without `DATA_CLASS=synthetic`, which NFR3.3 relies on. NFR3.3 is marked OK on prose alone. The repository has no commits, and `detect-secrets` scans "tracked files", so a first-run scan passes vacuously. | Add a stage 8 test that the app refuses a non-local database URL without `DATA_CLASS=synthetic`. Scan the working tree or staged files. | Resolved (reviewer) |
| R-06 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u1-walking-skeleton/infrastructure-design/monitoring-design.md > Metrics and SLOs ("20 runs", "verification command's end-to-end run") vs cicd-pipeline.md > stage 8 | Monitoring thresholds (case-detail p95 under 500 ms over 20 runs; zero 5xx; heartbeat) are said to be measured by the verification command. Stage 8 lists no 20-run latency test, no 5xx check and no heartbeat test. The full-volume run for NFR5.5 has no recorded mechanism. | Add these checks to stage 8, or mark them manual at the skeleton checkpoint. Say how the full-volume result is recorded. | Resolved (reviewer) |
| R-07 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u1-walking-skeleton/infrastructure-design/infrastructure-specification.md > Docker PostgreSQL row, Notes, and traceability.json > NFR2.10 | The Postgres image tag is unpinned and matching the Neon major version is only an assumption. NFR2.10 is marked OK, but encryption at rest on Neon is still open in the Open list. The security design said it would be closed in this stage. | Pin the major version at design time. Record the at-rest limit as an explicit accepted limit with an owner. | Resolved (reviewer) |
| R-08 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u1-walking-skeleton/infrastructure-design/cicd-pipeline.md > stage 4 Secret scan | The stage says `detect-secrets scan --all-files` fails the run on a secret-like string and skips gitignored paths. `detect-secrets scan` only prints a JSON baseline and exits 0 even when it finds secrets. `--all-files` does not honour .gitignore. As written it would scan backend/.env, node_modules and .venv, and it would never fail. The gate is therefore either vacuous or noisy. | Specify a mechanism that really fails. One option is `detect-secrets-hook` with a committed baseline over the file list from `git ls-files --cached --others --exclude-standard`. Another is scanning that file list and failing if the output has any entries. Also state how a reviewed false positive is recorded. | New |
| R-09 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u1-walking-skeleton/infrastructure-design/cicd-pipeline.md > stages 8 and 9 | Stage 9 requires line and branch coverage at 100%, but stage 8 runs plain `pytest --cov`. That records no branch data unless branch coverage is enabled in the coverage config. The money, date and approval modules are named only as `<...>`, with no owner for the list. | Say that branch=true is set in the coverage config and name who maintains the module list. | New |
| R-10 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u1-walking-skeleton/infrastructure-design/cicd-pipeline.md > stage 10 | `pip-audit` cannot filter on "fix available" by itself. Its default is to exit non-zero on any vulnerability, with `--ignore-vuln` for exceptions. The "fail only if a fix exists, minus the allow-list" rule needs a script that parses the JSON output, and none is named. | Name the wrapper script, or choose the simpler rule of failing on any finding except the allow-listed ones. | New |

> R-01 Reviewer note: Install (3) now precedes the secret scan (4). Type generation (12) follows both the backend install (3) and the frontend install (11). Stage 8 writes the coverage data and owns the 80% floor, and stage 9 reads it.

> R-02 Reviewer note: traceability.json parses and now lists NFR6.3 and NFR12.1 to NFR12.4, both in the covered list and as entries.

> R-03 Reviewer note: The ci environment is now described as "no hosted database and no AI provider, package and image registries only".

> R-04 Reviewer note: Stage 10 now names the gate as "fix available", with a reviewed allow-list. See the new Minor finding on how it is run.

> R-05 Reviewer note: Stage 8 includes the startup refusal test for a hosted URL without DATA_CLASS=synthetic. The scan now covers the working tree, so it is not vacuous in an empty repo. See the new Major finding on whether the scan can fail.

> R-06 Reviewer note: Stage 8 now lists the 20-run p95 check, the no-5xx assertion, the heartbeat check and the reduced volume test. The full-volume run is recorded in docs/quality/u1-volume-run.txt and attached to the checkpoint summary.

> R-07 Reviewer note: The image is pinned to postgres:16, and the NFR2.10 limit is recorded under Accepted limits with the central controller as owner and a closing condition.

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| traceability.json JSON parse | PASS | Valid JSON. NFR6.3 and NFR12.1 to NFR12.4 are present. |

### Summary

All seven prior findings are fixed. One Major remains: the secret-scan stage, as specified, would not fail on a secret and would scan gitignored files. The minor items are the missing branch-coverage setting and the unnamed pip-audit wrapper. With only one Major the verdict is READY, but the secret-scan gate should be corrected before U1 builds the script.

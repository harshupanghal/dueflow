## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-08T09:13:42Z
**Iteration:** 2
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u14-fixtures/nfr-requirements/tech-stack-decisions.md > NFR9.1 and Choices "Where the code lives" | Both say the pack checks run in the existing backend test stage with the same install step. In `scripts/verify.sh` stage 8 runs only `pytest tests/u1`, so tests in `backend/tests/fixtures_packs/` would never run. Stage 3 compiles and syncs the lock with `--extra dev` only and `backend/pyproject.toml` has only a `dev` extra, so a `fixtures` group is not installed, locked or audited. The Open item lists pyproject, ruff, mypy, coverage list and scan baseline, but not `scripts/verify.sh` (stages 3 and 8) or `requirements.lock`. The claim "no change to a shared script" used to reject Q2 option B is therefore false for option A. | State that `scripts/verify.sh` (stage 3 lock compile and sync, stage 8 test path) and `backend/requirements.lock` must change. Add them to the controller-routed list. Reword NFR9.1 so it does not claim the checks run inside verify.sh unaided. | Resolved (reviewer) |
| R-02 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u14-fixtures/nfr-requirements/tech-stack-decisions.md > NFR7.3 | The 100% floor cannot measure the check modules as designed. Stage 8 coverage uses `--cov=app` and `[tool.coverage.run] source = ["app"]`. Every entry in `coverage-floor-modules.txt` is an `app/...` path. The check modules are never placed: the generator is in `data/fixtures/packs/tools/`, the tests are in `backend/tests/`, and the module path is not named. A module outside `app/` would be unmeasured and the "per-module 100% stage" would pass or fail vacuously. | Decide where the check modules live (for example under `app/` or a measured package) or how coverage `source` and the floor script extend to them. Name the files to be added to the floor list. Make the pass/fail check name those paths. | Resolved (reviewer) |
| R-03 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u14-fixtures/nfr-requirements/tech-stack-decisions.md > NFR7.1 and security-requirements.md > NFR2.5 | The pass/fail checks rely on lint rules that the approved ruff config (`select = E,F,I,B,UP,S,FBT003`) does not provide. There is no built-in ruff rule banning `float`. Network-import bans need a `banned-api` configuration. `data/fixtures/packs/tools/` is outside `backend/`, which is where stage 5 and 6 run (`cd backend && ruff check .`, `mypy .`). A blanket float ban also conflicts with the Pillow generator, which needs float angles and noise. | Say how each ban is enforced (a configured rule or an AST test) and where. Scope the float ban to the money and arithmetic modules. Add the config change to the controller-routed list. | Resolved (reviewer) |
| R-04 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u14-fixtures/nfr-requirements/security-requirements.md > NFR2.1 | It asserts that the `scripts/verify.sh` secret scan "covers `data/fixtures/`". This was not verified, because stage 4 delegates to `secret_scan.py` and its scope is not recorded. | Mark it as an assumption to confirm at Code Generation, or cite the scan's path scope. | Resolved (reviewer) |
| R-05 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u14-fixtures/nfr-requirements/security-requirements.md > NFR2.4 | The check searches raw PDF bytes for names such as `/AA` and `/URI`. Compressed streams and the embedded font can contain such byte sequences by chance, so the test may fail on a clean file. A real payload may also hide in an object stream. | Specify a parsed check, for example `pypdf` walking the object tree and the catalogue and actions, rather than a raw byte search. | Resolved (reviewer) |
| R-06 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u14-fixtures/nfr-requirements/security-requirements.md > NFR13.1 | The tested trigger covers only the 12-month date. The register holds no MVP-acceptance date or withdrawal date, so the 90-day and withdrawal triggers, the 5-working-day limit and backup purge have no pass/fail check. There is also no requirement for the incident handling of BR5.1 (a real document found outside private storage) or the leak procedure of BR5.8, apart from the procedure file. | Add a measurable check for each trigger, or state they are checked only through the monthly review and name the review's output. Add a requirement for incident handling. | Resolved (reviewer) |
| R-07 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u14-fixtures/nfr-requirements/tech-stack-decisions.md > New dependencies, need and trade-off | The trade-off for `fpdf2` omits its licence. To my recollection it is LGPL, though I did not check. The font licence is covered (NFR2.3) but the package licences are not. | State the licences of the three packages and confirm that dev-only use is acceptable. | Unresolved |
| R-08 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u14-fixtures/nfr-requirements/tech-stack-decisions.md > NFR7.3 and Open item (3) | Stage 8 of `scripts/verify.sh` passes `--cov=app` on the command line, which overrides the `source` setting in `pyproject.toml`. Adding `fixture_checks` to the coverage `source` alone will not measure it. The new package must also be importable when pytest runs (`packages.find` includes only `app*`). | Add to the controller change list: `--cov=fixture_checks` on the stage-8 command (or drop the flag in favour of `source`), and confirm the import path from `backend/` works. | New |

> R-01 Reviewer note: NFR9.1 and the Open list now say stage 3 needs `--extra fixtures`, the lock is regenerated, the new tests go into the stage-8 pytest run (today `pytest tests/u1`), and the shared-file changes are routed to the controller. The false "same stage, same install" claim is gone.

> R-02 Reviewer note: NFR7.3 names the location (`backend/fixture_checks/`, tests in `backend/tests/fixtures_packs/`) and the controller-owned changes (coverage source, floor list, verify.sh). See the new Minor finding on the explicit `--cov=app` flag.

> R-03 Reviewer note: NFR7.1, NFR7.2 and NFR2.5 are now syntax-tree tests, not claimed ruff rules. The Pillow carve-out is stated, and the generator path is added to the ruff and mypy runs as a controller change.

> R-04 Reviewer note: NFR2.1 turns the secret-scan coverage into a Code Generation check with a planted-string test. `scripts/secret_scan.py` enumerates files via `git ls-files`, so `data/fixtures/` is covered unless git-ignored.

> R-05 Reviewer note: NFR2.4 now inspects the `pypdf` object tree, not raw bytes.

> R-06 Reviewer note: NFR3.8 adds incident handling. NFR13.3 states plainly that only the 12-month trigger is code-testable and the rest is a signed checklist.

> R-07 Reviewer note: Licences for `fpdf2`, `uharfbuzz` and `Pillow` are still recalled, not read. The artifact discloses this and assigns the controller to confirm at install, so it is not blocking.

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Spot-check `scripts/verify.sh`, `backend/pyproject.toml`, `backend/coverage-floor-modules.txt`, `scripts/secret_scan.py` | Stage 8 runs `pytest tests/u1`, stage 3 uses `--extra dev`, ruff and mypy run under `cd backend`, the floor list holds `app/` paths, and the scan uses `git ls-files` | The artifacts' description of the required shared-file changes now matches the files. |

### Summary

The three Major findings from iteration 1 are fixed: the artifacts now state the shared-file changes accurately and name the check-module location. One Minor finding is new (the `--cov=app` override) and one Minor carries over (package licences). Nothing blocks READY.

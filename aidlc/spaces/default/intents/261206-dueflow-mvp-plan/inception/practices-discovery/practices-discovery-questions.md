# Practices Discovery Questions

Suggested defaults come from the project rules and the framework defaults; nothing is affirmed until you answer.

## Q1. [Delivery] How should work be branched and merged?

Parallel workers each get their own branch and working copy, and the central controller merges them.

- A. One main branch (`main`); each unit of work is built on its own branch in a separate working copy, reviewed, then squash-merged into `main`
- B. Same, but merged with a normal merge commit (history kept)
- X. Other (please specify)

[Answer]: A

## Q2. [Delivery] Build a thin end-to-end slice first? A walking skeleton is a minimal version that runs the whole way through, built first to prove the pieces connect before the real features go in.

- A. Yes: first unit is the thinnest working path (sign in, upload a case, extract, one check, one approval), verified before other units
- B. No: build units in the order the plan sets
- X. Other (please specify)

[Answer]: A

## Q3. [Quality] Which testing approach for the code?

Money and date arithmetic must be deterministic and fully tested; the AI parts are measured by the evaluation set.

- A. Tests first for the deterministic rules (money, dates, validation, approvals); tests written right after implementation for everything else (mixed approach)
- B. Tests first everywhere (test-driven)
- C. Tests after implementation everywhere
- X. Other (please specify)

[Answer]: A

## Q4. [Quality] What minimum test coverage must be met before a merge?

- A. 80% line coverage overall, and 100% for the deterministic money, date and approval rules; AI evaluation results reported separately
- B. 80% line coverage overall only
- X. Other (please specify)

[Answer]: A

## Q5. [Operations] What deployment practice applies now?

This plan has no deployment stages; the deployment approach is designed later but not executed.

- A. None for now: runs locally and in CI only; a deployment approach is designed in Infrastructure Design and deployed only when you ask
- B. Deploy to a staging environment on every merge from the start
- X. Other (please specify)

[Answer]: A

## Q6. [Developer] How are code style tools chosen?

The frontend/backend languages are not decided yet (that is an architecture decision you will approve).

- A. Use each language's standard formatter and linter, configured once the stack is approved; lint, type-check and tests must pass in CI before merge
- B. Decide specific tools now (please specify)
- X. Other (please specify)

[Answer]: X. react or next for frontend, python for backend and neon db for storage?

Note: this is a stack preference raised as a question, not a decision. It is decided in Domain Design and the ADRs. Neon is a hosted external database, so invoice-data privacy and data-egress trade-offs must be weighed there. The Q6 option A code style approach (standard formatter and linter per language, configured once the stack is approved, with lint, type-check and tests passing in CI before merge) also applies.

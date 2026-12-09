# Code Generation Plan Approval

AI-DLC writes this file when it asks you to approve the plan. To answer here
instead of in chat, write your answer after `[Answer]:` and tell me in chat when you are done.

## Plan Approval

Approve the code plan for u14-fixtures?

- Builds: the golden set of 10 invented invoice packs with a generator, the `fixture_checks` package that guards them, and the register and procedure for redacted real documents.
- Touches: new `backend/fixture_checks/`, `backend/tests/fixtures_packs/`, `data/fixtures/packs/` (index, 10 packs, generator), `data/fixtures/fonts/`, `data/fixtures/permissions.md`, `docs/quality/r...
- Tests: about 90 tests (pytest), from 5 to 8 per module plus boundary, determinism, booby-trapped-file and whole-pack tests; the pure check modules are held to 100% line and branch coverage.

Full plan: aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u14-fixtures/code-generation/code-generation-plan.md
Test instructions: aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u14-fixtures/code-generation/unit-test-instructions.md

[Approval Fingerprint]: sha256:v3:5ffb5bdac1a8cb8c2372fd6f49e19dfe8461006d9654b4da87d07e11bcc5a55e
[Planned Source]: 5dcc24f3ce7125c5bc1d73bf7bc8b137a4bfdb0a7dc7703834ae6383cb703b6c

- A. Approve Plan
- B. Request Changes
- C. I'll edit the files

[Answer]: A. Approve Plan

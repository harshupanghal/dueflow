# Practices Discovery Evidence

## What was inspected

- Framework defaults in `aidlc/spaces/default/memory/org.md` and phase rules in `memory/phases/inception.md`.
- `team.md` and `project.md`: empty templates, nothing affirmed.
- `.claude/CLAUDE.md`: project engineering and collaboration rules. The validation commands section is all TODO.
- Approved scope document for the intent.
- Git state: repository on `main` with no commits. No code, tests, CI config, linters or lockfiles exist (greenfield).
- `docs/context/PROJECT_BRIEF.md` section 10 suggests Python/FastAPI, React or Streamlit and SQLite to PostgreSQL. It is a suggestion only and not approved.

## Suggested defaults (not affirmed)

- Trunk-based on `main`, per-Bolt worktrees, squash merge.
- Test-after, with tests alongside deterministic money and date code, an 80% line-coverage floor and CI before merge.
- Linter and formatter chosen with the stack.
- No deployment practice for now. Deploy on merge to staging and manual production approval later.

## Unresolved questions for the interview

1. Language and toolchain: which backend and frontend languages and package managers? (Deferred to Domain Design and ADRs, but linter and formatter choice depends on it.)
2. Test methodology (TDD, BDD, ATDD or test-after) and whether the default ordering suits the team.
3. Coverage floor: accept 80% line coverage, or something else? Is evaluation-harness reporting separate?
4. Branch and worktree flow: confirm trunk-based with squash merge, PR review requirements and commit message convention.
5. Lint and format tools, and whether they block merge.
6. CI expectations: is there a CI host, and what must pass before merge (lint, types, tests, evaluation harness)?
7. Walking skeleton: run the ceremony or not? Which verification command?
8. Fresh-checkout commands in `.claude/CLAUDE.md` must be filled before the Software Factory runs. When are they defined?
9. Deployment: confirm that no deployment practice is needed in this plan.

## Interview decisions (user answers)

- Q1 A: one `main`, each unit on its own branch and working copy, reviewed, squash-merged.
- Q2 A: walking skeleton first (sign in, upload a case, extract, one check, one approval).
- Q3 A: mixed. Tests first for deterministic rules, tests right after implementation elsewhere. Recorded as Methodology `custom`.
- Q4 A: 80% line coverage overall and 100% on money, date and approval rules. AI evaluation results reported separately.
- Q5 A: no deployment practice for now. Local and CI only.
- Q6: standard formatter, linter and type checker per language, configured once the stack is approved. The user also asked, as a question, "react or next for frontend, python for backend and neon db for storage?"

## Unaffirmed stack preference (not a rule)

React or Next.js frontend, Python backend and Neon Postgres storage. This is a preference raised as a question and is not mandated. It is decided in Domain Design and the ADRs. Neon is a hosted external database, so the privacy and data-egress trade-off for invoice data (and the tenant isolation implications) must be weighed there.

## Remaining uncertainty

- Stack, hosting, formatter and linter tool names: open until the ADRs.
- CI host and the exact CI pipeline: open.
- Pull request review rules and commit message convention: not asked.
- The skeleton verification command: to be selected and authorized by the human.
- Fresh-checkout commands in `.claude/CLAUDE.md` stay TODO until the stack is approved.

## Sources

- `aidlc/spaces/default/memory/org.md`
- `aidlc/spaces/default/memory/phases/inception.md`
- `.claude/CLAUDE.md`
- `aidlc/spaces/default/intents/261206-dueflow-mvp-plan/ideation/scope-definition/scope-document.md`
- `docs/context/PROJECT_BRIEF.md` (section 10, as cited in the conductor's brief)
- Conductor brief: user decisions (multi-tenant, human approvals, all five quality gates binding)
- Git repository state (no commits)

## Assumptions & Open Questions

- [assumption] The team treats `org.md` defaults as the starting point because no team or project practices exist. Not confirmed.
- [assumption] Test-after is the default methodology because no evidence of another preference exists. Not confirmed.
- Open: every item in the unresolved questions list above.
- Open: whether the evaluation harness belongs in the coverage and CI gate.

# Code Generation Plan — u12-web-app-core (revised for the Software Factory)

## Summary

- Builds: the web app's core screens S1–S4a and S9–S11 on MUI, built as 10 factory tasks (T1–T10) that run in isolated Git worktrees, each with four parallel reviews and an approver, under AI-DLC governance.
- Touches: `frontend/src/` (api, theme, components, layouts, features/{auth,cases,case,timeline,settings,audit}, routes, thin pages; U1 panels stay in `panels/`), `frontend/vite.config.ts`, `frontend/package.json` and lock file, `frontend/eslint.config.js`, `frontend/.env.example`, `frontend/scripts/`, `scripts/verify.sh`, `docs/quality/web-app-core-checklist.md`, plus six prerequisite integration items (I1–I6) that fix the Factory's missing pieces first.
- Tests: about 110 Vitest tests in `*.u12.test.ts(x)` files, split across the tasks, plus the existing suite and the build gates on every task.
- Adds: 5 new packages (4 runtime, 1 dev-only; the fifth, `@fontsource/ibm-plex-sans`, was added by the user's decision after T1's first build) and no data-model element; see Assumptions.

## Roles (who owns what)

| Layer | Owner | Does |
|---|---|---|
| Lifecycle and governance | AI-DLC (this session as conductor) | Plan approval, task sequencing, evidence collection, the unit's architecture review, Build and Test, unit approval gate, final integration |
| Implementation execution | Software Factory (`/factory`) | One factory job per task: spec, build in a worktree, four reviews, approver, bounded rework |
| Decisions that bind the project | You, as central controller | Approve this plan, the dependencies, shared-file changes, the style-policy exception, every `ESCALATE` from the approver, and the integration items I1–I6 |

The Developer Agent is **not** used as a fallback. If a factory step cannot run, the work stops and is reported to you (see "When the Factory cannot run").

## Factory integration status (inspected, not assumed)

| Piece | Finding in this repository |
|---|---|
| `/factory` skill and orchestration loop | Present: `.claude/skills/factory/SKILL.md` (spec → build → 4 parallel reviews → approver → merge, `MAX_RESUMES = 2`). |
| Agents | Present: `spec-writer`, `builder`, `reviewer-code`, `reviewer-security`, `reviewer-ux`, `reviewer-ui`, `approver` in `.claude/agents/`. |
| Backlog, jobs folder, dashboard | Present but empty: `factory/backlog.md` (no items), `factory/jobs/` (no jobs), `factory/dashboard.html`. `factory/jobs/` is gitignored runtime state. |
| Link to AI-DLC | **Missing.** Nothing connects the two: no task intake from an AI-DLC plan, no evidence hand-back, no mapping of jobs to units or requirement IDs. |
| Git baseline | **Missing.** `main` has no commits, so `git worktree add -b factory/<job> <path> main` cannot run, and a worktree made from an empty `main` would not contain U1's frontend or U14's work (all untracked). |
| `AGENTS.md` / validation commands | **Missing.** The builder and reviewers read `AGENTS.md` or `CLAUDE.md` for install, dev server and validation commands; `.claude/CLAUDE.md` still says `TODO` for all of them. |
| Merge behaviour | **Conflicts with project practice.** The skill merges into `main` with `--no-ff` and no human; `team.md` and `org.md` say each unit of work is squash-merged into `main` as one commit named by the Bolt slug, after review. |
| Browser checks | **Missing tool.** Builder and the UX and UI reviewers use the `agent-browser` CLI; it is not installed on this machine. |
| Approver rules | Present, and they matter: the approver must `ESCALATE` on any change that touches auth or identity, adds a dependency, or changes CI or build scripts. T1 (dependencies), T3 (sign-in) and T9 (build scripts, `verify.sh`) will therefore always reach you. |
| Parallelism | Per the skill, one job per Claude session: a session orchestrates only the job it started. Parallel tasks need parallel sessions that you open. |

## Prerequisite integration work (separate from the build, needs your action or approval)

None of the build tasks starts until I1–I4 are done. I5 and I6 are done by AI-DLC with your approval.

- [ ] **I1: Git baseline.** Create the first commit on `main` containing the current work (U1, U14, docs, AI-DLC records), so worktrees can be made and later merges are possible. A commit is yours to authorise: say so and I run it (staging explicit paths, no secrets; `.env` and `backend/.data/` are already gitignored). Without it, no factory job can start.
- [ ] **I2: Validation commands.** Fill the `TODO` block in `.claude/CLAUDE.md` (install, frontend start on port 5173, lint, type-check, unit tests, build) with the real commands from `scripts/verify.sh`, and add an `AGENTS.md` that points to it, so builders and reviewers read real commands. This changes a project instruction file, so it needs your approval.
- [ ] **I3: Merge target.** Change the factory merge step so a job merges into an AI-DLC integration branch for this unit (`aidlc/u12-web-app-core`, created from `main` after I1) with a squash commit named by the task id, and worktrees are made from that branch. AI-DLC then squash-merges the integration branch into `main` as one commit named by the Bolt slug, after its own review and Build and Test. This needs an edit to `.claude/skills/factory/SKILL.md` (the `main` and `--no-ff` lines), which is the factory's own file and yours to approve. Until this is done, the factory must not merge anything.
- [ ] **I4: Browser tool.** Either install the `agent-browser` CLI or tell the UX and UI reviewers, in each task card, to check pages through the Vite preview and screenshots-free DOM inspection instead. Your choice; if neither, UX and UI reviews of screens run on code and tests only and say so in their files.
- [ ] **I5: Task intake.** AI-DLC adds the ten task cards below to `factory/backlog.md` as approved, independent items (one line each, linking to the card in this plan), and each card is passed to `spec-writer` as its feature text, verbatim, so the specification matches the card. `spec-writer` does not invent scope.
- [ ] **I6: Evidence hand-back.** After each job ends, AI-DLC copies its `spec.md`, `build.md`, every `round-N/review-*.md` and `decision.md` into `code-generation/factory-evidence/<task-id>/` in the AI-DLC record (factory job folders are gitignored), adds the commit list, and records each task's result and verification output in `code-summary.md` and `traceability.json`.

### When the Factory cannot run

If any of I1–I4 is not done, or a job ends `needs-human`, or the worktree setup fails, AI-DLC stops, reports the exact failure and what it needs from you, and does not build the task itself or with the Developer Agent. You decide: fix the cause, change the plan, or tell me to use another mechanism.

## Assumptions

Nothing upstream is added to the data model; the interface stores nothing. Decisions needing your approval with this plan:

- **Dependencies (5).** Justified below; approving this plan approves exactly these five and no others. `@fontsource/ibm-plex-sans` was added by the user's decision on 2026-12-09 so the approved Ledger font (IBM Plex Sans) is actually served.
- **Design amendment A1: narrower style policy.** The approved infrastructure design allows `style-src 'self' 'unsafe-inline'`. This plan replaces it with a narrower rule: `style-src 'self'` and `style-src-attr 'none'` stay strict, and only style *elements* (what MUI's styling library injects) get an exception: `style-src-elem 'self' 'unsafe-inline'`. Scripts keep `script-src 'self'`. If the component tests or the real-browser check show MUI needs inline style attributes, the exception widens only to `style-src-attr` and goes back to you before it is made. Approving this plan records A1 as a decision update to `nfr-design/security-design.md` and `infrastructure-design/infrastructure-specification.md`; I amend those two documents' header table after approval and before T9. Nonces are still the stricter option if a host can set one.
- **Shared-file changes.** Each is owned by one task (matrix below); approving this plan approves exactly those and no others.
- **Contract gaps** (open in the functional spec): built against `Case.allowedActions` as typed; the Close dialog states the 90-day rule in words (no date field yet); a reloaded page cannot pick up a running extraction (no `activeJobId` yet). The contract is not edited.
- **Google sign-in header sources** are read from Google's current documentation in T3/T9 and recorded in the code summary, not guessed.
- **Existing U1 tests stay.** U1's frontend tests (`api/client.test.ts`, `pages/auth.test.tsx`, `panels/panels.test.tsx`, `routes/registry.test.tsx`, `smoke.test.ts`) keep passing in every task. If replacing a page with its MUI version forces a selector change in a U1 test, the change is listed in `build.md`, reviewed by `reviewer-code`, and never weakens an assertion.

## Dependency justification (the five new packages)

| Package | Kind | Need | Alternatives and why not | Cost and checks |
|---|---|---|---|---|
| `@mui/material` | runtime | Accessible dialogs, tabs, menus, tables, form fields and live regions already built and tested; chosen by you ([Q1] C). Imported by path so only used components ship. | Own components on plain CSS: more code and accessibility to test. A headless library: smaller, still a dependency, still custom styling. Another full library: comparable weight. | MIT licence; counted in the 300 KB first-load budget; `npm audit --omit=dev --audit-level=high` at stage 10b; version pinned in the lock file. |
| `@emotion/react` | runtime (peer of MUI) | Required by `@mui/material`'s default styling engine. | `@mui/styled-engine-sc` needs `styled-components`: a different, larger family. | Same budget and audit; no separate use in app code. |
| `@emotion/styled` | runtime (peer of MUI) | Required with `@emotion/react` by the default engine. | As above. | As above. |
| `eslint-plugin-react` | **dev-only** (`devDependencies`) | Supplies the `react/no-danger` rule that bans `dangerouslySetInnerHTML` (NFR2.12); `eslint-plugin-jsx-a11y` does not have it. | A custom lint rule: more code to own. A grep test: weaker. | Never bundled: lint only. Checked by a verification command, `npm --prefix frontend ls --omit=dev eslint-plugin-react`, which must report it absent from production dependencies. |
| `@fontsource/ibm-plex-sans` | runtime (font files) | Serves IBM Plex Sans, the approved Ledger font, from the app's own origin (`font-src 'self'`), with no request to a font CDN (NFR3 privacy, CSP). Only the weights the theme uses are imported (400, 500, 600, latin subset). | System sans fallback: not the approved direction. A font CDN: a third-party request and a CSP exception. | SIL Open Font License 1.1; font files only, no code; counted in the first-load budget; checked by `npm audit` and a test that the theme's font stack starts with IBM Plex Sans and the imports exist. |

## Testing contract

Methodology custom: tests are written first for the deterministic rules of this Unit (401 handling, `useCan` enablement from `allowedActions`, the polling helper, the contrast check, form validation, token clean-up) and right after implementation for every other layer. Strategy standard, scope classic: 5 to 8 tests per area, key boundaries, existing suite stays green. Coverage floors (80% overall; 100% on money, date and approval rules) are measured by Build and Test on the full suite; this Unit has no money, date or approval rule (NFR8.3). Each task's builder follows this ordering for its own area; `reviewer-code` checks it.

## Execution model

1. **Order.** Tasks run in waves by dependency; tasks in the same wave touch disjoint files and may run in parallel sessions. You open one Claude session per parallel job and start `/factory next` in each; AI-DLC runs the first.
2. **One job per task.** Job folder `factory/jobs/<nnn>-<task slug>/`, branch `factory/<job-id>`, worktree `../dueflow-factory/<job-id>` (made from the unit's integration branch after I3), ports from the skill (`5100 + 10n` for the builder, `5101 + 10n` UX, `5102 + 10n` UI; the frontend dev server uses these, not 5173, inside worktrees).
3. **Build.** `builder` implements only the card's files and writes `build.md` with evidence for every acceptance criterion and the card's verification commands' results.
4. **Review round.** `reviewer-code`, `reviewer-security`, `reviewer-ux`, `reviewer-ui` run **in parallel in one message**; the round ends only when all four files exist. For tasks with no screens (T1, T9, T10) the UX and UI reviewers state "not applicable" and PASS only if they find nothing, and that is recorded in the evidence.
5. **Rework.** Any `CHANGES` resumes the same builder; at most 2 resumes (3 review rounds). After that the job is `ESCALATE` with the outstanding findings, ends `needs-human`, and comes to you. Nothing is retried beyond that bound.
6. **Approver.** After an all-PASS round, `approver` checks every acceptance criterion with evidence, all four PASS verdicts, a conflict-free merge, and the escalation rules. T1, T3 and T9 will `ESCALATE` by rule; for those, AI-DLC shows you the decision, the diff summary and the evidence, and only your `/factory approve <job-id>` merges.
7. **Integration.** An approved job squash-merges into the unit's integration branch (I3), one commit per task. The next wave branches from that updated branch.
8. **Back to AI-DLC.** After each merge AI-DLC runs the verification below on the integration branch, copies the evidence (I6), ticks the plan step, and continues. When T10 is merged, AI-DLC writes the Step 5 files, runs the unit's architecture review (never skipped), then the unit approval gate, then squash-merges the integration branch into `main`.

## Shared-file ownership (no concurrent edits)

| Shared file | Owning task | Rule for every other task |
|---|---|---|
| `frontend/package.json`, `frontend/package-lock.json` | T1 | No other task changes them. A needed new package becomes a rework note to you, never a silent change. |
| `frontend/eslint.config.js` | T1 | Read-only for the rest. |
| `frontend/src/api/client.ts`, `api/session.tsx`, `api/useResource.ts`, `api/usePolling.ts`, `api/useCan.ts` | T1 | Read-only; a needed change is a rework note to T1's owner (you). |
| `frontend/src/theme/**`, `frontend/src/components/**` (shared set) | T1 | Feature-specific components go in the task's own `features/<feature>/` folder. |
| `frontend/src/layouts/**`, `frontend/src/app/**` | T2 | Read-only for the rest. |
| `frontend/src/App.tsx`, `routes/registry.ts`, `routes/pages.ts` | T2 | T2 registers every U12 route with one placeholder page per route; each page task replaces only its own page file, never the route file. |
| `frontend/vite.config.ts`, `frontend/.env.example`, `frontend/scripts/**` | T9 | Read-only for the rest. |
| `scripts/verify.sh` | T9 | Rebases onto the branch that contains U14's change to the same file; touches only the frontend stages and adds `15b`. |
| `frontend/src/pages/CasePage.tsx` and the tab registry | T5 | T6 adds its tab through the registry entry T5 defines. |
| U1 panels `ValuesPanel`, `ChecksPanel`, `ApprovalPanel` | none (U13) | Not edited; moved behind the tab registry by T5 with no code change inside them. |

**Structure rules (added after the architecture audit; no requirement, contract or decision changes).** Every task follows the "Structure rules" in `AGENTS.md`: pages stay thin (120 lines) and compose a feature; features hold their components and hooks (200 lines per component, 300 per other file); a feature never imports another feature, and shared UI moves to `components/` or `api/`; only `api/client.ts` calls `fetch`; no new inline `style={{}}` (use the theme); permission comes from `allowedActions` and `useCan`, never a role check in a component; loading, error and empty states use the shared components and hooks. `python3 scripts/structure_check.py` must report 0 new violations on every task. The placement above replaces the earlier flat folders (`src/auth`, `src/cases`, `src/case`, `src/timeline`, `src/settings`, `src/audit`); the tasks' scope, acceptance criteria, traces and the Testing Contract are unchanged.

Existing units' files are preserved: backend files are not touched; U1's frontend files are edited only where a card names them.

**Visual direction (approved by the user).** Ledger: cool slate, teal accent `#0B6E69`, IBM Plex Sans, status shown by text plus colour. Dark mode is out of scope for U12. T1's `theme/` implements it; no requirement, contract or decision changes.

## Verification gates (preserved on every task)

Every builder runs, inside its worktree, and every integration repeats on the integration branch:

1. Unit-scoped tests: `npm --prefix frontend exec -- vitest run <the card's test files>`.
2. Whole existing frontend suite: `npm --prefix frontend run test`.
3. `npm --prefix frontend run typecheck` and `npm --prefix frontend run lint`.
4. After T9: `npm --prefix frontend run build`, the size check and the header check (`15b`).
5. At unit close (AI-DLC): `bash scripts/verify.sh` in full where Docker is available, stages 1 to 15b. No gate is weakened or skipped to pass; a shortfall is reported.

## Task cards

Requirement mapping for all tasks: FR1.1–FR1.3, FR1.5, FR2.2, FR2.3, FR3.1, FR4.1–FR4.6, FR5.1, FR10.7, FR11.1, FR11.2, FR12.3, FR13, FR15.1; NFR1.1, NFR1.2, NFR2.8–NFR2.14, NFR3.9–NFR3.11, NFR5.2–NFR5.8, NFR11.1–NFR11.6; workflows W1–W14 (`functional-design/functional-spec.md`), components (`frontend-components.md`), `nfr-design/`, `infrastructure-design/`. Tests use file names `*.u12.test.ts(x)`. "Verify" below means the five gates above, in order, plus the card's own checks.

- [ ] **T1: Foundation** (was Steps 1–5). Wave 1. Depends on: I1–I4.
  - Scope: add the five packages (the fifth is `@fontsource/ibm-plex-sans`, imported for weights 400, 500 and 600 only) and install; `react/no-danger` and console-data ban in ESLint; `api/client.ts` `patch` and `del` helpers and a single 401 hook (not fired by `POST /v1/auth/login`, `POST /v1/auth/google` or the bootstrap `GET /v1/me`); `api/session.tsx` `resetAll()`, memory-only state; `useResource`, `usePolling`, `useCan`; `theme/` from the tokens; shared components `StatusChip`, `ConfirmDialog`, `LiveRegion`, `ErrorMessage`, `DataRegion`, `RouteErrorBoundary`, `OfflineBanner`. Tests first for 401, `useCan`, polling, contrast.
  - Owned files: `frontend/package.json`, lock file, `eslint.config.js`, `src/api/{client,session,useResource,usePolling,useCan}.*`, `src/theme/**`, `src/components/**` (new ones), their `*.u12.test.*`.
  - Acceptance: the 401 hook fires for ordinary calls and not for the three excluded ones; every state-changing helper sends `X-CSRF-Token`; after sign-out and a different sign-in no earlier data shows and browser storage holds no password or token; polling is non-overlapping, 2 s, stops at a final status and after three failures; `useCan` is true only for names in `allowedActions`; every theme text and background pair meets 4.5:1 (3:1 large and interface parts); `dangerouslySetInnerHTML` fails lint; the existing suite is green.
  - Extra verification: `npm --prefix frontend ls --omit=dev eslint-plugin-react` shows it is not a production dependency; `npm --prefix frontend audit --omit=dev --audit-level=high` passes.
  - Traces: NFR8.4, NFR8.5, NFR1.1, NFR1.2, NFR2.8, NFR2.9, NFR2.12, NFR3.9, NFR3.11, NFR5.4–NFR5.6, NFR11.2, NFR11.3.
  - Approver: will ESCALATE (dependencies); you decide.

- [ ] **T2: App shell and routes** (Step 6). Wave 2. Depends on: T1 merged.
  - Scope: MUI shell (top bar on phone, side navigation on desktop), role-filtered navigation, `OwnerOnlyPage`, `NotFoundPage`, route guard for Owner pages with no API call for an executive, lazy route entries for every U12 route each pointing at one placeholder page file.
  - Owned files: `src/App.tsx`, `src/app/**`, `src/layouts/**`, `src/routes/**`, placeholder page files, `*.u12.test.*` for these.
  - Acceptance: an Accounts executive sees no Owner entries and gets the "Owner only" page at an Owner address with zero API calls; an Owner sees them; unknown addresses go to Cases; existing registry tests pass unchanged.
  - Traces: FR15.1, NFR1.1, NFR5.3, NFR11.4.

- [ ] **T3: Account pages** (Step 7). Wave 3. Depends on: T2.
  - Scope: sign-in and sign-up extended; reset request and confirm pages; invite accept; `GoogleButton`; token clean-up from the address and no-referrer; form validation messages.
  - Owned files: `src/pages/{Login,Signup,Verify,ResetRequest,ResetConfirm,InviteAccept}Page.tsx` (thin, at most 120 lines), `src/features/auth/**`, their tests.
  - Acceptance: wrong credentials and unknown email show the same message; unverified shows the verify prompt; a token in the address is gone after load and held in memory only; no Google script is added when the client ID setting is empty or on other pages; the identity token is sent once and not stored; form validation messages match `frontend-components.md`; existing `pages/auth.test.tsx` passes unchanged in meaning.
  - Traces: FR1.1–FR1.3, NFR2.10, NFR2.11, NFR2.14, W1–W4.
  - Approver: will ESCALATE (auth and identity); you decide.

- [ ] **T4: Cases list and new case** (Step 8). Wave 3. Depends on: T2.
  - Scope: `CasesPage` (filters, search, cursor paging, table and cards), `NewCasePage` with buyer picker and inline buyer creation.
  - Owned files: `src/pages/{CasesPage,NewCasePage}.tsx` (thin, at most 120 lines), `src/features/cases/**`, their tests.
  - Acceptance: filter and search reload from page one and an older slow response never replaces a newer list; Load more appends; empty and no-match states; layout switches at 600 px; a missing buyer shows the field message; existing U1 cases tests pass.
  - Traces: FR4.1, FR11.1, FR2.2, W6, W7, NFR5.6.

- [ ] **T5: Case page frame, actions and Documents tab** (Step 9). Wave 3. Depends on: T2.
  - Scope: `CasePage` header plus tab registry (U1 panels moved behind it unchanged); `CaseActionsMenu` driven by `allowedActions`; confirm dialogs for accept, close and reopen; `DeleteCaseDialog` (typed case number); `ResolveSendDialog`; closed banner; `DocumentsTab` with drop zone, rows, paste email, Extract button and `ExtractionStatus` (2 s polling, status mapping).
  - Owned files: `src/pages/CasePage.tsx` (thin, at most 120 lines), `src/features/case/**`, `src/panels/DocumentsPanel.tsx` (replaced), their tests. Not owned: the other U1 panels.
  - Acceptance: an entry is enabled only when named in `allowedActions`; Owner-only entries show disabled "Owner only" for an executive; Delete stays disabled until the typed number matches; Close states the 90-day rule in words; Resolve-send shows both choices only when `sendMarker` is `unknown`; a partial upload keeps accepted files and lists refusals with reasons; extraction polls every 2 s and stops at a final status; the U1 panels still render and their tests pass.
  - Traces: FR2.3, FR4.2–FR4.6, FR11.2, FR13, FR15.1, NFR5.5, NFR5.7, W8, W9.

- [ ] **T6: Timeline tab** (Step 10). Wave 4. Depends on: T5.
  - Scope: timeline list, add buyer reply, classification Accept or Change, unavailable state; registered through T5's tab registry.
  - Owned files: `src/features/timeline/**` and one registry entry file named by T5, their tests.
  - Acceptance: events in time order with actor; reply classification polls until proposed, shows Accept or Change, and records nothing until the person confirms; unavailable shows "Classification unavailable. Choose it yourself."; paste-only reply.
  - Traces: FR10.7, FR11.1, FR12.3, W10.

- [ ] **T7: Settings** (Step 11). Wave 3. Depends on: T2.
  - Scope: users tab (invite, resend, role, remove with last-Owner message), buyers and contacts tab (edit warning), AI processing tab with consent dialog.
  - Owned files: `src/features/settings/**`, `src/pages/SettingsPage.tsx` (thin, at most 120 lines), their tests.
  - Acceptance: consent confirm disabled until ticked and the request carries `consentNoticeVersion`; turning off needs no notice and says running extractions stop; a 409 last-Owner message; contact edit warns approvals will be withdrawn.
  - Traces: FR1.5, FR3.1, FR5.1, NFR3.10, W11–W13.

- [ ] **T8: Audit log** (Step 12). Wave 3. Depends on: T2.
  - Scope: filters, table (desktop) and cards (phone), cursor paging.
  - Owned files: `src/features/audit/**`, `src/pages/AuditLogPage.tsx` (thin, at most 120 lines), their tests.
  - Acceptance: columns time, actor, action, case, outcome; filters reload; no document content is rendered; empty state.
  - Traces: FR12.3, W14.

- [ ] **T9: Build configuration and gates** (Step 13). Wave 4. Depends on: T1, T3 (Google sources).
  - Scope: Vite manifest and chunking; dev headers `Referrer-Policy` and `X-Content-Type-Options`; preview headers including the amended policy A1 and two `Cache-Control` values through a small middleware; `frontend/scripts/check-bundle-size.mjs` and `check-headers.mjs` (Node standard library only); `frontend/.env.example` with `VITE_GOOGLE_CLIENT_ID` empty; `scripts/verify.sh` size check after stage 15 and new stage `15b`.
  - Owned files: `frontend/vite.config.ts`, `frontend/.env.example`, `frontend/scripts/**`, `scripts/verify.sh`.
  - Acceptance: first-load gzip total for `/login` and `/cases` at most 300 KB with the chunk list printed; the header check asserts the exact policy (script strict, `style-src 'self'`, `style-src-attr 'none'`, `style-src-elem 'self' 'unsafe-inline'`), referrer, nosniff and both cache values; the dev server sends only the two light headers; `verify.sh` stages 1 to 15 keep their order and gates, with `15b` added in the style of `10b`.
  - Extra verification: a real-browser load of the preview build with the policy shows no policy violation in the console when `agent-browser` is available (I4); otherwise stated as not verified.
  - Traces: NFR5.3, NFR5.8, NFR2.10, NFR2.11.
  - Approver: will ESCALATE (build scripts); you decide.

- [ ] **T10: Cross-cutting tests and checklist** (Steps 14–15). Wave 5. Depends on: T3, T4, T5, T6, T7, T8, T9 merged.
  - Scope: keyboard-only tests for sign in, create case, upload, case actions and AI consent; markup-bearing names render as text; a 500 with a stack trace shows only the plain message; console output holds no test values; package list has no analytics package; layout switch at 599, 600, 1023 and 1024 px; `docs/quality/web-app-core-checklist.md`.
  - Owned files: `src/**/*.u12.test.*` cross-cutting set, `docs/quality/web-app-core-checklist.md`. Test and doc files only; no production code.
  - Acceptance: each listed test exists, fails if its rule is broken (reviewer checks by mutation), and passes; the checklist lists every screen with keyboard, focus, label, contrast, 320 px, referrer and `Origin` checks; no test asserts less than before.
  - Traces: NFR11.1, NFR11.2, NFR11.4, NFR11.5, NFR2.12, NFR2.13, NFR3.9, NFR3.11, NFR2.11.

### Waves

| Wave | Tasks | Parallel? |
|---|---|---|
| 0 | I1–I4 (prerequisites), I5–I6 (AI-DLC) | You and AI-DLC |
| 1 | T1 | No |
| 2 | T2 | No |
| 3 | T3, T4, T5, T7, T8 | Yes, five sessions, disjoint files |
| 4 | T6, T9 | Yes, after T5 and T3 |
| 5 | T10 | No |
| 6 | AI-DLC: Step 5 files, unit architecture review, Build and Test, unit gate, squash-merge to `main` | No |

## AI-DLC steps after the factory tasks

- [ ] **A1: Evidence and records.** Copy factory evidence (I6); write `code-summary.md`, `traceability.json` and `source-manifest.json` (every created or changed path, from the merged commits); record each approver decision.
- [ ] **A2: Unit architecture review** by `aidlc-architecture-reviewer-agent` over the integrated result, up to the stage's two iterations; a NOT-READY is repaired through the factory (a new rework job), not by hand.
- [ ] **A3: Gates.** Unit approval, then Build and Test, then the squash-merge to `main`.

## Out of scope

S5 to S8 and their panels (U13), any backend or contract change, deployment and production hosting, real-user monitoring, translations, an automated accessibility engine ([Q2] B), changing the Software Factory beyond I3 and I5, and the open contract items (noted, not built around).

## Sources

- `functional-design/`, `nfr-requirements/`, `nfr-design/`, `infrastructure-design/`, contract C1, `design-system-mapping.md`, `unit-of-work.md`.
- `.claude/skills/factory/SKILL.md` and `.claude/agents/{spec-writer,builder,reviewer-code,reviewer-security,reviewer-ux,reviewer-ui,approver}.md` (inspected 2026-12-08); `factory/backlog.md`; `.github/workflows/ci.yml`; `.claude/CLAUDE.md`; `aidlc/spaces/default/memory/{org,team}.md` (merge practice).
- `aidlc engine testing-posture render` (methodology custom, strategy standard).
- Your change request of 2026-12-08 (Software Factory as the implementation mechanism); answers: functional design [Q1] C, [Q2] A, [Q3] A, [Q4] A; NFR requirements [Q1] A, [Q2] B.

## Testing Contract

```json
{
  "version": 1,
  "methodology": "custom",
  "source": "team",
  "ordering": "Write tests first for the deterministic rules (money, dates, validation, approvals), and write tests right after implementation for every other layer.",
  "scope": "classic",
  "test_strategy": "standard",
  "project_type": "greenfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "- **Methodology**: custom\n- **Ordering**: Write tests first for the deterministic rules (money, dates, validation, approvals), and write tests right after implementation for every other layer.\n- **Methodology evidence**: The user chose the mixed approach (Q3 A). No code exists yet (greenfield). `.claude/CLAUDE.md` requires deterministic financial and date code and tests with every behavior change.\n- Coverage floor before merge: 80% line coverage overall and 100% on the money, date and approval rules (Q4 A).\n- AI evaluation results against the golden set are reported separately and never replace coverage."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "custom",
    "runner_step": "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
      "Custom ordering - Write tests first for the deterministic rules (money, dates, validation, approvals), and write tests right after implementation for every other layer.",
      "Implementation and tests - preserve that exact ordering; do not convert it to layer-local TDD.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:9efa75d31873039470ebb433d8581757ac035c9a8ce08e99b956c4f20d5d9885",
  "contract_sha256": "sha256:76501edeb8fa01f567c6d4cf37505d2c3d4f679829ede95dfa21eae5893f3629"
}
```

# Unit Test Instructions — u12-web-app-core

Scope: the screens and shared frontend code of this Unit. Commands run from the workspace root as written. They need Node 20 and `npm ci` done in `frontend/` (`scripts/verify.sh` stage 11 does this).

## Framework and configuration

Vitest with jsdom, Testing Library and `user-event` (already in `frontend/package.json`), with the existing setup file and the mock server `frontend/src/test/mockApi.ts`. All of this Unit's test files are named `*.u12.test.ts` or `*.u12.test.tsx`, so one name filter selects exactly them. No network, no backend, no AI call.

## Run this Unit's tests

```bash
npm --prefix frontend exec -- vitest run u12
```

The command works before the first test is written (it exits cleanly with no tests found when run with `--passWithNoTests` added; Step 1 of the plan confirms this form on the empty set):

```bash
npm --prefix frontend exec -- vitest run u12 --passWithNoTests
```

Type-check and lint for this Unit's files (part of the same unit check):

```bash
npm --prefix frontend run typecheck
```

```bash
npm --prefix frontend run lint
```

Build and bundle checks (not tests; run at Step 13 and Step 16):

```bash
npm --prefix frontend run build
```

## Expected coverage targets

- The project-wide 80% line coverage floor is measured by Build and Test on the full suite; a Unit-scoped run does not judge it and no threshold is changed here.
- This Unit has no money, date or approval rule, so the 100% module floor has nothing to list from this Unit.
- Frontend coverage tooling is not configured today; Build and Test decides how the 80% is measured for the frontend. If it needs a coverage provider, that is a new dev dependency and goes to the central controller.

## Mocking and stubbing

All server calls go through `mockApi` with handlers keyed by method and path; unknown routes answer 404. Time-dependent code (polling) uses Vitest fake timers. The Google script is stubbed by a test double that is never loaded from the network. Browser storage is the jsdom one, inspected after each flow. Window width is set per test for the layout checks.

## Test data

Synthetic values only (invented names, emails on `example.com`, invented case numbers). No real document, address or token.

## Test list (about 110 tests, standard strategy)

| Area | Tests |
|---|---|
| API client (patch, del, CSRF, 401 hook and its exclusions) | 8 |
| Session (reset, storage, sign-out and switch) | 6 |
| `useResource`, `usePolling`, `useCan` | 18 |
| Theme contrast and shared components | 12 |
| App shell, role navigation, Owner-only page | 8 |
| Account pages and token clean-up, Google button | 12 |
| Cases list, new case | 8 |
| Case actions and dialogs, closed banner | 12 |
| Documents tab, extraction status | 10 |
| Timeline and reply classification | 6 |
| Settings (users, buyers, AI processing and consent) | 10 |
| Audit log | 4 |
| Cross-cutting (keyboard flows, markup, error body, console, packages, layouts) | 8 |

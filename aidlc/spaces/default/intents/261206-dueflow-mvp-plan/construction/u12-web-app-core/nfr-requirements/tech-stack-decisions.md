# Tech Stack Decisions — u12-web-app-core

**Collaborator:** aidlc-architect-agent

Scope: choices for the screens of this Unit on top of the approved frontend stack (React 18, Vite, TypeScript strict, React Router, `openapi-typescript`, `vitest`, Testing Library, ESLint with `jsx-a11y`, Prettier; see U1 `tech-stack-decisions.md`). Only the changes below are new. Every requirement inherits an inception NFR ID.

| ID | Decision | Reason | Alternatives considered |
|----|----------|--------|--------------------------|
| NFR8.4 | Add **MUI** (`@mui/material` with its two styling packages `@emotion/react` and `@emotion/styled`) as the component library, with a theme built from the tokens in `design-system-mapping.md` ([Q1] C, chosen by the person). Added to `frontend/package.json` at Code Generation after the central controller approves this entry. | Accessible dialogs, tabs, menus, tables, form fields and live regions already built and tested; fastest route to the screens listed in `design-system-mapping.md`. | Own components on plain CSS (no dependency; more code to write and test). A headless library such as Radix UI (smaller, still a dependency family). A full-weight alternative such as Chakra or Ant Design (comparable weight, different theming). |
| NFR8.5 | Server data loads through small own hooks over the existing client (`{state, data, error, reload}`); no query-cache library ([Q2] A, functional design). | No new dependency; the screens reload after a write, which is enough for this Unit's lists. | TanStack Query. |
| NFR8.6 | The interface language is English only; text is written in the components (functional design [Q3] A). | Simplest for the MVP. | A string table for later translation. |
| NFR5.8 | Route-level code splitting with the router's lazy loading and Vite's chunking; a build step measures gzip chunk sizes against the budget in NFR5.3 (a small script in `frontend/` that reads the build output; no new dependency). | Meets the 300 KB budget with MUI in the first load only for what the first screens need. | A bundle analyser plugin (new dependency). |
| NFR11.6 | Accessibility is checked with the existing `eslint-plugin-jsx-a11y`, Testing Library role queries, a small contrast check over the theme file, and a written checklist ([Q2] B). No automated accessibility engine is added. | No new dependency; reflects the person's choice. | An automated engine such as axe (recommended, declined). |
| NFR2.14 | Google sign-in uses Google's own sign-in script loaded on demand, not an npm package. The client ID is the build setting `VITE_GOOGLE_CLIENT_ID`; unset hides the button. | No dependency; the token path is the API's. | A wrapper package for the Google script. |

## Dependency need and trade-off for the central controller

| Package | Need | Trade-off | Checks at Code Generation |
|---------|------|-----------|---------------------------|
| `@mui/material`, `@emotion/react`, `@emotion/styled` | The component set in `design-system-mapping.md` with accessibility behaviour built in, chosen by the person. | Large dependency tree; bundle weight against the 300 KB budget (mitigated by importing components by path and splitting by route); theming effort to match the tokens; version upgrades across MUI majors. Licence is MIT. | Pinned in `package-lock.json`; `npm audit` at Build and Test; first-load size against NFR5.3; no `@mui/icons-material` full import (icons imported one by one). If the budget cannot be met, the gap goes to the central controller, not by raising the budget. |

## Controller-owned shared changes requested at Code Generation

- `frontend/package.json` and `frontend/package-lock.json` (the MUI packages above).
- `frontend/vite.config.ts` (chunking) and the new size-budget script wired into the frontend build command.
- `frontend/src/routes/pages.ts` and the new tab registry (add-only entries, shared with U13).
- `scripts/verify.sh`: the size-budget step in the frontend build stage.

## Sources

- U1 `tech-stack-decisions.md`; `design-system-mapping.md`; `functional-design-questions.md` [Q1]–[Q4]; `nfr-requirements-questions.md` [Q1] A, [Q2] B.
- `.claude/CLAUDE.md`: do not add dependencies without explaining the need and trade-off.

## Assumptions & Open Questions

- [assumption] MUI v6 or the current stable major at Code Generation; the version is fixed then and pinned.
- [assumption] The build-size script is written by this Unit and is small enough to need no dependency.
- Open: the controller's approval of the MUI entry is recorded when the Code Generation plan is approved.

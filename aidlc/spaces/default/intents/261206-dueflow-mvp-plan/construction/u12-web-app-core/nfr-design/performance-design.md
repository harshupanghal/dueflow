# Performance Design — u12-web-app-core

**Collaborator:** aidlc-architect-agent

Patterns that meet the performance requirements of this Unit (NFR5.2 to NFR5.7). No questions were needed: the requirements and the person's earlier answers fix the choices. Server-side caching, pooling and scaling do not apply to a browser unit.

## Load budget and code splitting (NFR5.3)

- **Entry chunk** holds the shell, the router, the session context, the sign-in and sign-up pages, the cases list, and the MUI parts they use. Everything else is loaded on demand with the router's lazy loading: Documents tab, Timeline tab, Settings (three tabs), Audit log, new-case page, case actions dialogs.
- **What the 300 KB covers (clarified):** the sum of the gzip sizes of every chunk the browser downloads for the first load of the sign-in page and of the cases list, including any shared vendor chunk (React, router, MUI core, emotion). Splitting a vendor chunk off does not reduce the number; the check adds it back. The check is run for two entry routes (`/login`, `/cases`) and reports each separately and the larger one is compared with the budget.
- **How it is measured:** a small script in `frontend/` reads the Vite build manifest, follows the entry's static imports (not dynamic imports) for each of the two routes, gzips each file, sums, and exits non-zero above 300 KB. It prints the chunk list so a miss shows what is heavy.
- **Keeping MUI small:** components are imported by path (`@mui/material/Button`), not from the package root; icons are imported one by one; no full-theme or lab packages; fonts are the system stack (`design-system-mapping.md`), so no web font is downloaded.
- **If the budget cannot be met:** the gap goes to the central controller. The budget is never raised to pass.

## Loading and refresh pattern (NFR5.4, NFR5.6)

- One hook per resource returns `{state, data, error, reload}`; `state` is idle, loading, ready, empty or error. The skeleton shows from the first render while loading, so the loading state is present at first paint of the screen.
- List screens request one page and keep the cursor; Load more appends the next page. A filter or search change resets the list and requests page one. Requests from an older query are ignored when a newer one has been made (the hook keeps a request counter), so a slow response never overwrites a newer list.
- After a successful write the screen calls `reload` for the data it owns; it does not guess the new server state.

## Polling (NFR5.5)

- A single polling helper takes a fetch function, an interval (2 seconds) and a stop test. It schedules the next poll only after the previous one has finished, so polls never overlap. It stops when the stop test returns true (final status), when the component unmounts, or when the route changes. "Leaving the tab" means leaving the page's route, not the browser tab; the browser tab hidden state also pauses polling and resumes it when visible.
- Backoff: after a failed poll, the next poll waits 4 seconds, then 8, capped at 10; a successful poll resets to 2 seconds. Three failures in a row stop polling and show the error with Retry.

## Upload (NFR5.7)

- One multipart request for all selected files. The upload control shows a busy state; the rest of the page stays enabled. Progress is the per-file result after the response; byte-level progress is not shown. The 10 MB, 10 files hint is text only; the backend decides.

## What the tests prove and what they do not

- Fake timers prove polling intervals, non-overlap and stopping. A delayed mock proves the loading state is present before the data arrives. They do not prove the 100 ms or the 2-second figures; those are measured on the finished app and reported at Build and Test.

## Requirement mapping

| Requirement | Design element |
|---|---|
| NFR5.2 (API-side 2 s target, owned by U1) | Page shows loading state at first paint and the data when the API answers; the interface adds no extra request round trips before showing data |
| NFR5.3 | Code splitting, chunk budget script, MUI import rules |
| NFR5.4 | Resource hook states, skeleton at first paint |
| NFR5.5 | Single polling helper with non-overlap, stop rules, backoff |
| NFR5.6 | Cursor paging with stale-response guard |
| NFR5.7 | Single multipart upload, non-blocking busy state |

## Sources

- `nfr-requirements/performance-requirements.md`, `tech-stack-decisions.md`; `functional-design/functional-spec.md` W6, W8, W10; contract C1 (`cursor`, jobs).

## Assumptions & Open Questions

- [assumption] The Vite build manifest is enabled for the size script.
- [assumption] Hidden-tab pausing uses the browser's visibility state.
- Open: whether first-load size is also measured at the two other entry routes (`/signup`, `/verify`) is left to Code Generation; they are small and share the entry chunk.

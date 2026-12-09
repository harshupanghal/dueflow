# Logical Components — u12-web-app-core

**Collaborator:** aidlc-architect-agent

The component-level view of where the performance and security patterns sit in the browser application. These are code modules inside the single frontend application, not services; the application is one static bundle served by one host (Infrastructure Design decides the host).

## Inventory

| Module | Responsibility | Patterns applied | Failure domain |
|---|---|---|---|
| `api/client` (existing) | One place for requests, the CSRF header and error shape | CSRF header, error mapping | A failed call only; no state kept |
| `api/session` (existing, extended) | `Me` context, `resetAll`, 401 handler | Memory-only state, tenant reset | Whole app (sign-out); designed to fail closed |
| `api/useResource` (new) | Resource hook `{state, data, error, reload}`, stale-response guard, cursor paging | Loading states, paging | One screen region |
| `api/usePolling` (new) | Polling helper with non-overlap, stop rules, backoff | Polling | One job status |
| `api/useCan` (new) | Enablement from `allowedActions` | No role-based enable | One control |
| `components/ErrorMessage` | The only way an API error is shown | Safe error text | One region |
| `components/StatusChip`, `ConfirmDialog`, `Tabs`, `LiveRegion` | Fixed accessibility behaviour wrappers over MUI | Keyboard, focus, announcement | Per component |
| `theme/` | MUI theme from the tokens, contrast pairs | Contrast test | Visual only |
| `routes/` (existing) | Route registry; lazy entries; Owner route guard | Code splitting, role guard | One route |
| `auth/GoogleButton` | On-demand Google script and token pass-through | Third-party isolation | The sign-in pages only |
| `tools/check-bundle-size` (build script) | First-load size against the 300 KB budget | Budget gate | Build only |

## Blast radius

- A crash in a screen is caught by one error boundary per route, which shows a plain "Something went wrong" with a link to Cases; the shell and navigation stay up.
- A failed poll or list never affects other regions. A 401 resets the whole app by design.
- The build-size script and the contrast test fail the build, not the running application.

## Shared resources

- `routes/pages.ts` and the case-page tab registry are shared with U13 (add-only entries); `api/*` hooks and the shared components are used by U13 and are owned by this Unit after merge.
- The theme and the shell are shared with U13.

## Mapping to Infrastructure Design

| Need | Where it goes |
|---|---|
| Static hosting of the build, security headers (content-security-policy, referrer policy), cache headers for hashed chunks | Infrastructure Design |
| `VITE_GOOGLE_CLIENT_ID` build setting | Infrastructure Design and CI settings |

## Sources

- `performance-design.md`, `security-design.md`; `functional-design/frontend-components.md`; existing `frontend/src`.

## Assumptions & Open Questions

- [assumption] One error boundary per route is enough for the MVP.
- Open: where the shared hooks live in the folder tree is fixed in Code Generation.

## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-08
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u12-web-app-core/nfr-design/security-design.md > Session and token handling (401 handler) and logical-components.md > api/client row | The design says a 401 anywhere clears state and shows "Your session has ended." The existing `frontend/src/api/client.ts` has no 401 hook, and the logical-components table lists `api/client` as "existing" with "no state kept". As written, a wrong-password 401 from `POST /v1/auth/login` and the first-load 401 from `GET /v1/me` (signed out, normal) would both fire the handler. That shows a false "session ended" message on the sign-in page, or loops. The design also says the client adds the CSRF header for POST, PUT, PATCH and DELETE, but `api` has only get, post, put and upload, with no patch or delete. | State that the client gains a registered 401 callback (a change to `api/client`, not "existing"). Exclude the sign-in, sign-up, Google and `GET /me` bootstrap calls from the "session ended" path, or fire it only when a session was active. Add the missing patch and delete helpers, or say none are used. Add a test for each case. | New |
| R-02 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u12-web-app-core/nfr-design/traceability.json | `upstream_ids` omits NFR2.14, NFR5.8 and NFR11.6, which the requirements define and the design uses (Google section heading, code splitting and size script, accessibility checks). NFR2.1, NFR2.7 and NFR5.2 are marked "OK" with a design file as target, although the design only says the backend owns them. Targets are file names, which is correct. | Add NFR2.14, NFR5.8 and NFR11.6 with their targets. Mark NFR2.1, NFR2.7 and NFR5.2 as backend-owned, or add a note that "OK" means "interface does not weaken it". | New |
| R-03 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u12-web-app-core/nfr-design/security-design.md > Requirement mapping | The opening says each control names its test, but the mapping table has no test column. Tests are missing for the storage check (NFR2.8), the sign-out then other-user check (NFR1.2), the markup-name and long-name render (NFR2.12, NFR2.13), the captured-console check (NFR3.9), the 500 with a stack trace (NFR3.11), the consent request body (NFR3.10), and the no-script-when-unset check (NFR2.11). | Add a test column to the mapping tables in both design files. Each NFR ID in the requirements needs one named test or a named manual check. | New |
| R-04 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u12-web-app-core/nfr-design/security-design.md > Google sign-in and CSP | The policy ask covers only Google's script host. Google's sign-in script also needs `frame-src`, `connect-src` and `style-src` allowances for Google's host. The design may therefore be approved with a policy that breaks the button. The `eslint-plugin-react` dev dependency is recorded only as an assumption here. It is not in the dependency trade-off table of `tech-stack-decisions.md`, which `.claude/CLAUDE.md` requires. | List the full directive set the Google flow needs in the controller request. Add `eslint-plugin-react` with its need and trade-off to the controller-owned changes list, with `package.json`. | New |
| R-05 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u12-web-app-core/nfr-design/performance-design.md > Polling | NFR5.5 says a 2-second poll. The design adds backoff of 4, 8 and 10 seconds and stops after three failures. This is reasonable but differs from the requirement, and the fake-timer tests are not listed for it. A mock-only check of the 300 KB script also cannot confirm that the manifest import walk includes preloaded CSS-free vendor chunks. | Say the backoff is a deliberate extension of NFR5.5, and add fake-timer tests for it. Run the size script once against a real build and record the result at Code Generation. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| No validation tool declared for this stage | Not run | Review by reading and by cross-checking the design against `frontend/src/api/client.ts`, `session.tsx`, `package.json`, `eslint.config.js` and contract C1. |
| C1 cross-check (cookie, CSRF, Origin) | Consistent | The design matches C1 on HttpOnly cookie, header on state changes, `Me.csrfToken` from sign-in and `GET /me`, and Origin on unauthenticated routes (the browser sets it). |
| Prior review notes (size-check scope, CSP vs emotion, lint dependency, jsdom limits) | Addressed | Size check now sums static-import gzip sizes for two routes and takes the larger. The CSP trade-off is stated and flagged to the controller. The lint plugin is named. jsdom limits are listed (referrer, Origin, layout). |

### Summary

The design gives each requirement a concrete element, is honest about jsdom limits, and flags the MUI style-policy decision. One Major gap remains: the global 401 handler needs a client change and would misfire on sign-in and the first `GET /me`. The other items are Minor (traceability ids, a test column, the full Google policy and plugin dependency).

# Security Requirements — u12-web-app-core

**Collaborator:** aidlc-architect-agent

Scope: the browser screens S1–S4a and S9–S11, including accessibility (NFR11). The backend enforces every security rule; the interface only avoids weakening them and avoids leaking data. Every requirement inherits an inception NFR ID and adds a sub-number.

## Sessions, tokens and the browser

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR2.8 | The interface never reads, stores or logs the session cookie, a password, a CSRF token beyond the header it sends, or an identity token. The session cookie is `HttpOnly` and is not touched by page code. Passwords stay in the form field only; the CSRF token is held in memory. | Test: after sign-in, local storage, session storage and non-cookie browser storage hold no password, token or identity token; a search of source finds no write of these values. |
| NFR2.9 | Every POST, PUT, PATCH and DELETE sends `X-CSRF-Token` (existing client behaviour); unauthenticated routes send the browser's `Origin` unchanged. A 401 on any call clears the signed-in state and shows the sign-in page. | Test with the mock server: missing header is refused by the mock; a 401 clears session context and routes to sign-in. |
| NFR2.10 | The invite, verification and password-reset tokens read from the page address are removed from the address at once (history replace), held in memory only until used, and the page asks the browser to send no referrer. | Test: after load, the address has no token and the token is not in any storage; the referrer policy is set on those pages. |
| NFR2.11 | Google sign-in loads Google's script only on the sign-in and sign-up pages, only when `VITE_GOOGLE_CLIENT_ID` is set, and sends the identity token once to the API. The content-security-policy allowance for Google's script is recorded and approved by the central controller. | Test: no script is added when the setting is empty or on other pages; the token is not stored. The policy line is checked in Infrastructure Design. |
| NFR2.12 | The interface renders all server text (names, file names, reply text, audit fields) as text, never as HTML; it uses no `dangerouslySetInnerHTML` and no `eval`-style code. | Lint rule fails on `dangerouslySetInnerHTML`; a test renders a name containing markup and finds it shown as text. |
| NFR2.13 | A file name or text typed by a person is shown truncated with the full value available as text and as the accessible name; the interface does not follow links found in server text. | Component test with a long and a markup-bearing name. |

## Owner-only screens and tenant isolation

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR1.1 | Role display is not authority. Navigation hides Owner-only entries from an Accounts executive; a direct address shows "Owner only"; case actions are enabled only when named in `Case.allowedActions`. The interface relies on the backend's refusal (403 or 404) for every call and shows that result. | Tests: executive sees no Owner entries and an "Owner only" page at the address; an entry absent from `allowedActions` is not enabled even for the Owner role; a 403 and a 404 from the mock render the matching messages with no data from another workspace. |
| NFR1.2 | The interface never combines data across workspaces: on sign-out or when `Me` changes, every cached list and form value is cleared. | Test: sign out, sign in as another mock user; no earlier data appears. |

## Privacy

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR3.9 | The interface writes no document contents, GSTIN, bank details, email addresses or reply text to the console, to analytics, or to any error report. No analytics or third-party tracking script is added. | Test: console output is captured during the flow tests and contains none of the test values; a lint rule bans console logging of data objects; the dependency list holds no analytics package. |
| NFR3.10 | The AI processing consent dialog states that document text is sent to a hosted AI provider, requires the box to be ticked, and sends the notice version with the request. Turning processing off needs no notice and states that running extractions stop. | Test: confirm stays disabled until ticked; the request body carries `consentNoticeVersion`; the off path shows the stop message. |
| NFR3.11 | Error messages shown come from the API's error body or fixed interface text; stack traces and raw response bodies are never shown. | Test: a mock 500 with a stack trace in the body shows only the plain message and Retry. |

## Accessibility and usability (NFR11)

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR11.1 | Every form control has a visible label and errors are linked to their fields; all actions in S1–S4a and S9–S11 are reachable and operable with Tab, Enter, Space and Escape. Core flows operable by keyboard alone: sign in, create case, upload, case actions, AI consent. | `eslint-plugin-jsx-a11y` passes with no disabled rules; one component test per core flow drives it with the keyboard only ([Q2] B). |
| NFR11.2 | Dialogs trap focus, close on Escape and return focus to the control that opened them; tabs support arrow keys; status changes and toasts are announced in a live region; chips show text and icon, never colour alone. | Component tests for each dialog, the tabs and the live region; test that every chip has a text label. |
| NFR11.3 | Text contrast is at least 4.5:1, large text and interface parts at least 3:1 (WCAG 2.1 AA), in the MUI theme built from the tokens. | A unit test computes the contrast ratio of each theme text and background colour pair from the theme file and fails below those values. Contrast on the rendered app is checked by hand ([Q2] B). |
| NFR11.4 | Responsive behaviour holds at 600 and 1024 px: tables become cards under 600; tab bars scroll; the case actions open as a bottom sheet on phone; no horizontal scrolling of the page at 320 px width. | Component tests at the three widths for the layout switch; manual check recorded in the checklist for the 320 px case. |
| NFR11.5 | A written keyboard and screen-text checklist covers every screen in this Unit; the person signs it off on the finished screens. | The checklist file exists at the path set in Code Generation and lists every screen; sign-off is recorded at the Unit's approval. No automated accessibility engine is added ([Q2] B). |

## Sources

- `requirements.md` NFR1, NFR2, NFR3, NFR11; contract C1 (CSRF, cookie, error responses); `functional-spec.md` global behaviour, W2, W4, W9, W13.
- U1 `security-requirements.md` (NFR2.1–NFR2.7 on the backend side).
- `nfr-requirements-questions.md` [Q1] A, [Q2] B; `functional-design-questions.md` [Q1] C, [Q4] A.

## Assumptions & Open Questions

- [Q2] The person chose lint, component tests and a checklist over an automated accessibility engine. The residual risk is that some contrast and focus problems are found only by the manual check.
- [assumption] The checklist file is `docs/quality/web-app-core-checklist.md` or similar; the path is fixed in Code Generation.
- [assumption] `Case.allowedActions` carries the names listed in `functional-spec.md`; the controller confirms (open item there).
- Open: the Google content-security-policy allowance is decided in Infrastructure Design.

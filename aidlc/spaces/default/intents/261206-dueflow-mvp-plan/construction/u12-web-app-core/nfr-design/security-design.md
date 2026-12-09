# Security Design — u12-web-app-core

**Collaborator:** aidlc-architect-agent

Design for the security, privacy and accessibility requirements of this Unit. The backend enforces every rule; the interface avoids weakening it. Each control below says what is tested and what jsdom cannot observe.

## Threats considered

| Threat | Control |
|---|---|
| Script injection through names, file names, reply text, audit fields | Text-only rendering; lint ban on raw HTML insertion; strict script policy |
| Token or password leak through storage, logs, URL or referrer | Memory-only tokens, address clean-up, no-referrer, no logging of data |
| Another workspace's data shown after a user switch | Clear all cached state on sign-out and when `Me` changes |
| Owner-only action shown as available to an executive | Enablement only from `allowedActions`; navigation hides Owner entries; backend refusal rendered |
| Cross-site request | `X-CSRF-Token` on every state-changing call (existing client) |
| Third-party script risk (Google) | Loaded only on two pages, only when configured, allowed by policy |

## Session and token handling (NFR2.8, NFR2.9, NFR2.10)

- The session cookie is `HttpOnly`; page code never touches it. The signed-in state is the `Me` object held in a context in memory. A page reload calls `GET /me`.
- The CSRF token comes from the API as the existing client already handles it and is held in memory only; every POST, PUT, PATCH and DELETE adds the header in one place (the client), so no screen can forget it.
- A 401 anywhere calls one handler: clear the context, clear every resource hook's data, route to sign-in with the message "Your session has ended."
- Invite, verification and reset tokens: on page load the page reads the token from the address, immediately replaces the address with the token-free path (history replace), and keeps the token in component memory until it is used. These pages set `<meta name="referrer" content="no-referrer">`, and the Vite dev server and the production host send `Referrer-Policy: no-referrer` for them (Infrastructure Design).
- What jsdom cannot show: the browser's `Origin` header and the referrer policy. Those two are checked by reading the page's meta tag in a test and by one manual check in the checklist.

## Google sign-in (NFR2.11, NFR2.14)

- `GoogleButton` loads Google's script when mounted on the sign-in or sign-up page and the build setting `VITE_GOOGLE_CLIENT_ID` is non-empty, and removes it on unmount. The callback receives the identity token, passes it to the API call once and drops it. Failure shows the fixed message in the functional spec.
- Content-security-policy line for the script is requested from the central controller in Infrastructure Design; the interface works with no Google button when the setting is empty.

## Content-security-policy and MUI styles (new decision)

MUI uses emotion, which adds style rules to the page at runtime.

- **Scripts:** `script-src 'self'` plus Google's script host only for the two pages; no inline scripts, no `eval`. Vite production builds need neither.
- **Styles:** two options. (a) `style-src 'self' 'unsafe-inline'`: simple with a static host; inline styles cannot run script, so the risk is limited to style-based tricks. (b) `style-src 'self' 'nonce-<value>'` with the nonce given to emotion's cache: stricter, but needs the host to create a fresh nonce for each page response, which a static file host does not do. **Decision for the design: (a) for the MVP**, with the policy stated in Infrastructure Design, and (b) listed as a hardening step if the host can set a nonce. Cost: a weaker style policy. This is flagged for the central controller because it is a security boundary.
- A test reads the shipped `index.html` and fails if it contains an inline script or an `eval`-style tag.

## Output safety (NFR2.12, NFR2.13, NFR3.11)

- All server text goes through React's text rendering. A lint rule (`react/no-danger`, from `eslint-plugin-react`, added as a dev dependency to be approved with this Unit's dependencies) bans `dangerouslySetInnerHTML`.
- One `ErrorMessage` component is the only place that shows an API error: it shows the body's `message` field if it is a short string, otherwise a fixed text by status code. It never prints the body or a stack.
- Long names use CSS truncation with the full text in the element's accessible name and a tooltip; links in server text are not turned into anchors.

## Role display and tenant isolation (NFR1.1, NFR1.2)

- `useCan(action)` returns true only when `Case.allowedActions` includes the action. There is no role-based enable. The role is read in two places only: the navigation filter (hide Owner entries) and the "Owner only" label on disabled case-action entries.
- A route guard for Owner pages checks `Me.role`; for an executive it renders the "Owner only" page and makes no API call. The backend refusal (403) still renders if the call is made by another path.
- On sign-out, 401, or a change in the `Me` user or workspace id, a single `resetAll()` clears the context and every resource hook (hooks subscribe to the session id and drop their data when it changes).
- Honest limit: a mock 403 or 404 proves the screens render the refusal and show no data; tenant isolation itself is proved in the backend tests.

## Privacy (NFR3.9, NFR3.10)

- No logging of data: a lint rule bans `console.*` calls in `src/` except in a single `debugLog` helper that is a no-op in production builds and takes no data objects (only fixed strings). No analytics or tracking package is added; a test reads `package.json` and fails on a list of known analytics packages (a working list the controller may extend).
- Consent dialog (AiProcessingTab): confirm disabled until the box is ticked; request carries `consentNoticeVersion` taken from the notice text constant the dialog displays, so the version sent is the version shown.

## Accessibility design (NFR11.1 to NFR11.5)

- MUI's dialog, tabs, menu and table are used with their keyboard support. Wrapper components fix the rules in one place: `ConfirmDialog` returns focus to the opener, `Tabs` use arrow keys, a live region at the shell (`role="status"`, polite) carries toasts and status text, assertive for errors.
- Chips always render icon plus text from one `StatusChip` component, so no screen can use colour alone.
- Contrast is fixed in the theme file; a unit test computes contrast for each text and background pair and for interface parts, and fails below 4.5:1 and 3:1.
- Layout: a `useBreakpoint` helper reads the two breakpoints (600, 1024) from the theme; tests set the window width and check which layout renders. What the layout looks like at 320, 600 and 1024 px, including no horizontal page scroll, is checked in the written checklist, because jsdom has no layout.
- Core flows named in NFR11.1 are the flows of this Unit's screens. The inception NFR11 also names review values and approve; those belong to U13 and are covered by its own tests.
- The written checklist lists every screen with keyboard, focus, label, contrast and 320 px checks, and the referrer and `Origin` checks that jsdom cannot see. The person signs it off.

## Requirement mapping

| Requirement | Design element |
|---|---|
| NFR1.1, NFR1.2 | `useCan`, route guard, navigation filter, `resetAll` |
| NFR2.1, NFR2.7 (backend rules for passwords, CSRF and audit; U1 and U2 own them) | Interface sends no password anywhere but the sign-in call and keeps none; CSRF header in the client |
| NFR2.8, NFR2.9 | Memory-only state, single client header, 401 handler |
| NFR2.10 | Address clean-up and no-referrer |
| NFR2.11 | `GoogleButton`, policy line to the controller |
| NFR2.12, NFR2.13 | Text rendering, `react/no-danger`, truncation |
| NFR3.9 | Lint ban on console data, no analytics package check |
| NFR3.10 | Consent dialog |
| NFR3.11 | `ErrorMessage` component |
| NFR11.1 to NFR11.5 | MUI wrappers, live region, `StatusChip`, theme contrast test, breakpoint helper, checklist |

## Sources

- `nfr-requirements/security-requirements.md`, `tech-stack-decisions.md`; `functional-design/functional-spec.md` global behaviour, W2, W4, W9, W13; contract C1 (cookie, CSRF, errors).
- NFR Requirements review notes (CSP and MUI styles, lint rule dependency, jsdom limits).

## Assumptions & Open Questions

- [assumption] `eslint-plugin-react` is added as a dev-only dependency for the `react/no-danger` rule; it is requested with the MUI entry in Code Generation.
- [assumption] The production host can send `Referrer-Policy` and the content-security-policy headers; Infrastructure Design confirms.
- Open, for the central controller: the style policy decision above, and the Google script allowance.

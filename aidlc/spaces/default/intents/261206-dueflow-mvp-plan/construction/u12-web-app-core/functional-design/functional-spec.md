# Functional Specification — u12-web-app-core

**Collaborator:** aidlc-architect-agent

Unit kind: ui. This file is self-contained: it specifies the workflows and screen state transitions of screens S1–S4a and S9–S11. It has no entities or rules of its own, because the interface shows state and evidence and never decides (project rule; interaction-spec principle 1). Every rule, permission and state change comes from the backend through contract C1. Components, props and API calls per screen are in `frontend-components.md`.

Stories: none were produced in this plan; the Unit is traced by requirement IDs (FR2.2, FR3.1, FR5.1, FR12.3, FR15.1) in `traceability.json`.

## Scope

| Screen | Name | Requirements |
|---|---|---|
| S1 | Sign in and sign up (with verify, password reset, invite accept) | FR1.1–FR1.3, FR15.1 |
| S2 | Cases list | FR4.1, FR11.1, FR15.1 |
| S3 | New case | FR4.1, FR2.2 |
| S4 | Documents tab | FR4.2–FR4.6, FR2.2 |
| S4a | Case actions menu and dialogs | FR2.3, FR11.2, FR13, FR15.1 |
| S9 | Timeline tab, add buyer reply | FR11.1, FR10.7, FR12.3 |
| S10 | Settings: Users, Buyers and contacts, AI processing | FR1.5, FR3.1, FR5.1 |
| S11 | Audit log | FR12.3 |

Out of scope: S5, S5a, S6, S7, S8 (Unit U13); the backend behaviour behind every call (U1–U11); a minimal S1, S4 and S5 already exist from U1 and are replaced in place, not duplicated.

## Global behaviour (all screens)

1. **Loading.** Each data region shows skeleton rows until the first response; a write shows a busy state on its own button only.
2. **Empty.** A first-use prompt with the one action that fills it.
3. **Error.** A plain message from the response's error body (never a stack trace), with a Retry action; 401 returns to sign in; 403 shows "You do not have permission"; 404 shows "Not found"; 429 shows when to retry.
4. **Offline.** A banner appears; every write control is disabled; read data already on screen stays. No queued actions.
5. **Session expired.** A 401 on any call shows "Your session has ended. Sign in again." Unsaved edits on that page are lost; the page warns of this before leaving.
6. **Stale write.** A 409 conflict (stale `caseVersion` or `contentVersion`) shows "This changed while you were working. Reload to see the latest." and reloads on request; the interface never retries a write by itself.
7. **Money and dates.** Shown exactly as the decimal strings and ISO dates the API returns, with currency; the interface performs no arithmetic on money.
8. **Roles.** The role comes from `GET /me`. Owner-only navigation entries are hidden from an Accounts executive; opening an Owner-only address directly shows a plain "Owner only" page with a link to Cases (Q4 A). Controls shown disabled with the reason "Owner only" are limited to the case actions menu. The backend still refuses every call.
9. **Language.** English only; text is written in the components (Q3 A).

## Workflows

### W1 Sign up and verify (S1)
1. Person opens Create a workspace; enters email and password (or Continue with Google).
2. `POST /auth/signup` → 202: screen shows "Check your email to verify your address".
3. Person opens the emailed link → verify page calls `POST /auth/verify-email` with the token → 204 → "Verified. Sign in."
4. Errors: 422 shows field messages; 429 shows when to retry; an invalid or used token shows "This link is not valid or has expired" and a link to request a new one.

### W2 Sign in (S1)
1. Person enters email and password or chooses Continue with Google. The Google button uses Google's sign-in script, loaded only on the sign-in and sign-up pages, with the client ID from the build setting `VITE_GOOGLE_CLIENT_ID`; when that setting is empty the button is not shown. The script returns an identity token, which the interface sends once to `POST /auth/google` and never stores. Linking to an existing user with the same verified address is the backend's; the interface shows the result. A dismissed or failed Google step shows "Google sign-in did not complete. Try again or use your email."; a 401 from the call shows the sign-in error.
2. `POST /auth/login` → 200 `Me` → Cases.
3. 401: one message for wrong credentials and unknown email alike. 403 unverified: "Verify your email first" with a resend link. 429 or lockout: states when to retry. The password field has a show control.

### W3 Reset password (S1)
Forgot password → email form → `POST /auth/password-reset` → always "If that address has an account, a link was sent". Emailed link → new-password form → `POST /auth/password-reset/confirm` → 204 → "Password changed. Sign in."; 422 shows the field reason.

### W4 Accept an invite (S1)
Invitee follows the emailed link carrying a token; if not signed in, signs in or up first (the token is read from the page address on load and removed from the address at once with a history replace; it is kept in memory only until the person has signed in, never in storage, and the page asks the browser to send no referrer); then `POST /invites/accept` → 200 → Cases. 422 shows "This invitation is not valid or has expired. Ask the Owner to resend it."

### W5 Sign out
Account menu → `POST /auth/logout` → 204 → sign-in page; cached data on screen is cleared.

### W6 List and find cases (S2)
1. `GET /cases` with `state`, `buyerId`, `q` and `cursor`; filters and search change the query and the list loads again.
2. Table on desktop and tablet, cards on phone; each row: case, buyer, PO, state, updated. A row opens the case page.
3. "Load more" follows the response cursor. A filter that returns nothing shows "No matches"; no cases at all shows "No cases yet. Create your first case."
4. State labels come from the API's state value mapped to a display label; the interface holds the label map but no transitions.

### W7 Create a case (S3)
1. Fields: Buyer (pick from `GET /buyers` or create one inline by name), PO reference, Invoice number (optional). Create, Cancel.
2. `POST /cases` → 201 → case page, Documents tab. 422 shows field messages (for example missing buyer).

### W8 Upload and manage documents (S4)
1. Drop zone or Choose (phone also offers camera upload). Hint: PDF PNG JPG CSV TXT, 10 MB, 10 files. The hints are text; the checks are the backend's.
2. Selected files go in one multipart `POST /cases/{id}/documents` with the chosen document type; result is per file (207): accepted files appear as rows; refused files show their reason (too large, unsupported, empty, corrupted, password-protected, duplicate) and stay out; accepted files are kept.
3. Each row: name, type selector (`PATCH /documents/{id}`), status, and Remove. Remove asks for confirmation.
4. Paste buyer email text is added as a buyer-email document.
5. 409 transition refused (case is in Awaiting approval, Accepted or Closed): upload controls are disabled with the backend's reason.
6. **Extraction (AI processing on).** Extraction is one job per case in C1, not one per file. The Documents tab shows an Extract button, enabled when `GET /workspace/ai-processing` says on and the case has documents; it is also started once automatically after an upload finishes when AI is on. It calls `POST /cases/{id}/extractions` (202 returns the job, whose `jobId` the page keeps in memory); 409 shows "AI processing is off". The page polls `GET /jobs/{jobId}` every 2 seconds and stops when the status is final or the person leaves the tab. Job status shows as: queued "Waiting", running "Extracting", succeeded "Ready", failed "Needs attention" with the `failureReason` text, cancelled "Stopped". The job's `progress` map is shown beside the matching document row as the text the API gives, never interpreted. With AI off, the button is absent and Review values opens empty rows (U13).

### W9 Case actions (S4a)
1. The case header Actions menu has a fixed set of entries: Request acceptance, Mark accepted, Close case, Reopen case, Delete case, Resolve unknown send (two choices: delivered, not sent). An entry is enabled only when its action name is in `Case.allowedActions` (`request-acceptance`, `accept`, `close`, `reopen`, `delete`, `resolve-send-delivered`, `resolve-send-not-sent`); the interface holds no table of which state allows which action.
2. Owner: an entry not in `allowedActions` is not shown. Accounts executive: Owner-only entries not in `allowedActions` are shown disabled with "Owner only"; the role is used only for that label, never to enable an entry. Request acceptance follows `allowedActions` like the rest.
3. Mark accepted, Close and Delete open a confirmation dialog naming the case and the effect. Close states that files and data will be deleted automatically 90 days after closing; the date itself is not computed by the interface and appears in the closed banner once the API returns `deleteOn` (see Open). Delete states that files and data are removed and a deletion record (who, when, reason) is kept, and asks for the case number to be typed and an optional reason; the Delete button stays disabled until the typed number matches. Reopen asks for confirmation and removes the closed banner.
4. Each action calls `POST /cases/{id}/actions/{action}` with `caseVersion` set to the case's current `Case.version` (Delete: `DELETE /cases/{id}` with `confirmCaseNumber`) and shows the returned case. A 409 `transition_refused` shows the backend's reason; any other 409 shows the stale-write message. Delete 202 shows "Deleting…" until the case answers 404, then returns to Cases.
4a. Resolve unknown send: when `sendMarker` is `unknown` the case header shows "Send outcome unknown" and the Owner's two entries open a dialog stating what each records ("The email was delivered" or "The email was not sent; a new approval is needed"), then call the matching action.
5. A closed case shows the banner "Closed on {date}. Files and data will be deleted automatically on {date}." with Reopen for the Owner.
6. Every action is audited by the backend; the interface shows a success message in a live region.

### W10 Timeline and buyer reply (S9)
1. `GET /cases/{id}/timeline` lists events (uploaded, confirmed, check run, approval, sent, reply added, state change) with actor and time, in time order; empty shows "No events yet".
2. Add buyer reply opens a paste box → `POST /cases/{id}/replies` → 201. With AI on, the interface polls `GET /cases/{id}/replies/{replyId}` until the classification is proposed, then shows it with Accept or Change; the person's choice is sent with `PUT /replies/{id}/classification`. With AI off, or when the status is `unavailable` (the job failed), the screen says "Classification unavailable. Choose it yourself." and the person picks by hand. The MVP accepts pasted reply text only; a reply received as a file is added on the Documents tab as a buyer-email document. Nothing is recorded as classified until the person confirms.
3. When the reply changes values, the API marks checks stale; the case page shows the stale banner owned by U13.

### W11 Settings: users (S10, Owner)
1. `GET /users` lists users and pending invites: Pending or Expired with Resend.
2. Invite: email and role → `POST /invites` → 201; 422 shows field messages. Resend: `POST /invites/{id}/resend` → 204.
3. Change role: `PATCH /users/{id}`; Remove: dialog then `DELETE /users/{id}`. 409 (last Owner) shows "At least one Owner must remain".

### W12 Settings: buyers and contacts (S10)
1. `GET /buyers` lists buyers with their contacts. Add buyer: `POST /buyers`. Add contact: name and email → `POST /buyers/{id}/contacts`. Edit contact: `PATCH /contacts/{id}`.
2. Editing a contact shows beforehand that approvals naming it will be withdrawn. Changes are flagged on approvals by U13 and audited by the backend.

### W13 Settings: AI processing (S10, Owner)
1. `GET /workspace/ai-processing` shows state (off by default) and the consent record (user, notice version, time).
2. Turning on opens the consent notice (document text is sent to a hosted AI provider) with a checkbox; confirm is disabled until ticked; `PUT /workspace/ai-processing` with `enabled: true` and `consentNoticeVersion`. Turning off needs no notice and says that running extractions stop. 403 and 422 show their messages.

### W14 Audit log (S11, Owner)
`GET /audit-log` with `actorId`, `caseId`, `action`, `cursor`: table of time, actor, action, case, outcome; cards on phone. Contains no document contents; export is not offered. Empty shows "No matching entries".

## Screen state machines

| Screen | States | Transitions |
|---|---|---|
| Any data region | idle → loading → ready or empty or error | request sent → success with items → ready; success with none → empty; failure → error; Retry → loading |
| Write control | enabled → busy → done or failed | click → busy; success → done (data reloads); failure → failed with message, control enabled again |
| Upload row | selected → uploading → accepted or refused | per-file result of the 207 response |
| Extraction job (per file) | queued → running → ready or needs attention | polled status; polling ends on a final status |
| Delete dialog | closed → open (button disabled) → open (button enabled) → submitted | typed number equals case number enables the button; Escape or Cancel closes |
| Consent dialog | closed → open (confirm disabled) → open (confirm enabled) → submitted | box ticked enables confirm |
| Session | signed out → signed in → expired | login success; 401 on any call |

## Responsive and keyboard behaviour

- Breakpoints 600 and 1024 px. Desktop (1024+): table layouts, side navigation. Tablet (600–1023): tables stay, source panes (U13) collapsible. Phone (under 600): cards replace tables, top bar navigation, tabs scroll horizontally, case actions open as a bottom sheet, forms are one column.
- All actions reachable by Tab, Enter, Space and Escape; focus order follows reading order; dialogs trap focus and return it to the control that opened them; status changes are announced in a live region; chips show text and icon, never colour alone.
- Core flows to verify by keyboard alone: sign in, create case, upload, case actions, AI consent.

## Error and edge cases

| Case | Behaviour |
|---|---|
| Two tabs, one signs out | next call returns 401 → sign-in |
| Double click on a write button | control is busy; second click ignored |
| Network drop during upload | per-file failure with Retry; accepted files stay |
| Browser back during delete | dialog closes; nothing is submitted |
| Pasted invite token invalid or replayed | W4 message; no sign-in side effect |
| Very long buyer or file names | truncated with the full name in a tooltip and the accessible name |
| Case deleted while open | next call returns 404 → "This case no longer exists" with a link to Cases |
| Role changed while signed in | the next `GET /me` or a 403 updates the navigation and disables controls |

## Consequences of the component library choice ([Q1] C, MUI)

- A large new dependency family for the frontend; the need and trade-off (accessibility primitives, speed against bundle size, theming, licence, audit) are written in NFR Requirements for this Unit and approved by the central controller before Code Generation. This stage records the choice, not the approval.
- The MUI theme is built from the tokens in `design-system-mapping.md` (font, spacing scale, colour roles, 600 and 1024 breakpoints) and checked for WCAG 2.1 AA contrast; status chips keep text and icon.
- The component list in `design-system-mapping.md` is the mapping target; no component is added without a note there.

## Requirement coverage by workflow

| Requirement | Where |
|---|---|
| FR1.1–FR1.3 sign-in, rate limits, lockout | W1, W2, W3 |
| FR1.5 users and invites | W4, W11 |
| FR2.2 (create cases, upload documents; confirm, edit drafts and request approval belong to U13) | W7, W8 |
| FR2.3, FR11.2, FR13 case actions | W9 |
| FR3.1 buyers and contacts | W12 |
| FR4.1–FR4.6 cases and documents | W6, W7, W8 |
| FR5.1 AI processing setting | W13 |
| FR10.7 buyer reply | W10 |
| FR11.1, FR12.3 timeline and audit log | W10, W14 |
| FR15.1 (sign in, switch AI, create and open cases, upload, timeline, delete a case; the review, approval and draft actions belong to U13) | W2, W6–W9, W10, W13 |
| NFR11 keyboard and WCAG 2.1 AA | Global behaviour, Responsive and keyboard behaviour |

## Sources

- `inception/refined-mockups/mockups.md`, `interaction-spec.md`, `design-system-mapping.md`, `accessibility-checklist.md`.
- `inception/requirements-analysis/requirements.md` (FR1–FR5, FR11–FR13, FR15, NFR11).
- `inception/contract-design/contract-summary.md` C1 paths named in each workflow.
- `inception/units-generation/unit-of-work.md` (U12 responsibilities).
- `functional-design-questions.md` [Q1] C (MUI), [Q2] A, [Q3] A, [Q4] A.

## Assumptions & Open Questions

- [Q1] The person chose a full component library (MUI). That adds a large dependency family not yet recorded in the stack decisions; NFR Requirements for this Unit records the need, the trade-off, the audit and the theming to the design-system tokens, and the central controller approves it before Code Generation.
- [assumption] The interface polls extraction and reply-classification status every 2 seconds and stops when the status is final.
- [assumption] Invite tokens travel in the page address and are never kept in local storage.
- Open, for the central controller (additive changes to C1; this Unit does not edit the contract): (a) confirm that `Case.allowedActions` carries the seven names above including `delete` (the action path enum has no `delete`; delete uses `DELETE /cases/{id}`); (b) an optional `retentionDays` on `Case`, or the date a close would set, so the Close dialog can show the date as the mockup does without the interface adding 90 days; until then the dialog gives the rule in words; (c) an optional `activeJobId` on `Case`, so a page reload can pick up a running extraction; until then a reload shows the documents without live progress and the Extract button; (d) a client-visible Google client ID build setting and, for the Google script, a content-security-policy allowance, recorded in NFR Requirements.
- Open: `Case.version` is sent as `caseVersion`; `contentVersion` is U13's.
- [Q1] consequence of choosing MUI: see the next section.

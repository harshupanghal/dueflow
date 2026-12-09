# Frontend Components — u12-web-app-core

**Collaborator:** aidlc-architect-agent

Component hierarchy, state, interaction flows, form rules and API integration for screens S1–S4a and S9–S11. Behaviour is in `functional-spec.md`; this file holds the structure. Components hold no business rules: they send what the person entered and show what the API returned (FR15.1, project rule).

## Hierarchy

```
App (providers: session, theme)
  AppShell (nav by role, offline banner, live region, toast host)
    Routes (from the route registry; add-only entries)
      Public:   LoginPage, SignupPage, VerifyPage, ResetRequestPage, ResetConfirmPage, InviteAcceptPage
      Cases:    CasesPage -> CaseFilters, CaseTable | CaseCards, LoadMore
                NewCasePage -> BuyerPicker (inline create), NewCaseForm
                CasePage (shared with U13) -> CaseHeader -> CaseActionsMenu -> ConfirmDialog | DeleteCaseDialog
                                           -> CaseTabs: DocumentsTab | (U13 tabs) | TimelineTab
                DocumentsTab -> DropZone, DocumentRow[], PasteEmailBox
                TimelineTab -> TimelineList, AddReplyBox, ReplyClassification
      Owner:    SettingsPage -> UsersTab | BuyersTab | AiProcessingTab
                AuditLogPage -> AuditFilters, AuditTable | AuditCards
      Other:    OwnerOnlyPage, NotFoundPage
```

Text fallback: the shell wraps public pages, the cases pages with the case page and its tabs, and the Owner pages (settings and audit log).

## Components

| Component | Props | State | Notes |
|---|---|---|---|
| AppShell | children | `me`, offline flag | Hides Owner entries for an Accounts executive (Q4 A); renders `OfflineBanner` and the live region |
| DataRegion | `state` (loading, empty, error, ready), `onRetry`, `emptyPrompt` | none | One place for skeleton, empty and error text (global states) |
| StatusChip | `kind`, `label` | none | Text plus icon, never colour alone |
| CaseTable / CaseCards | `items`, `onOpen` | none | Table at 600 and above, cards below |
| CaseFilters | `value`, `onChange`, `buyers` | draft query | Search and state and buyer filters |
| NewCaseForm | `buyers`, `onCreated` | field values, errors | Fields in the form table below |
| DropZone | `disabled`, `reason`, `onFiles` | drag-over | Keyboard operable Choose button; camera upload on phone |
| DocumentRow | `document`, `onType`, `onRemove` | busy | Type select with all document types from the API enum |
| CaseActionsMenu | `case`, `role` | open | Entries enabled only when named in `Case.allowedActions`; Owner-only entries disabled with "Owner only" for an Accounts executive; bottom sheet on phone |
| ResolveSendDialog | `case`, `onResolved` | busy | Two choices (delivered, not sent) with what each records |
| ExtractionStatus | `caseId`, `jobId` | job status | Polls `GET /jobs/{id}` every 2 seconds; maps status to Waiting, Extracting, Ready, Needs attention, Stopped |
| GoogleButton | `onToken` | script loaded | Hidden when `VITE_GOOGLE_CLIENT_ID` is empty |
| ConfirmDialog | `title`, `effect`, `confirmLabel`, `onConfirm` | busy | Focus trap, returns focus on close; used by accept, close, reopen, remove user, remove document |
| DeleteCaseDialog | `case`, `onConfirm` | typed number, reason | Confirm enabled only when typed number equals the case number |
| TimelineList | `events` | none | Actor, time, event text |
| AddReplyBox | `caseId` | text, reply id, classification | Polls reply while a job runs; Accept or Change |
| UsersTab | none | users, invite form | Role select, Remove dialog, Resend |
| BuyersTab | none | buyers, edit form | Add buyer, add and edit contact; edit warning text |
| AiProcessingTab | none | setting, dialog open, ticked | Consent dialog with checkbox |
| AuditTable / AuditCards | `items` | none | Time, actor, action, case, outcome |
| ThemeProvider | tokens | none | MUI theme built from the tokens in `design-system-mapping.md` ([Q1] C) |

## State and data

- Data loading follows [Q2] A: a small hook per resource returns `{state, data, error, reload}` over the existing client; after a successful write the screen calls `reload`. No query cache, no global store.
- `session` context holds `me` (user, role, workspace); the only global state. A 401 clears it.
- Form drafts live in the component and are dropped on leave, after the unsaved-changes warning.

## Form fields and validation

The interface validates shape only, for a faster message. The backend's 422 is authoritative and always shown beside the field.

| Form | Field | Interface check | Message |
|---|---|---|---|
| Sign up | Email | Non-empty, address shape | "Enter a valid email address" |
| Sign up | Password | Non-empty | field error from the 422 |
| Sign in | Email, Password | Non-empty | "Enter your email and password" |
| New case | Buyer | One selected or created | "Choose a buyer" |
| New case | PO reference | Non-empty | "Enter the PO reference" |
| Invite | Email, Role | Address shape, role chosen | "Enter a valid email address" |
| Contact | Name, Email | Non-empty, address shape | "Enter a name" / "Enter a valid email address" |
| Delete case | Typed number | Equal to the case number | button stays disabled |
| AI consent | Checkbox | Ticked | confirm stays disabled |
| Reply | Text | Non-empty | "Paste the reply text" |

Labels are always visible; errors are linked to their fields (`aria-describedby`) and announced.

## API integration points (contract C1)

| Component | Calls |
|---|---|
| Login, Signup, Verify, Reset, InviteAccept | `/auth/login`, `/auth/google`, `/auth/signup`, `/auth/verify-email`, `/auth/password-reset`, `/auth/password-reset/confirm`, `/invites/accept` |
| AppShell, session | `GET /me`, `POST /auth/logout` |
| CasesPage, NewCasePage | `GET /cases`, `POST /cases`, `GET /buyers`, `POST /buyers` |
| CaseHeader, actions | `GET /cases/{id}`, `POST /cases/{id}/actions/{action}` (including the two resolve-send actions), `DELETE /cases/{id}` |
| DocumentsTab | `GET` and `POST /cases/{id}/documents`, `PATCH /documents/{id}`, `POST /cases/{id}/extractions`, `GET /jobs/{id}`, `GET /workspace/ai-processing` |
| TimelineTab | `GET /cases/{id}/timeline`, `POST /cases/{id}/replies`, `GET /cases/{id}/replies/{id}`, `PUT /replies/{id}/classification` |
| UsersTab | `GET /users`, `POST /invites`, `POST /invites/{id}/resend`, `PATCH` and `DELETE /users/{id}` |
| BuyersTab | `GET /buyers`, `POST /buyers`, `POST /buyers/{id}/contacts`, `PATCH /contacts/{id}` |
| AiProcessingTab | `GET` and `PUT /workspace/ai-processing` |
| AuditLogPage | `GET /audit-log` |

Every write sends `X-CSRF-Token` (existing client behaviour) and, for case actions, the current `caseVersion`. Types come from `npm run gen:types`; the Unit builds against the contract with a mock server (`src/test/mockApi.ts`).

## Interaction flows

| Flow | Sequence |
|---|---|
| Create and upload | NewCaseForm → `POST /cases` → CasePage Documents → DropZone → one multipart post → per-file rows |
| Close a case | CaseActionsMenu → ConfirmDialog (shows deletion date) → action post → banner |
| Delete a case | CaseActionsMenu → DeleteCaseDialog (type number) → `DELETE` → "Deleting…" → Cases |
| Turn on AI | AiProcessingTab → consent dialog → tick → `PUT` → consent record shown |
| Invite | UsersTab → form → `POST /invites` → pending row with Resend |

## Accessibility and test hooks

- Interactive elements carry `data-testid`. Dialogs trap focus; tabs support arrow keys; the Case page tabs scroll horizontally on phone; a skip link goes to main content.
- Contrast 4.5:1 for text and 3:1 for large text and UI parts (WCAG 2.1 AA, NFR11); the MUI theme is checked against the token contrast values.
- Automated checks: `eslint-plugin-jsx-a11y` (already configured) plus a keyboard-only test for each core flow in the Unit's tests.

## Sources

- `functional-spec.md` (this folder), `mockups.md`, `design-system-mapping.md`, `interaction-spec.md`, `accessibility-checklist.md`, contract C1.
- `frontend/src` as it stands after U1 (route registry, `client.ts`, `useAction.ts`, `Field.tsx`, `mockApi.ts`).
- `functional-design-questions.md` [Q1]–[Q4].

## Assumptions & Open Questions

- [Q1] MUI is the chosen library; its theme is derived from the tokens, and its bundle and licence are covered in NFR Requirements.
- [assumption] Existing U1 pages (`LoginPage`, `SignupPage`, `VerifyPage`, `CasesPage`, `CasePage`, `DocumentsPanel`) are extended in place; U13 owns the other case tabs inside the shared `CasePage` through the route registry and a tab registry, added in Code Generation.
- Open items for the controller (additive C1 changes) are listed in `functional-spec.md` under Assumptions & Open Questions.

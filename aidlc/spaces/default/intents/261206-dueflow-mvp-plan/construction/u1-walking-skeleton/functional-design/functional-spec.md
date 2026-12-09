# U1 Walking Skeleton: Functional Specification

The thinnest working path from sign-in to an approved send into a local test mailbox, specified as ordered workflows, state machines and screen behaviour. Data shapes are in `entities.md` and decision rules in `rules.md` (rule ids `BRx.y`). Upstream inputs: `unit-of-work.md` (U1 definition), `unit-of-work-story-map.md` (U1 rows: FR1.1, FR4.1, FR6.1, FR8.1, FR10.3, FR10.4, NFR8, NFR9), `requirements.md`, `components.md` (components and the Case states table) and `contract-summary.md` (C1 to C9). No user stories exist in this plan, so requirements are the traceability base.

## Scope of U1

| Piece | Built in U1 (thin) | Completed by |
|---|---|---|
| IdentityWorkspace | sign-up, email verification, password sign-in, session and CSRF, workspace context, authorize, AI setting | U2 |
| Case | buyers, contacts, case create, state machine for the skeleton path, markers, contentVersion, timeline, C2 operations | U4, U11 |
| DocumentStore | PDF upload and storage with hash | U4 |
| Extraction | one schema, one provider call per document through the adapter, recorded response in tests | U5 |
| ValueReview (thin, [Q3] A) | confirm, correct, enter, history, readiness | U6 |
| ValidationRules | one rule, `PO_INVOICE_QUANTITY` | U7 |
| ExceptionDiagnosis (thin, [Q3] A) | one exception per non-pass result, template statement with citations | U8 |
| DraftApproval | template draft, approval request, preview hash, approve, reject | U10 |
| EmailDelivery | at-most-once send into the local test mailbox, `listStaleMarkers` use | U9 |
| AuditRetention | `record` in the same transaction, test reader | U3 |
| Frontend | shell, route registry, sign-in, case page (upload, values, check, approval) | U12, U13 |

Out of U1 (other Units): Google sign-in, invites, rate limits, line matching screens, every other check, retention and deletion, evaluation, the full interface, real mail provider, real customer documents.

## Field keys and the skeleton field catalogue

A `fieldKey` is `<role>.<name>` for header fields and `<role>.line.<lineRef>.<name>` for line fields, where `role` is `po` or `invoice` (the document's type). U1 reads two kinds of field from schema version 1 of C9:

| fieldKey pattern | Meaning | Money-affecting |
|---|---|---|
| `po.poReference`, `invoice.poReference` | PO reference as written on each document | no |
| `po.line.<lineRef>.quantity`, `invoice.line.<lineRef>.quantity` | ordered and invoiced quantity of one line | yes (FR7.1) |

The skeleton PO and invoice each have one line (`L1` in the test files). `lineRef` is whatever the document prints, kept as an opaque string, so two lines match only when the strings are identical. The pattern is a U1 choice that U5, U6 and U7 inherit (see Assumptions).

## Case transition names

C2 left the final list of transition names to this stage. Names are lowercase with hyphens; "who requests" is the component whose call causes the move. `requestTransition` takes the first group; the second group moves only through their own operations.

| Name | From to | Who requests | Rule |
|---|---|---|---|
| start-values-review | documents-ready to values-review | Extraction job end (via API layer) | BR3.5 |
| mark-ready-for-checks | values-review to ready-for-checks | ValueReview | BR4.5 |
| complete-checks | ready-for-checks to checks-complete | ValidationRules | BR5.5 |
| request-approval | checks-complete to awaiting-approval | DraftApproval | BR7.3 |
| reject-approval | awaiting-approval to checks-complete | DraftApproval (Owner) | BR7.8 |
| void-approval | awaiting-approval to checks-complete | DraftApproval (draft edit) | BR7.2 |
| register-document (operation `registerDocumentChange`) | new to documents-ready; ready-for-checks, checks-complete or sent to ready-for-checks; same state in documents-ready and values-review | API layer | BR2.5 |
| return-to-ready (operation `bumpContentVersion` after a value change) | ready-for-checks, checks-complete, awaiting-approval or sent to ready-for-checks | ValueReview | BR4.4 |
| mark-sent (operation `recordSendOutcome` sent) | awaiting-approval (pending) to sent | DraftApproval | BR7.9 |
| fail-send (operation `recordSendOutcome` failed) | awaiting-approval (pending) to checks-complete | DraftApproval | BR7.9 |
| mark-send-unknown (operation `recordSendOutcome` unknown) | marker pending to unknown, state stays | DraftApproval | BR7.9 |

Refused in U1 (completed in U11): request-acceptance, accept, close, reopen, resolve-send-delivered, resolve-send-not-sent, deletion. These keep the signatures C2 and C1 already fix.

### Case state machine (skeleton rows of `components.md`)

```mermaid
stateDiagram-v2
  [*] --> new
  new --> documents_ready: first accepted upload
  documents_ready --> values_review: extraction succeeded
  values_review --> ready_for_checks: all quantities confirmed and lines matched
  ready_for_checks --> checks_complete: check run
  checks_complete --> awaiting_approval: approval requested
  awaiting_approval --> checks_complete: rejected, voided, or send failed
  awaiting_approval --> sent: provider accepted
  awaiting_approval --> awaiting_approval: marker pending then unknown
  checks_complete --> ready_for_checks: value or document changed
  awaiting_approval --> ready_for_checks: value changed, no marker pending
  sent --> ready_for_checks: value or document changed
  sent --> [*]: accepted and closed are U11
```

Text fallback: new, documents-ready, values-review, ready-for-checks, checks-complete, awaiting-approval, sent in order. Awaiting-approval goes back to checks-complete on reject, void or failed send. A changed value or a new document sends ready-for-checks, checks-complete, awaiting-approval (values only) and sent back to ready-for-checks. Accepted and closed are not reachable in U1. Mermaid state names use underscores for syntax; the contract values use hyphens.

### Smaller state machines

| Record | States and moves |
|---|---|
| Job | queued to running to succeeded or failed; cancelled is reserved |
| ConfirmedValue | unresolved (typed by hand: enter) to corrected; unconfirmed to confirmed (confirm) or corrected (correct); confirmed or corrected to corrected (correct again) |
| Draft | draft to approval-requested; approval-requested to approved, rejected or voided; a voided or rejected draft returns to draft on edit |
| ApprovalRequest | requested to approved, rejected or voided; terminal after that |
| SendAttempt | pending to sent, failed or unknown; terminal after that |
| Send marker (on Case) | none to pending (setSendMarker); pending to none (sent or failed recorded) or unknown (unknown recorded or sweeper); unknown stays until U11 |

## Workflows

Each step names the rule that governs it. Every step that changes data also writes its audit entry and timeline event in the same transaction (BR10.1, BR9.6).

### W1 Sign up and verify (FR1.1)

1. Visitor submits email, password and workspace name to `POST /auth/signup`. BR1.1.
2. The system creates the workspace and an unverified Owner, sends a verification email to the local test mailbox and answers 202 whatever the address state.
3. The user opens the emailed link; the page posts the token to `POST /auth/verify-email`. BR1.3.
4. The account becomes active. A used or expired token is refused.

### W2 Sign in (FR1.1)

1. User submits email and password to `POST /auth/login`. BR1.2.
2. Unverified: 403 and the verification prompt, no session. Wrong password or unknown address: the same 401. Verified: a new session cookie and the Me body with the CSRF token. BR1.4.
3. Every later state-changing call sends the CSRF token. BR1.5.

### W3 Owner turns AI processing on (FR5.1)

1. Owner reads the plain confirmation that document text goes to a hosted AI provider and sends `PUT /workspace/ai-processing` with enabled true and the notice version. BR1.8.
2. The flag and consent record are stored and an audit entry is written. A non-Owner is refused. BR1.7.

### W4 Create a buyer, a contact and a case (FR4.1)

1. User creates a buyer (`POST /buyers`) and a saved contact (`POST /buyers/{id}/contacts`). BR2.2.
2. User creates the case with buyer and PO reference. BR2.1. The case is in state new with a case number.

### W5 Upload the PO and the invoice ([Q1] A, FR4.1)

1. User uploads the PO PDF with documentType po, then the invoice PDF with documentType invoice (`POST /cases/{id}/documents`, multipart). BR2.3, BR2.4.
2. For each accepted file the API calls Case first and DocumentStore second. BR2.5. The first accepted file moves the case to documents-ready.
3. A refused file is reported with its reason and nothing is stored for it; accepted files in the same request are kept.

### W6 Extract (FR6.1)

1. User starts extraction (`POST /cases/{id}/extractions`). BR3.1, BR3.2. With AI off the answer is 409 and the case continues unchanged (the manual path is U6).
2. The system answers 202 with a Job; the interface polls `GET /jobs/{jobId}`.
3. For each document the adapter calls the AI provider once, validates the answer against schema version 1 and stores values with their sources, or marks fields unresolved. BR3.3, BR3.4.
4. On success the case moves to values-review and the values appear unconfirmed. BR3.5. On failure the job shows a reason and the case stays in documents-ready.

### W7 Confirm values and become ready (FR7.2 via BR4)

1. The interface lists values (`GET /cases/{id}/values`) with status, source quote, page and confidence beside each. BR3.4.
2. User confirms, corrects, or for an unresolved value enters one (`PUT /cases/{id}/values/{fieldKey}` with valueVersion). BR4.2. An old version gets the newer value back. BR4.3.
3. When every quantity is confirmed and the PO and invoice lines match by identical reference, the case moves to ready-for-checks. BR4.5.

### W8 Run the check (FR8.1)

1. User requests checks (`POST /cases/{id}/checks`). If something is unconfirmed or unmatched the answer lists it. BR5.1.
2. The rule `PO_INVOICE_QUANTITY` compares exact decimals per matched line. BR5.2, BR5.3.
3. In one transaction the run, results, exceptions and the move to checks-complete are stored. BR5.5.
4. The interface shows pass or fail per line with the compared values and the rule and rule-set names.

### W9 See the exception (FR9 via BR6)

1. `GET /cases/{id}/exceptions` returns one exception per non-pass result, with the template statement and its sources. BR6.1, BR6.2.
2. The interface shows each statement with its cited quote and page. Receipt status shows as not verified. BR6.3.

### W10 Draft and request approval (FR10.3)

1. User creates a draft from the exception ids (`POST /cases/{id}/drafts`). BR7.1.
2. User may edit subject and body (`PUT /drafts/{id}`); an edit voids any open request. BR7.2.
3. User requests approval (`POST /drafts/{id}/approval-requests`); the case becomes awaiting-approval. BR7.3.

### W11 Owner approves and the message is sent (FR10.3, FR10.4)

1. The Owner opens the approval and sees the exact subject, body, citations and the single recipient (`GET /approvals/{id}?contactId=`). BR7.4. A new or changed contact shows the address-check tick. BR7.5.
2. The Owner approves (`POST /approvals/{id}/approve` with Idempotency-Key, selectedContactId, contentHash, caseContentVersion). BR7.6, BR7.7.
3. DraftApproval sets the send marker to pending, then EmailDelivery writes a pending attempt and calls the mail provider adapter. BR8.1 to BR8.3.
4. The attempt becomes sent, failed or unknown; the case moves to sent, back to checks-complete, or keeps the marker unknown. BR7.9.
5. The message appears in the local test mailbox. The interface shows the result (sent, failed with reason, or outcome unknown).

### W12 Owner rejects

1. The Owner sends a reason (`POST /approvals/{id}/reject`). BR7.8. The case returns to checks-complete and the draft shows rejected.

### W13 Content changes after approval is requested

1. A value is corrected, or a document added, while the case is awaiting-approval with no marker pending. Values return the case to ready-for-checks (BR4.4); a document upload is refused in awaiting-approval (BR2.5).
2. The open approval is void (the contentVersion is newer) and approve is refused with the reason. BR7.6.

## Screens in minimal form (frontend scaffold, NFR8)

The interface shows results and sends requests; it contains no business rules. Every button follows `allowedActions` and error bodies from the backend.

| Screen | Content | Calls |
|---|---|---|
| Sign up and sign in | email, password, workspace name; a verification-needed message; the link page for the token | W1, W2 |
| Case page | buyer and contact quick-add, new case form, upload for PO and invoice, job progress | W4 to W6 |
| Values panel | each quantity with source quote and page, confidence or "unresolved", status badge, confirm and correct controls | W7 |
| Check panel | a run button, a blocked list when refused, pass or fail rows, a stale marker | W8, W9 |
| Approval panel | exception statements with citations, draft subject and body, request approval, and for an Owner the exact preview, recipient, address-check tick, approve and reject | W10 to W12 |

Interface rules that come from the requirements: show the source and confidence beside every extracted value (FR15.2); never show an unconfirmed value as confirmed (FR15.3); show "unresolved" instead of a guess (FR6.3); handle `checks_blocked`, `approval_blocked`, `version_conflict`, 401, 403, 404, 429 and 5xx with a plain message and no stack trace; keep what the user typed on an error; disable a button while its request runs so a double click does not repeat it; Approve is available to an Owner only and sends an Idempotency-Key created when the panel opens. S1 and S5 to S8 are minimal here and become full screens in U12 and U13.

## Derived views

Entity relationships, derived from `entities.md` (its YAML block is the source of truth):

```mermaid
erDiagram
  Workspace ||--o{ User : has
  User ||--o{ Session : signs_in
  User ||--o{ VerificationToken : verifies_with
  Workspace ||--o{ Buyer : has
  Buyer ||--o{ BuyerContact : has
  Buyer ||--o{ Case : concerns
  Case ||--o{ TimelineEvent : records
  Case ||--o{ Document : holds
  Case ||--o{ Job : runs
  Job ||--o{ ExtractionRun : starts
  Document ||--o{ ExtractionRun : read_by
  ExtractionRun ||--o{ ExtractedValue : proposes
  Case ||--o{ ConfirmedValue : has
  ConfirmedValue ||--o{ ValueChange : history
  RuleSet ||--o{ CheckRun : used_by
  Case ||--o{ CheckRun : checked_by
  CheckRun ||--o{ CheckResult : yields
  CheckResult ||--o| CaseException : becomes
  CaseException ||--o{ ExplanationStatement : explained_by
  Case ||--o{ Draft : has
  Draft ||--o{ ApprovalRequest : needs
  ApprovalRequest ||--o| SendAttempt : sent_as
  Workspace ||--o{ AuditEntry : logs
```

Text fallback: a Workspace has Users (with Sessions and VerificationTokens), Buyers (with BuyerContacts) and AuditEntries. A Buyer has Cases. A Case holds TimelineEvents, Documents, Jobs, ConfirmedValues (with ValueChanges), CheckRuns (with CheckResults, each non-pass result becoming one CaseException with ExplanationStatements) and Drafts. A Draft has ApprovalRequests; an approved one has one SendAttempt.

Rules summary, derived from `rules.md` (its YAML block is the source of truth): BR1 identity (8 rules), BR2 intake (6), BR3 extraction (5), BR4 confirmation (5), BR5 check (5), BR6 exceptions (3), BR7 draft and approval (9), BR8 sending (5), BR9 case state machine (6), BR10 audit (4); 56 rules in all.

## Integration points

| With | How | Rule |
|---|---|---|
| AI provider | adapter C7 `extractFields` only; recorded response in tests and the verification command | BR3.1, BR3.3 |
| Mail provider | adapter C8; local test mailbox for verification mail and the approved message | BR1.1, BR8.5 |
| Later Units | C2 Case operations with the signatures the contract fixes; C3, C4, C6 interfaces; add-only registration points for routers, migrations and the frontend route registry | `unit-of-work.md` shared files |
| Transactional store | one shared store so each audit entry commits with its action (ADR-011) | BR10.1 |

## Error handling and corner conditions

The corner checklist was swept for each component on the path. Each condition ends as a rule, an assumption or an exclusion.

| Condition | Result |
|---|---|
| Two people edit the same value | version check, newer value shown (BR4.3); case version for transitions (BR9.2) |
| Extraction requested twice | the running job is returned (BR3.2) |
| Approve clicked twice, or retried after a network loss | same Idempotency-Key and body return the first result (BR7.7); a different key is refused |
| Crash between marker set and attempt written | marker stays pending; `listStaleMarkers` finds it; the sweeper is U9 and the Owner resolution is U11 (BR8.4) |
| Provider gives no answer | attempt becomes unknown; never retried (BR8.3, BR7.9) |
| Provider returns malformed output | nothing stored, job fails (BR3.3) |
| Value corrected after checks or after a draft | contentVersion rises; run, exception and approval are stale or void (BR4.4, BR5.4, BR7.6) |
| Document added while awaiting approval | refused (BR2.5) |
| Upload empty, corrupted, password-protected, wrong type, too large, duplicate, eleventh | refused with its reason; others kept (BR2.3) |
| Session expires mid-flow | 401; the interface keeps typed input and asks to sign in again |
| Unverified user signs in | 403 and prompt (BR1.2) |
| Another workspace's record | 404 (BR1.6) |
| Audit write fails | the action fails (BR10.1) |
| Zero quantity, very large quantity, or a decimal with many digits | accepted as decimals and compared exactly; no rounding is needed for quantities (BR5.2) |
| No saved contact, or two saved contacts and none proposed | approve is blocked until one is chosen (BR7.4) |
| Empty case, no documents, no values | each list shows an empty state that names the next action (interface) |

Excluded from U1 (decided elsewhere): rate limits and lockout (U2), reply handling (U4, U5), line matching by description (U6), dates, prices, totals and partial delivery (U7), AI explanations and drafts (U8, U10), the sweeper and resolution of unknown sends (U9, U11), retention and deletion (U11).

## Verification path

The Construction Verification Command chosen with you before U1 is built must run this whole path against the local test mailbox, using two synthetic PDFs and a recorded provider response:

1. Sign up, read the verification mail from the test mailbox, verify, sign in. Owner turns AI processing on.
2. Create a buyer, one contact, and a case; upload the PO (quantity 100, line L1) and the invoice (quantity 120, line L1).
3. Extract; confirm the PO quantity and correct nothing; confirm the invoice quantity.
4. Run the check; expect one fail result with difference 20 and one exception with a cited statement.
5. Create a draft, request approval, approve as Owner with the address check ticked; expect the message in the test mailbox and the case in sent.
6. Expect one audit entry for each of the actions in BR10.4 that the path used, none holding document text; and a second approve call with the same key returning the first result with no second message.

Tests for BR5 (check) and BR7 (approval) are written before their code (team practices); 100% coverage on the money, date and approval rules (the quantity comparison, the approval binding and the send-once rule) and 80% overall.

## Requirement coverage

| ID | What U1 does | Rules |
|---|---|---|
| FR1.1 | email and password sign-up, verification before use, verified sign-in | BR1.1 to BR1.5 |
| FR4.1 | create a case with buyer and PO reference, upload the PO and invoice | BR2.1 to BR2.5 |
| FR6.1 | extract the quantity and PO reference with sources through the adapter | BR3.1 to BR3.5 |
| FR8.1 | one deterministic PO against invoice quantity check | BR4.1 to BR4.5, BR5.1 to BR5.5 |
| FR10.3 | the Owner sees the exact message and recipient before approving, or rejects | BR7.1 to BR7.8 |
| FR10.4 | after approval, one message to one saved contact, at most once | BR7.6, BR7.9, BR8.1 to BR8.5 |
| NFR8 | separate backend and frontend, linked only by the API contract | all rules live in the backend |
| NFR9 | fresh-checkout install, run, lint, type-check and test commands; the commands are fixed at the stack decision, not here | outside functional design |

## Sources

- `unit-of-work.md`, `unit-of-work-story-map.md`, `requirements.md`, `components.md` (component behaviour and "Case states"), `contract-summary.md` (C1 to C9).
- `functional-design-questions.md`: [Q1] two single-page PDFs, [Q2] thin Owner-only AI setting, [Q3] thin ValueReview and ExceptionDiagnosis in U1.
- `team-practices.md` and project rules in `aidlc/spaces/default/memory/project.md` for the test-first order and coverage floors.

## Assumptions & Open Questions

- [assumption] The field key pattern, the rule name `PO_INVOICE_QUANTITY` and the transition names above are U1's choices; the central controller confirms them because U5, U6, U7 and the contract tests inherit them.
- [assumption] Skeleton documents hold one PO line and one invoice line with the same line reference; any other layout makes the case unready until U6 adds line matching.
- [assumption] The skeleton shows no consent notice text beyond a plain confirmation; U2 adds the real notice.
- [assumption] Session limits other than idle and absolute expiry, and all rate limits, are U2.
- Open: `reason` codes that the contract does not yet list (ai_processing_off, documents_missing, case_state, hash_mismatch) are added to the error details as additive values by the central controller.
- Open: the Construction Verification Command and the stack are fixed in NFR Requirements and Infrastructure Design before Code Generation; this design does not depend on them.

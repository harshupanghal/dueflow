# DueFlow MVP: Contract Summary

Ten contracts. The only public boundary is the web API (C1); the others are module interfaces inside the single backend application (Q2 deployment answer in Units Generation) and adapters to two outside providers. Formats are stack-neutral: OpenAPI for C1 and typed shared schemas for the rest. Answers: REST JSON with OpenAPI and `/v1` [Q1 A], job id with polling [Q2 A], secure session cookie plus CSRF token [Q3 A].

## Contracts table

| # | Provider Unit | Consumer | Mechanism | Owner |
|---|---|---|---|---|
| C1 | U1-U11 (backend) | U12, U13 (web app); External: the browser | synchronous REST JSON, OpenAPI `/v1` | central controller |
| C2 | U1 (Case operations); U4 (contacts) | U6, U7, U8, U9, U10, U11 | in-process typed interface (shared schema) | central controller |
| C3 | U2 (workspace context, permissions) | all backend Units | in-process typed interface | central controller |
| C4 | U1 (audit interface), U3 (implementation) | all backend Units | in-process typed interface, same transaction | central controller |
| C5 | U4, U5, U6, U7, U8, U9, U10 (purge) | U11 | in-process typed interface, idempotent | central controller |
| C6 | U9 (send) | U10 | in-process typed interface (message snapshot) | central controller |
| C7 | U5, U8, U10 (callers); External: AI provider | AI provider adapter | typed adapter over the provider's API | central controller |
| C8 | U9, U2 (callers); External: mail provider | mail provider adapter | typed adapter over the provider's API | central controller |
| C9 | U5 (extraction schema) | U6, U8, U13, U15 | versioned shared schema | U5, approved by central controller |
| C10 | U14 (pack and ground-truth format) | U15 | shared schema (files) | U14 |

## Conventions for every contract

- Money is a decimal string (for example `"480.00"`) with a currency code, never a floating-point number. Quantities are decimal strings. Dates are ISO 8601 (`2026-12-06`) and date-times are UTC.
- Every state-changing request is checked against the caller's workspace and role; a resource of another workspace is answered as not found, so its existence is never revealed (NFR1).
- Unknown fields in a response are ignored by consumers; new optional fields are additive.
- No response, log or error carries document contents beyond the field values the user already sees (NFR3).
- Money-affecting amounts are shown with a currency: `Value.currency`, `CheckRun.currency`, and `Money` on exception differences.
- Every authenticated route can also answer 401 (not signed in), 403 (role not allowed, logged), 404 (not found or another workspace) and 429; these are not repeated per path.

### Who may call what

| Operation | Accounts executive | Owner |
|---|---|---|
| Sign in, read cases, documents, values, checks, exceptions, drafts, timeline | yes | yes |
| Create case, upload, extract, confirm or correct values, line matches, run checks, create or edit draft, request approval, add reply, classify reply | yes | yes |
| Add or change buyers and contacts | yes (audited) | yes (audited) |
| Request acceptance | yes | yes |
| Approve or reject a send, accept, close, reopen, delete a case, resolve an unknown send | no | yes |
| Users, invites, roles, AI processing setting, audit log | no | yes |

### System transitions and what triggers them

The single source for every transition, its guard and its refusals is the "Case states" table in `components.md`; this contract does not restate it. It only names the API event that causes each automatic move, and the backend applies the table:

| Automatic move (as in components.md) | API event that triggers it |
|---|---|
| New to Documents ready | first accepted upload (`POST /cases/{id}/documents`) |
| Documents ready to Values review | extraction job succeeded, or the first manual value entered (`PUT /values/{fieldKey}`) |
| Values review to Ready for checks | last money-affecting value confirmed and every PO line matched, as a result of `PUT /values/{fieldKey}`, `bulk-confirm` or `PUT /line-matches` |
| Ready for checks, Checks complete, Awaiting approval or Sent back to Ready for checks (refused while a send is pending or unknown) | a value changed or a line match changed |
| Ready for checks, Checks complete or Sent back to Ready for checks | a document added; in Awaiting approval, Accepted and Closed an upload is refused (409 transition_refused) |
| Ready for checks to Checks complete | `POST /cases/{id}/checks` |
| Checks complete to Awaiting approval | `POST /drafts/{id}/approval-requests` |
| Awaiting approval to Checks complete | `POST /approvals/{id}/reject`, a draft edit (`PUT /drafts/{id}`) that voids the approval, or a failed send |
| Awaiting approval to Sent, or marker pending then unknown | `POST /approvals/{id}/approve` outcome, or the sweeper |
| Sent to Accepted or Closed, Closed to Ready for checks, unknown send resolved | `POST /cases/{id}/actions/{action}` |

Since 2026-12-27: a request may hold 1 MB, and on routes that take files 11 MB (`POST /cases/{caseId}/documents`: 101 MB); more is answered 413, in plain text. Per workspace and hour: 30 approvals that send, 60 extractions, 60 replies; more is answered 429 with `Retry-After`.

Since 2026-12-28: a file that is fine but could not be saved is refused as `not_stored` (it was `corrupted`), so the person knows to try again.

## C1. Web API (OpenAPI)

```yaml
openapi: 3.0.3
info:
  title: DueFlow API
  version: 1.0.0
  description: >
    Versioned in the path (/v1). Authentication is a session cookie set by the backend, not readable by page scripts;
    every POST, PUT, PATCH and DELETE also needs the X-CSRF-Token header, except the unauthenticated routes (signup, login, google, verify-email, verify-email/resend, password-reset), which instead require an Origin header equal to the app's own origin. The cookie is HttpOnly, Secure and SameSite=Lax, and a new session id is issued at every sign-in. The CSRF token is returned by every sign-in response and by GET /me, and changes with the session. A missing or wrong token gives 403 forbidden with details.reason csrf_invalid. Every authenticated route may also return 401, 403, 404 and 429 as described under Conventions. The backend decides every state change and every
    permission; the interface only shows results.
servers:
  - url: /v1
security:
  - sessionCookie: []
    csrfToken: []
paths:
  /auth/signup:
    post:
      summary: Create an account and a new workspace (first user becomes Owner); sends a verification email
      security: []
      requestBody: { $ref: '#/components/requestBodies/Signup' }
      responses: { '202': { description: Verification email sent }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /auth/verify-email:
    post:
      summary: Confirm an email address from the emailed token
      security: []
      requestBody: { content: { application/json: { schema: { type: object, required: [token], properties: { token: { type: string } } } } } }
      responses: { '204': { description: Verified }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /auth/verify-email/resend:
    post:
      summary: Send a new verification link to an unverified address and end the earlier links (added 2026-12-22); always 202, never reveals whether the address exists
      security: []
      requestBody: { content: { application/json: { schema: { type: object, required: [email], properties: { email: { type: string, format: email } } } } } }
      responses: { '202': { description: Accepted }, '429': { $ref: '#/components/responses/RateLimited' } }
  /auth/login:
    post:
      summary: Sign in with email and password; refused for an unverified address
      security: []
      requestBody: { content: { application/json: { schema: { type: object, required: [email, password], properties: { email: { type: string, format: email }, password: { type: string } } } } } }
      responses: { '200': { description: Signed in, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } }, '401': { $ref: '#/components/responses/Unauthenticated' }, '403': { description: Email not verified }, '429': { $ref: '#/components/responses/RateLimited' } }
  /auth/google:
    post:
      summary: Sign in or sign up with a Google identity token; links to an existing user with the same verified address. workspaceName (added 2026-12-22) is sent only from the sign-up page; an address with no account and no workspaceName gets 422 on workspaceName instead of a new workspace, with details.reason no_account, the address and its open invitations. inviteId (added 2026-12-25) joins that workspace
      security: []
      requestBody: { content: { application/json: { schema: { type: object, required: [idToken], properties: { idToken: { type: string }, workspaceName: { type: string, maxLength: 120 }, inviteId: { type: string } } } } } }
      responses: { '200': { description: Signed in, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } }, '401': { $ref: '#/components/responses/Unauthenticated' }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /auth/logout:
    post: { summary: End the session, responses: { '204': { description: Signed out } } }
  /auth/password-reset:
    post:
      summary: Request a reset link (always 202, never reveals whether the address exists)
      security: []
      requestBody: { content: { application/json: { schema: { type: object, required: [email], properties: { email: { type: string, format: email } } } } } }
      responses: { '202': { description: Accepted }, '429': { $ref: '#/components/responses/RateLimited' } }
  /auth/password-reset/confirm:
    post:
      summary: Set a new password from the emailed token
      security: []
      requestBody: { content: { application/json: { schema: { type: object, required: [token, newPassword], properties: { token: { type: string }, newPassword: { type: string } } } } } }
      responses: { '204': { description: Password changed }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /me:
    get: { summary: The signed-in user, role and workspace, responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } }, '401': { $ref: '#/components/responses/Unauthenticated' } } }
    patch:
      summary: "Set the person's own name, in all their workspaces. An empty name takes it back"
      requestBody: { content: { application/json: { schema: { type: object, required: [name], properties: { name: { type: string, maxLength: 80 } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /me/password:
    post:
      summary: "Change the password with the current one. Every other session of the address ends. An address that only signs in with Google gets 409 no_password and sets one through the mailed link"
      requestBody: { content: { application/json: { schema: { type: object, required: [currentPassword, newPassword], properties: { currentPassword: { type: string }, newPassword: { type: string } } } } } }
      responses: { '204': { description: Password changed }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /workspaces:
    post:
      summary: "Create another workspace for the signed-in address, as its Owner, and go into it (several workspaces added 2026-12-25)"
      requestBody: { content: { application/json: { schema: { type: object, required: [name], properties: { name: { type: string, maxLength: 120 } } } } } }
      responses: { '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /workspaces/switch:
    post:
      summary: "Go into another workspace of the signed-in address. Ends this session and opens one for that workspace, with the role held there. Audited there"
      requestBody: { content: { application/json: { schema: { type: object, required: [workspaceId], properties: { workspaceId: { type: string } } } } } }
      responses: { '200': { description: Switched, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' }, '404': { $ref: '#/components/responses/NotFound' } }
  /workspaces/join:
    post:
      summary: "Take an open invitation of the signed-in address and go into that workspace"
      requestBody: { content: { application/json: { schema: { type: object, required: [inviteId], properties: { inviteId: { type: string } } } } } }
      responses: { '200': { description: Joined, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' }, '404': { $ref: '#/components/responses/NotFound' } }
  /workspaces/restore:
    post:
      summary: "Owner of that workspace only. Take back its deletion within the 7 days and go into it (settings added 2026-12-25)"
      requestBody: { content: { application/json: { schema: { type: object, required: [workspaceId], properties: { workspaceId: { type: string } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '404': { $ref: '#/components/responses/NotFound' } }
  /workspace:
    patch:
      summary: "Owner only. Rename the workspace"
      requestBody: { content: { application/json: { schema: { type: object, required: [name], properties: { name: { type: string, maxLength: 120 } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
    delete:
      summary: "Owner only, with the exact name of the workspace. It closes for everyone at once: its sessions end, invitations to it cannot be taken, and every other route of it answers 403 with details.reason workspace_closed. After 7 days its files and every row of it are erased. The answer is a session in another workspace of the address, or in this one when there is none"
      requestBody: { content: { application/json: { schema: { type: object, required: [confirmName], properties: { confirmName: { type: string } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Me' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /workspace/ai-processing:
    get: { summary: Current AI processing setting and consent record, responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/AiProcessingSetting' } } } } } }
    put:
      summary: Owner turns AI processing on or off; turning on needs the consent notice version
      requestBody: { content: { application/json: { schema: { type: object, required: [enabled], properties: { enabled: { type: boolean }, consentNoticeVersion: { type: string } } } } } }
      responses: { '200': { description: Setting saved, content: { application/json: { schema: { $ref: '#/components/schemas/AiProcessingSetting' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /users:
    get: { summary: Owner lists users and pending invites, responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/UserList' } } } }, '403': { $ref: '#/components/responses/Forbidden' } } }
  /invites:
    post:
      summary: Owner invites a user by email with a role
      requestBody: { content: { application/json: { schema: { type: object, required: [email, role], properties: { email: { type: string, format: email }, role: { $ref: '#/components/schemas/Role' } } } } } }
      responses: { '201': { description: Invite created, content: { application/json: { schema: { $ref: '#/components/schemas/Invite' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /invites/{inviteId}/resend:
    post: { summary: Owner resends a pending or expired invite, parameters: [{ $ref: '#/components/parameters/InviteId' }], responses: { '204': { description: Resent }, '403': { $ref: '#/components/responses/Forbidden' } } }
  /invites/preview:
    post:
      summary: "What an emailed invitation is for (added 2026-12-25): address, workspace, role, and whether the address has an account and so needs no password"
      security: []
      requestBody: { content: { application/json: { schema: { type: object, required: [token], properties: { token: { type: string } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/InvitePreview' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /invites/accept:
    post:
      summary: Accept an invite from the emailed token. A password is needed only when the address has no account (2026-12-25)
      requestBody: { content: { application/json: { schema: { type: object, required: [token], properties: { token: { type: string }, password: { type: string } } } } } }
      responses: { '200': { description: Joined the workspace }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /users/{userId}:
    patch:
      summary: Owner changes a role; refused when it would leave no Owner
      parameters: [{ $ref: '#/components/parameters/UserId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [role], properties: { role: { $ref: '#/components/schemas/Role' } } } } } }
      responses: { '200': { description: Updated }, '409': { $ref: '#/components/responses/Conflict' }, '403': { $ref: '#/components/responses/Forbidden' } }
    delete: { summary: Owner removes a user; refused for the last Owner, parameters: [{ $ref: '#/components/parameters/UserId' }], responses: { '204': { description: Removed }, '409': { $ref: '#/components/responses/Conflict' }, '403': { $ref: '#/components/responses/Forbidden' } } }
  /buyers:
    get: { summary: List buyers with their contacts, responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { items: { type: array, items: { $ref: '#/components/schemas/Buyer' } } } } } } } } }
    post:
      summary: Create a buyer
      requestBody: { content: { application/json: { schema: { type: object, required: [name], properties: { name: { type: string } } } } } }
      responses: { '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Buyer' } } } } }
  /buyers/{buyerId}/contacts:
    post:
      summary: Add a saved contact (executive or Owner); audited
      parameters: [{ $ref: '#/components/parameters/BuyerId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [name, email], properties: { name: { type: string }, email: { type: string, format: email } } } } } }
      responses: { '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Contact' } } } } }
  /contacts/{contactId}:
    patch:
      summary: Change a contact; audited; voids approvals that named it
      parameters: [{ $ref: '#/components/parameters/ContactId' }]
      requestBody: { content: { application/json: { schema: { type: object, properties: { name: { type: string }, email: { type: string, format: email } } } } } }
      responses: { '200': { description: Updated, content: { application/json: { schema: { $ref: '#/components/schemas/Contact' } } } } }
  /cases:
    get:
      summary: List cases with filters
      parameters:
        - { name: state, in: query, schema: { $ref: '#/components/schemas/CaseState' } }
        - { name: buyerId, in: query, schema: { type: string } }
        - { name: q, in: query, schema: { type: string } }
        - { name: cursor, in: query, schema: { type: string } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/CaseList' } } } } }
    post:
      summary: Create a case
      requestBody: { content: { application/json: { schema: { type: object, required: [buyerId, poReference], properties: { buyerId: { type: string }, poReference: { type: string }, invoiceNumber: { type: string } } } } } }
      responses: { '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Case' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /cases/{caseId}:
    get: { summary: One case with state, markers and contentVersion, parameters: [{ $ref: '#/components/parameters/CaseId' }], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Case' } } } }, '404': { $ref: '#/components/responses/NotFound' } } }
    delete:
      summary: Owner deletes the case and all its data; refused while a send is pending or unknown; typed case number required
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [confirmCaseNumber], properties: { confirmCaseNumber: { type: string }, reason: { type: string } } } } } }
      responses: { '202': { description: Deletion started; the case reads deletionStatus deleting until finished and then answers 404, content: { application/json: { schema: { $ref: '#/components/schemas/Case' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '403': { $ref: '#/components/responses/Forbidden' } }
  /cases/{caseId}/actions/{action}:
    post:
      summary: Case lifecycle action; the backend applies the transition table and refuses anything else
      parameters:
        - { $ref: '#/components/parameters/CaseId' }
        - { name: action, in: path, required: true, schema: { type: string, enum: [request-acceptance, accept, close, reopen, resolve-send-delivered, resolve-send-not-sent] } }
      requestBody: { content: { application/json: { schema: { type: object, required: [caseVersion], properties: { caseVersion: { type: integer }, reason: { type: string } } } } } }
      responses: { '200': { description: New case, content: { application/json: { schema: { $ref: '#/components/schemas/Case' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '409': { $ref: '#/components/responses/TransitionRefused' } }
  /cases/{caseId}/documents:
    get: { summary: List documents, parameters: [{ $ref: '#/components/parameters/CaseId' }], responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { items: { type: array, items: { $ref: '#/components/schemas/Document' } } } } } } } } }
    post:
      summary: Upload one or more files (multipart); each file is checked by content; accepted files are kept when others are refused
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      requestBody: { content: { multipart/form-data: { schema: { type: object, properties: { files: { type: array, items: { type: string, format: binary } }, documentType: { $ref: '#/components/schemas/DocumentType' } } } } } }
      responses: { '207': { description: Per-file result, content: { application/json: { schema: { $ref: '#/components/schemas/UploadResult' } } } }, '409': { $ref: '#/components/responses/TransitionRefused' }, '413': { $ref: '#/components/responses/ValidationFailed' } }
  /documents/{documentId}:
    get: { summary: Download the original (same workspace only; audited), parameters: [{ $ref: '#/components/parameters/DocumentId' }], responses: { '200': { description: File }, '404': { $ref: '#/components/responses/NotFound' } } }
    patch:
      summary: Correct the document type
      parameters: [{ $ref: '#/components/parameters/DocumentId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [documentType], properties: { documentType: { $ref: '#/components/schemas/DocumentType' } } } } } }
      responses: { '200': { description: Updated, content: { application/json: { schema: { $ref: '#/components/schemas/Document' } } } } }
  /cases/{caseId}/buyer-email:
    post:
      summary: Add pasted buyer email text as a document of type buyer-email
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [text], properties: { text: { type: string } } } } } }
      responses: { '201': { description: Added } }
  /cases/{caseId}/extractions:
    post:
      summary: Start extraction for the case's documents; refused when AI processing is off
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      responses: { '202': { description: Job started, content: { application/json: { schema: { $ref: '#/components/schemas/Job' } } } }, '409': { description: AI processing is off }, '429': { $ref: '#/components/responses/RateLimited' } }
  /jobs/{jobId}:
    get: { summary: Poll a job, parameters: [{ $ref: '#/components/parameters/JobId' }], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Job' } } } } } }
  /cases/{caseId}/values:
    get: { summary: Values with confirmation status, source and confidence, parameters: [{ $ref: '#/components/parameters/CaseId' }], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ValueList' } } } } } }
  /cases/{caseId}/values/{fieldKey}:
    put:
      summary: Confirm, correct or enter a value by hand; refused with the newer value if valueVersion is old
      parameters: [{ $ref: '#/components/parameters/CaseId' }, { $ref: '#/components/parameters/FieldKey' }]
      requestBody: { content: { application/json: { schema: { $ref: '#/components/schemas/ConfirmValueRequest' } } } }
      responses: { '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/Value' } } } }, '409': { $ref: '#/components/responses/VersionConflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /cases/{caseId}/values/bulk-confirm:
    post:
      summary: Confirm several values at once; only Unconfirmed values with confidence at or above the threshold (0.90); others are returned as skipped
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [items], properties: { items: { type: array, items: { type: object, required: [fieldKey, valueVersion], properties: { fieldKey: { type: string }, valueVersion: { type: integer } } } } } } } } }
      responses: { '200': { description: Result with confirmed and skipped lists, content: { application/json: { schema: { $ref: '#/components/schemas/BulkConfirmResult' } } } } }
  /cases/{caseId}/line-matches:
    get: { summary: PO, invoice and delivery line matches (suggested or manual), parameters: [{ $ref: '#/components/parameters/CaseId' }], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/LineMatchList' } } } } } }
    put:
      summary: Confirm, change or mark no match for one PO line
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [poLineRef, status, matchVersion], properties: { poLineRef: { type: string }, invoiceLineRef: { type: string }, deliveryLineRef: { type: string }, status: { type: string, enum: [confirmed, no-match] }, matchVersion: { type: integer } } } } } }
      responses: { '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/LineMatch' } } } }, '409': { $ref: '#/components/responses/VersionConflict' } }
  /cases/{caseId}/checks:
    post:
      summary: Run the deterministic checks; refused with the list of unconfirmed fields or unmatched lines
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      responses: { '200': { description: Check run, content: { application/json: { schema: { $ref: '#/components/schemas/CheckRun' } } } }, '409': { $ref: '#/components/responses/ChecksBlocked' } }
    get: { summary: Latest check run with stale flag, parameters: [{ $ref: '#/components/parameters/CaseId' }], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/CheckRun' } } } } } }
  /cases/{caseId}/exceptions:
    get: { summary: Exceptions with cited statements and stale flag, parameters: [{ $ref: '#/components/parameters/CaseId' }], responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { items: { type: array, items: { $ref: '#/components/schemas/CaseException' } } } } } } } } }
  /exceptions/{exceptionId}/resolution:
    put:
      summary: "Record how an exception ended (added 2026-12-22): buyer-accepted, invoice-corrected or not-an-issue, with an optional note of up to 500 characters. Any member may do it while the case is ready-for-checks, checks-complete, sent or accepted (allowedActions has resolve-exception); refused while a message awaits approval and on a closed case. Sends nothing and never changes the case state. The same resolution again changes nothing; a different one replaces it."
      parameters: [{ name: exceptionId, in: path, required: true, schema: { type: string } }]
      requestBody: { content: { application/json: { schema: { type: object, required: [outcome], properties: { outcome: { type: string, enum: [buyer-accepted, invoice-corrected, not-an-issue] }, note: { type: string, maxLength: 500 } } } } } }
      responses: { '200': { description: Resolved, content: { application/json: { schema: { $ref: '#/components/schemas/ExceptionStatus' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
    delete:
      summary: Reopen a resolved exception (added 2026-12-22); it returns to open. 409 when it is not resolved.
      parameters: [{ name: exceptionId, in: path, required: true, schema: { type: string } }]
      responses: { '200': { description: Reopened, content: { application/json: { schema: { $ref: '#/components/schemas/ExceptionStatus' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' } }
  /cases/{caseId}/drafts:
    get: { summary: List drafts, parameters: [{ $ref: '#/components/parameters/CaseId' }], responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { items: { type: array, items: { $ref: '#/components/schemas/Draft' } } } } } } } } }
    post:
      summary: Create a draft from confirmed exceptions; refused while checks are stale
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [exceptionIds], properties: { exceptionIds: { type: array, items: { type: string } }, proposedContactId: { type: string } } } } } }
      responses: { '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Draft' } } } }, '409': { $ref: '#/components/responses/Conflict' } }
  /drafts/{draftId}:
    put:
      summary: Edit a draft; refused with the newer draft if draftVersion is old; voids any open approval request
      parameters: [{ $ref: '#/components/parameters/DraftId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [subject, body, draftVersion], properties: { subject: { type: string }, body: { type: string }, proposedContactId: { type: string }, draftVersion: { type: integer }, attachmentDocumentIds: { type: array, maxItems: 5, items: { type: string }, description: Added 2026-12-27. Documents of the case that go with the message; left out keeps the present ones } } } } } }
      responses: { '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/Draft' } } } }, '409': { $ref: '#/components/responses/VersionConflict' } }
  /drafts/{draftId}/approval-requests:
    post:
      summary: Request Owner approval; moves the case to Awaiting approval
      parameters: [{ $ref: '#/components/parameters/DraftId' }]
      responses: { '201': { description: Requested, content: { application/json: { schema: { $ref: '#/components/schemas/Approval' } } } }, '409': { $ref: '#/components/responses/Conflict' } }
  /approvals:
    get: { summary: Owner lists open approval requests, responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { items: { type: array, items: { $ref: '#/components/schemas/Approval' } } } } } } }, '403': { $ref: '#/components/responses/Forbidden' } } }
  /approvals/{approvalId}:
    get:
      summary: >
        Exact message preview. The contentHash covers subject, body, attachment hashes, citations and the recipient (ADR-009), so it is computed for one recipient:
        the optional contactId query chooses it (default is the draft's proposed contact; if there is none, the buyer's only saved contact, otherwise selectedContactId is null and approve is blocked until one is chosen). A contactId that is not a saved contact of the case's buyer is answered 409 approval_blocked with reason contact_not_saved. Warnings in the preview, including contact_new_or_changed, are computed for the selected recipient. When the Owner changes the recipient in the dropdown, the interface asks again with the new contactId and
        receives the preview and hash for that recipient; approve must send that same contactId and hash.
      parameters:
        - { $ref: '#/components/parameters/ApprovalId' }
        - { name: contactId, in: query, schema: { type: string } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ApprovalPreview' } } } }, '404': { $ref: '#/components/responses/NotFound' } }
  /approvals/{approvalId}/approve:
    post:
      summary: >
        Owner approves and sends. Idempotency-Key required. The server recomputes the hash for selectedContactId and compares it with contentHash, and compares caseContentVersion with the current value.
        At most one send per approval. Same key and same body again: the original result is returned, no second send. A different key (or different body) on an approval already approved:
        409 approval_blocked with reason approval_already_used. No answer from the mail provider: sendResult unknown, never retried.
      parameters:
        - { $ref: '#/components/parameters/ApprovalId' }
        - { name: Idempotency-Key, in: header, required: true, schema: { type: string } }
      requestBody: { content: { application/json: { schema: { $ref: '#/components/schemas/ApproveRequest' } } } }
      responses: { '202': { description: Send started; poll the case for Sent, Failed or Unknown, content: { application/json: { schema: { $ref: '#/components/schemas/Approval' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '409': { $ref: '#/components/responses/ApprovalBlocked' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /approvals/{approvalId}/reject:
    post:
      summary: Owner rejects with a reason; the case returns to Checks complete
      parameters: [{ $ref: '#/components/parameters/ApprovalId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [reason], properties: { reason: { type: string } } } } } }
      responses: { '200': { description: Rejected }, '403': { $ref: '#/components/responses/Forbidden' } }
  /cases/{caseId}/timeline:
    get: { summary: Timeline events, parameters: [{ $ref: '#/components/parameters/CaseId' }], responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { items: { type: array, items: { $ref: '#/components/schemas/TimelineEvent' } } } } } } } } }
  /cases/{caseId}/email-file:
    post:
      summary: "Show what a saved email (.eml, up to 10 MB) holds: sender, date, subject, what was written apart from the messages it answers, and its files with the reason one cannot be a case document (added 2026-12-27). Fixed code, no AI; nothing is stored. senderIsContact compares the address the file claims with this buyer's contacts and proves nothing."
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file], properties: { file: { type: string, format: binary } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/EmailView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /cases/{caseId}/email-file/documents:
    post:
      summary: "Add the chosen files of a saved email to the case, each with its document type, through the same checks as any upload. The text is added separately as a reply or a buyer email."
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file, index, documentType], properties: { file: { type: string, format: binary }, index: { type: array, items: { type: integer } }, documentType: { type: array, items: { type: string, enum: [po, invoice, delivery-evidence, buyer-receipt, other] } } } } } } }
      responses: { '207': { description: Per-file result, content: { application/json: { schema: { $ref: '#/components/schemas/UploadResult' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /cases/{caseId}/replies:
    get: { summary: List the case's buyer replies, oldest first (added 2026-12-10 with the user's approval), parameters: [{ $ref: '#/components/parameters/CaseId' }], responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { items: { type: array, items: { $ref: '#/components/schemas/Reply' } } } } } } } } }
    post:
      summary: >
        Add a buyer reply as pasted text (the MVP accepts pasted text only; an uploaded reply file is out of scope here and is added as a buyer-email document instead). The reply is saved first. With AI processing on, the API layer (not Case) then calls Extraction's proposeReplyClassification and the response carries a job to poll;
        with AI off, job is null and the person classifies it by hand.
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [text], properties: { text: { type: string } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/ReplyCreated' } } } } }
  /cases/{caseId}/replies/{replyId}:
    get: { summary: Read one reply with its classification status; the interface polls it while the job from POST /replies runs, parameters: [{ $ref: '#/components/parameters/CaseId' }, { $ref: '#/components/parameters/ReplyId' }], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Reply' } } } }, '404': { $ref: '#/components/responses/NotFound' } } }
  /replies/{replyId}/classification:
    put:
      summary: Confirm or change the proposed classification
      parameters: [{ $ref: '#/components/parameters/ReplyId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [classification], properties: { classification: { type: string, enum: [correction-request, partial-acceptance, objection, acceptance, other] } } } } } }
      responses: { '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/Reply' } } } } }
  /audit-log:
    get:
      summary: "Owner reads the workspace audit log (no document contents). The log holds ids only; names of people and records are looked up while reading (one history across modules added 2026-12-25)"
      parameters:
        - { name: actorId, in: query, schema: { type: string } }
        - { name: caseId, in: query, schema: { type: string } }
        - { name: action, in: query, schema: { type: string } }
        - { name: area, in: query, schema: { $ref: '#/components/schemas/AuditArea' } }
        - { name: cursor, in: query, schema: { type: string } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/AuditPage' } } } }, '403': { $ref: '#/components/responses/Forbidden' } }
  /payments/statements:
    get:
      summary: List bank statements uploaded to this workspace, each with its reconciliation counts
      responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { items: { type: array, items: { $ref: '#/components/schemas/PaymentStatement' } } } } } } } }
    post:
      summary: Upload a bank statement CSV; parses it, reconciles every transaction against the workspace's cases (reference match, else amount-and-date within 45 days) and stores the result
      requestBody: { content: { multipart/form-data: { schema: { type: object, properties: { file: { type: string, format: binary } } } } } }
      responses: { '201': { description: Ingested, content: { application/json: { schema: { $ref: '#/components/schemas/PaymentStatementResult' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /payments/statements/{statementId}:
    get: { summary: A statement's transactions with each one's reconciliation outcome, parameters: [{ $ref: '#/components/parameters/StatementId' }], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/PaymentStatementDetail' } } } }, '404': { $ref: '#/components/responses/NotFound' } } }
  /payments/statements/{statementId}/recheck:
    post:
      summary: "Match the statement's credits again with the cases and invoices as they are now (added 2026-12-27). A case a person chose stays and only its amount is compared again; a cleared match and a split receipt are not touched. PaymentStatementDetail.outdated says beforehand how many credits would change."
      parameters: [{ $ref: '#/components/parameters/StatementId' }]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/PaymentStatementDetail' } } } }, '404': { $ref: '#/components/responses/NotFound' } }
  /payments/transactions/{transactionId}/match:
    put:
      summary: Assign, reassign or clear (null) the case on a credit transaction; the match status is recomputed from the chosen case's confirmed invoice total, never chosen by the caller. Refused for a debit.
      parameters: [{ $ref: '#/components/parameters/TransactionId' }]
      requestBody: { content: { application/json: { schema: { type: object, properties: { caseId: { type: string, nullable: true } } } } } }
      responses: { '200': { description: Resolved, content: { application/json: { schema: { $ref: '#/components/schemas/PaymentTransaction' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /payments/transactions/{transactionId}/allocations:
    put:
      summary: "Split one bank receipt across 1 to 20 cases (added 2026-12-25). A person types each part; nothing is proposed. Parts are plain digits with at most 2 decimals and may add up to less than the receipt (the rest is reported as unallocated), never more. Replaces any earlier link or split; assigning one case or clearing the match removes the split. A debit is refused."
      parameters: [{ $ref: '#/components/parameters/TransactionId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [allocations], properties: { allocations: { type: array, items: { type: object, required: [caseId, amount], properties: { caseId: { type: string }, amount: { type: string } } } } } } } } }
      responses: { '200': { description: Split, content: { application/json: { schema: { $ref: '#/components/schemas/PaymentTransaction' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /procurement/purchases:
    get:
      summary: "Purchases of this workspace, newest first, with how many quotations and orders each has (procurement added 2026-12-25)"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/PurchaseList' } } } } }
    post:
      summary: "Start a purchase: a title under which supplier quotations are compared"
      requestBody: { content: { application/json: { schema: { type: object, required: [title], properties: { title: { type: string } } } } } }
      responses: { '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/PurchaseSummary' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /procurement/vendors:
    get: { summary: "Vendors of this workspace by name, each with its orders counted by delivery outcome (counts only, never a score); a vendor is created with its first quotation", responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/VendorList' } } } } } }
  /procurement/vendors/{vendorId}:
    get: { summary: "One vendor's orders with their delivery outcome, and how its quoted price for each item moved. Facts from this workspace's records, no score or prediction. Lateness is calendar days after the order date plus the delivery days quoted; without those days nothing is called late.", parameters: [{ $ref: '#/components/parameters/VendorId' }], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/VendorView' } } } }, '404': { $ref: '#/components/responses/NotFound' } } }
  /procurement/purchases/{purchaseId}:
    get: { summary: "Quotations side by side, and every order checked against its quotation. Computed on read with exact decimals; it states facts and gaps and never recommends a vendor. A price is lowest only among valid quotations with the same unit and quantity; a total only when, besides, every item is quoted by all and tax and freight are stated.", parameters: [{ $ref: '#/components/parameters/PurchaseId' }], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/PurchaseView' } } } }, '404': { $ref: '#/components/responses/NotFound' } } }
  /procurement/line-drafts:
    post:
      summary: "Read priced lines from the table of a PDF, PNG or JPEG (added 2026-12-25). Fixed code on this machine, no AI. Nothing is saved: a person checks the lines and adds them as a CSV of lines. A value in doubt is blank with the reason in check; lines inside the table that are not items are in notRead."
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file], properties: { file: { type: string, format: binary } } } } } }
      responses: { '200': { description: Read, content: { application/json: { schema: { $ref: '#/components/schemas/LineDraft' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /procurement/purchases/{purchaseId}/quotations:
    post:
      summary: "Add a supplier quotation: a CSV of lines (item, quantity and unit price; description, unit and tax rate when present) and typed terms. A row that cannot be read exactly refuses the whole file. Blank validUntil, deliveryDays or freight means not stated, not zero. One live quotation per vendor and at most 10 per purchase. Returns the purchase."
      parameters: [{ $ref: '#/components/parameters/PurchaseId' }]
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file, vendorName, reference, quotedOn], properties: { file: { type: string, format: binary }, vendorName: { type: string }, reference: { type: string }, quotedOn: { type: string }, validUntil: { type: string }, deliveryDays: { type: string }, freight: { type: string } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/PurchaseView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /procurement/quotations/{quotationId}:
    delete:
      summary: "Remove a quotation (kept with who and when, no longer compared). 409 while an order is checked against it. Returns the purchase."
      parameters: [{ $ref: '#/components/parameters/QuotationId' }]
      responses: { '200': { description: Removed, content: { application/json: { schema: { $ref: '#/components/schemas/PurchaseView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' } }
  /procurement/quotations/{quotationId}/orders:
    post:
      summary: "Check the workspace's own purchase order (same CSV format) against this quotation. Exact, no tolerance; findings say what differs, never who is wrong, and are recomputed on every read. An order number is used once per workspace. Returns the purchase."
      parameters: [{ $ref: '#/components/parameters/QuotationId' }]
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file, reference, orderedOn], properties: { file: { type: string, format: binary }, reference: { type: string }, orderedOn: { type: string } } } } } }
      responses: { '201': { description: Checked, content: { application/json: { schema: { $ref: '#/components/schemas/PurchaseView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /procurement/orders/{orderId}:
    delete:
      summary: "Remove a purchase order added by mistake (kept with who and when). 409 while deliveries are recorded on it. Returns the purchase."
      parameters: [{ $ref: '#/components/parameters/OrderId' }]
      responses: { '200': { description: Removed, content: { application/json: { schema: { $ref: '#/components/schemas/PurchaseView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' } }
  /procurement/orders/{orderId}/receipts:
    post:
      summary: "Record goods received against an order; an order may have several deliveries. A person types each quantity, nothing is proposed. receivedOn is from the order date up to today in India time; each item is named once, as on the order; more than was ordered is accepted and shown. Returns the purchase."
      parameters: [{ $ref: '#/components/parameters/OrderId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [receivedOn, lines], properties: { receivedOn: { type: string }, reference: { type: string, nullable: true }, lines: { type: array, items: { type: object, required: [item, quantity], properties: { item: { type: string }, quantity: { type: string } } } } } } } } }
      responses: { '201': { description: Recorded, content: { application/json: { schema: { $ref: '#/components/schemas/PurchaseView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /procurement/receipts/{receiptId}:
    delete:
      summary: "Remove a delivery recorded by mistake (kept with who and when). Returns the purchase."
      parameters: [{ $ref: '#/components/parameters/ReceiptId' }]
      responses: { '200': { description: Removed, content: { application/json: { schema: { $ref: '#/components/schemas/PurchaseView' } } } }, '404': { $ref: '#/components/responses/NotFound' } }
  /orders:
    get:
      summary: "Customer orders with what needs attention first, longest late first (order fulfilment added 2026-12-25). Every reason is a fact true today with its days or quantity; there is no risk score. state unknown means no promised date was recorded."
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SalesOrderList' } } } } }
    post:
      summary: "Add a customer order: a CSV of lines (item and quantity; description and unit when present), the buyer, its order number and dates. A blank dueOn means not stated. An order number is used once per buyer."
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file, buyerId, reference, orderedOn], properties: { file: { type: string, format: binary }, buyerId: { type: string }, reference: { type: string }, orderedOn: { type: string }, dueOn: { type: string } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/SalesOrderView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /orders/tally-drafts:
    post:
      summary: "Read the sales orders in an XML file exported by Tally (added 2026-12-25). Nothing is saved: a person chooses the orders and each is added through POST /orders. buyerId is the buyer with the party's name, or null. An order that cannot be read exactly carries the reason in problem."
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file], properties: { file: { type: string, format: binary } } } } } }
      responses: { '200': { description: Read, content: { application/json: { schema: { $ref: '#/components/schemas/TallyDraft' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /orders/{salesOrderId}:
    get:
      summary: "One customer order: lines with what was dispatched and delivered, planned steps, material readiness, the purchase orders it waits for, and invoice cases with the same buyer and order number"
      parameters: [{ $ref: '#/components/parameters/SalesOrderId' }]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SalesOrderView' } } } }, '404': { $ref: '#/components/responses/NotFound' } }
    delete:
      summary: "Remove an order added by mistake (kept with who and when)"
      parameters: [{ $ref: '#/components/parameters/SalesOrderId' }]
      responses: { '204': { description: Removed }, '404': { $ref: '#/components/responses/NotFound' } }
  /orders/{salesOrderId}/plan:
    put:
      summary: "Replace the promised date and the planned steps. Planned dates are on or after the order date; done dates are up to today in India time."
      parameters: [{ $ref: '#/components/parameters/SalesOrderId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [milestones], properties: { dueOn: { type: string, nullable: true }, milestones: { type: array, items: { type: object, required: [kind], properties: { kind: { type: string }, dueOn: { type: string, nullable: true }, doneOn: { type: string, nullable: true } } } } } } } } }
      responses: { '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/SalesOrderView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /orders/{salesOrderId}/assignee:
    put:
      summary: "Say who is responsible for the order; null clears it. Any member may take it or clear it; naming someone else needs manage-users. The person must be an active member of the workspace, and every member can see their email on the order."
      parameters: [{ $ref: '#/components/parameters/SalesOrderId' }]
      requestBody: { content: { application/json: { schema: { type: object, properties: { userId: { type: string, nullable: true } } } } } }
      responses: { '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/SalesOrderView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '404': { $ref: '#/components/responses/NotFound' } }
  /orders/{salesOrderId}/dispatches:
    post:
      summary: "Record goods sent to the buyer; an order may have several dispatches. Quantities are typed, more than was ordered is accepted and shown."
      parameters: [{ $ref: '#/components/parameters/SalesOrderId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [dispatchedOn, lines], properties: { dispatchedOn: { type: string }, reference: { type: string, nullable: true }, lines: { type: array, items: { type: object, required: [item, quantity], properties: { item: { type: string }, quantity: { type: string } } } } } } } } }
      responses: { '201': { description: Recorded, content: { application/json: { schema: { $ref: '#/components/schemas/SalesOrderView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /orders/{salesOrderId}/dispatches/{dispatchId}:
    delete:
      summary: "Remove a dispatch recorded by mistake (kept with who and when)"
      parameters: [{ $ref: '#/components/parameters/SalesOrderId' }, { $ref: '#/components/parameters/DispatchId' }]
      responses: { '200': { description: Removed, content: { application/json: { schema: { $ref: '#/components/schemas/SalesOrderView' } } } }, '404': { $ref: '#/components/responses/NotFound' } }
  /orders/{salesOrderId}/dispatches/{dispatchId}/delivery:
    put:
      summary: "Record when a dispatch reached the buyer and the proof seen; a null date takes it back. Without it a dispatch is never called delivered."
      parameters: [{ $ref: '#/components/parameters/SalesOrderId' }, { $ref: '#/components/parameters/DispatchId' }]
      requestBody: { content: { application/json: { schema: { type: object, properties: { deliveredOn: { type: string, nullable: true }, reference: { type: string, nullable: true } } } } } }
      responses: { '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/SalesOrderView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /orders/{salesOrderId}/materials:
    post:
      summary: "Import a material list: a CSV of item, needed and available, and the date it was true. The latest import counts. Goods linked purchase orders received after that date are added; what they still owe is coming; the rest is short. Once a person records the material as ready on or after that date (settledOn), the list raises no reason."
      parameters: [{ $ref: '#/components/parameters/SalesOrderId' }]
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file, asOf], properties: { file: { type: string, format: binary }, asOf: { type: string } } } } } }
      responses: { '201': { description: Imported, content: { application/json: { schema: { $ref: '#/components/schemas/SalesOrderView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /orders/{salesOrderId}/supplies:
    put:
      summary: "Replace the purchase orders this order waits for (up to 20)"
      parameters: [{ $ref: '#/components/parameters/SalesOrderId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [orderIds], properties: { orderIds: { type: array, items: { type: string } } } } } } }
      responses: { '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/SalesOrderView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /signals:
    get:
      summary: "Stock and capacity against customer orders (inventory and production signals added 2026-12-25). Material is shared by promised date: the latest stock count and everything received after it go to the earliest promise first, and what a purchase order still owes is shared among the orders linked to it, so nothing is counted twice. For each work centre, all hours promised by a date are compared with the hours it works up to that date. Nothing is scheduled, reserved or predicted; what could not be checked is listed under unknowns."
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SignalsView' } } } } }
  /signals/stock:
    post:
      summary: "Import a stock count: a CSV of item and quantity (unit, description and location when present) and the date it was true. The last import counts. Rows of one item in several locations add up."
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file, asOf], properties: { file: { type: string, format: binary }, asOf: { type: string } } } } } }
      responses: { '201': { description: Imported, content: { application/json: { schema: { $ref: '#/components/schemas/SignalsView' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /signals/work:
    post:
      summary: "Import a production work list: a CSV of order (the buyer's order number), work centre and hours left (buyer when present) and the date it was true. The last import counts. A row that fits no order, or several, is listed and not guessed."
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file, asOf], properties: { file: { type: string, format: binary }, asOf: { type: string } } } } } }
      responses: { '201': { description: Imported, content: { application/json: { schema: { $ref: '#/components/schemas/SignalsView' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /signals/hours:
    put:
      summary: "Say how many hours a day and days a week (from Monday) a work centre works; null hours take the statement back. Without it the centre is never called short."
      requestBody: { content: { application/json: { schema: { type: object, required: [centre], properties: { centre: { type: string }, hoursPerDay: { type: string, nullable: true }, daysPerWeek: { type: integer, minimum: 1, maximum: 7, default: 6 } } } } } }
      responses: { '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/SignalsView' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /compliance/records:
    get:
      summary: "Records the workspace said it must hold (compliance document readiness added 2026-12-25), its own or a supplier's, with their copies and where each stands today in India time: missing, expired, not-started, unknown (no end date recorded), expiring (within the record's own reminder days) or valid. A renewal that follows without a gap extends the cover. DueFlow states no legal requirement."
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/RecordsView' } } } } }
    post:
      summary: "Name a record to follow; an empty vendorName means the workspace itself"
      requestBody: { content: { application/json: { schema: { type: object, required: [name], properties: { name: { type: string }, vendorName: { type: string }, remindDays: { type: integer, minimum: 1, maximum: 365, default: 30 } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/RecordsView' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /compliance/records/{requiredId}:
    delete:
      summary: "Stop following a record; its copies are removed and their files deleted (rows kept with who and when)"
      parameters: [{ name: requiredId, in: path, required: true, schema: { type: string } }]
      responses: { '200': { description: Removed, content: { application/json: { schema: { $ref: '#/components/schemas/RecordsView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' } }
  /compliance/records/{requiredId}/copies:
    post:
      summary: "Add a copy: a PDF, PNG or JPEG and the number and dates a person read on it. Dates may be left out; noExpiry says that it does not end."
      parameters: [{ name: requiredId, in: path, required: true, schema: { type: string } }]
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file], properties: { file: { type: string, format: binary }, number: { type: string }, validFrom: { type: string }, expiresOn: { type: string }, noExpiry: { type: boolean } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/RecordsView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /compliance/copies/{copyId}:
    delete:
      summary: "Remove a copy; its file is deleted"
      parameters: [{ name: copyId, in: path, required: true, schema: { type: string } }]
      responses: { '200': { description: Removed, content: { application/json: { schema: { $ref: '#/components/schemas/RecordsView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' } }
  /compliance/copies/{copyId}/file:
    get:
      summary: "Download a copy; the reading is audited"
      parameters: [{ name: copyId, in: path, required: true, schema: { type: string } }]
      responses: { '200': { description: The file }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' } }
  /compliance/cases:
    get:
      summary: "Cases with a missing document, references or dates that do not agree, an invoice number or file also used on another case, or open exceptions of the last check run. from and to limit by invoice date; a case without a known one is always kept. unconfirmed marks a finding that rests on a value AI read and nobody confirmed; unread lists what could not be compared."
      parameters: [{ name: from, in: query, schema: { type: string } }, { name: to, in: query, schema: { type: string } }]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/CasesView' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /compliance/case-documents:
    put:
      summary: "Choose which documents every case should hold (po, invoice, delivery-evidence, buyer-receipt); until someone chooses, all four are looked for"
      requestBody: { content: { application/json: { schema: { type: object, required: [documents], properties: { documents: { type: array, items: { type: string } } } } } } }
      responses: { '204': { description: Saved }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /compliance/pack:
    get:
      summary: "Exception pack of a period for an accountant: a ZIP of CSV lists (cases, findings, records, files) and the originals of cases with something to look at, up to 100 MB; what is left out is named. Amounts only when a person confirmed them. No tax or legal conclusion. The download and each original in it are audited."
      parameters: [{ name: from, in: query, schema: { type: string } }, { name: to, in: query, schema: { type: string } }]
      responses: { '200': { description: ZIP file }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /sources:
    get:
      summary: "Linked sheets of the workspace and how their last reading went. The link itself is never sent back, only its host"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SourcesView' } } } } }
    post:
      summary: "Owner only. Link a Google Sheet or a CSV file on the public web, over https, as the stock count or the work list. It is read at once and kept only when it can be imported"
      requestBody: { content: { application/json: { schema: { type: object, required: [name, kind, url], properties: { name: { type: string, maxLength: 80 }, kind: { type: string, enum: [stock, work] }, url: { type: string, maxLength: 2000 } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/SourcesView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /sources/{sourceId}:
    delete:
      summary: "Owner only. Remove the link; what was imported from it stays"
      parameters: [{ name: sourceId, in: path, required: true, schema: { type: string } }]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SourcesView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '404': { $ref: '#/components/responses/NotFound' } }
  /sources/{sourceId}/daily:
    put:
      summary: "Owner only. Read this sheet once a day, from 06:00 India time, or stop doing so (added 2026-12-27). Off until turned on. A reading by itself follows the same rules as one somebody asked for, and is audited without an actor"
      parameters: [{ name: sourceId, in: path, required: true, schema: { type: string } }]
      requestBody: { content: { application/json: { schema: { type: object, required: [daily], properties: { daily: { type: boolean } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SourcesView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '404': { $ref: '#/components/responses/NotFound' } }
  /sources/{sourceId}/read:
    post:
      summary: "Read the sheet again. Unchanged rows are not imported again, so an old count does not look new. A failed reading is said in lastDetail and changes nothing else"
      parameters: [{ name: sourceId, in: path, required: true, schema: { type: string } }]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SourcesView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections:
    get:
      summary: "Accounts outside DueFlow this workspace is connected to (added 2026-12-28), and which kinds this server can connect. The keys are kept encrypted and are never sent back"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectionsView' } } } } }
  /connections/{kind}:
    delete:
      summary: "Owner only. Forget the keys; what was imported stays. Zoho is told that its key is no longer needed"
      parameters: [{ name: kind, in: path, required: true, schema: { type: string } }]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectionsView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '409': { $ref: '#/components/responses/Conflict' } }
  /connections/zoho/sign-in:
    post:
      summary: "Owner only. The page at Zoho where the person agrees that DueFlow may read. Only read permissions are asked for"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SignInPage' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '409': { $ref: '#/components/responses/Conflict' } }
  /connections/zoho:
    post:
      summary: "Owner only. The code Zoho sent the person back with. The state must be the one made for this person and workspace within the last 15 minutes"
      requestBody: { content: { application/json: { schema: { type: object, required: [code, state], properties: { code: { type: string }, state: { type: string }, location: { type: string, default: in } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectionsView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /connections/zoho/organisations:
    get:
      summary: "Owner only. The companies this Zoho account can open"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/OutsideCompaniesOfAccount' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '409': { $ref: '#/components/responses/Conflict' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections/zoho/organisation:
    put:
      summary: "Owner only. Read from another company of the same account"
      requestBody: { content: { application/json: { schema: { type: object, required: [organisationId], properties: { organisationId: { type: string } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectionsView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections/zoho/orders:
    get:
      summary: "The newest 200 sales orders in Zoho Books, without drafts and cancelled ones. Nothing is saved"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/OutsideOrders' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections/zoho/orders/drafts:
    post:
      summary: "Up to 20 of them with their lines, read again from Zoho, in the form a Tally file is read into. Nothing is saved: each is added through POST /orders"
      requestBody: { content: { application/json: { schema: { type: object, required: [orderIds], properties: { orderIds: { type: array, minItems: 1, maxItems: 20, items: { type: string } } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/TallyDraft' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections/zoho/stock:
    post:
      summary: "Import the stock on hand of every active item as a new stock count, true today. An item Zoho keeps no count of is left out and counted, never taken as zero"
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/OutsideStockAdded' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections/zoho/companies/{kind}:
    parameters: [{ name: kind, in: path, required: true, schema: { type: string, enum: [customer, vendor] } }]
    get:
      summary: "Customers or vendors in Zoho Books, and which are buyers or suppliers here already"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/OutsideCompanies' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '429': { $ref: '#/components/responses/RateLimited' } }
    post:
      summary: "Add up to 50 of them as buyers (with the main contact Zoho names) or as suppliers. A name that is here already is skipped and said"
      requestBody: { content: { application/json: { schema: { type: object, required: [contactIds], properties: { contactIds: { type: array, minItems: 1, maxItems: 50, items: { type: string } } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/OutsideCompaniesAdded' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections/zoho/invoices:
    get:
      summary: "The newest 200 invoices in Zoho Books, without drafts and cancelled ones"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/OutsideInvoices' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections/zoho/invoices/{invoiceId}/case:
    post:
      summary: "Create a case for one of them with the invoice's own PDF in it. Its values are read and confirmed as for any upload. An invoice number the buyer has a case for is refused"
      parameters: [{ name: invoiceId, in: path, required: true, schema: { type: string } }]
      requestBody: { content: { application/json: { schema: { type: object, required: [buyerId, poReference], properties: { buyerId: { type: string }, poReference: { type: string } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/OutsideCaseAdded' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections/razorpay:
    post:
      summary: "Owner only. Connect Razorpay with a key made in its dashboard. The key is tried first and kept, encrypted, only when Razorpay takes it"
      requestBody: { content: { application/json: { schema: { type: object, required: [keyId, keySecret], properties: { keyId: { type: string }, keySecret: { type: string, format: password } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectionsView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /connections/{kind}/receipts:
    parameters: [{ name: kind, in: path, required: true, schema: { type: string, enum: [zoho, razorpay] } }]
    get:
      summary: "Money received in one month according to the account. state says whether a receipt is here already, or one of the same amount from about that day is. Nothing is saved"
      parameters: [{ name: month, in: query, required: true, schema: { type: string, example: 2026-12 } }]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/OutsideReceipts' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
    post:
      summary: "Add the chosen ones, read again from the account, beside the bank statements and compared with the cases in the same way. A receipt that is here already is never added twice"
      requestBody: { content: { application/json: { schema: { type: object, required: [month, receiptIds], properties: { month: { type: string }, receiptIds: { type: array, minItems: 1, maxItems: 500, items: { type: string } } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/OutsideReceiptsAdded' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections/gst-check:
    post:
      summary: "Owner only. Connect the business's own Cashfree account, which checks GST numbers. The keys are kept encrypted and first tried with the first check, because every check costs money"
      requestBody: { content: { application/json: { schema: { type: object, required: [clientId, clientSecret], properties: { clientId: { type: string }, clientSecret: { type: string, format: password } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectionsView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /gst-numbers/{kind}/{companyId}:
    parameters: [{ name: kind, in: path, required: true, schema: { type: string, enum: [buyer, vendor] } }, { name: companyId, in: path, required: true, schema: { type: string } }]
    put:
      summary: "Keep a GST number whose check character fits; an empty one takes it away. What the register said about the number before goes with it"
      requestBody: { content: { application/json: { schema: { type: object, required: [gstNumber], properties: { gstNumber: { type: string } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/GstNumberView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /gst-numbers/{kind}/{companyId}/check:
    parameters: [{ name: kind, in: path, required: true, schema: { type: string, enum: [buyer, vendor] } }, { name: companyId, in: path, required: true, schema: { type: string } }]
    post:
      summary: "Ask the GST register about the number, through the connected Cashfree account. Only the number is sent"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/GstNumberView' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /documents/{documentId}/e-invoice:
    parameters: [{ $ref: '#/components/parameters/DocumentId' }]
    get:
      summary: "Read the signed QR code of an e-invoice from its PDF, say whether the government signed it, and set it beside what the case holds. Nothing is saved. code is null when the PDF has none"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/EInvoiceReading' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections/mailbox:
    post:
      summary: "Owner only. Connect a mailbox over encrypted IMAP (port 993, public servers only) with an app password. It is opened once first and kept, encrypted, only when that works"
      requestBody: { content: { application/json: { schema: { type: object, required: [host, address, password], properties: { host: { type: string }, address: { type: string, format: email }, password: { type: string, format: password } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectionsView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /cases/{caseId}/mailbox:
    parameters: [{ $ref: '#/components/parameters/CaseId' }]
    get:
      summary: "The newest messages in the inbox of the last 180 days sent by the saved contacts of this case's buyer, and no others. The mailbox is only read and nothing is saved"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/MailboxMessages' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /cases/{caseId}/mailbox/{messageId}:
    parameters: [{ $ref: '#/components/parameters/CaseId' }, { name: messageId, in: path, required: true, schema: { type: integer } }]
    get:
      summary: "One such message as an email file, for the routes that read a saved email. 404 when somebody else sent it"
      responses: { '200': { description: The message, content: { application/octet-stream: { schema: { type: string, format: binary } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /connections/tally:
    post:
      summary: "Owner only. Make the key of the program that runs beside Tally. It is shown this once, only its hash is kept, and the key before stops working. The key can do one thing: hand in what Tally answered"
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/TallyKey' } } } }, '403': { $ref: '#/components/responses/Forbidden' } }
  /connections/tally/program:
    get:
      summary: "The program itself, one Python file. It asks Tally on its own computer and sends the answer; DueFlow never connects to Tally"
      responses: { '200': { description: The program, content: { text/x-python: { schema: { type: string } } } } }
  /connections/tally/sent:
    get:
      summary: "What Tally sent last and nobody has to use"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/TallySent' } } } } }
  /connections/tally/stock:
    post:
      summary: "The stock Tally sent becomes the newest stock count, true on the day it was sent"
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/StockAdded' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /connections/tally/orders/drafts:
    post:
      summary: "The sales orders Tally sent, shown before any is added. Nothing is saved"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/TallyDraft' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /tally/{kind}:
    parameters: [{ name: kind, in: path, required: true, schema: { type: string, enum: [stock, orders] } }]
    post:
      summary: "For the program beside Tally: hand in what Tally answered, up to 10 MB. No session; Authorization carries the key as a bearer token. The newest of each kind is kept, encrypted, and changes nothing until a person uses it"
      security: []
      requestBody: { content: { application/octet-stream: { schema: { type: string, format: binary } } } }
      responses: { '201': { description: Kept, content: { application/json: { schema: { $ref: '#/components/schemas/TallyReceived' } } } }, '401': { description: The key is not valid }, '422': { $ref: '#/components/responses/ValidationFailed' }, '429': { $ref: '#/components/responses/RateLimited' } }
  /knowledge/documents:
    get:
      summary: "The company's own documents (company knowledge added 2026-12-25): waiting for approval, approved or replaced, and what this person may do. A document for Owners is not shown to anyone else."
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/LibraryView' } } } } }
    post:
      summary: "Add a PDF, PNG or JPEG (up to 200 pages, 5 of them scans). Its text is read on this server, without AI. It is searched only after an Owner approved it. Only an Owner may choose the audience owners."
      requestBody: { content: { multipart/form-data: { schema: { type: object, required: [file, title, kind], properties: { file: { type: string, format: binary }, title: { type: string }, kind: { type: string, enum: [policy, procedure, other] }, audience: { type: string, enum: [everyone, owners], default: everyone } } } } } }
      responses: { '201': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/LibraryView' } } } }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /knowledge/documents/{documentId}:
    delete:
      summary: "Owner only. Delete the file and its text; who removed it and when is kept."
      parameters: [{ name: documentId, in: path, required: true, schema: { type: string } }]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/LibraryView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '404': { $ref: '#/components/responses/NotFound' } }
  /knowledge/documents/{documentId}/approval:
    post:
      summary: "Owner only. From now on the document is searched, in place of an approved one of the same title, which is kept as replaced."
      parameters: [{ name: documentId, in: path, required: true, schema: { type: string } }]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/LibraryView' } } } }, '403': { $ref: '#/components/responses/Forbidden' }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' } }
  /knowledge/documents/{documentId}/file:
    get:
      summary: "The original file; the download is audited"
      parameters: [{ name: documentId, in: path, required: true, schema: { type: string } }]
      responses: { '200': { description: The file }, '404': { $ref: '#/components/responses/NotFound' } }
  /knowledge/search:
    post:
      summary: "Find the passage of an approved document this person may open, or the past resolution of a case, that holds more than half of the words asked for. Quotes the source word for word with its page, names the words found nowhere and says how much was searched; nothing found is said as such. No AI."
      requestBody: { content: { application/json: { schema: { type: object, required: [question], properties: { question: { type: string, maxLength: 200 } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SearchView' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /ask:
    post:
      summary: "Answer a question in plain words from the records of this workspace (added 2026-12-27). A closed set of questions recognised by fixed rules, no AI and nothing sent outside: every word must be accounted for, else answer is null and notUnderstood names the words, or the records that all fit. An answer is a sentence, notes on what is unknown or not covered, and up to 20 of the records behind it."
      requestBody: { content: { application/json: { schema: { type: object, required: [question], properties: { question: { type: string, minLength: 1, maxLength: 200 } } } } } }
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/AskView' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /ask/examples:
    get:
      summary: "The questions that can be asked, with names from this workspace's records"
      responses: { '200': { description: OK, content: { application/json: { schema: { type: object, properties: { examples: { type: array, items: { type: string } } } } } } } }
  /insights/inbox:
    get:
      summary: "What waits for a person in every module (business intelligence added 2026-12-25): customer orders with their reasons, cases with an open exception of the last check run, a message to approve or a send with no known result, bank credits without an invoice that nobody decided about, overdue supplier orders and records that are not valid. No score across them."
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/InboxView' } } } } }
  /insights/patterns:
    get:
      summary: "What the recorded history shows, each figure with its records: per customer the confirmed totals, share, amount due, median days from invoice to full payment (null below minHistory paid invoices) and invoices with exceptions; items whose last two purchase-order prices differ; bought material at the last price against the confirmed taxable value of orders dispatched in full, or why an order has no figure; and what went wrong in two or more records, out of how many. No AI and no prediction. Since 2026-12-27 a period narrows it: invoices by their date, prices by the order that changed them, margins by the day the order was sent in full, repeats by the day due (or the invoice's date); cash is always as of today, and undated counts the cases no period can claim. The financial year is April to March."
      parameters: [{ name: period, in: query, required: false, schema: { type: string, enum: [all, this-month, last-month, last-3-months, this-year, last-year], default: all } }]
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/PatternsView' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /insights/trends:
    get:
      summary: "The last twelve months, oldest first (added 2026-12-27): confirmed totals by invoice date, bank receipts linked to a case by the day they came in, and how many supplier and customer orders came due and were late. No AI and no prediction."
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/TrendsView' } } } } }
  /procurement/orders:
    get:
      summary: "Every purchase order with its vendor and how its delivery stands, newest first"
      responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/PlacedOrderList' } } } } }
  /payments/receivables:
    get: { summary: "What every case is owed and for how long (added 2026-12-22). Read-only; five queries whatever the number of cases. ageDays is whole days since the confirmed invoice date, today taken in India time (+05:30), given only while money is still due; it is elapsed time, never a due date (MSMED dates are out of scope). The summary always covers every case except one being deleted; status only narrows items. Sorted longest-owed first.", parameters: [{ name: status, in: query, required: false, schema: { type: string, enum: [unpaid, part-paid, paid, settled, overpaid, total-unknown] } }], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Receivables' } } } }, '422': { $ref: '#/components/responses/ValidationFailed' } } }
  /cases/{caseId}/payments:
    get: { summary: "What the bank says about one case (added 2026-12-22): every credit linked to it by reconciliation or by a person, and its payment status computed from the confirmed invoice total (exact decimals, no tolerance; total-unknown when there is no confirmed total). Since 2026-12-25 it also lists the case's adjustments, which reduce outstanding; settled means cleared partly or wholly by them", parameters: [{ $ref: '#/components/parameters/CaseId' }], responses: { '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/CasePayments' } } } }, '404': { $ref: '#/components/responses/NotFound' } } }
  /cases/{caseId}/adjustments:
    post:
      summary: "Record a credit note, TDS or buyer deduction (added 2026-12-25). A person types it; nothing is computed or proposed. Any member, in any case state except while the case is being deleted; it never changes the case state or content version and sends nothing. amount is plain digits with at most 2 decimals; date is not after today in India time; together the adjustments may not pass a confirmed invoice total. 409 when the same kind, amount, date and reference is already recorded. Returns the case's payments view."
      parameters: [{ $ref: '#/components/parameters/CaseId' }]
      requestBody: { content: { application/json: { schema: { type: object, required: [kind, amount, date], properties: { kind: { type: string, enum: [credit-note, tds, buyer-deduction] }, amount: { type: string }, date: { type: string, format: date }, reference: { type: string, nullable: true, maxLength: 100 }, note: { type: string, nullable: true, maxLength: 500 } } } } } }
      responses: { '201': { description: Recorded, content: { application/json: { schema: { $ref: '#/components/schemas/CasePayments' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' }, '422': { $ref: '#/components/responses/ValidationFailed' } }
  /cases/{caseId}/adjustments/{adjustmentId}:
    delete:
      summary: "Remove an adjustment recorded by mistake (added 2026-12-25). The row is kept with who removed it and when, but no longer counts or is listed. Returns the case's payments view."
      parameters: [{ $ref: '#/components/parameters/CaseId' }, { name: adjustmentId, in: path, required: true, schema: { type: string } }]
      responses: { '200': { description: Removed, content: { application/json: { schema: { $ref: '#/components/schemas/CasePayments' } } } }, '404': { $ref: '#/components/responses/NotFound' }, '409': { $ref: '#/components/responses/Conflict' } }
components:
  securitySchemes:
    sessionCookie: { type: apiKey, in: cookie, name: dueflow_session }
    csrfToken: { type: apiKey, in: header, name: X-CSRF-Token, description: required on POST, PUT, PATCH and DELETE except the unauthenticated routes }
  parameters:
    CaseId: { name: caseId, in: path, required: true, schema: { type: string } }
    DocumentId: { name: documentId, in: path, required: true, schema: { type: string } }
    DraftId: { name: draftId, in: path, required: true, schema: { type: string } }
    ApprovalId: { name: approvalId, in: path, required: true, schema: { type: string } }
    JobId: { name: jobId, in: path, required: true, schema: { type: string } }
    FieldKey: { name: fieldKey, in: path, required: true, schema: { type: string } }
    BuyerId: { name: buyerId, in: path, required: true, schema: { type: string } }
    ContactId: { name: contactId, in: path, required: true, schema: { type: string } }
    UserId: { name: userId, in: path, required: true, schema: { type: string } }
    InviteId: { name: inviteId, in: path, required: true, schema: { type: string } }
    ReplyId: { name: replyId, in: path, required: true, schema: { type: string } }
    StatementId: { name: statementId, in: path, required: true, schema: { type: string } }
    PurchaseId: { name: purchaseId, in: path, required: true, schema: { type: string } }
    QuotationId: { name: quotationId, in: path, required: true, schema: { type: string } }
    OrderId: { name: orderId, in: path, required: true, schema: { type: string } }
    VendorId: { name: vendorId, in: path, required: true, schema: { type: string } }
    ReceiptId: { name: receiptId, in: path, required: true, schema: { type: string } }
    SalesOrderId: { name: salesOrderId, in: path, required: true, schema: { type: string } }
    DispatchId: { name: dispatchId, in: path, required: true, schema: { type: string } }
    TransactionId: { name: transactionId, in: path, required: true, schema: { type: string } }
  requestBodies:
    Signup: { content: { application/json: { schema: { type: object, required: [email, password, workspaceName], properties: { email: { type: string, format: email }, password: { type: string }, workspaceName: { type: string } } } } } }
  responses:
    ValidationFailed: { description: Input failed validation, content: { application/json: { schema: { $ref: '#/components/schemas/Error' } } } }
    Unauthenticated: { description: Not signed in or session expired, content: { application/json: { schema: { $ref: '#/components/schemas/Error' } } } }
    Forbidden: { description: Role not allowed; the attempt is logged, content: { application/json: { schema: { $ref: '#/components/schemas/Error' } } } }
    NotFound: { description: Not found or in another workspace, content: { application/json: { schema: { $ref: '#/components/schemas/Error' } } } }
    Conflict: { description: Request conflicts with current state, content: { application/json: { schema: { $ref: '#/components/schemas/Error' } } } }
    VersionConflict: { description: A newer version exists; details carry the current value, content: { application/json: { schema: { $ref: '#/components/schemas/Error' } } } }
    TransitionRefused: { description: Transition or change not allowed in this state, content: { application/json: { schema: { $ref: '#/components/schemas/Error' } } } }
    ChecksBlocked: { description: Unconfirmed money-affecting values or unmatched lines; details list each field or line, content: { application/json: { schema: { $ref: '#/components/schemas/Error' } } } }
    ApprovalBlocked: { description: Stale checks, unconfirmed cited value, changed content or contentVersion, or an unchecked new contact; details name the reason, content: { application/json: { schema: { $ref: '#/components/schemas/Error' } } } }
    RateLimited: { description: Too many requests; Retry-After header says when, content: { application/json: { schema: { $ref: '#/components/schemas/Error' } } } }
  schemas:
    Error:
      type: object
      required: [error]
      properties:
        error:
          type: object
          required: [code, message]
          properties:
            code: { type: string, enum: [validation_failed, unauthenticated, forbidden, not_found, conflict, version_conflict, transition_refused, checks_blocked, approval_blocked, rate_limited, payload_too_large, unsupported_type, server_error] }
            message: { type: string }
            details: { type: object, additionalProperties: true, description: 'checks_blocked carries ChecksBlockedDetails, approval_blocked carries ApprovalBlockedDetails, version_conflict carries VersionConflictDetails; forbidden may carry reason csrf_invalid' }
            requestId: { type: string }
    Role: { type: string, enum: [accounts-executive, owner] }
    Me:
      type: object
      required: [userId, email, role, workspaceId, aiProcessingEnabled]
      properties: { userId: { type: string }, email: { type: string }, role: { $ref: '#/components/schemas/Role' }, workspaceId: { type: string }, aiProcessingEnabled: { type: boolean }, csrfToken: { type: string }, workspaceName: { type: string }, name: { type: string, nullable: true }, signInMethods: { type: array, items: { type: string, enum: [password, google] } }, erasedAt: { type: string, format: date-time, nullable: true }, allowedActions: { type: array, items: { type: string, enum: [manage-workspace, manage-sources] } }, workspaces: { type: array, items: { $ref: '#/components/schemas/WorkspaceChoice' } }, invitations: { type: array, items: { $ref: '#/components/schemas/Invitation' } } }
    WorkspaceChoice: { type: object, required: [workspaceId, name, role], properties: { workspaceId: { type: string }, name: { type: string }, role: { $ref: '#/components/schemas/Role' }, erasedAt: { type: string, format: date-time, nullable: true }, mayRestore: { type: boolean } } }
    SourcesView: { type: object, required: [sources], properties: { sources: { type: array, items: { $ref: '#/components/schemas/Source' } } } }
    Source: { type: object, required: [sourceId, name, kind, host, lastReadAt, lastOutcome, daily], properties: { daily: { type: boolean }, sourceId: { type: string }, name: { type: string }, kind: { type: string, enum: [stock, work] }, host: { type: string }, lastReadAt: { type: string, format: date-time }, lastOutcome: { type: string, enum: [imported, unchanged, failed] }, lastDetail: { type: string, nullable: true } } }
    ConnectionsView: { type: object, required: [connections, available], properties: { connections: { type: array, items: { $ref: '#/components/schemas/Connection' } }, available: { type: array, items: { type: string } } } }
    Connection: { type: object, required: [kind, label, addedAt, lastUsedAt, lastProblem], properties: { kind: { type: string }, label: { type: string }, addedAt: { type: string, format: date-time }, lastUsedAt: { type: string, format: date-time, nullable: true }, lastProblem: { type: string, nullable: true } } }
    SignInPage: { type: object, required: [url], properties: { url: { type: string } } }
    OutsideCompaniesOfAccount: { type: object, required: [companies], properties: { companies: { type: array, items: { type: object, required: [organisationId, name], properties: { organisationId: { type: string }, name: { type: string } } } } } }
    OutsideOrders: { type: object, required: [orders, more], properties: { orders: { type: array, items: { type: object, properties: { orderId: { type: string }, party: { type: string }, reference: { type: string }, orderedOn: { type: string, format: date, nullable: true }, status: { type: string } } } }, more: { type: boolean } } }
    OutsideStockAdded: { type: object, required: [items, leftOut], properties: { items: { type: integer }, leftOut: { type: integer } } }
    OutsideCompanies: { type: object, required: [companies, more], properties: { companies: { type: array, items: { type: object, properties: { contactId: { type: string }, name: { type: string }, email: { type: string, nullable: true }, alreadyAdded: { type: boolean } } } }, more: { type: boolean } } }
    OutsideCompaniesAdded: { type: object, required: [added, skipped], properties: { added: { type: integer }, skipped: { type: array, items: { type: string } } } }
    OutsideInvoices: { type: object, required: [invoices, more], properties: { invoices: { type: array, items: { type: object, properties: { invoiceId: { type: string }, invoiceNumber: { type: string }, party: { type: string }, buyerId: { type: string, nullable: true }, poReference: { type: string }, date: { type: string, format: date, nullable: true }, total: { type: string, nullable: true }, currency: { type: string }, alreadyAdded: { type: boolean } } } }, more: { type: boolean } } }
    OutsideCaseAdded: { type: object, required: [caseId], properties: { caseId: { type: string } } }
    OutsideReceipts: { type: object, required: [receipts, leftOut, complete], properties: { receipts: { type: array, items: { type: object, properties: { receiptId: { type: string }, date: { type: string, format: date }, amount: { type: string }, direction: { type: string, enum: [credit, debit] }, party: { type: string }, reference: { type: string }, state: { type: string, enum: [new, added, maybe] } } } }, leftOut: { type: integer }, complete: { type: boolean } } }
    OutsideReceiptsAdded: { type: object, required: [statementId, rowCount, counts], properties: { statementId: { type: string }, rowCount: { type: integer }, counts: { type: object, additionalProperties: { type: integer } } } }
    GstNumber: { type: object, nullable: true, required: [number, status, legalName, checkedAt], properties: { number: { type: string }, status: { type: string, nullable: true, enum: [active, not-active, not-found, null] }, legalName: { type: string, nullable: true }, checkedAt: { type: string, format: date-time, nullable: true } } }
    GstNumberView: { type: object, required: [gst], properties: { gst: { $ref: '#/components/schemas/GstNumber' } } }
    EInvoiceReading: { type: object, required: [code, checks], properties: { code: { type: object, nullable: true, required: [signature, irn, kind, sellerGstNumber, lineCount], properties: { signature: { type: string, enum: [valid, broken, unknown-key] }, irn: { type: string }, kind: { type: string, nullable: true, enum: [invoice, credit-note, debit-note, null] }, sellerGstNumber: { type: string, nullable: true }, lineCount: { type: integer, nullable: true } } }, checks: { type: array, items: { type: object, required: [key, onCode, inCase, same], properties: { key: { type: string, enum: [invoice-number, invoice-date, invoice-total, buyer-gst-number] }, onCode: { type: string, nullable: true }, inCase: { type: string, nullable: true, description: a total only once a person confirmed it }, same: { type: boolean, nullable: true } } } } } }
    MailboxMessages: { type: object, required: [messages, hasContacts], properties: { messages: { type: array, description: newest first, items: { type: object, required: [messageId, senderAddress, subject, sent, tooLarge], properties: { messageId: { type: integer }, senderAddress: { type: string }, subject: { type: string }, sent: { type: string }, tooLarge: { type: boolean } } } }, hasContacts: { type: boolean } } }
    TallyKey: { allOf: [{ $ref: '#/components/schemas/ConnectionsView' }, { type: object, required: [key], properties: { key: { type: string } } }] }
    TallyWaiting: { type: object, nullable: true, required: [receivedAt, rowCount], properties: { receivedAt: { type: string, format: date-time }, rowCount: { type: integer } } }
    TallySent: { type: object, required: [stock, orders], properties: { stock: { $ref: '#/components/schemas/TallyWaiting' }, orders: { $ref: '#/components/schemas/TallyWaiting' } } }
    TallyReceived: { type: object, required: [kind, rowCount], properties: { kind: { type: string, enum: [stock, orders] }, rowCount: { type: integer } } }
    Invitation: { type: object, required: [inviteId, workspaceName, role], properties: { inviteId: { type: string }, workspaceName: { type: string }, role: { $ref: '#/components/schemas/Role' } } }
    InvitePreview: { type: object, required: [inviteId, email, workspaceName, role, hasAccount], properties: { inviteId: { type: string }, email: { type: string }, workspaceName: { type: string }, role: { $ref: '#/components/schemas/Role' }, hasAccount: { type: boolean } } }
    CaseState: { type: string, enum: [new, documents-ready, values-review, ready-for-checks, checks-complete, awaiting-approval, sent, accepted, closed] }
    DocumentType: { type: string, enum: [po, invoice, delivery-evidence, buyer-receipt, buyer-email, other] }
    Money: { type: object, required: [amount, currency], properties: { amount: { type: string, pattern: '^-?[0-9]+(\.[0-9]+)?$' }, currency: { type: string, example: INR } } }
    Buyer: { type: object, required: [buyerId, name], properties: { buyerId: { type: string }, name: { type: string }, gst: { $ref: '#/components/schemas/GstNumber' }, contacts: { type: array, items: { $ref: '#/components/schemas/Contact' } } } }
    Contact: { type: object, required: [contactId, name, email], properties: { contactId: { type: string }, name: { type: string }, email: { type: string }, addedAt: { type: string, format: date-time }, changedAt: { type: string, format: date-time } } }
    Case:
      type: object
      required: [caseId, caseNumber, updatedAt, state, version, contentVersion, sendMarker, deletionStatus]
      properties:
        caseId: { type: string }
        buyerId: { type: string }
        poReference: { type: string }
        invoiceNumber: { type: string }
        state: { $ref: '#/components/schemas/CaseState' }
        version: { type: integer }
        updatedAt: { type: string, format: date-time }
        contentVersion: { type: integer }
        sendMarker: { type: string, enum: [none, pending, unknown] }
        acceptanceRequested: { type: boolean }
        closedAt: { type: string, format: date-time, nullable: true }
        deleteOn: { type: string, format: date, nullable: true, description: 90 days after closedAt }
        caseNumber: { type: string, description: Readable number shown in lists and typed to confirm deletion }
        deletionStatus: { type: string, enum: [none, deleting], description: deleting while purge runs; then the case answers 404 }
        allowedActions: { type: array, items: { type: string }, description: Actions the backend allows this user now }
    CaseList: { type: object, properties: { items: { type: array, items: { $ref: '#/components/schemas/Case' } }, nextCursor: { type: string, nullable: true } } }
    UploadResult:
      type: object
      properties:
        accepted: { type: array, items: { type: object, properties: { documentId: { type: string }, name: { type: string } } } }
        refused: { type: array, items: { type: object, properties: { name: { type: string }, reason: { type: string, enum: [too_large, too_many_files, unsupported, empty, corrupted, password_protected, duplicate, not_stored] } } } }
    Job: { type: object, required: [jobId, status], properties: { jobId: { type: string }, status: { type: string, enum: [queued, running, succeeded, failed, cancelled] }, progress: { type: object, additionalProperties: { type: string } }, failureReason: { type: string, nullable: true } } }
    Source: { type: object, required: [documentId, page, quotedText], properties: { documentId: { type: string }, page: { type: integer }, location: { type: string }, quotedText: { type: string } } }
    Value:
      type: object
      required: [fieldKey, status, valueVersion, moneyAffecting]
      properties:
        fieldKey: { type: string }
        proposedValue: { type: string, nullable: true }
        currentValue: { type: string, nullable: true }
        originalValue: { type: string, nullable: true }
        status: { type: string, enum: [unconfirmed, confirmed, corrected, unresolved] }
        moneyAffecting: { type: boolean }
        currency: { type: string, nullable: true, description: Set on money-affecting amounts; amounts are decimal strings with this currency }
        confidence: { type: number, minimum: 0, maximum: 1, nullable: true }
        source: { $ref: '#/components/schemas/Source' }
        valueVersion: { type: integer }
    ValueList: { type: object, properties: { schemaVersion: { type: string }, items: { type: array, items: { $ref: '#/components/schemas/Value' } } } }
    ConfirmValueRequest: { type: object, required: [action, valueVersion], properties: { action: { type: string, enum: [confirm, correct, enter] }, value: { type: string }, valueVersion: { type: integer } } }
    CheckRun:
      type: object
      properties:
        checkRunId: { type: string }
        ruleSetVersion: { type: string }
        caseContentVersion: { type: integer }
        stale: { type: boolean }
        currency: { type: string, description: Currency of the amounts in comparedValues }
        results: { type: array, items: { type: object, required: [ruleId, outcome], properties: { ruleId: { type: string }, outcome: { type: string, enum: [pass, fail, review, cannot-determine] }, comparedValues: { type: object, additionalProperties: { type: string } }, missingItems: { type: array, items: { type: string } } } } }
    Draft: { type: object, properties: { draftId: { type: string }, subject: { type: string }, body: { type: string }, citations: { type: array, items: { $ref: '#/components/schemas/Source' } }, proposedContactId: { type: string }, attachmentDocumentIds: { type: array, items: { type: string } }, draftVersion: { type: integer }, status: { type: string, enum: [draft, approval-requested, approved, rejected, voided] } } }
    ApprovalWarning: { type: object, required: [code, effect], properties: { code: { type: string, enum: [checks_stale, cited_value_unconfirmed, contact_new_or_changed, content_changed] }, effect: { type: string, enum: [blocks, informs, withdraws] }, requiresAddressCheck: { type: boolean, description: true only for contact_new_or_changed; the Owner must tick addressChecked } } }
    Approval:
      type: object
      required: [approvalId, caseId, status]
      properties:
        approvalId: { type: string }
        caseId: { type: string }
        caseNumber: { type: string }
        buyerName: { type: string }
        requestedBy: { type: string }
        requestedAt: { type: string, format: date-time }
        status: { type: string, enum: [requested, approved, rejected, voided] }
        warnings: { type: array, items: { $ref: '#/components/schemas/ApprovalWarning' } }
        sendResult: { type: string, enum: [none, pending, sent, failed, unknown] }
        failureReason: { type: string, nullable: true }
    ApprovalPreview:
      description: Everything the Owner needs to review the exact message, for one chosen recipient
      allOf:
        - { $ref: '#/components/schemas/Approval' }
        - type: object
          required: [subject, body, contentHash, caseContentVersion, selectedContactId, candidateContacts]
          properties:
            subject: { type: string }
            body: { type: string }
            attachments: { type: array, items: { type: object, required: [documentId, name, contentHash], properties: { documentId: { type: string }, name: { type: string }, contentHash: { type: string }, sizeBytes: { type: integer } } } }
            citations: { type: array, items: { $ref: '#/components/schemas/Source' } }
            contentHash: { type: string, description: Hash for the selected recipient }
            caseContentVersion: { type: integer }
            selectedContactId: { type: string }
            candidateContacts: { type: array, items: { type: object, required: [contactId, name, email, isNewOrChanged], properties: { contactId: { type: string }, name: { type: string }, email: { type: string }, addedAt: { type: string, format: date-time }, changedAt: { type: string, format: date-time }, isNewOrChanged: { type: boolean } } } }
    ApprovalBlockedDetails: { type: object, required: [reasons], properties: { reasons: { type: array, items: { type: string, enum: [checks_stale, cited_value_unconfirmed, content_changed, content_version_changed, contact_new_or_changed_unchecked, contact_not_saved, approval_already_used, approval_voided] } } } }
    ChecksBlockedDetails: { type: object, required: [unconfirmedFields, unmatchedLines], properties: { unconfirmedFields: { type: array, items: { type: string } }, unmatchedLines: { type: array, items: { type: string } } } }
    VersionConflictDetails: { type: object, required: [currentVersion], properties: { currentVersion: { type: integer }, currentValue: { type: object, additionalProperties: true, description: The newer record as the caller may read it } } }
    ApproveRequest: { type: object, required: [selectedContactId, contentHash, caseContentVersion], properties: { selectedContactId: { type: string }, contentHash: { type: string }, caseContentVersion: { type: integer }, addressChecked: { type: boolean } } }
    AiProcessingSetting: { type: object, required: [enabled], properties: { enabled: { type: boolean }, consentNoticeVersion: { type: string, nullable: true }, consentedBy: { type: string, nullable: true }, consentedAt: { type: string, format: date-time, nullable: true } } }
    User: { type: object, required: [userId, email, role], properties: { userId: { type: string }, email: { type: string }, role: { $ref: '#/components/schemas/Role' }, lastSignInAt: { type: string, format: date-time, nullable: true } } }
    Invite: { type: object, required: [inviteId, email, role, status], properties: { inviteId: { type: string }, email: { type: string }, role: { $ref: '#/components/schemas/Role' }, status: { type: string, enum: [pending, expired, accepted] }, expiresAt: { type: string, format: date-time } } }
    UserList: { type: object, properties: { users: { type: array, items: { $ref: '#/components/schemas/User' } }, invites: { type: array, items: { $ref: '#/components/schemas/Invite' } } } }
    Document: { type: object, required: [documentId, name, documentType, contentHash], properties: { documentId: { type: string }, name: { type: string }, documentType: { $ref: '#/components/schemas/DocumentType' }, pageCount: { type: integer }, sizeBytes: { type: integer }, contentHash: { type: string }, uploadedAt: { type: string, format: date-time }, uploadedBy: { type: string } } }
    BulkConfirmResult: { type: object, required: [confirmed, skipped], properties: { confirmed: { type: array, items: { $ref: '#/components/schemas/Value' } }, skipped: { type: array, items: { type: object, required: [fieldKey, reason], properties: { fieldKey: { type: string }, reason: { type: string, enum: [below_threshold, unresolved, not_unconfirmed, version_conflict] } } } } } }
    LineMatch: { type: object, required: [poLineRef, status, matchVersion], properties: { poLineRef: { type: string }, invoiceLineRef: { type: string, nullable: true }, deliveryLineRef: { type: string, nullable: true }, status: { type: string, enum: [suggested, confirmed, no-match] }, origin: { type: string, enum: [ai, manual] }, matchVersion: { type: integer } } }
    LineMatchList: { type: object, properties: { items: { type: array, items: { $ref: '#/components/schemas/LineMatch' } }, poLines: { type: array, items: { type: object, properties: { lineRef: { type: string }, description: { type: string } } } }, invoiceLines: { type: array, items: { type: object, properties: { lineRef: { type: string }, description: { type: string } } } }, deliveryLines: { type: array, items: { type: object, properties: { lineRef: { type: string }, description: { type: string } } } } } }
    CaseException:
      type: object
      required: [exceptionId, ruleId, outcome, stale]
      properties:
        exceptionId: { type: string }
        ruleId: { type: string }
        outcome: { type: string, enum: [fail, review, cannot-determine] }
        difference: { $ref: '#/components/schemas/Money' }
        statements: { type: array, items: { type: object, required: [text, sources], properties: { text: { type: string }, sources: { type: array, items: { $ref: '#/components/schemas/Source' } } } } }
        notVerified: { type: array, items: { type: string }, description: Items that could not be verified }
        stale: { type: boolean }
        status: { type: string, enum: [open, addressed, resolved], description: "addressed: a follow-up citing it was sent; resolved: a person recorded how it ended (added 2026-12-22)" }
        resolutionOutcome: { type: string, enum: [follow-up-sent, buyer-accepted, invoice-corrected, not-an-issue] }
        resolvedBy: { type: string }
        resolvedAt: { type: string, format: date-time }
        resolutionNote: { type: string }
    ExceptionStatus: { type: object, required: [exceptionId, status], properties: { exceptionId: { type: string }, status: { type: string, enum: [open, addressed, resolved] }, resolutionOutcome: { type: string }, resolvedBy: { type: string }, resolvedAt: { type: string, format: date-time }, resolutionNote: { type: string } } }
    TimelineEvent: { type: object, required: [eventId, time, kind], properties: { eventId: { type: string }, time: { type: string, format: date-time }, kind: { type: string, enum: [case-created, document-added, extraction, value-confirmed, checks-run, draft, approval-requested, approved, rejected, sent, send-failed, send-unknown, reply, classification, state-change, acceptance, closed, reopened, exception, adjustment] }, actorId: { type: string }, summary: { type: string } } }
    Reply: { type: object, required: [replyId, text, classificationStatus], properties: { replyId: { type: string }, text: { type: string }, classification: { type: string, nullable: true, enum: [correction-request, partial-acceptance, objection, acceptance, other] }, classificationStatus: { type: string, enum: [none, proposed, confirmed, unavailable] }, receivedAt: { type: string, format: date-time } } }
    ReplyCreated: { type: object, required: [reply], properties: { reply: { $ref: '#/components/schemas/Reply' }, job: { allOf: [{ $ref: '#/components/schemas/Job' }], nullable: true } } }
    AuditPage: { type: object, properties: { items: { type: array, items: { type: object, properties: { time: { type: string, format: date-time }, actorId: { type: string }, action: { type: string }, caseId: { type: string }, outcome: { type: string }, actorName: { type: string, nullable: true }, area: { $ref: '#/components/schemas/AuditArea' }, subject: { type: object, nullable: true, properties: { name: { type: string }, kind: { type: string }, id: { type: string } } } } } }, nextCursor: { type: string, nullable: true }, people: { type: array, items: { type: object, properties: { userId: { type: string }, name: { type: string } } } } } }
    AuditArea: { type: string, enum: [cases, approvals, payments, orders, stock, procurement, records, knowledge, access] }
    PaymentMatchStatus: { type: string, enum: [matched, amount-mismatch, unmatched, ambiguous, split] }
    PaymentStatementCounts: { type: object, properties: { matched: { type: integer }, amount-mismatch: { type: integer }, unmatched: { type: integer }, ambiguous: { type: integer }, split: { type: integer } } }
    PaymentStatement: { type: object, required: [statementId, originalName, rowCount, uploadedAt, counts], properties: { statementId: { type: string }, originalName: { type: string }, rowCount: { type: integer }, uploadedAt: { type: string, format: date-time }, counts: { $ref: '#/components/schemas/PaymentStatementCounts' } } }
    PaymentStatementResult: { type: object, required: [statementId, rowCount, counts], properties: { statementId: { type: string }, rowCount: { type: integer }, counts: { $ref: '#/components/schemas/PaymentStatementCounts' } } }
    PaymentMatch: { type: object, required: [status, caseId, comparedValues], properties: { status: { $ref: '#/components/schemas/PaymentMatchStatus' }, caseId: { type: string, nullable: true }, comparedValues: { type: object, additionalProperties: { type: string } }, allocations: { type: array, description: "the parts of a split receipt", items: { type: object, properties: { caseId: { type: string }, caseNumber: { type: string }, amount: { type: string } } } }, unallocated: { type: string, nullable: true }, resolvedBy: { type: string, nullable: true }, resolvedAt: { type: string, format: date-time, nullable: true } } }
    PaymentTransaction: { type: object, required: [transactionId, lineRef, date, amount, direction, match], properties: { transactionId: { type: string }, lineRef: { type: string }, date: { type: string, format: date }, amount: { type: string }, direction: { type: string, enum: [credit, debit] }, reference: { type: string, nullable: true }, match: { $ref: '#/components/schemas/PaymentMatch' } } }
    ReceivableItem: { type: object, required: [caseId, caseNumber, buyerName, invoiceNumber, invoiceDate, invoiceTotal, received, adjusted, outstanding, status, ageDays, ageBucket], properties: { caseId: { type: string }, caseNumber: { type: string }, buyerName: { type: string }, invoiceNumber: { type: string, nullable: true }, invoiceDate: { type: string, format: date, nullable: true }, invoiceTotal: { type: string, nullable: true }, received: { type: string }, adjusted: { type: string }, outstanding: { type: string, nullable: true }, status: { type: string, enum: [unpaid, part-paid, paid, settled, overpaid, total-unknown] }, ageDays: { type: integer, nullable: true }, ageBucket: { type: string, nullable: true, enum: [0-30, 31-60, 61-90, 90+] } } }
    Receivables: { type: object, required: [today, summary, items], properties: { today: { type: string, format: date }, summary: { type: object, required: [invoiced, received, adjusted, outstanding, overpaid, unagedOutstanding, outstandingByAge, counts], properties: { invoiced: { type: string }, received: { type: string }, adjusted: { type: string }, outstanding: { type: string }, overpaid: { type: string }, unagedOutstanding: { type: string }, outstandingByAge: { type: object, additionalProperties: { type: string } }, counts: { type: object, additionalProperties: { type: integer } } } }, items: { type: array, items: { $ref: '#/components/schemas/ReceivableItem' } } } }
    CasePayment: { type: object, required: [transactionId, statementId, statementName, date, amount, splitFrom, linkedBy], properties: { transactionId: { type: string }, statementId: { type: string }, statementName: { type: string }, date: { type: string, format: date }, amount: { type: string }, splitFrom: { type: string, nullable: true, description: "the whole receipt, when amount is only this case's part" }, reference: { type: string, nullable: true }, linkedBy: { type: string, enum: [reconciliation, person] } } }
    CaseAdjustment: { type: object, required: [adjustmentId, kind, amount, date, reference, note], properties: { adjustmentId: { type: string }, kind: { type: string, enum: [credit-note, tds, buyer-deduction] }, amount: { type: string }, date: { type: string, format: date }, reference: { type: string, nullable: true }, note: { type: string, nullable: true } } }
    CasePayments: { type: object, required: [caseId, status, invoiceTotal, received, adjusted, outstanding, payments, adjustments], properties: { caseId: { type: string }, status: { type: string, enum: [unpaid, part-paid, paid, settled, overpaid, total-unknown] }, invoiceTotal: { type: string, nullable: true }, received: { type: string }, adjusted: { type: string }, outstanding: { type: string, nullable: true, description: negative when overpaid }, payments: { type: array, items: { $ref: '#/components/schemas/CasePayment' } }, adjustments: { type: array, items: { $ref: '#/components/schemas/CaseAdjustment' } } } }
    PurchaseSummary: { type: object, required: [purchaseId, title, createdAt, quotationCount, orderCount], properties: { purchaseId: { type: string }, title: { type: string }, createdAt: { type: string, format: date-time }, quotationCount: { type: integer }, orderCount: { type: integer } } }
    LineDraft: { type: object, properties: { fileName: { type: string }, pageCount: { type: integer }, scannedPages: { type: array, items: { type: integer } }, emptyPages: { type: array, items: { type: integer } }, goods: { type: string, nullable: true }, lines: { type: array, items: { type: object, properties: { page: { type: integer }, text: { type: string }, item: { type: string }, description: { type: string }, unit: { type: string }, quantity: { type: string }, unitPrice: { type: string }, taxRate: { type: string }, check: { type: string, nullable: true } } } }, notRead: { type: array, items: { type: object, properties: { page: { type: integer }, text: { type: string } } } } } }
    TallyDraft: { type: object, properties: { fileName: { type: string }, orders: { type: array, items: { type: object, properties: { party: { type: string }, buyerId: { type: string, nullable: true }, reference: { type: string }, orderedOn: { type: string, format: date, nullable: true }, dueOn: { type: string, format: date, nullable: true }, lines: { type: array, items: { type: object, properties: { item: { type: string }, unit: { type: string }, quantity: { type: string } } } }, alreadyAdded: { type: boolean }, problem: { type: string, nullable: true } } } } } }
    PurchaseList: { type: object, required: [items], properties: { items: { type: array, items: { $ref: '#/components/schemas/PurchaseSummary' } } } }
    VendorList: { type: object, required: [items], properties: { items: { type: array, items: { $ref: '#/components/schemas/VendorItem' } } } }
    VendorItem: { type: object, required: [vendorId, name, gst, quotationCount, orderCount, deliveries], properties: { vendorId: { type: string }, name: { type: string }, gst: { $ref: '#/components/schemas/GstNumber' }, quotationCount: { type: integer }, orderCount: { type: integer }, deliveries: { type: object, required: [on-time, late, overdue, due, no-date], additionalProperties: { type: integer } } } }
    VendorView: { allOf: [{ $ref: '#/components/schemas/VendorItem' }, { type: object, required: [orders, items], properties: { orders: { type: array, items: { $ref: '#/components/schemas/VendorOrder' } }, items: { type: array, items: { type: object, required: [item, prices], properties: { item: { type: string }, prices: { type: array, description: newest first, items: { $ref: '#/components/schemas/VendorPrice' } } } } } } }] }
    VendorOrder: { type: object, required: [orderId, purchaseId, purchaseTitle, reference, orderedOn, status, timing, expectedOn, completedOn, daysLate, differences], properties: { orderId: { type: string }, purchaseId: { type: string }, purchaseTitle: { type: string }, reference: { type: string }, orderedOn: { type: string, format: date }, status: { type: string, enum: [waiting, part-received, received] }, timing: { type: string, enum: [on-time, late, overdue, due, no-date] }, expectedOn: { type: string, nullable: true }, completedOn: { type: string, nullable: true }, daysLate: { type: integer, nullable: true, description: negative when early }, differences: { type: integer } } }
    VendorPrice: { type: object, required: [quotationId, purchaseId, reference, quotedOn, quantity, unit, unitPrice, change, changePercent], properties: { quotationId: { type: string }, purchaseId: { type: string }, reference: { type: string }, quotedOn: { type: string, format: date }, quantity: { type: string }, unit: { type: string, nullable: true }, unitPrice: { type: string }, change: { type: string, nullable: true, description: against the previous quotation in the same unit }, changePercent: { type: string, nullable: true } } }
    DeliveryView: { type: object, required: [status, timing, expectedOn, completedOn, daysLate, items, receipts], properties: { status: { type: string, enum: [waiting, part-received, received] }, timing: { type: string, enum: [on-time, late, overdue, due, no-date] }, expectedOn: { type: string, nullable: true }, completedOn: { type: string, nullable: true }, daysLate: { type: integer, nullable: true }, items: { type: array, items: { type: object, required: [item, unit, ordered, received, outstanding], properties: { item: { type: string }, unit: { type: string, nullable: true }, ordered: { type: string }, received: { type: string }, outstanding: { type: string, description: negative when more came than was ordered } } } }, receipts: { type: array, items: { type: object, required: [receiptId, receivedOn, reference, lines], properties: { receiptId: { type: string }, receivedOn: { type: string, format: date }, reference: { type: string, nullable: true }, lines: { type: array, items: { type: object, required: [item, quantity], properties: { item: { type: string }, quantity: { type: string } } } } } } } } }
    PurchaseView: { type: object, required: [purchaseId, title, createdAt, today, quotations, items, orders], properties: { purchaseId: { type: string }, title: { type: string }, createdAt: { type: string, format: date-time }, today: { type: string, format: date }, quotations: { type: array, items: { $ref: '#/components/schemas/QuotationView' } }, items: { type: array, items: { $ref: '#/components/schemas/ComparedItem' } }, orders: { type: array, items: { $ref: '#/components/schemas/OrderView' } } } }
    QuotationView: { type: object, required: [quotationId, vendorId, vendorName, reference, quotedOn, validUntil, deliveryDays, fileName, goods, tax, freight, total, unknowns, missingItems, expired, lowest], properties: { quotationId: { type: string }, vendorId: { type: string }, vendorName: { type: string }, reference: { type: string }, quotedOn: { type: string, format: date }, validUntil: { type: string, nullable: true }, deliveryDays: { type: integer, nullable: true }, fileName: { type: string }, goods: { type: string }, tax: { type: string, nullable: true }, freight: { type: string, nullable: true }, total: { type: string, nullable: true, description: null while tax or freight is not stated }, unknowns: { type: array, items: { type: string, enum: [tax, freight] } }, missingItems: { type: integer }, expired: { type: boolean }, lowest: { type: boolean } } }
    ComparedItem: { type: object, required: [item, description, issues, prices], properties: { item: { type: string }, description: { type: string, nullable: true }, issues: { type: array, items: { type: string, enum: [not-quoted-by-all, unit-differs, quantity-differs] } }, prices: { type: array, items: { type: object, required: [quotationId, quantity, unit, unitPrice, taxRate, total, lowest, fileRow, source], properties: { quotationId: { type: string }, quantity: { type: string }, unit: { type: string, nullable: true }, unitPrice: { type: string }, taxRate: { type: string, nullable: true }, total: { type: string }, lowest: { type: boolean }, fileRow: { type: integer }, source: { type: string } } } } } }
    OrderView: { type: object, required: [orderId, quotationId, reference, orderedOn, fileName, lineCount, findings, delivery], properties: { delivery: { $ref: '#/components/schemas/DeliveryView' }, orderId: { type: string }, quotationId: { type: string }, reference: { type: string }, orderedOn: { type: string, format: date }, fileName: { type: string }, lineCount: { type: integer }, findings: { type: array, items: { $ref: '#/components/schemas/OrderFinding' } } } }
    OrderFinding: { type: object, required: [kind, item, quoted, ordered, costDifference, quoteRow, orderRow], properties: { kind: { type: string, enum: [quote-expired, unit-differs, price-higher, price-lower, quantity-differs, tax-differs, not-quoted, not-ordered] }, item: { type: string, nullable: true }, quoted: { type: string, nullable: true }, ordered: { type: string, nullable: true }, costDifference: { type: string, nullable: true, description: before tax at the ordered quantity }, quoteRow: { type: integer, nullable: true }, orderRow: { type: integer, nullable: true } } }
    SalesOrderList: { type: object, required: [today, items], properties: { today: { type: string, format: date }, items: { type: array, items: { $ref: '#/components/schemas/SalesOrderSummary' } } } }
    AttentionReason: { type: object, required: [kind, subject, days, quantity], properties: { kind: { type: string, enum: [dispatch-overdue, delivery-unconfirmed, milestone-overdue, milestone-after-due, material-short, supply-overdue, supply-late, capacity-short] }, subject: { type: string, nullable: true }, days: { type: integer, nullable: true }, quantity: { type: string, nullable: true } } }
    SalesOrderSummary: { type: object, required: [salesOrderId, buyerId, buyerName, reference, orderedOn, dueOn, assignee, itemCount, itemsDispatched, deliveredOn, state, reasons, unknowns], properties: { salesOrderId: { type: string }, buyerId: { type: string }, buyerName: { type: string }, reference: { type: string }, orderedOn: { type: string, format: date }, dueOn: { type: string, nullable: true }, assignee: { type: object, nullable: true, properties: { userId: { type: string }, email: { type: string } } }, itemCount: { type: integer }, itemsDispatched: { type: integer }, deliveredOn: { type: string, nullable: true }, state: { type: string, enum: [attention, unknown, clear, delivered] }, reasons: { type: array, items: { $ref: '#/components/schemas/AttentionReason' } }, unknowns: { type: array, items: { type: string, enum: [due-date, assignee, supply-date, shared-stock] } } } }
    SalesOrderView: { allOf: [{ $ref: '#/components/schemas/SalesOrderSummary' }, { type: object, required: [today, fileName, lines, milestones, dispatches, materials, supplies, cases, allowedActions], properties: { today: { type: string, format: date }, fileName: { type: string }, lines: { type: array, items: { type: object, required: [item, description, unit, ordered, dispatched, delivered, outstanding, fileRow, source], properties: { item: { type: string }, description: { type: string, nullable: true }, unit: { type: string, nullable: true }, ordered: { type: string }, dispatched: { type: string }, delivered: { type: string }, outstanding: { type: string }, fileRow: { type: integer }, source: { type: string } } } }, milestones: { type: array, items: { type: object, required: [kind, dueOn, doneOn], properties: { kind: { type: string, enum: [material-ready, production-done, inspection-done] }, dueOn: { type: string, nullable: true }, doneOn: { type: string, nullable: true } } } }, dispatches: { type: array, items: { type: object, required: [dispatchId, dispatchedOn, reference, deliveredOn, proofReference, lines], properties: { dispatchId: { type: string }, dispatchedOn: { type: string, format: date }, reference: { type: string, nullable: true }, deliveredOn: { type: string, nullable: true }, proofReference: { type: string, nullable: true }, lines: { type: array, items: { type: object, required: [item, quantity], properties: { item: { type: string }, quantity: { type: string } } } } } } }, materials: { $ref: '#/components/schemas/MaterialsView' }, supplies: { type: array, items: { $ref: '#/components/schemas/PlacedOrderView' } }, cases: { type: array, items: { type: object, required: [caseId, caseNumber, invoiceNumber, state], properties: { caseId: { type: string }, caseNumber: { type: string }, invoiceNumber: { type: string, nullable: true }, state: { type: string } } } }, allowedActions: { type: array, items: { type: string, enum: [assign-others] } } } }] }
    MaterialsView: { type: object, nullable: true, required: [asOf, settledOn, fileName, items], properties: { asOf: { type: string, format: date }, settledOn: { type: string, nullable: true }, fileName: { type: string }, items: { type: array, items: { type: object, required: [item, description, unit, needed, available, counted, shared, arrived, coming, short, status, fileRow], properties: { item: { type: string }, description: { type: string, nullable: true }, unit: { type: string, nullable: true }, needed: { type: string }, available: { type: string }, counted: { type: string, nullable: true }, shared: { type: boolean }, arrived: { type: string }, coming: { type: string }, short: { type: string }, status: { type: string, enum: [ready, coming, short] }, fileRow: { type: integer } } } } } }
    SignalOrder: { type: object, required: [salesOrderId, reference, buyerName, dueOn], properties: { salesOrderId: { type: string }, reference: { type: string }, buyerName: { type: string }, dueOn: { type: string, nullable: true } } }
    ImportView: { type: object, nullable: true, required: [asOf, ageDays, fileName, rowCount], properties: { asOf: { type: string, format: date }, ageDays: { type: integer }, fileName: { type: string }, rowCount: { type: integer } } }
    NeededItem: { type: object, required: [item, description, unit, counted, setAside, needed, inHand, coming, short, shared, orders, notLinked], properties: { item: { type: string }, description: { type: string, nullable: true }, unit: { type: string, nullable: true }, counted: { type: string, nullable: true }, setAside: { type: string, nullable: true }, needed: { type: string }, inHand: { type: string }, coming: { type: string }, short: { type: string }, shared: { type: boolean }, orders: { type: array, items: { allOf: [{ $ref: '#/components/schemas/SignalOrder' }, { type: object, required: [needed, coming, short, status], properties: { needed: { type: string }, coming: { type: string }, short: { type: string }, status: { type: string, enum: [ready, coming, short] } } }] } }, notLinked: { type: array, items: { type: object, required: [purchaseId, reference, vendorName, quantity], properties: { purchaseId: { type: string }, reference: { type: string }, vendorName: { type: string }, quantity: { type: string } } } } } }
    WorkCentre: { type: object, required: [name, hoursPerDay, daysPerWeek, undatedHours, orders], properties: { name: { type: string }, hoursPerDay: { type: string, nullable: true }, daysPerWeek: { type: integer, nullable: true }, undatedHours: { type: string }, orders: { type: array, items: { allOf: [{ $ref: '#/components/schemas/SignalOrder' }, { type: object, required: [hours, promisedHours, availableHours, short], properties: { hours: { type: string }, promisedHours: { type: string }, availableHours: { type: string, nullable: true }, short: { type: string, nullable: true } } }] } } } }
    SignalsView: { type: object, required: [today, stock, work, materials, centres, unknowns], properties: { today: { type: string, format: date }, stock: { $ref: '#/components/schemas/ImportView' }, work: { $ref: '#/components/schemas/ImportView' }, materials: { type: array, items: { $ref: '#/components/schemas/NeededItem' } }, centres: { type: array, items: { $ref: '#/components/schemas/WorkCentre' } }, unknowns: { type: object, required: [noMaterialList, noWork, unmatchedWork], properties: { noMaterialList: { type: array, items: { $ref: '#/components/schemas/SignalOrder' } }, noWork: { type: array, items: { $ref: '#/components/schemas/SignalOrder' } }, unmatchedWork: { type: array, items: { type: object, required: [fileRow, order, buyer, centre, hours, problem], properties: { fileRow: { type: integer }, order: { type: string }, buyer: { type: string, nullable: true }, centre: { type: string }, hours: { type: string }, problem: { type: string, enum: [no-order, several-orders] } } } } } } } }
    PlacedOrderList: { type: object, required: [items], properties: { items: { type: array, items: { $ref: '#/components/schemas/PlacedOrderView' } } } }
    PlacedOrderView: { type: object, required: [orderId, purchaseId, vendorName, reference, orderedOn, status, timing, expectedOn, completedOn, daysLate], properties: { orderId: { type: string }, purchaseId: { type: string }, vendorName: { type: string }, reference: { type: string }, orderedOn: { type: string, format: date }, status: { type: string, enum: [waiting, part-received, received] }, timing: { type: string, enum: [on-time, late, overdue, due, no-date] }, expectedOn: { type: string, nullable: true }, completedOn: { type: string, nullable: true }, daysLate: { type: integer, nullable: true } } }
    PaymentStatementDetail:
      allOf:
        - $ref: '#/components/schemas/PaymentStatement'
        - type: object
          required: [transactions]
          properties: { transactions: { type: array, items: { $ref: '#/components/schemas/PaymentTransaction' } } }
```

## C2. Case operations (shared schema)

Created in U1 with simple versions and test doubles; U11 completes the remaining transitions behind the same signatures. BuyerContact lookup is provided by U4.

```yaml shared-schema
module: Case
context: WorkspaceContext   # see C3; every call carries it
operations:
  requestTransition:
    input: { caseId: id, transition: string, expectedCaseVersion: integer, reason: string (optional) }
    output: { case: Case }
    errors: [transition_refused, version_conflict, forbidden, not_found]
  registerDocumentChange:    # called by the API layer before DocumentStore stores a file
    input: { caseId: id }
    output: { case: Case }   # contentVersion raised; state may move; refused in awaiting-approval, accepted, closed
    errors: [transition_refused, not_found]
  bumpContentVersion:        # called by ValueReview on any confirmed value or line-match change
    input: { caseId: id }
    output: { contentVersion: integer }
  setSendMarker:
    input: { caseId: id, marker: pending, approvalContentVersion: integer }
    output: { case: Case }
    errors: [content_version_mismatch, transition_refused]
  recordSendOutcome:         # one caller per path: DraftApproval records sent, failed, or unknown when EmailDelivery.send returns that status; the EmailDelivery sweeper records unknown only for an attempt that never returned
    input: { caseId: id, approvalId: id, outcome: [sent, failed, unknown] }
    output: { case: Case }   # sent -> state sent; failed -> checks-complete; unknown -> marker unknown
    errors: [outcome_already_recorded, approval_mismatch]   # a stale or duplicate outcome for an approval that is not the case's pending one is refused
  listStaleMarkers:          # used by the EmailDelivery sweeper; returns cases whose marker is pending, older than the limit (an already unknown marker needs the Owner and is not touched again)
    input: { olderThanMinutes: integer }
    output: { cases: [ { caseId: id, workspaceId: id, approvalId: id } ] }
  saveReply:                 # U4; called by POST /replies
    input: { caseId: id, text: string }
    output: { reply: Reply }   # classificationStatus none
  setReplyClassification:    # called by the API layer with the result of Extraction.proposeReplyClassification, or by a user's confirmation
    input: { replyId: id, classification: string (optional), status: [proposed, confirmed, unavailable] }
    output: { reply: Reply }
    behaviour: unavailable is set when the classification job fails or the provider errors; AI processing off leaves status none; a confirmation by a user sets confirmed and writes a timeline event with the chosen classification
  getContact:                # U4
    input: { contactId: id }
    output: { contact: Contact, buyerId: id }
  beginDeletion:             # Retention only
    input: { caseId: id }
    output: { deletionStatus: deleting }
    errors: [send_pending_or_unknown, not_found]
  finishDeletion:            # Retention only, after the DeletionRecord is written
    input: { caseId: id }
    output: { removed: true }
  listClosedDue:             # Retention only
    input: { asOf: date-time }
    output: { caseIds: [id] }
transition_table: see components.md "Case states"
```

## C3. Workspace context and permissions (shared schema)

```yaml shared-schema
module: IdentityWorkspace
types:
  WorkspaceContext: { workspaceId: id, userId: id, role: [accounts-executive, owner], requestId: string }
operations:
  authorize:
    input: { ctx: WorkspaceContext, action: string, caseId: id (optional) }
    output: { allowed: boolean }
    behaviour: a refusal is written to the audit log (C4); Owner-only actions are approve-send, reject-send, accept, close, reopen, delete, resolve-send, manage-users, set-ai-processing, read-audit-log
  aiProcessingEnabled:
    input: { workspaceId: id }
    output: { enabled: boolean }
  isOwner:
    input: { workspaceId: id, userId: id }
    output: { owner: boolean }
rules:
  - every component method takes a WorkspaceContext and filters by workspaceId; a record of another workspace is "not found"
  - background jobs (retention, sweeper, extraction) create a context per workspace and never run across workspaces
```

## C4. Audit write (shared schema)

```yaml shared-schema
module: AuditRetention
operations:
  record:
    input: { ctx: WorkspaceContext, action: string, caseId: "id, optional", outcome: [success, refused, failed], refs: "entityType and entityId, optional" }
    output: { auditEntryId: id }
    behaviour: >
      written in the same transaction as the action; if the write fails, the action fails (NFR6).
      No document contents, GSTIN or bank details in any field.
  read:
    input: { authorizedContext: WorkspaceContext (owner), filters: { actorId, caseId, action }, cursor }
    output: { items: [AuditEntry], nextCursor }
  writeDeletionRecord:
    input: { workspaceId: id, caseId: id, deletedBy: string, reason: [manual, automatic] }
    output: { deletionRecordId: id }
    idempotency: one record per caseId
```

## C5. Purge case (shared schema)

```yaml shared-schema
operation: purgeCase
implemented_by: [DocumentStore, Extraction, ValueReview, ValidationRules, ExceptionDiagnosis, DraftApproval, EmailDelivery]
called_by: Retention
input: { ctx: WorkspaceContext, caseId: id }
output: { removedCounts: { <entityName>: integer } }
rules:
  - idempotent: running it twice leaves the same result and no error
  - removes every record and file carrying the caseId in that workspace; Retention order is DocumentStore, Extraction, ValueReview, ValidationRules, ExceptionDiagnosis, DraftApproval, EmailDelivery
  - a test per component proves nothing for the caseId remains and nothing for other cases is touched
```

## C6. Message snapshot for sending (shared schema)

```yaml shared-schema
operation: send
provider: EmailDelivery
called_by: DraftApproval
input:
  ctx: WorkspaceContext
  approvalId: id
  approver: { userId: id }
  contentHash: string         # hash of subject, body, attachment hashes, citations, recipient
  snapshot:
    subject: string
    body: string
    attachments: [ { documentId: id, contentHash: string } ]
    citations: [ Source ]
    recipientContactId: id
output: { sendAttemptId: id, status: [pending, sent, failed, unknown], failureReason: string (optional) }
rules:
  - recomputes the hash from the snapshot and refuses on a mismatch
  - refuses unless the approver is an Owner and the recipient is a saved contact of the case's buyer
  - one SendAttempt per approvalId, written as pending (with its audit entry) before the provider call
  - never retries; failed or unknown needs a new approval
  - sweeper: a pending attempt older than 10 minutes becomes unknown
```

## C7. AI provider adapter (shared schema)

```yaml shared-schema
adapter: AiProvider
called_by: [Extraction, ExceptionDiagnosis, DraftApproval]   # classifyReply is reached only through Extraction.proposeReplyClassification (U5), which the API layer calls after Case has saved the reply; Case never calls Extraction, so the U4 to U5 edge is not reversed
precondition: caller has checked aiProcessingEnabled for the workspace; the adapter refuses calls without that assertion
operations:
  extractFields:
    input: { documentRef: id, pages: [integer], schemaVersion: string }
    output: { values: [ { fieldKey: string, rawValue: string, page: integer, quotedText: string, confidence: number } ], unresolved: [string], usage: { calls: integer, tokens: integer, estimatedCost: Money } }
  classifyReply:
    input: { text: string }
    output: { classification: string, confidence: number }
  explainException:
    input: { exceptionFacts: object, evidenceRefs: [Source] }
    output: { statements: [ { text: string, sourceRefs: [Source] } ] }   # a statement without sourceRefs is dropped by the caller
  draftMessage:
    input: { exceptions: [object], evidenceRefs: [Source] }
    output: { subject: string, body: string, citations: [Source] }
behaviour:
  timeout: 60 seconds per call (working value)
  retries: up to 2 with backoff for read-only calls; none for a call that already returned an error of kind refused
  failure: "a typed error with kind timeout, refused, unavailable or invalid_output; invalid_output is never stored as fact"
  privacy: the provider's terms must exclude training on the data (NFR3); no document text in logs
```

## C8. Mail provider adapter (shared schema)

```yaml shared-schema
adapter: MailProvider
operations:
  sendApprovedMessage:      # EmailDelivery only
    input: { to: email (exactly one), subject: string, body: string, attachments: [ { name, bytes, mime } ], idempotencyKey: approvalId }
    output: { providerMessageId: string }
    errors: [ { kind: rejected }, { kind: unknown } ]   # unknown = no answer; never retried
  sendSystemMail:           # verification, invite and reset emails
    input: { to: email, template: [verify, invite, reset], variables: object }
    output: { providerMessageId: string }
    retries: up to 3 with backoff
default_implementation: local test mailbox for development, tests and the walking skeleton
rules:
  - exactly one recipient; no CC or BCC; no list addresses
  - message bodies are never logged
```

## C9. Extraction schema (shared schema)

```yaml shared-schema
schema: ExtractionResult
version: "1"                 # a new version for any change; ExtractedValue stores the version
fields:
  header: [invoiceNumber, invoiceDate, poReference, poDate, poValidTill, supplierGstin, buyerGstin, currency, paymentDueDate]
  lines: [ { lineRef, description, unit, quantity, unitPrice, lineTotal, taxRate, taxAmount } ]
  totals: [taxableTotal, taxTotal, invoiceTotal]
  delivery: [ { lineRef, deliveredQuantity, deliveryDate, challanNumber } ]
  receipt: [ { lineRef, receivedQuantity, grnNumber, receiptDate } ]
operations:
  proposeReplyClassification:   # owned by U5, which also registers the wiring step that runs after U4's POST /replies has saved the reply (see unit-of-work-dependency.md); never called by Case
    input: { ctx: WorkspaceContext, replyId: id, text: string }
    output: { replyId: id, classification: [correction-request, partial-acceptance, objection, acceptance, other], confidence: number }
    behaviour: runs as the job returned by POST /replies; the API layer then stores the proposal on the reply through Case (classificationStatus proposed); when AI processing is off it is not called and classificationStatus stays none
    errors: [ai_processing_off, provider_error]
value_shape: { fieldKey: string, rawValue: string, source: { documentId, page, location, quotedText }, confidence: number, status: [proposed, unresolved] }
rules:
  - amounts and quantities are decimal strings; dates ISO 8601; Hindi and English text allowed in descriptions
  - a field that cannot be read is unresolved, never guessed
  - money-affecting fields: quantity, unitPrice, lineTotal, taxRate, taxAmount, totals, currency, paymentDueDate
```

## C10. Fixture pack format (shared schema)

```yaml shared-schema
pack:
  folder: fixtures/<pack-id>/
  files: [ documents (3 to 5 synthetic files), ground-truth.yaml ]
ground_truth:
  packId: string
  language: [english, hindi, mixed]
  scenario: [clean-match, quantity-mismatch, price-mismatch, missing-document, po-reference-or-expiry, partial-delivery-split-or-partial-payment, differing-descriptions-or-units, conflicting-email]
  values: [ { fieldKey, expected, documentId, page } ]
  expectedExceptions: [ { ruleId, outcome, citedSources: [ { documentId, page } ] } ]
  abstentionExpected: [fieldKey]
  writtenBy: person       # never the model under test
```

## Contract ownership rules

- The central controller owns every contract. Workers change a contract only through a request to the controller; the controller approves the change, updates this file and the generated types, and tells the affected Units. Nobody edits a contract inside a Unit's branch.
- Within `/v1`, only additive changes are allowed: new optional fields, new endpoints, new enum values documented as "consumers ignore unknown values". Removing or renaming a field, changing a type, or changing the meaning of a status code is a breaking change: it needs a new version path and your approval.
- Consumers (U12, U13) ignore unknown response fields and unknown enum values and build against a mock server generated from the OpenAPI file.
- Each backend Unit has contract tests: requests and responses are checked against the OpenAPI file and the shared schemas in CI.
- Error codes and the 409 detail shapes (`checks_blocked`, `approval_blocked`, `version_conflict`) are part of the contract; the interface must handle each.

## Error, timeout and retry behaviour

| Boundary | Timeout | Retry | On failure |
|---|---|---|---|
| Web API reads | 30 seconds | the interface may retry reads | plain message and retry button, no stack traces |
| Web API state changes | 30 seconds | never automatic; `approve` needs an Idempotency-Key | the user sees the result and decides |
| Extraction job | 2 minutes target, 5 minutes limit | no automatic retry of a failed job | per-file reason; manual entry remains possible |
| AI provider call | 60 seconds | up to 2 for read-only calls | typed error; the case continues without AI output |
| Mail provider, approved message | 30 seconds | none | failed or unknown; new Owner approval needed |
| Mail provider, system mail | 30 seconds | up to 3 with backoff | user can resend |
| Purge and retention | per component, resumable | next run resumes | case stays in deleting status until complete |

## Open questions

| Contract | Question | Blocks |
|---|---|---|
| C1 | Exact password rules, rate-limit numbers and session lifetimes are working values from NFR2 | U2 |
| C1 | Maximum page size and cursor format for lists | U4, U12 |
| C2 | Final list of transition names is fixed in Functional Design from the state table | U1, U11 |
| C7 | AI provider, its model and its price per case, and data residency | U5 (NFR Requirements and ADR) |
| C8 | Mail provider and sender domain setup | U9 (Infrastructure Design) |
| C9 | Whether additional fields (for example freight or discounts) are needed | U5, U7 |
| all | Where the approved contract files live in the repository (docs/contracts) | U1 |

## Sources

- `requirements.md` FR1-FR15, NFR1-NFR13; `components.md` and `decisions.md` (ADR-002, ADR-006, ADR-007, ADR-009, ADR-011); `unit-of-work.md` and `unit-of-work-dependency.md`; `mockups.md` and `interaction-spec.md` (screens and error states); [Q1]-[Q3] in `contract-design-questions.md`.

## Assumptions & Open Questions

- [assumption] `X-CSRF-Token` and the cookie name `dueflow_session` are working names. Origin: [Q3].
- [assumption] The confidence threshold for bulk confirm is 0.90, set in Domain Design [Q6 there].
- [assumption] The AI call timeout (60 seconds), the two retries for read-only calls and the 5-minute extraction limit are working values; confirm in NFR Requirements.
- [assumption] Case actions use one endpoint with an action name to keep the transition table in one place.
- [assumption] Reply classification is called from the API layer, not from Case. This changes one line of the approved Domain Design (`components.md`: the Case to Extraction dependency and its graph edge were removed) so that Unit U4 stays before U5; it follows the same pattern as the document-change order in ADR-002. Origin: review finding R-04; needs your confirmation at the gate.
- [assumption] Replies are pasted text only in the MVP (FR4 and S9 in the requirements say text); an uploaded reply file is added as a buyer-email document.
- Open: see the table above; none blocks approval of the contract shape.

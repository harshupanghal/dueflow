# U1 Walking Skeleton: Business Rules

The rules the skeleton path enforces, in plain language and without code. Each rule names where it comes from in `requirements.md` (FR and NFR ids), the approved `components.md` and `contract-summary.md`, and the U1 definition in `unit-of-work.md`. Where U1 builds only a thin version, the rule says which Unit completes it. All rules live in the backend (NFR8); the interface only shows results.

Groups: BR1 identity and access, BR2 intake and documents, BR3 extraction, BR4 value confirmation, BR5 deterministic check, BR6 exceptions, BR7 draft and approval, BR8 sending, BR9 case state machine, BR10 audit.

## Business rules (source of truth)

```yaml
rules:
  # BR1 Identity and access (IdentityWorkspace)
  - id: BR1.1
    statement: Sign-up creates one new workspace and one unverified user who will be its Owner.
    category: policy
    applies_to: [Workspace, User]
    trigger: POST /auth/signup
    logic: "IF email, password and workspace name pass validation AND the lower-cased email is not already used THEN create Workspace, create User with role owner and status unverified, store only a salted slow hash of the password, create a VerificationToken, send the verification email through the local test mailbox, answer 202. IF the email is already used THEN answer 202 as well and send nothing new that reveals the account."
    violation: "422 validation_failed naming the field; 429 when the rate limit of U2 applies; never a 4xx that reveals whether an address exists."
    source: FR1.1, FR1.4, NFR2

  - id: BR1.2
    statement: An unverified account cannot sign in and sees no workspace data.
    category: authorization
    applies_to: [User, Session]
    trigger: POST /auth/login
    logic: "IF the password matches AND status is unverified THEN refuse with 403 and the verification prompt and create no session. IF the password does not match, or the address is unknown, THEN answer 401 with the same body in both cases."
    violation: "403 forbidden for unverified; 401 unauthenticated otherwise; an audit entry with outcome refused."
    source: FR1.1

  - id: BR1.3
    statement: A verification token works once, until it expires, and then activates the account.
    category: validation
    applies_to: [VerificationToken, User]
    trigger: POST /auth/verify-email
    logic: "IF the hash of the token matches a VerificationToken that is not used and not expired (24 hours, working value) THEN set usedAt, set the user's status to active and emailVerifiedAt to now in one transaction. OTHERWISE refuse."
    violation: "422 validation_failed for an unknown, used or expired token; no information about which."
    source: FR1.1

  - id: BR1.4
    statement: Every sign-in starts a new session with a new session id and a new CSRF token.
    category: policy
    applies_to: [Session]
    trigger: successful POST /auth/login
    logic: "Create a Session with a fresh unpredictable sessionId and csrfToken, set the cookie as HttpOnly, Secure and SameSite=Lax, and return the CSRF token in the Me response. IF a request already carries an older session id THEN that session ends. A session is invalid 30 minutes after last use and 12 hours after creation."
    violation: "401 unauthenticated for a missing, expired or ended session."
    source: NFR2

  - id: BR1.5
    statement: Every state-changing request needs the CSRF token, and unauthenticated state-changing requests need an Origin equal to the app's own.
    category: validation
    applies_to: [Session]
    trigger: any POST, PUT, PATCH or DELETE
    logic: "IF the route is authenticated AND the X-CSRF-Token header is missing or differs from the session's token THEN refuse. IF the route is signup, login, verify-email or password-reset AND the Origin header is missing or differs from the app's origin THEN refuse."
    violation: "403 forbidden with details.reason csrf_invalid; no change is made."
    source: NFR2

  - id: BR1.6
    statement: Every request carries a workspace context, and a record of another workspace answers as not found.
    category: authorization
    applies_to: [all workspace-scoped entities]
    trigger: every component read or write
    logic: "The context is built once per request from the session (workspaceId, userId, role, requestId). Every query filters by workspaceId. IF a record exists in another workspace THEN answer exactly as if it does not exist. Background work builds its own context for one workspace and never spans workspaces."
    violation: "404 not_found; a test per route proves a user of workspace A gets 404 for workspace B's case, document, value, check, exception, draft, approval, contact and timeline."
    source: NFR1

  - id: BR1.7
    statement: Owner-only actions are refused for any other role, and the refusal is audited.
    category: authorization
    applies_to: [User]
    trigger: approve, reject, set AI processing (and the U11 and U2 Owner-only actions when they exist)
    logic: "IF the action is Owner-only AND the context role is not owner THEN refuse and write an audit entry with outcome refused. The check is one function (authorize) used by every component; no component keeps its own copy. U1 has only Owners, but the check and its tests are real."
    violation: "403 forbidden; audit action authorization-refused."
    source: FR2.3

  - id: BR1.8
    statement: AI processing is off for a new workspace, and only the Owner changes it.
    category: policy
    applies_to: [Workspace]
    trigger: GET and PUT /workspace/ai-processing
    logic: "A new workspace has aiProcessingEnabled false. IF the Owner sends enabled true THEN the request must carry a consentNoticeVersion; store it with the user and time as the consent record. IF the Owner sends enabled false THEN keep the old consent record and set the flag false. Every change writes an audit entry. U1 shows no consent notice text beyond a plain confirmation; U2 adds the notice and full consent screen."
    violation: "403 forbidden for a non-Owner; 422 validation_failed when enabling without a consent notice version."
    source: FR5.1, FR5.3

  # BR2 Intake and documents (Case, DocumentStore)
  - id: BR2.1
    statement: A case needs a buyer of the same workspace and a PO reference.
    category: validation
    applies_to: [Case, Buyer]
    trigger: POST /cases
    logic: "IF buyerId names a Buyer of the same workspace AND poReference is 1 to 60 characters after trimming THEN create the Case in state new, version 1, contentVersion 0, with the next caseNumber of the workspace (pattern C-0001), and write a case-created timeline event and an audit entry in the same transaction."
    violation: "422 validation_failed naming the field; 404 for a buyer of another workspace."
    source: FR4.1

  - id: BR2.2
    statement: A buyer contact is the only possible recipient, and adding one is audited.
    category: constraint
    applies_to: [Buyer, BuyerContact]
    trigger: POST /buyers, POST /buyers/{id}/contacts
    logic: "IF the name is 1 to 160 characters AND the email is a valid address of at most 254 characters AND (buyerId, email) is not already saved THEN save it and write an audit entry. An Accounts executive or an Owner may add a contact. Changing a contact's email sets changedAt."
    violation: "422 validation_failed; 409 conflict for a duplicate contact."
    source: FR3.1, FR3.3

  - id: BR2.3
    statement: An upload is accepted only if its bytes are a readable PDF within the limits.
    category: validation
    applies_to: [Document]
    trigger: POST /cases/{id}/documents
    logic: "For each file: decide the type from the bytes, not the file name. IF the file is larger than 10 MB THEN refuse too_large. IF the case already has 10 documents THEN refuse too_many_files. IF the file is empty THEN refuse empty. IF the bytes are not a PDF THEN refuse unsupported. IF the PDF cannot be opened THEN refuse corrupted. IF the PDF is password-protected THEN refuse password_protected. IF a document of the case has the same SHA-256 THEN refuse duplicate. Accepted files are kept when others in the same request are refused (partial acceptance). The answer is 207 with accepted and refused lists. U4 completes types other than PDF and the broader scenarios."
    violation: "Per-file reason in the 207 body; 413 payload_too_large when the whole request exceeds the size limit; nothing is stored for a refused file."
    source: FR4.1, NFR2

  - id: BR2.4
    statement: Each original is stored unmodified with its hash, assigned a document type, and never overwritten.
    category: constraint
    applies_to: [Document]
    trigger: accepted upload
    logic: "Compute the SHA-256 of the received bytes, store the bytes unmodified under an opaque storage key that includes the workspace and case, set documentType from the request (po or invoice in U1), and keep one PO document and one invoice document per case. IF a second PO or invoice is uploaded THEN refuse it with the existing reason unsupported in the 207 body and keep the first. Never execute or render the content on the server."
    violation: "207 refused entry; the stored file is untouched."
    source: FR4.1, NFR2

  - id: BR2.5
    statement: A document change goes to Case first and DocumentStore second.
    category: constraint
    applies_to: [Case, Document]
    trigger: accepted upload
    logic: "The API layer calls Case.registerDocumentChange before DocumentStore stores the file. Case refuses in awaiting-approval, accepted and closed, and while sendMarker is pending or unknown; otherwise it raises contentVersion by 1, moves new to documents-ready, and returns ready-for-checks, checks-complete or sent to ready-for-checks. IF the store then fails THEN the raised contentVersion stays (it only makes earlier checks stale), the failure is reported, and nothing is shown as stored."
    violation: "409 transition_refused with the state named."
    source: FR4.1, FR11.4

  - id: BR2.6
    statement: A file is served only to a user of its own workspace, and each view is audited.
    category: authorization
    applies_to: [Document]
    trigger: GET /documents/{id}
    logic: "IF the document belongs to the context's workspace THEN return the file with a download disposition and write an audit entry (document-viewed). OTHERWISE answer not found."
    violation: "404 not_found."
    source: NFR1

  # BR3 Extraction (Extraction)
  - id: BR3.1
    statement: Extraction runs only when AI processing is on and sends nothing out when it is off.
    category: constraint
    applies_to: [Extraction, Workspace]
    trigger: POST /cases/{id}/extractions
    logic: "IF the workspace flag is false THEN refuse before any call to the AI provider. The flag is read again immediately before each provider call, so turning it off mid-job stops the remaining calls and fails the job. The AI provider adapter itself refuses a call that does not assert the flag was checked. Document text is never written to a log."
    violation: "409 conflict with details.reason ai_processing_off; no provider call; no job."
    source: FR5.2, NFR3

  - id: BR3.2
    statement: Extraction starts only for a case in documents-ready that has both its PO and its invoice, and only one job runs per case.
    category: constraint
    applies_to: [Extraction, Case, Job]
    trigger: POST /cases/{id}/extractions
    logic: "IF the state is not documents-ready THEN refuse. IF the case has no PO document or no invoice document THEN refuse listing the missing type. IF a job of kind extraction for the case is queued or running THEN return that job instead of starting another. OTHERWISE create the Job, answer 202 with it, and run one ExtractionRun for each document."
    violation: "409 transition_refused or conflict with details.reason documents_missing; the case is unchanged."
    source: FR6.1

  - id: BR3.3
    statement: Extraction output must match the versioned schema, or nothing is stored.
    category: validation
    applies_to: [ExtractionRun, ExtractedValue]
    trigger: AI provider answer
    logic: "Validate the whole provider answer against schema version 1 (field names from the skeleton field catalogue, quantities as decimal strings, page numbers within the document, quoted text present). IF it does not match THEN mark the run failed with kind invalid_output, store no ExtractedValue, and fail the job with a short reason. A provider timeout, refusal or outage fails the job with the typed kind. No automatic retry of the job."
    violation: "Job status failed with failureReason; the case stays in documents-ready; the user may start extraction again."
    source: FR6.1

  - id: BR3.4
    statement: Every extracted value carries its source, and a value that cannot be read is unresolved, never guessed.
    category: policy
    applies_to: [ExtractedValue]
    trigger: successful extraction
    logic: "Store for each value: field key, raw value, source document, page, location when given, quoted text and confidence. IF the provider lists the field as unresolved, OR returns no value or no quote for it, OR a required field of the catalogue is missing THEN store the field with status unresolved and no raw value. An unresolved value carries no quote and no confidence; its page and quote are optional only in that status. A line whose reference cannot be read is stored as one unresolved value with the placeholder key po.line.unreadable-N.quantity or invoice.line.unreadable-N.quantity (N counts from 1 per document), so the person can see it, ; U1 has no way to fix it (manual line matching is U6), so the case stays in values-review and a check request lists it as an unmatched line. This is an accepted limit of the skeleton: the person can only delete nothing and start a new case with clean documents. An extracted value is a proposal; nothing uses it until it is confirmed."
    violation: "Not applicable: the rule never fails an extraction, it marks fields unresolved."
    source: FR6.1, FR6.3

  - id: BR3.5
    statement: A successful extraction opens the review of values and records its cost.
    category: policy
    applies_to: [Case, ExtractionRun, ConfirmedValue]
    trigger: job succeeded
    logic: "In one transaction: for each ExtractedValue create a ConfirmedValue with status unconfirmed (or unresolved), request the Case transition start-values-review, write a timeline event and an audit entry, and store calls, tokens and estimated cost on the run. IF the Case transition is refused THEN the job fails and no value is kept."
    violation: "Job status failed; nothing partially stored."
    source: FR6.1, NFR12

  # BR4 Value confirmation (ValueReview, thin)
  - id: BR4.1
    statement: A quantity is money-affecting and stays unconfirmed until a person confirms or corrects it.
    category: policy
    applies_to: [ConfirmedValue]
    trigger: creation and every later read
    logic: "In U1 the money-affecting set is the quantity of a PO or invoice line. The flag comes from the field catalogue, not from the caller. A value is unconfirmed until its status is confirmed or corrected. No check runs on, and no draft cites, an unconfirmed value."
    violation: "checks_blocked (BR5.1) or approval_blocked cited_value_unconfirmed (BR7.6)."
    source: FR7.1, FR7.2

  - id: BR4.2
    statement: Confirm, correct and enter are the only ways a value becomes current, and each keeps history.
    category: policy
    applies_to: [ConfirmedValue, ValueChange]
    trigger: PUT /cases/{id}/values/{fieldKey}
    logic: "confirm: allowed when a proposed value exists; currentValue stays the proposed value and the status becomes confirmed. correct: the new value replaces currentValue and the status becomes corrected. enter: allowed only for an unresolved value; the typed value becomes currentValue and the status becomes corrected. A new value for a quantity is a decimal string, zero or more, with 1 to 12 integer digits and at most 3 fraction digits (working values), no sign and no leading zeros except a single 0; the stored form is canonical (trailing fraction zeros removed), so equal quantities compare and hash equally. Confirm on an already confirmed value, or correct to the same value, changes nothing and returns the current value without raising any version. The same transaction writes a ValueChange (previous value, new value, who, when), raises valueVersion by 1, calls Case.bumpContentVersion, writes a timeline event and an audit entry (without the values). An Accounts executive or an Owner may act."
    violation: "422 validation_failed for a bad value or an action not allowed for the status; 404 for an unknown field key."
    source: FR7.2, FR7.3

  - id: BR4.3
    statement: A save with an old version is refused and shows the newer value.
    category: constraint
    applies_to: [ConfirmedValue]
    trigger: PUT /cases/{id}/values/{fieldKey}
    logic: "IF valueVersion in the request differs from the stored version THEN make no change and answer with the current value. Last write never silently wins."
    violation: "409 version_conflict with details.currentVersion and details.currentValue."
    source: FR7.2

  - id: BR4.4
    statement: Values in the case can change again after checks or approval, and then earlier results are stale.
    category: constraint
    applies_to: [Case, CheckRun, ApprovalRequest]
    trigger: a confirmed value changes
    logic: "IF the case state is ready-for-checks, checks-complete, awaiting-approval or sent AND sendMarker is none THEN Case returns it to ready-for-checks (the contentVersion has risen, so the check run is stale and an open approval is void). IF sendMarker is pending or unknown THEN refuse the change."
    violation: "409 transition_refused naming the marker."
    source: FR7.2, FR10.5

  - id: BR4.5
    statement: The case is ready for checks only when every quantity is confirmed and every PO line has an invoice line with the same line reference.
    category: policy
    applies_to: [Case, ConfirmedValue]
    trigger: after any value confirmation or correction while the state is values-review
    logic: "IF every money-affecting ConfirmedValue of the case has status confirmed or corrected AND every PO line reference has an invoice line with the identical reference and no invoice line is left without a PO line THEN ValueReview requests the Case transition mark-ready-for-checks. OTHERWISE the case stays in values-review. U1 has no manual line matching; U6 adds it."
    violation: "Not applicable: the rule only decides readiness; blocked reasons are reported by BR5.1."
    source: FR8.1, FR11.3

  # BR5 Deterministic check (ValidationRules, thin)
  - id: BR5.1
    statement: Checks run only on confirmed values, and an early request lists what is missing.
    category: constraint
    applies_to: [CheckRun]
    trigger: POST /cases/{id}/checks
    logic: "IF any money-affecting value is not confirmed or corrected, OR a PO line has no invoice line of the same reference, OR an invoice line has no PO line, THEN refuse and list each unconfirmed field key and each unmatched line reference. IF the case state is not ready-for-checks THEN refuse as a transition."
    violation: "409 checks_blocked with unconfirmedFields and unmatchedLines; 409 transition_refused for a wrong state."
    source: FR7.2, FR8.1

  - id: BR5.2
    statement: The rule PO_INVOICE_QUANTITY compares the confirmed invoice quantity with the confirmed PO quantity of the same line using exact decimals.
    category: calculation
    applies_to: [CheckResult]
    trigger: a check run
    logic: "For each matched line: compare invoiceQuantity with poQuantity as exact decimals (no floating point). IF equal THEN outcome pass. IF different THEN outcome fail with comparedValues poQuantity, invoiceQuantity and difference (invoiceQuantity minus poQuantity, a signed decimal string, no rounding because both are exact decimals). IF an input is missing at run time THEN outcome cannot-determine with the missing items. No AI model, no prompt text and no date logic takes part in this rule. Dates, prices, totals and other rules are U7."
    violation: "Not applicable: a failed rule is a result, not an error."
    source: FR8.1, FR8.8, NFR7

  - id: BR5.3
    statement: The same confirmed inputs always give the same results, and each result names its rule and rule set.
    category: policy
    applies_to: [CheckRun, CheckResult]
    trigger: a check run
    logic: "Record ruleSetVersion (skeleton-1) and a hash of the sorted confirmed inputs on the run; each result names ruleId. Running twice on the same inputs gives equal results and an equal inputsHash. A rule change means a new ruleSetVersion."
    violation: "Not applicable."
    source: FR8.1, NFR7

  - id: BR5.4
    statement: A check run is stale when the case content has changed since it ran.
    category: constraint
    applies_to: [CheckRun, CaseException]
    trigger: any read of a run or of an exception
    logic: "IF the run's caseContentVersion is less than the case's current contentVersion THEN stale is true. Staleness is found by comparing, never pushed. A stale run cannot feed a new draft or an approval."
    violation: "409 conflict on draft creation (BR7.1); approval_blocked checks_stale (BR7.6)."
    source: FR8.1, FR10.5

  - id: BR5.5
    statement: A completed run moves the case to checks-complete in the same transaction that stores it.
    category: policy
    applies_to: [Case, CheckRun]
    trigger: a check run
    logic: "Store the CheckRun, its CheckResults, create the exceptions (BR6.1), request the Case transition complete-checks, write the timeline event and the audit entry check-run, all in one transaction. The run reads contentVersion and the case version inside that transaction and the Case transition carries that expected version, so a value change that commits first makes the run fail with version_conflict and none of it is kept; the user runs the check again. Case.bumpContentVersion raises contentVersion and also Case.version by 1. IF any part fails THEN none of it is kept."
    violation: "500 server_error with a request id; no partial state."
    source: FR8.1, NFR6

  # BR6 Exceptions (ExceptionDiagnosis, thin)
  - id: BR6.1
    statement: Each failed, review or cannot-determine result becomes one exception from a fixed template.
    category: policy
    applies_to: [CaseException]
    trigger: a check run completes
    logic: "For each result whose outcome is not pass create one CaseException with issue from the rule catalogue (for PO_INVOICE_QUANTITY: 'Invoice quantity differs from PO quantity for line {lineRef}'), the compared values, unknowns from the missing items, likelyOwner 'to be determined', nextStep 'Ask the buyer to confirm the correct quantity for line {lineRef}', and notVerified containing buyer-receipt-status. No AI writes any of these in U1."
    violation: "Not applicable."
    source: FR8.1, FR9.1

  - id: BR6.2
    statement: Every statement is cited, and one without a source is dropped.
    category: policy
    applies_to: [ExplanationStatement]
    trigger: exception creation
    logic: "Build the statement from the template 'Invoice line {lineRef} states quantity {invoiceQuantity}; PO line {lineRef} states quantity {poQuantity}.' with sourceRefs set to the sources (document, page, quoted text) of the two confirmed values' extracted proposals. A value typed by hand has no extracted source: IF a needed source is missing THEN do not store the statement and add the field to the exception's unknowns."
    violation: "Statement not stored; the exception shows the unknown."
    source: FR9.2

  - id: BR6.3
    statement: Buyer receipt status is not verified in U1.
    category: policy
    applies_to: [CaseException]
    trigger: exception creation
    logic: "Because no receipt document type is accepted in U1, every exception lists buyer-receipt-status in notVerified and never states that goods were received."
    violation: "Not applicable."
    source: FR9.4

  # BR7 Draft and approval (DraftApproval, thin)
  - id: BR7.1
    statement: A draft is created from exceptions of a current check run.
    category: constraint
    applies_to: [Draft]
    trigger: POST /cases/{id}/drafts
    logic: "IF the case state is checks-complete AND the latest check run is not stale AND every exceptionId names a not-stale exception of this case THEN create the Draft with a template subject and body that restate the cited statements, citations from the statements' sources, no attachments, and the proposed contact when the buyer has exactly one saved contact (otherwise none). No AI draft call is made in U1."
    violation: "409 conflict with details.reason checks_stale or case_state; 422 validation_failed for an empty exceptionIds list."
    source: FR10.3

  - id: BR7.2
    statement: Editing a draft needs the current version and voids any open approval.
    category: constraint
    applies_to: [Draft, ApprovalRequest]
    trigger: PUT /drafts/{id}
    logic: "IF draftVersion differs from the stored version THEN refuse with the newer draft. OTHERWISE save, raise the version by 1, set any open ApprovalRequest to voided, set the draft to draft again (editing a rejected or voided draft does the same; an approved draft cannot be edited, and its approval is spent) and, when the case is awaiting-approval with no marker pending or unknown, request the Case transition void-approval (back to checks-complete). Subject must be 1 to 200 characters and body 1 to 10000."
    violation: "409 version_conflict; 422 validation_failed; 409 transition_refused when a send is pending or unknown."
    source: FR10.3

  - id: BR7.3
    statement: An approval request moves the case to awaiting-approval and binds nothing yet.
    category: policy
    applies_to: [ApprovalRequest, Case]
    trigger: POST /drafts/{id}/approval-requests
    logic: "IF the draft status is draft AND the case state is checks-complete AND the latest check run is not stale AND the draft has no open request THEN create the ApprovalRequest with caseContentVersion equal to the case's current value, set the draft to approval-requested, request the Case transition request-approval, write the timeline event and audit entry. An Accounts executive or an Owner may request."
    violation: "409 conflict or transition_refused naming the reason."
    source: FR10.3

  - id: BR7.4
    statement: The content hash covers exactly what the Owner sees, for one recipient.
    category: calculation
    applies_to: [ApprovalRequest]
    trigger: GET /approvals/{id} and POST /approvals/{id}/approve
    logic: "contentHash is the SHA-256 of a fixed canonical text made from subject, body, the sorted attachment hashes (none in U1), the citations in order, and the recipient's address. The same inputs always give the same hash. The preview picks the recipient from the contactId query, else the draft's proposed contact, else the buyer's only saved contact; with none selected the preview answers selectedContactId null and approval is blocked until one is chosen."
    violation: "409 approval_blocked with reason contact_not_saved when the contact is not a saved contact of the case's buyer."
    source: FR10.3

  - id: BR7.5
    statement: A new or changed contact needs a tick from the Owner that the address was checked.
    category: policy
    applies_to: [BuyerContact, ApprovalRequest]
    trigger: preview and approve
    logic: "A contact is new or changed when no SendAttempt with status sent exists for it after its latest addedAt or changedAt. The preview warns contact_new_or_changed with requiresAddressCheck true. Approve is refused unless addressChecked is true when this warning applies."
    violation: "409 approval_blocked with reason contact_new_or_changed_unchecked."
    source: FR10.3

  - id: BR7.6
    statement: Only the Owner approves, and approval is refused unless everything still matches.
    category: authorization
    applies_to: [ApprovalRequest, Case, Draft]
    trigger: POST /approvals/{id}/approve
    logic: "Step 1, one transaction (the claim), refusing at the first check that fails: the caller is an Owner (BR1.7); an Idempotency-Key header is present; the approval status is requested; the draft version and recipient hash recomputed now equal the request's contentHash (else content_changed); the case contentVersion equals the request's caseContentVersion (else content_version_changed); the latest check run is not stale (else checks_stale); every cited value is confirmed (else cited_value_unconfirmed); the selected contact is saved for the buyer (else contact_not_saved) and, when new or changed, addressChecked is true. IF all hold THEN, as one atomic compare-and-set that succeeds for exactly one caller (status requested to approved), mark the approval approved with decidedBy and decidedAt, store the key and body digest, and call Case.setSendMarker(pending, approvalContentVersion); commit. A concurrent approve with a different key loses the compare-and-set and gets approval_already_used. Step 2, after the commit and outside any transaction: call EmailDelivery.send with the full snapshot. The provider call is never inside the approval transaction, so a rollback cannot leave a sent mail without a recorded approval. If EmailDelivery refuses before writing an attempt (hash_mismatch, approver_not_owner, recipient_not_saved, attempt_exists), DraftApproval records the outcome failed through Case.recordSendOutcome so the marker is cleared and the case returns to checks-complete; the approval is spent and a new one is needed."
    violation: "403 forbidden for non-Owner; 409 approval_blocked with the list of reasons; nothing is sent and the marker is not set."
    source: FR10.3, FR10.4, FR2.3

  - id: BR7.7
    statement: An approval is used once, and a repeat of the same call returns the same result.
    category: constraint
    applies_to: [ApprovalRequest]
    trigger: POST /approvals/{id}/approve
    logic: "IF the approval is already approved AND the Idempotency-Key and body digest equal the stored ones THEN return the original result as it stands now: the approval's sendResult is none while the send is in flight or when no SendAttempt exists yet (a repeat then returns 202 with sendResult pending and never starts a second send), otherwise the attempt's recorded status. The approval's own status, not the SendAttempt, is the once-only guard. IF the approval is already approved with a different key or body THEN refuse. Voided, rejected and spent approvals cannot be approved."
    violation: "409 approval_blocked with reason approval_already_used or approval_voided."
    source: FR10.4, NFR10

  - id: BR7.8
    statement: The Owner can reject with a reason, and the case goes back to checks-complete.
    category: authorization
    applies_to: [ApprovalRequest, Case, Draft]
    trigger: POST /approvals/{id}/reject
    logic: "IF the caller is an Owner AND the approval status is requested AND the reason is 1 to 500 characters THEN set the approval rejected with the reason, set the draft rejected, request the Case transition reject-approval, write the timeline event and audit entry."
    violation: "403 forbidden; 422 validation_failed without a reason; 409 conflict when the status is not requested."
    source: FR10.3

  - id: BR7.9
    statement: The send result decides the case state, and a failed or unknown send is never retried.
    category: policy
    applies_to: [Case, ApprovalRequest]
    trigger: EmailDelivery.send returns
    logic: "On sent: Case.recordSendOutcome(sent) moves the case to sent and clears the marker. On failed: Case.recordSendOutcome(failed) returns the case to checks-complete and the approval is spent, so a new approval is needed. On unknown: Case.recordSendOutcome(unknown) sets the marker to unknown and keeps the state; the Owner resolves it in U11. DraftApproval records the outcome; nothing retries."
    violation: "Case refuses with outcome_already_recorded or approval_mismatch for a stale or duplicate outcome."
    source: FR10.4, NFR10

  # BR8 Sending (EmailDelivery, thin)
  - id: BR8.1
    statement: Sending refuses if the snapshot does not hash to the approved content.
    category: validation
    applies_to: [SendAttempt]
    trigger: EmailDelivery.send
    logic: "Recompute the hash from the snapshot received and compare it with the contentHash received. IF they differ THEN refuse without writing an attempt."
    violation: "Typed refusal hash_mismatch; DraftApproval reports approval_blocked content_changed."
    source: FR10.4

  - id: BR8.2
    statement: The approver must be an Owner and the recipient a saved contact of the case's buyer.
    category: authorization
    applies_to: [SendAttempt]
    trigger: EmailDelivery.send
    logic: "Ask IdentityWorkspace whether the approver is an Owner of the workspace and ask Case whether the recipient contact belongs to the case's buyer. IF either answer is no THEN refuse. Exactly one recipient; no CC, no BCC, no list address."
    violation: "Typed refusal approver_not_owner or recipient_not_saved."
    source: FR10.4

  - id: BR8.3
    statement: At most one send per approval, recorded before the provider is called.
    category: constraint
    applies_to: [SendAttempt]
    trigger: EmailDelivery.send
    logic: "In one transaction write a SendAttempt with status pending (unique per approvalId) and its audit entry, then call the mail provider. IF a SendAttempt already exists for the approvalId THEN refuse. Afterwards record sent with the provider message id, or failed with the reason, or unknown when the provider gave no answer or the outcome write failed."
    violation: "Typed refusal attempt_exists; failure and unknown outcomes are returned as results."
    source: FR10.4, NFR10

  - id: BR8.4
    statement: Old pending markers can be found so a later sweeper can settle them.
    category: constraint
    applies_to: [Case, SendAttempt]
    trigger: Case.listStaleMarkers
    logic: "Return cases of one workspace whose sendMarker is pending and whose sendMarkerSetAt is older than the given minutes (the working value is 10), with the approval id. A marker already unknown is not returned. U1 provides this operation only; the minute-by-minute sweeper job is U9."
    violation: "Not applicable."
    source: FR10.4, NFR10

  - id: BR8.5
    statement: The skeleton sends only to the local test mailbox, and message text is never logged.
    category: policy
    applies_to: [SendAttempt]
    trigger: provider call
    logic: "The mail provider adapter's default implementation writes the message to a local test mailbox that tests and the verification command read. Logs and audit entries hold ids and statuses only."
    violation: "Not applicable."
    source: FR10.4, NFR3

  # BR9 Case state machine (Case, thin)
  - id: BR9.1
    statement: Only transitions in the Case states table are applied; everything else is refused whoever asks.
    category: constraint
    applies_to: [Case]
    trigger: any request that changes state
    logic: "Case alone changes state. The accepted requests in U1 are listed in functional-spec.md 'Case transition names'. Any other name, and any listed name from a state it does not start from, is refused. The lifecycle actions request-acceptance, accept, close, reopen, resolve-send-delivered and resolve-send-not-sent are refused in U1 and become available in U11."
    violation: "409 transition_refused."
    source: FR11.4, FR8.1

  - id: BR9.2
    statement: Every transition names the version it expects, and every change raises the version.
    category: constraint
    applies_to: [Case]
    trigger: Case.requestTransition and marker changes
    logic: "IF expectedCaseVersion differs from Case.version THEN refuse. Every applied transition and every marker change raises version by 1 and updatedAt."
    violation: "409 version_conflict with the current case."
    source: FR11.4

  - id: BR9.3
    statement: Document changes and value changes raise contentVersion; state changes do not.
    category: calculation
    applies_to: [Case]
    trigger: registerDocumentChange, bumpContentVersion
    logic: "contentVersion rises by 1 for each accepted document change and each confirmed or corrected value. It never falls. Case never pushes staleness; readers compare."
    violation: "Not applicable."
    source: FR8.1, FR10.5

  - id: BR9.4
    statement: The send marker is set only for the approval that is current.
    category: constraint
    applies_to: [Case]
    trigger: Case.setSendMarker
    logic: "IF the state is awaiting-approval AND the marker is none AND approvalContentVersion equals the case's contentVersion THEN set the marker to pending, store the approval id and the time. OTHERWISE refuse."
    violation: "content_version_mismatch or transition_refused."
    source: FR10.4, NFR10

  - id: BR9.5
    statement: A send outcome applies only to the case's one pending approval, once.
    category: constraint
    applies_to: [Case]
    trigger: Case.recordSendOutcome
    logic: "IF the marker is pending (or unknown for a later resolution) AND approvalId equals the stored approval id THEN apply: sent moves to sent, failed moves to checks-complete, unknown sets the marker unknown. IF the outcome for that approval was already recorded THEN outcome_already_recorded. IF approvalId differs THEN approval_mismatch."
    violation: "outcome_already_recorded or approval_mismatch."
    source: FR10.4, NFR10

  - id: BR9.6
    statement: Every state change writes a timeline event and an audit entry in the same transaction.
    category: policy
    applies_to: [Case, TimelineEvent, AuditEntry]
    trigger: any applied transition
    logic: "The Case component writes the new state, the TimelineEvent and the AuditEntry together. IF the audit write fails THEN the transition fails."
    violation: "500 server_error; the state is unchanged."
    source: FR12.1, NFR6

  # BR10 Audit (AuditRetention, thin)
  - id: BR10.1
    statement: An audit entry is written in the same transaction as the action it records.
    category: policy
    applies_to: [AuditEntry]
    trigger: every action in BR10.4
    logic: "Components call the audit write with the workspace context, the action name, the case id when any, the outcome and an entity reference. IF the write fails THEN the action fails."
    violation: "500 server_error; the action is not applied."
    source: NFR6, FR12.1

  - id: BR10.2
    statement: An audit entry never holds document contents or secrets.
    category: constraint
    applies_to: [AuditEntry]
    trigger: every audit write
    logic: "Only ids, action names, outcomes and timestamps are stored. Quoted text, field values, GSTIN, bank details, passwords, tokens and message text are never put in an entry, and a test scans entries from the whole skeleton run for them."
    violation: "The write is refused as a defect; a test fails."
    source: NFR3

  - id: BR10.3
    statement: Audit entries cannot be changed or removed through any interface.
    category: constraint
    applies_to: [AuditEntry]
    trigger: always
    logic: "AuditRetention offers record (and, in U3, read) only. No update or delete operation exists. The public audit log read screen and its Owner-only read are U3 and U12; U1 reads entries only through a test reader."
    violation: "Not applicable: the operation does not exist."
    source: FR12.1, NFR6

  - id: BR10.4
    statement: The skeleton records a fixed list of actions.
    category: policy
    applies_to: [AuditEntry]
    trigger: each action
    logic: "Action names in U1: sign-up, email-verified, sign-in, sign-in-refused, authorization-refused, ai-processing-changed, buyer-created, contact-added, contact-changed, case-created, document-uploaded, document-viewed, extraction-run, value-confirmed, value-corrected, value-entered, check-run, exception-created, draft-created, draft-edited, approval-requested, approval-approved, approval-rejected, approval-voided, send-attempted, send-result, state-changed."
    violation: "A test fails when an action in this list occurs without an entry."
    source: FR12.1, NFR6
```

## Rules summary

| Group | Rules | What they decide | Completed by |
|---|---|---|---|
| BR1 Identity | BR1.1 to BR1.8 | sign-up, verified sign-in, sessions, CSRF, workspace context, Owner-only, AI flag | U2 |
| BR2 Intake | BR2.1 to BR2.6 | case, contact, PDF upload limits, storage, order of document change, scoped file read | U4 |
| BR3 Extraction | BR3.1 to BR3.5 | AI on only, one job, schema check, source evidence, unresolved, cost | U5 |
| BR4 Confirmation | BR4.1 to BR4.5 | quantity confirmation, history, version check, readiness | U6 |
| BR5 Check | BR5.1 to BR5.5 | confirmed-only, quantity rule, determinism, stale, transaction | U7 |
| BR6 Exceptions | BR6.1 to BR6.3 | one per non-pass result, cited statement, receipt not verified | U8 |
| BR7 Draft and approval | BR7.1 to BR7.9 | draft, edit, approval request, hash, Owner approval, once-only, reject, outcome | U10 |
| BR8 Sending | BR8.1 to BR8.5 | hash recheck, Owner and saved contact, at most once, old markers, test mailbox | U9 |
| BR9 Case | BR9.1 to BR9.6 | transitions, version, contentVersion, marker, outcome, timeline | U11 |
| BR10 Audit | BR10.1 to BR10.4 | same transaction, no contents, append-only, action list | U3 |

## Sources

- `requirements.md` (FR1.1, FR1.4, FR2.3, FR3.1, FR3.3, FR4.1, FR5.1 to FR5.3, FR6.1 to FR6.3, FR7.1 to FR7.3, FR8.1, FR8.8, FR9.1, FR9.2, FR9.4, FR10.3 to FR10.5, FR11.3, FR11.4, FR12.1, NFR1, NFR2, NFR3, NFR6, NFR7, NFR10, NFR12).
- `components.md` (component behaviour and the Case states table), `contract-summary.md` (C1 to C9), `unit-of-work.md` (U1 definition and boundaries).
- `functional-design-questions.md` [Q1] to [Q3].

## Assumptions & Open Questions

- [assumption] The 24-hour verification token life, the 10-minute marker age, the 500-character reject reason and the 10000-character draft body are working values.
- [assumption] A second PO or invoice document in one case is refused in U1 only to keep the skeleton to one pair; U4 lifts that.
- [assumption] The check rule name `PO_INVOICE_QUANTITY` and the field key pattern in `functional-spec.md` are U1's choices that U5 and U7 inherit.
- Open: if the process stops between committing the approval claim (BR7.6 step 1) and writing the SendAttempt, the case stays locked with the marker pending until the U9 sweeper and U11 Owner resolution exist; U1 only provides listStaleMarkers (BR8.4). Accepted for the skeleton.
- Open: the exact enumeration text of refusal `reason` codes beyond those already in the contract (for example `documents_missing`, `ai_processing_off`, `case_state`) is added to the contract as additive details by the central controller.

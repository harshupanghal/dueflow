# DueFlow MVP: Component Catalogue

Eleven logical building blocks of the backend (the ten you chose in Q1 A plus Retention, added after the architecture review so case deletion can reach all case data without a call cycle; see ADR-007), plus the case state model. These are code components, not deployable units: grouping into deployable units is decided in Units Generation, and the tech stack in NFR Requirements and Infrastructure Design. The web interface is a separate frontend application that calls the backend only through the API contract (NFR8); it owns no business rules and no entities, so it is not a component here.

## Component catalogue (source of truth)

```yaml
components:
  - name: IdentityWorkspace
    summary: Accounts, sign-in, workspaces, roles and the AI processing setting.
    behaviour: >
      Verified email and password sign-up and Google sign-in; links a Google and an email account with the same verified
      address into one user [Q4]. Creates one isolated workspace per sign-up with the first user as Owner. Issues sessions
      (30 minutes idle, 12 hours absolute) and applies rate limits. Owns the only permission check: given a user and an
      action it answers allow or refuse, and logs refusals. Owner-only actions are approve send, mark accepted, close,
      reopen, delete, manage users and the AI setting; the Accounts executive may also request acceptance [Q5]. Supplies the
      workspace context that every other component must use for every read and write. Holds the AI processing flag and
      consent record; refuses removing or demoting the last Owner. The API layer must call it before reading the audit
      log: only an Owner may read it, and only for their own workspace (AuditRetention itself has no outgoing calls).
    responsibilities:
      - Sign-up, sign-in, email verification, password reset, invites and role changes
      - Workspace isolation context and permission decisions
      - AI processing setting and consent record
    depends_on:
      - component: AuditRetention
        interaction: record sign-in, role, invite and AI setting events
        style: sync
    dependents:
      - component: Case
        interaction: authorize actions and obtain workspace context
      - component: DocumentStore
        interaction: authorize and scope file access
      - component: Extraction
        interaction: check the AI processing setting
      - component: ValueReview
        interaction: authorize confirmations
      - component: ValidationRules
        interaction: authorize check runs
      - component: ExceptionDiagnosis
        interaction: authorize and check the AI processing setting
      - component: DraftApproval
        interaction: authorize drafts and Owner-only approval
      - component: EmailDelivery
        interaction: verify the approver is an Owner of the workspace
      - component: Retention
        interaction: authorize Owner deletion and run per workspace
    external_dependencies:
      - name: Transactional store
        kind: database
        purpose: users, workspaces, invites
      - name: Google sign-in
        kind: third-party-api
        purpose: Google account authentication
      - name: Mail provider
        kind: third-party-api
        purpose: verification and invite emails
    entities:
      - name: Workspace
        identifier: workspaceId
        attributes: [workspaceId, name, aiProcessingEnabled, aiConsentUserId, aiConsentNoticeVersion, createdAt]
      - name: User
        identifier: userId
        attributes: [userId, workspaceId, email, role, status, signInMethods, passwordHash, emailVerifiedAt]
        references:
          - entity: Workspace
            owned_by: IdentityWorkspace
            relationship: each User belongs to exactly one Workspace
      - name: Invite
        identifier: inviteId
        attributes: [inviteId, workspaceId, email, role, status, expiresAt, invitedBy]
        references:
          - entity: Workspace
            owned_by: IdentityWorkspace
            relationship: each Invite is for one Workspace

  - name: Case
    summary: Buyers, contacts, invoice cases, the case state machine, the timeline and deletion of closed cases.
    behaviour: >
      Owns the only case state model (see "Case states"); every other component asks Case to move a case and Case refuses
      any transition not in the table (FR11.4), regardless of caller. Case keeps a contentVersion that ValueReview
      increments (through Case) on every confirmed value or line-match change, and Case increments on reopen and on a
      new document. Staleness is derived by comparison, never pushed: CheckRun and ApprovalRequest record the
      contentVersion they used, and ValidationRules, ExceptionDiagnosis and DraftApproval treat anything older than the
      case's current contentVersion as stale or voided. A change after checks also returns the case to Ready for checks.
      Case and value changes carry a version number for edit conflicts; a save with an old version is refused with the
      newer value shown [Q3]. Case keeps three markers besides the state: sendMarker (none, pending, unknown),
      acceptanceRequested (who, when; set only in Sent) and deletionStatus (none, deleting). Documents: the application
      layer (the API) calls Case.registerDocumentChange first, which refuses in Awaiting approval, Accepted and Closed,
      raises contentVersion, moves New to Documents ready, and returns the case to Ready for checks from later states; only
      then does the API call DocumentStore to store the file. A failed store leaves a raised contentVersion, which only
      makes checks stale and is safe. This keeps Case and DocumentStore free of a dependency in either direction.
      Case.setSendMarker(pending) takes the approval's recorded contentVersion and is refused if the case's current value
      differs. Reopen clears closedAt, so the 90-day clock starts again at the next close. Owns buyers and their saved contacts; sends go only to a saved
      contact. Keeps the timeline of events and buyer replies (text only; the API layer asks Extraction for a proposed classification after Case has saved the reply, and a user confirms it; Case never calls Extraction. Clarified in Contract Design to keep the Unit edge U4 before U5). Refuses deletion while sendMarker is pending or unknown. It
      exposes beginDeletion (sets deletionStatus to deleting) and finishDeletion (removes its own records), which only
      the Retention component calls.
    responsibilities:
      - Buyer, contact and case records
      - Case states, markers, contentVersion and optimistic version checks
      - Timeline and buyer replies
      - Deleting its own case records on request from Retention
    depends_on:
      - component: IdentityWorkspace
        interaction: authorize actions and scope by workspace
        style: sync
      - component: AuditRetention
        interaction: record state changes
        style: sync
    dependents:
      - component: ValueReview
        interaction: request transitions out of the review states
      - component: ValidationRules
        interaction: request the move to Checks complete
      - component: ExceptionDiagnosis
        interaction: read case context
      - component: EmailDelivery
        interaction: confirm the recipient is a saved contact of the case's buyer
      - component: DraftApproval
        interaction: request Awaiting approval, Sent and return transitions, set sendMarker
      - component: Retention
        interaction: begin and finish deletion, list closed cases due for deletion
    external_dependencies:
      - name: Transactional store
        kind: database
        purpose: cases, buyers, contacts, timeline
    entities:
      - name: Buyer
        identifier: buyerId
        attributes: [buyerId, workspaceId, name]
        references:
          - entity: Workspace
            owned_by: IdentityWorkspace
            relationship: each Buyer belongs to one Workspace
      - name: BuyerContact
        identifier: contactId
        attributes: [contactId, buyerId, name, email, addedBy, addedAt, changedAt]
        references:
          - entity: Buyer
            owned_by: Case
            relationship: each BuyerContact belongs to one Buyer
      - name: Case
        identifier: caseId
        attributes: [caseId, workspaceId, buyerId, poReference, invoiceNumber, state, version, contentVersion, sendMarker, acceptanceRequested, deletionStatus, closedAt, createdBy]
        references:
          - entity: Buyer
            owned_by: Case
            relationship: each Case is for one Buyer
          - entity: Workspace
            owned_by: IdentityWorkspace
            relationship: each Case belongs to one Workspace
      - name: TimelineEvent
        identifier: eventId
        attributes: [eventId, caseId, eventType, actorId, occurredAt, summary]
        references:
          - entity: Case
            owned_by: Case
            relationship: each TimelineEvent belongs to one Case
      - name: BuyerReply
        identifier: replyId
        attributes: [replyId, caseId, text, proposedClass, confirmedClass, confirmedBy, addedBy, addedAt]
        references:
          - entity: Case
            owned_by: Case
            relationship: each BuyerReply belongs to one Case

  - name: DocumentStore
    summary: Upload checks and storage of original documents with content hashes.
    behaviour: >
      Accepts PNG, JPEG, PDF, CSV and TXT files up to 10 MB and 10 files per case. Checks content type from the bytes, not
      the file name; refuses or flags empty, corrupted, password-protected, unsupported and duplicate (same hash) files with
      a reason and keeps the accepted files from a partial upload. Stores each original unmodified and never overwrites it.
      Serves a file only to a user of the same workspace. Never executes uploaded content. Deletes all files of a case on
      request from Case.
    responsibilities:
      - Upload validation, hashing and storage of originals
      - Document type assignment and correction
      - Scoped file reads and file deletion
    depends_on:
      - component: IdentityWorkspace
        interaction: authorize and scope file access
        style: sync
      - component: AuditRetention
        interaction: record uploads, views and deletions
        style: sync
    dependents:
      - component: Extraction
        interaction: read originals for extraction
      - component: ExceptionDiagnosis
        interaction: resolve evidence references to documents
      - component: Retention
        interaction: purge all files of a deleted case (idempotent)
    external_dependencies:
      - name: Object storage
        kind: object-store
        purpose: encrypted original files
      - name: Transactional store
        kind: database
        purpose: document metadata
    entities:
      - name: Document
        identifier: documentId
        attributes: [documentId, workspaceId, caseId, documentType, contentHash, originalName, mimeType, sizeBytes, storageKey, uploadedBy, uploadedAt]
        references:
          - entity: Case
            owned_by: Case
            relationship: each Document belongs to one Case
          - entity: Workspace
            owned_by: IdentityWorkspace
            relationship: each Document carries its Workspace so files are scoped without calling Case

  - name: Extraction
    summary: AI reading of documents into typed values with source evidence, and proposed reply classification.
    behaviour: >
      Runs only when the workspace AI processing flag is on; otherwise it creates no values and the user enters them by hand
      through ValueReview. Produces typed records against a versioned schema; each value stores source document, page or
      location, quoted text, confidence and status, or is marked unresolved and never guessed. Handles English and Hindi
      text. Output is a proposal, never a fact, until ValueReview confirms it. Reports AI cost per run. Proposes a
      classification for a pasted buyer reply for a user to confirm. Sends nothing to an AI provider when the setting is off
      and keeps no document text in logs.
    responsibilities:
      - Extraction runs and the versioned extraction schema
      - Proposed values with evidence and confidence
      - Proposed buyer reply classification
    depends_on:
      - component: DocumentStore
        interaction: read originals
        style: sync
      - component: IdentityWorkspace
        interaction: check the AI processing setting
        style: sync
      - component: AuditRetention
        interaction: record runs and cost
        style: sync
    dependents:
      - component: ValueReview
        interaction: read proposed values
      - component: Retention
        interaction: purge runs and proposed values of a deleted case (idempotent)
    external_dependencies:
      - name: AI and OCR provider
        kind: third-party-api
        purpose: read documents and classify text
      - name: Transactional store
        kind: database
        purpose: runs and proposed values
    entities:
      - name: ExtractionRun
        identifier: runId
        attributes: [runId, workspaceId, caseId, documentId, schemaVersion, status, startedAt, finishedAt, calls, tokens, estimatedCost]
        references:
          - entity: Document
            owned_by: DocumentStore
            relationship: each ExtractionRun reads one Document
          - entity: Case
            owned_by: Case
            relationship: each ExtractionRun belongs to one Case
      - name: ExtractedValue
        identifier: extractedValueId
        attributes: [extractedValueId, runId, fieldName, rawValue, sourceDocumentId, page, location, quotedText, confidence, status]
        references:
          - entity: ExtractionRun
            owned_by: Extraction
            relationship: each ExtractedValue comes from one ExtractionRun
          - entity: Document
            owned_by: DocumentStore
            relationship: each ExtractedValue cites one source Document (sourceDocumentId)

  - name: ValueReview
    summary: Human confirmation and correction of values, and confirmation of line matches.
    behaviour: >
      Holds the confirmed value of each field, created from a proposal or typed by hand when AI processing is off. A
      money-affecting field (quantity, unit price, line and invoice totals, tax amount and rate, currency, stated due date)
      is Unconfirmed until a user confirms or corrects it; each confirmation records original value, new value, who and
      when. Bulk confirm is allowed only for Unconfirmed values with confidence 0.90 or higher, never Unresolved ones
      [Q6]. Line matches suggested by AI or entered by hand must be confirmed before checks use them (FR8.5). When every
      money-affecting value is confirmed and every PO line is matched, it asks Case to move to Ready for checks. Saves
      carry a version; an old version is refused [Q3]. Lists unconfirmed fields when checks are requested too early.
    responsibilities:
      - Confirmed values and their history
      - Line matches
      - Readiness for checks
    depends_on:
      - component: Extraction
        interaction: read proposed values and evidence
        style: sync
      - component: Case
        interaction: request transitions and check the case version
        style: sync
      - component: IdentityWorkspace
        interaction: authorize confirmations
        style: sync
      - component: AuditRetention
        interaction: record confirmations and corrections
        style: sync
    dependents:
      - component: ValidationRules
        interaction: read confirmed values and line matches
      - component: ExceptionDiagnosis
        interaction: read confirmed values
      - component: Retention
        interaction: purge confirmed values and matches of a deleted case (idempotent)
    external_dependencies:
      - name: Transactional store
        kind: database
        purpose: confirmed values and matches
    entities:
      - name: ConfirmedValue
        identifier: confirmedValueId
        attributes: [confirmedValueId, workspaceId, caseId, fieldName, extractedValueId, originalValue, currentValue, status, version, confirmedBy, confirmedAt]
        references:
          - entity: ExtractedValue
            owned_by: Extraction
            relationship: a ConfirmedValue may start from one ExtractedValue
          - entity: Case
            owned_by: Case
            relationship: each ConfirmedValue belongs to one Case
      - name: LineMatch
        identifier: matchId
        attributes: [matchId, workspaceId, caseId, poLineRef, invoiceLineRef, deliveryLineRef, status, suggestedBy, confirmedBy, confirmedAt]
        references:
          - entity: Case
            owned_by: Case
            relationship: each LineMatch belongs to one Case

  - name: ValidationRules
    summary: Deterministic checks on confirmed values using exact decimal money and plain date logic.
    behaviour: >
      Pure code, no AI. Runs only on confirmed values and confirmed line matches; refuses and lists unconfirmed fields
      otherwise. Checks PO against invoice, invoice against delivery and buyer receipt, arithmetic, and dates (PO validity,
      invoice and delivery order) with one documented rounding rule and exact decimals. Flags partial delivery, split
      invoice, credit note and partial payment as needs human review. Returns pass, fail, review or cannot determine with
      the missing items. Identical inputs give identical results, each naming rule and rule-set version. Shows the due date
      as written, with no legal or interest calculation. Asks Case to move to Checks complete.
    responsibilities:
      - Versioned rule set
      - Check runs and results
      - Stale detection: a run is stale when its caseContentVersion is older than the case's current one
    depends_on:
      - component: ValueReview
        interaction: read confirmed values and line matches
        style: sync
      - component: Case
        interaction: request the move to Checks complete
        style: sync
      - component: IdentityWorkspace
        interaction: authorize check runs
        style: sync
      - component: AuditRetention
        interaction: record check runs
        style: sync
    dependents:
      - component: ExceptionDiagnosis
        interaction: read check results
      - component: Retention
        interaction: purge check runs and results of a deleted case (idempotent)
    external_dependencies:
      - name: Transactional store
        kind: database
        purpose: check runs and results
    entities:
      - name: RuleSet
        identifier: ruleSetVersion
        attributes: [ruleSetVersion, releasedAt, description]
      - name: CheckRun
        identifier: checkRunId
        attributes: [checkRunId, workspaceId, caseId, ruleSetVersion, caseContentVersion, inputsHash, ranBy, ranAt]
        references:
          - entity: RuleSet
            owned_by: ValidationRules
            relationship: each CheckRun uses one RuleSet version
          - entity: Case
            owned_by: Case
            relationship: each CheckRun belongs to one Case
      - name: CheckResult
        identifier: checkResultId
        attributes: [checkResultId, checkRunId, ruleId, outcome, comparedValues, missingItems]
        references:
          - entity: CheckRun
            owned_by: ValidationRules
            relationship: each CheckResult belongs to one CheckRun

  - name: ExceptionDiagnosis
    summary: Exceptions from check results, with cited explanations and abstention.
    behaviour: >
      Creates one exception per failed or flagged result with issue, compared values, source references, unknowns, likely
      owner and next step. Explanations may be written by AI only when the AI setting is on and only from confirmed values and
      documents; every factual statement carries a source reference and a statement without one is not stored or shown.
      With incomplete or contradictory evidence it states cannot determine and the missing items. Buyer receipt and approval
      status is Not verified unless evidence in the case proves it. Marks exceptions stale when their check run is stale.
    responsibilities:
      - Exceptions and their evidence links
      - Cited explanation statements and abstention
    depends_on:
      - component: ValidationRules
        interaction: read check results
        style: sync
      - component: ValueReview
        interaction: read confirmed values
        style: sync
      - component: DocumentStore
        interaction: resolve evidence to documents
        style: sync
      - component: Case
        interaction: read case context
        style: sync
      - component: IdentityWorkspace
        interaction: authorize and check the AI processing setting
        style: sync
      - component: AuditRetention
        interaction: record exception creation
        style: sync
    dependents:
      - component: DraftApproval
        interaction: read exceptions and citations for drafts
      - component: Retention
        interaction: purge exceptions and statements of a deleted case (idempotent)
    external_dependencies:
      - name: AI provider
        kind: third-party-api
        purpose: write cited explanations
      - name: Transactional store
        kind: database
        purpose: exceptions and statements
    entities:
      - name: CaseException
        identifier: exceptionId
        attributes: [exceptionId, workspaceId, caseId, checkResultId, issue, comparedValues, unknowns, likelyOwner, nextStep]
        references:
          - entity: CheckResult
            owned_by: ValidationRules
            relationship: each CaseException comes from one CheckResult
          - entity: Case
            owned_by: Case
            relationship: each CaseException belongs to one Case; it is stale when its check run is older than the case contentVersion
      - name: ExplanationStatement
        identifier: statementId
        attributes: [statementId, exceptionId, text, sourceRefs]
        references:
          - entity: CaseException
            owned_by: ExceptionDiagnosis
            relationship: each ExplanationStatement belongs to one CaseException

  - name: DraftApproval
    summary: Drafts for the buyer, Owner approval bound to exact content and recipient, and rejection.
    behaviour: >
      Builds a draft from confirmed exceptions with cited claims (from a plain template when AI processing is off).
      The drafter proposes one saved buyer contact; the Owner confirms or changes it at approval and is the only one who may
      approve. An approval is bound to a hash of subject, body, attachment hashes, citations and recipient, and to the case
      contentVersion at request time. It is void when the draft or contact changed (hash differs) or when the case's current
      contentVersion is newer (any value, line match, document or reopen change); DraftApproval checks both at approve time by
      reading Case, so no other component has to push a void. Approve is blocked when checks are stale or a cited value is
      unconfirmed; a contact added or changed since the last send requires the Owner to tick that the address was checked.
      On approval it sets Case sendMarker to pending, then calls EmailDelivery with the full message snapshot, approvalId,
      content hash and the approver; on the result it asks Case to set Sent, return to Checks complete, or mark unknown.
      It never sends on its own.
    responsibilities:
      - Drafts and edits
      - Approval requests, decisions and voiding rules
    depends_on:
      - component: ExceptionDiagnosis
        interaction: read exceptions and citations
        style: sync
      - component: Case
        interaction: request transitions and read contacts
        style: sync
      - component: IdentityWorkspace
        interaction: Owner-only approval and AI setting
        style: sync
      - component: EmailDelivery
        interaction: send an approved message
        style: sync
      - component: AuditRetention
        interaction: record drafts, requests, approvals and rejections
        style: sync
    dependents:
      - component: Retention
        interaction: purge drafts and approvals of a deleted case (idempotent)
    external_dependencies:
      - name: AI provider
        kind: third-party-api
        purpose: draft text when AI processing is on
      - name: Transactional store
        kind: database
        purpose: drafts and approvals
    entities:
      - name: Draft
        identifier: draftId
        attributes: [draftId, workspaceId, caseId, exceptionIds, subject, body, attachmentDocumentIds, proposedContactId, status, version]
        references:
          - entity: Case
            owned_by: Case
            relationship: each Draft belongs to one Case
          - entity: BuyerContact
            owned_by: Case
            relationship: each Draft proposes one saved BuyerContact
          - entity: CaseException
            owned_by: ExceptionDiagnosis
            relationship: each Draft cites one or more CaseExceptions (exceptionIds)
          - entity: Document
            owned_by: DocumentStore
            relationship: each Draft may attach Documents (attachmentDocumentIds)
      - name: ApprovalRequest
        identifier: approvalId
        attributes: [approvalId, workspaceId, draftId, contentHash, caseContentVersion, selectedContactId, status, requestedBy, decidedBy, decidedAt, reason]
        references:
          - entity: Draft
            owned_by: DraftApproval
            relationship: each ApprovalRequest is for one Draft
          - entity: BuyerContact
            owned_by: Case
            relationship: each ApprovalRequest names the one selected BuyerContact (selectedContactId)

  - name: EmailDelivery
    summary: Sends one approved message to one saved contact, at most once.
    behaviour: >
      Receives from DraftApproval the full message snapshot, approvalId, the content hash and the approver, so it needs no
      access to Draft or ApprovalRequest. It recomputes the hash from the snapshot and refuses on a mismatch; confirms through
      IdentityWorkspace that the approver is an Owner of the workspace; confirms through Case that the recipient is a saved
      contact of the case's buyer. One recipient, no CC or BCC. At-most-once: it first writes a SendAttempt with status
      pending (unique per approvalId; a second request for the same approvalId is refused), together with its audit entry in
      one transaction, and only then calls the mail provider. It then records sent or failed with the reason; if the provider
      answer is lost or the outcome write fails, the attempt is marked unknown. A failure or unknown outcome is never retried
      without a new approval. Recovery: EmailDelivery runs a sweeper every minute. A SendAttempt still pending after 10
      minutes becomes unknown; a Case marker pending for 10 minutes with no SendAttempt (crash between the two writes) is
      set to unknown through Case, and the Owner resolves it as not sent. Keeps no message contents in logs.
    responsibilities:
      - Send attempts and their results
      - At-most-once guarantee
    depends_on:
      - component: Case
        interaction: confirm the recipient is a saved contact of the case's buyer
        style: sync
      - component: IdentityWorkspace
        interaction: confirm the approver is an Owner of the workspace
        style: sync
      - component: AuditRetention
        interaction: record each send attempt in the same transaction
        style: sync
    dependents:
      - component: DraftApproval
        interaction: send an approved message
      - component: Retention
        interaction: purge send attempts of a deleted case (idempotent)
    external_dependencies:
      - name: Mail provider
        kind: third-party-api
        purpose: deliver the approved email
      - name: Transactional store
        kind: database
        purpose: send attempts
    entities:
      - name: SendAttempt
        identifier: sendAttemptId
        attributes: [sendAttemptId, workspaceId, caseId, approvalId, recipientAddress, status, providerMessageId, failureReason, attemptedAt]
        references:
          - entity: ApprovalRequest
            owned_by: DraftApproval
            relationship: each SendAttempt belongs to one ApprovalRequest

  - name: AuditRetention
    summary: Append-only audit entries and deletion records, without document contents.
    behaviour: >
      Accepts audit entries from every component inside the operation that performs the action (a failed write fails the
      action). Entries cannot be edited or deleted through any interface and never hold document contents, GSTIN or bank
      details. Each entry is written in the same transaction as the action it records (NFR6; see ADR-011). Only an Owner may read
      the workspace audit log, scoped to their workspace: the read API receives an authorized context that
      IdentityWorkspace issued, because this component makes no outgoing calls. An Accounts executive reads case timelines
      through Case. Writes a deletion record (case identifier, who or what, when, manual or automatic) when Retention asks.
      It does not run the retention job, so there is no call cycle.
    responsibilities:
      - Append-only audit store and its read view
      - Deletion records
    depends_on: []
    dependents:
      - component: IdentityWorkspace
        interaction: sign-in, role, invite and AI setting events
      - component: Case
        interaction: state changes and deletion records
      - component: DocumentStore
        interaction: uploads, views and file deletions
      - component: Extraction
        interaction: extraction runs and cost
      - component: ValueReview
        interaction: confirmations and corrections
      - component: ValidationRules
        interaction: check runs
      - component: ExceptionDiagnosis
        interaction: exception creation
      - component: DraftApproval
        interaction: drafts, approvals and rejections
      - component: EmailDelivery
        interaction: send attempts
      - component: Retention
        interaction: deletion records
    external_dependencies:
      - name: Transactional store
        kind: database
        purpose: append-only audit and deletion records
    entities:
      - name: AuditEntry
        identifier: auditEntryId
        attributes: [auditEntryId, workspaceId, actorId, action, caseId, outcome, occurredAt]
        references:
          - entity: Workspace
            owned_by: IdentityWorkspace
            relationship: each AuditEntry belongs to one Workspace
      - name: DeletionRecord
        identifier: deletionRecordId
        attributes: [deletionRecordId, workspaceId, caseId, deletedBy, deletedAt, reason]
        references:
          - entity: Workspace
            owned_by: IdentityWorkspace
            relationship: each DeletionRecord belongs to one Workspace

  - name: Retention
    summary: Deletes a case and all its data, on Owner request or 90 days after close, then records the deletion.
    behaviour: >
      Runs a daily job per workspace and handles Owner delete requests (authorized through IdentityWorkspace). For each
      case due or requested it calls Case.beginDeletion, which refuses while sendMarker is pending or unknown and sets
      deletionStatus to deleting. It then asks, in this order, DocumentStore, Extraction, ValueReview, ValidationRules,
      ExceptionDiagnosis, DraftApproval and EmailDelivery to purge the case (each purge is idempotent and keyed by caseId),
      then AuditRetention to write the DeletionRecord (once per caseId, so a rerun does not duplicate it), and last
      Case.finishDeletion. A case left in deleting status after a failure is resumed by the next run, so no data stays
      behind and the record is never missing. Nothing calls Retention except the scheduler and the API.
    responsibilities:
      - The 90-day retention job and Owner deletion
      - Ordered, resumable purge of all case-scoped data
    depends_on:
      - component: IdentityWorkspace
        interaction: authorize Owner deletion and iterate workspaces
        style: sync
      - component: Case
        interaction: list closed cases due, begin and finish deletion
        style: sync
      - component: DocumentStore
        interaction: purge files
        style: sync
      - component: Extraction
        interaction: purge runs and values
        style: sync
      - component: ValueReview
        interaction: purge confirmed values and matches
        style: sync
      - component: ValidationRules
        interaction: purge check runs and results
        style: sync
      - component: ExceptionDiagnosis
        interaction: purge exceptions and statements
        style: sync
      - component: DraftApproval
        interaction: purge drafts and approvals
        style: sync
      - component: EmailDelivery
        interaction: purge send attempts
        style: sync
      - component: AuditRetention
        interaction: write the deletion record
        style: sync
    dependents: []
    external_dependencies:
      - name: Scheduler
        kind: other
        purpose: starts the daily retention job
    entities: []
```

## Component diagram

```mermaid
graph TD
  IdentityWorkspace --> AuditRetention
  Case --> IdentityWorkspace
  Case --> AuditRetention
  DocumentStore --> IdentityWorkspace
  DocumentStore --> AuditRetention
  Extraction --> DocumentStore
  Extraction --> IdentityWorkspace
  Extraction --> AuditRetention
  ValueReview --> Extraction
  ValueReview --> Case
  ValueReview --> IdentityWorkspace
  ValueReview --> AuditRetention
  ValidationRules --> ValueReview
  ValidationRules --> Case
  ValidationRules --> IdentityWorkspace
  ValidationRules --> AuditRetention
  ExceptionDiagnosis --> ValidationRules
  ExceptionDiagnosis --> ValueReview
  ExceptionDiagnosis --> DocumentStore
  ExceptionDiagnosis --> Case
  ExceptionDiagnosis --> IdentityWorkspace
  ExceptionDiagnosis --> AuditRetention
  DraftApproval --> ExceptionDiagnosis
  DraftApproval --> Case
  DraftApproval --> IdentityWorkspace
  DraftApproval --> EmailDelivery
  DraftApproval --> AuditRetention
  EmailDelivery --> Case
  EmailDelivery --> IdentityWorkspace
  EmailDelivery --> AuditRetention
  Retention --> IdentityWorkspace
  Retention --> Case
  Retention --> DocumentStore
  Retention --> Extraction
  Retention --> ValueReview
  Retention --> ValidationRules
  Retention --> ExceptionDiagnosis
  Retention --> DraftApproval
  Retention --> EmailDelivery
  Retention --> AuditRetention
```

Text fallback: every component calls AuditRetention; the workflow runs Case, DocumentStore, Extraction, ValueReview, ValidationRules, ExceptionDiagnosis, DraftApproval, EmailDelivery in order, each calling the earlier ones; Retention sits on top and calls all of them to purge a case. There are no cycles. Staleness and voided approvals are found by comparing contentVersion numbers, not by one component calling another.

## Component summary

| Component | Purpose | Depends On | Dependents | Entities Owned |
|---|---|---|---|---|
| IdentityWorkspace | accounts, roles, AI setting | AuditRetention | 9 components | Workspace, User, Invite |
| Case | cases, states, markers, timeline | IdentityWorkspace, AuditRetention | 6 components | Buyer, BuyerContact, Case, TimelineEvent, BuyerReply |
| DocumentStore | original files | IdentityWorkspace, AuditRetention | Extraction, ExceptionDiagnosis, Retention | Document |
| Extraction | AI proposals with evidence | DocumentStore, IdentityWorkspace, AuditRetention | ValueReview, Retention | ExtractionRun, ExtractedValue |
| ValueReview | human confirmation | Extraction, Case, IdentityWorkspace, AuditRetention | ValidationRules, ExceptionDiagnosis, Retention | ConfirmedValue, LineMatch |
| ValidationRules | deterministic checks | ValueReview, Case, IdentityWorkspace, AuditRetention | ExceptionDiagnosis, Retention | RuleSet, CheckRun, CheckResult |
| ExceptionDiagnosis | cited exceptions | ValidationRules, ValueReview, DocumentStore, Case, IdentityWorkspace, AuditRetention | DraftApproval, Retention | CaseException, ExplanationStatement |
| DraftApproval | drafts and approvals | ExceptionDiagnosis, Case, IdentityWorkspace, EmailDelivery, AuditRetention | Retention | Draft, ApprovalRequest |
| EmailDelivery | single approved send | Case, IdentityWorkspace, AuditRetention | DraftApproval, Retention | SendAttempt |
| AuditRetention | audit and deletion records | none | all other 10 | AuditEntry, DeletionRecord |
| Retention | 90-day and Owner deletion | IdentityWorkspace, Case, DocumentStore, Extraction, ValueReview, ValidationRules, ExceptionDiagnosis, DraftApproval, EmailDelivery, AuditRetention | none | none |

## Entity ownership

| Entity | Owning Component | Identifier | Attributes | References |
|---|---|---|---|---|
| Workspace | IdentityWorkspace | workspaceId | name, aiProcessingEnabled, consent | none |
| User | IdentityWorkspace | userId | workspaceId, email, role, status | Workspace |
| Invite | IdentityWorkspace | inviteId | email, role, status, expiresAt | Workspace |
| Buyer | Case | buyerId | workspaceId, name | none |
| BuyerContact | Case | contactId | name, email, addedBy | Buyer |
| Case | Case | caseId | state, version, contentVersion, sendMarker, acceptanceRequested, deletionStatus, closedAt | Buyer, Workspace |
| TimelineEvent | Case | eventId | eventType, actorId, occurredAt | Case |
| BuyerReply | Case | replyId | text, proposedClass, confirmedClass | Case |
| Document | DocumentStore | documentId | workspaceId, documentType, contentHash, storageKey | Case, Workspace |
| ExtractionRun | Extraction | runId | workspaceId, schemaVersion, status, cost | Document, Case |
| ExtractedValue | Extraction | extractedValueId | fieldName, quotedText, confidence | ExtractionRun, Document |
| ConfirmedValue | ValueReview | confirmedValueId | originalValue, currentValue, status, version | ExtractedValue, Case |
| LineMatch | ValueReview | matchId | poLineRef, invoiceLineRef, deliveryLineRef | Case |
| RuleSet | ValidationRules | ruleSetVersion | releasedAt | none |
| CheckRun | ValidationRules | checkRunId | caseContentVersion, inputsHash, ranAt | RuleSet, Case |
| CheckResult | ValidationRules | checkResultId | ruleId, outcome, missingItems | CheckRun |
| CaseException | ExceptionDiagnosis | exceptionId | issue, unknowns, nextStep | CheckResult, Case |
| ExplanationStatement | ExceptionDiagnosis | statementId | text, sourceRefs | CaseException |
| Draft | DraftApproval | draftId | subject, body, proposedContactId | Case, BuyerContact, CaseException, Document |
| ApprovalRequest | DraftApproval | approvalId | contentHash, caseContentVersion, selectedContactId, status | Draft, BuyerContact |
| SendAttempt | EmailDelivery | sendAttemptId | status, failureReason | ApprovalRequest |
| AuditEntry | AuditRetention | auditEntryId | actorId, action, outcome | Workspace |
| DeletionRecord | AuditRetention | deletionRecordId | caseId, deletedBy, reason | Workspace |

## External dependencies

| Component | Dependency | Kind | Purpose |
|---|---|---|---|
| all components except Retention | Transactional store | database | records of each component; a single shared transactional store is assumed so each audit entry commits with its action (open for NFR Requirements, ADR-011) |
| DocumentStore | Object storage | object-store | encrypted original files |
| Extraction | AI and OCR provider | third-party-api | read documents, classify replies |
| ExceptionDiagnosis, DraftApproval | AI provider | third-party-api | cited explanations and draft text |
| IdentityWorkspace | Google sign-in | third-party-api | Google authentication |
| IdentityWorkspace, EmailDelivery | Mail provider | third-party-api | verification, invites, approved sends |
| Retention | Scheduler | other | daily retention job |

Specific products are chosen later; these are roles. Data residency of stored files is an open ADR item.

## Case states

State set chosen in Q2 A. Case alone applies these transitions; every other caller only requests them.

| From | To | Trigger | Who |
|---|---|---|---|
| New | Documents ready | documents uploaded and typed | Executive or Owner |
| Documents ready | Values review | extraction finished, or manual entry started | system or user |
| Values review | Ready for checks | all money-affecting values confirmed and all PO lines matched | system on user action |
| Ready for checks | Checks complete | checks ran | Executive or Owner |
| Checks complete | Awaiting approval | approval requested | Executive or Owner |
| Awaiting approval | Awaiting approval (sendMarker pending) | Owner approved; Case sets the marker before EmailDelivery is called | Owner |
| Awaiting approval (pending) | Sent | provider accepted the message | system |
| Awaiting approval (pending) | Checks complete | send failed; the approval is spent, a new approval is needed | system |
| Awaiting approval (pending) | Awaiting approval (sendMarker unknown) | outcome lost or unconfirmed (S8 "Outcome unknown"); no retry | system |
| Awaiting approval (unknown) | Sent or Checks complete | Owner records "delivered" or "not sent" after checking the mail provider | Owner |
| Awaiting approval | Checks complete | Owner rejected, or approval voided (no marker pending) | Owner or system |
| Ready for checks, Checks complete, Awaiting approval, Sent | Ready for checks | a confirmed value or line match changed, or (in Ready for checks, Checks complete or Sent) a document was added (contentVersion increases, so checks and approvals become stale or void); a document added in Awaiting approval is refused; all refused while sendMarker is pending or unknown | Executive or Owner |
| Documents ready, Values review | same state | a document is added (the API calls Case.registerDocumentChange first, then DocumentStore) | Executive or Owner |
| Awaiting approval (pending, older than 10 minutes) | Awaiting approval (unknown) | sweeper by EmailDelivery; the Owner then records delivered or not sent | system |
| Sent | Sent (acceptanceRequested set) | Executive or Owner requests acceptance; a flag, not a state | Executive or Owner |
| Sent | Accepted | buyer accepted; clears the flag | Owner |
| Checks complete, Sent, Accepted | Closed | case closed (starts the 90-day clock) | Owner |
| Closed | Ready for checks | reopened within 90 days; contentVersion increases so earlier checks, exceptions and approvals are stale or void | Owner |
| any state | deleted (not a state) | delete; refused while sendMarker is pending or unknown | Owner, or Retention job |

Any transition not in the table is refused, including document changes in Awaiting approval, Accepted and Closed (reopen first). Accounts executive may request acceptance [Q5]; the Owner decides. The send, acceptance and deletion markers on Case keep the state set at the nine states of Q2 A.

## Rationale

| Component | Why separate |
|---|---|
| IdentityWorkspace | distinct concern (security) and the one place for permission checks; changes for sign-in methods, not for invoices |
| Case | owns the state machine and deletion; every workflow component depends on one authority for transitions |
| DocumentStore | distinct data (files, hashes) and distinct risks (hostile files); changes for formats and limits |
| Extraction | all AI reading in one place so AI can be switched off and its output is only ever a proposal |
| ValueReview | human confirmation is its own lifecycle and the guard for money-affecting values |
| ValidationRules | pure deterministic code, highest test coverage (100%), no AI and no I/O |
| ExceptionDiagnosis | explanations with citations and abstention change at a different rate from rules |
| DraftApproval | approval binding and voiding rules are sensitive and need their own tests |
| EmailDelivery | the only outbound integration; at-most-once logic is isolated from drafting |
| AuditRetention | append-only store that no other component may bypass; no outgoing calls so it cannot form a cycle |
| Retention | one place that knows every case-scoped store, so deletion cannot leave orphans; sits on top so nothing calls back into it |

### Alternatives Rejected

- **Four coarse components (Accounts, Case Management, AI Pipeline, Messaging)** [Q1 B]: fewer pieces, but workers would share files and the deterministic rules would sit beside AI code. Rejected for Q1 A.
- **Retention job inside AuditRetention or Case**: inside AuditRetention it would create a Case/Audit cycle; inside Case it would need to call every case-scoped component, which already call Case (cycles). A separate Retention component on top avoids both (ADR-007). This adds an eleventh component to your Q1 A choice and is flagged for your approval.
- **Pushing "void" and "stale" events between components**: needs cyclic dependencies. A contentVersion on Case that readers compare avoids them (ADR-002).
- **Frontend as a component**: it owns no entities or business rules, so it is a separate application, not a building block here.

## Sources

- `requirements.md` FR1-FR15, NFR1-NFR13; `domain-design-questions.md` [Q1]-[Q6]; accepted review findings from Requirements and Refined Mockups (stale checks, AI-off path, recipient control, account linking, bulk confirm).
- `team-practices.md` (practices) and project rules in `aidlc/spaces/default/memory/project.md`.
- `refined-mockups/mockups.md` and `interaction-spec.md` for roles and screens.

## Assumptions & Open Questions

- [assumption] Bulk confirm confidence 0.90 and the 12-hour and 30-minute session numbers stay as set in requirements; confirm at approval. Origin: [Q6].
- [assumption] A BuyerReply keeps text only; uploaded reply files are stored as Documents of type Buyer email.
- [assumption] Executive may add buyer contacts; the Owner confirms the address when approving a send (FR3.3).
- [assumption] The Owner can resolve an unknown send outcome by recording "delivered" or "not sent" after checking the mail provider. Origin: review finding R-03 and mockups S8 "Outcome unknown". Confirm at approval.
- [assumption] The 10-minute pending-send timeout and the one-minute sweeper interval are working values; confirm in NFR Requirements.
- [assumption] The API layer (not a component) orchestrates uploads: Case first, then DocumentStore. Contracts record this order.
- [assumption] Retention is an eleventh component (Q1 A named ten). Origin: review finding R-04. Confirm at approval.
- [assumption] One shared transactional store lets each audit entry commit with its action (ADR-011); to be confirmed in NFR Requirements.
- Open: tech stack, database product, AI and mail providers and data residency of stored files are decided in NFR Requirements and Infrastructure Design (ADR-010).
- Open: data types, constraints and cardinality of every entity are defined in Functional Design.

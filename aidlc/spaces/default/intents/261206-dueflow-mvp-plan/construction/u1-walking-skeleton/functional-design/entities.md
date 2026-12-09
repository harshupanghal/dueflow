# U1 Walking Skeleton: Entity Model

Thin versions of the entities that the skeleton path touches, taken from `components.md` (ownership and identifiers) and `unit-of-work.md` (U1 boundaries). Attribute lists follow the catalogue; refinements are marked `added` and listed under "Refinements to confirm". Entities used only by later Units (Invite, BuyerReply, LineMatch, DeletionRecord) are not part of U1. The requirements are in `requirements.md`; the contracts that carry these shapes are in `contract-summary.md`.

Logical types: `id` (opaque string, never parsed), `string`, `email` (lower-cased on save), `decimal-string` (exact decimal as text, never floating point), `instant` (UTC date-time), `date`, `integer`, `boolean`, `enum`, `hash` (SHA-256 as 64 lower-case hex characters), `list<T>`, `map<string,string>`.

## Entity model (source of truth)

```yaml
entities:
  - name: Workspace
    owner: IdentityWorkspace
    description: One isolated customer account. Every other record carries its workspaceId.
    identifier: workspaceId
    attributes:
      - { name: workspaceId, type: id, required: true, unique: true }
      - { name: name, type: string, required: true, min: 1, max: 120 }
      - { name: aiProcessingEnabled, type: boolean, required: true, default: false }
      - { name: aiConsentUserId, type: id, required: false, references: User.userId, constraints: "set only together with aiConsentNoticeVersion and aiConsentAt" }
      - { name: aiConsentNoticeVersion, type: string, required: false, max: 40 }
      - { name: aiConsentAt, type: instant, required: false }
      - { name: createdAt, type: instant, required: true }
    constraints:
      - "aiProcessingEnabled true requires a consent record (user, notice version, time)"

  - name: User
    owner: IdentityWorkspace
    description: A person who signs in. Belongs to exactly one Workspace (FR1.6). In U1 the first user of a workspace is its Owner.
    identifier: userId
    attributes:
      - { name: userId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: email, type: email, required: true, unique: true, constraints: "unique across the whole system after lower-casing, because a user has one workspace" }
      - { name: role, type: enum, required: true, allowed: [accounts-executive, owner], default: owner, constraints: "U1 only creates owner; accounts-executive is created by invites in U2" }
      - { name: status, type: enum, required: true, allowed: [unverified, active], default: unverified, constraints: "U2 adds removed (additive)" }
      - { name: signInMethods, type: list<enum>, required: true, allowed: [password], constraints: "U2 adds google (additive)" }
      - { name: passwordHash, type: string, required: true, constraints: "salted slow hash only; never returned by any API, log or audit entry" }
      - { name: emailVerifiedAt, type: instant, required: false, constraints: "set exactly when status becomes active" }
      - { name: createdAt, type: instant, required: true }
    constraints:
      - "status active if and only if emailVerifiedAt is set"
    relationships:
      - { to: Workspace, cardinality: "many-to-one", direction: User -> Workspace, note: "each User belongs to one Workspace" }

  - name: VerificationToken
    owner: IdentityWorkspace
    description: Single-use emailed token that proves control of an address. added (supporting record, not in the catalogue).
    identifier: tokenId
    attributes:
      - { name: tokenId, type: id, required: true, unique: true }
      - { name: userId, type: id, required: true, references: User.userId }
      - { name: tokenHash, type: hash, required: true, unique: true, constraints: "only the hash is stored; the token itself exists only in the email" }
      - { name: expiresAt, type: instant, required: true }
      - { name: usedAt, type: instant, required: false }
    relationships:
      - { to: User, cardinality: "many-to-one", direction: VerificationToken -> User }

  - name: Session
    owner: IdentityWorkspace
    description: A signed-in browser session. added (supporting record, not in the catalogue).
    identifier: sessionId
    attributes:
      - { name: sessionId, type: id, required: true, unique: true, constraints: "new value at every sign-in; unpredictable" }
      - { name: userId, type: id, required: true, references: User.userId }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: csrfToken, type: string, required: true, constraints: "changes with the session" }
      - { name: createdAt, type: instant, required: true }
      - { name: lastSeenAt, type: instant, required: true }
      - { name: expiresAt, type: instant, required: true, constraints: "createdAt plus 12 hours; also invalid after 30 minutes without use (working values from NFR2)" }
    relationships:
      - { to: User, cardinality: "many-to-one", direction: Session -> User }

  - name: Buyer
    owner: Case
    description: A customer of the supplier that the invoice case is about.
    identifier: buyerId
    attributes:
      - { name: buyerId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: name, type: string, required: true, min: 1, max: 160 }
    constraints:
      - "unique (workspaceId, lower-cased name)"
    relationships:
      - { to: Workspace, cardinality: "many-to-one", direction: Buyer -> Workspace }

  - name: BuyerContact
    owner: Case
    description: A saved person at a buyer. The only kind of recipient an approved message may go to (FR3.2).
    identifier: contactId
    attributes:
      - { name: contactId, type: id, required: true, unique: true }
      - { name: buyerId, type: id, required: true, references: Buyer.buyerId }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId, constraints: "added; so a contact is scoped without joining Buyer" }
      - { name: name, type: string, required: true, min: 1, max: 160 }
      - { name: email, type: email, required: true, max: 254 }
      - { name: addedBy, type: id, required: true, references: User.userId }
      - { name: addedAt, type: instant, required: true }
      - { name: changedAt, type: instant, required: false }
    constraints:
      - "unique (buyerId, email)"
    relationships:
      - { to: Buyer, cardinality: "many-to-one", direction: BuyerContact -> Buyer }

  - name: Case
    owner: Case
    description: One invoice case. Owns the state machine, the markers and contentVersion.
    identifier: caseId
    attributes:
      - { name: caseId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: caseNumber, type: string, required: true, constraints: "readable, pattern C-0001 (C- plus the workspace's next sequence number, at least 4 digits); unique per workspace; added from the contract" }
      - { name: buyerId, type: id, required: true, references: Buyer.buyerId }
      - { name: poReference, type: string, required: true, min: 1, max: 60 }
      - { name: invoiceNumber, type: string, required: false, max: 60 }
      - { name: state, type: enum, required: true, allowed: [new, documents-ready, values-review, ready-for-checks, checks-complete, awaiting-approval, sent, accepted, closed], default: new, constraints: "U1 can reach new through sent; accepted and closed need U11" }
      - { name: version, type: integer, required: true, min: 1, default: 1, constraints: "plus 1 on every transition and every change of a marker; used for edit conflicts" }
      - { name: contentVersion, type: integer, required: true, min: 0, default: 0, constraints: "plus 1 on every accepted document change and every confirmed or corrected value; never decreases" }
      - { name: sendMarker, type: enum, required: true, allowed: [none, pending, unknown], default: none }
      - { name: sendMarkerApprovalId, type: id, required: false, references: ApprovalRequest.approvalId, constraints: "added; set with the marker, so a send outcome can be matched to the one pending approval" }
      - { name: sendMarkerSetAt, type: instant, required: false, constraints: "added; set with the marker, read by listStaleMarkers" }
      - { name: acceptanceRequested, type: boolean, required: true, default: false, constraints: "only U11 changes it" }
      - { name: deletionStatus, type: enum, required: true, allowed: [none, deleting], default: none, constraints: "only U11 changes it" }
      - { name: closedAt, type: instant, required: false, constraints: "only U11 sets it" }
      - { name: createdBy, type: id, required: true, references: User.userId }
      - { name: createdAt, type: instant, required: true }
      - { name: updatedAt, type: instant, required: true }
    constraints:
      - "unique (workspaceId, caseNumber)"
      - "sendMarker is none unless state is awaiting-approval"
      - "sendMarker not none requires sendMarkerApprovalId and sendMarkerSetAt"
      - "the buyer must belong to the same workspace as the case"
    relationships:
      - { to: Buyer, cardinality: "many-to-one", direction: Case -> Buyer }
      - { to: Workspace, cardinality: "many-to-one", direction: Case -> Workspace }

  - name: TimelineEvent
    owner: Case
    description: One line of a case's history. Holds no document contents.
    identifier: eventId
    attributes:
      - { name: eventId, type: id, required: true, unique: true }
      - { name: caseId, type: id, required: true, references: Case.caseId }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId, constraints: "added; so a timeline read is scoped without joining Case" }
      - { name: eventType, type: enum, required: true, allowed: [case-created, document-added, extraction, value-confirmed, checks-run, draft, approval-requested, approved, rejected, sent, send-failed, send-unknown, state-change], constraints: "subset of the contract's TimelineEvent kinds that U1 writes" }
      - { name: actorId, type: id, required: false, references: User.userId, constraints: "empty for system events" }
      - { name: occurredAt, type: instant, required: true }
      - { name: summary, type: string, required: true, max: 200, constraints: "ids and field names only; no document text, no message text" }
    relationships:
      - { to: Case, cardinality: "many-to-one", direction: TimelineEvent -> Case }

  - name: Document
    owner: DocumentStore
    description: One stored original file. Never modified or overwritten.
    identifier: documentId
    attributes:
      - { name: documentId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: caseId, type: id, required: true, references: Case.caseId }
      - { name: documentType, type: enum, required: true, allowed: [po, invoice, delivery-evidence, buyer-receipt, buyer-email, other], constraints: "U1 accepts only po and invoice" }
      - { name: contentHash, type: hash, required: true, constraints: "SHA-256 of the exact stored bytes" }
      - { name: originalName, type: string, required: true, max: 255, constraints: "display only; never used as a path" }
      - { name: mimeType, type: string, required: true, allowed: [application/pdf], constraints: "decided from the bytes, not the name; U4 adds other types" }
      - { name: sizeBytes, type: integer, required: true, min: 1, max: 10485760 }
      - { name: pageCount, type: integer, required: true, min: 1 }
      - { name: storageKey, type: string, required: true, unique: true, constraints: "opaque; contains the workspaceId and caseId segments so a path cannot cross workspaces" }
      - { name: uploadedBy, type: id, required: true, references: User.userId }
      - { name: uploadedAt, type: instant, required: true }
    constraints:
      - "unique (caseId, contentHash)"
      - "at most 10 documents per case"
      - "at most one po and one invoice document per case in U1 (the skeleton has one of each)"
    relationships:
      - { to: Case, cardinality: "many-to-one", direction: Document -> Case }

  - name: Job
    owner: Extraction
    description: A background job the interface polls. added (supporting record; the contract defines the Job response shape).
    identifier: jobId
    attributes:
      - { name: jobId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: caseId, type: id, required: true, references: Case.caseId }
      - { name: kind, type: enum, required: true, allowed: [extraction], constraints: "U5 adds reply-classification" }
      - { name: status, type: enum, required: true, allowed: [queued, running, succeeded, failed, cancelled], default: queued }
      - { name: failureReason, type: string, required: false, max: 200, constraints: "a reason code and a short sentence; never document text" }
      - { name: createdAt, type: instant, required: true }
      - { name: updatedAt, type: instant, required: true }
    relationships:
      - { to: Case, cardinality: "many-to-one", direction: Job -> Case }

  - name: ExtractionRun
    owner: Extraction
    description: One reading of one Document by the AI provider.
    identifier: runId
    attributes:
      - { name: runId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: caseId, type: id, required: true, references: Case.caseId }
      - { name: documentId, type: id, required: true, references: Document.documentId }
      - { name: jobId, type: id, required: true, references: Job.jobId, constraints: "added" }
      - { name: schemaVersion, type: string, required: true, allowed: ["1"] }
      - { name: status, type: enum, required: true, allowed: [running, succeeded, failed], default: running }
      - { name: startedAt, type: instant, required: true }
      - { name: finishedAt, type: instant, required: false }
      - { name: calls, type: integer, required: true, min: 0, default: 0 }
      - { name: tokens, type: integer, required: true, min: 0, default: 0 }
      - { name: estimatedCost, type: decimal-string, required: true, default: "0.00", constraints: "rupees; marked as an estimate wherever shown" }
    relationships:
      - { to: Document, cardinality: "many-to-one", direction: ExtractionRun -> Document }
      - { to: Job, cardinality: "many-to-one", direction: ExtractionRun -> Job }

  - name: ExtractedValue
    owner: Extraction
    description: A value the AI proposed, with where it came from. A proposal, never a fact.
    identifier: extractedValueId
    attributes:
      - { name: extractedValueId, type: id, required: true, unique: true }
      - { name: runId, type: id, required: true, references: ExtractionRun.runId }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId, constraints: "added" }
      - { name: fieldKey, type: string, required: true, constraints: "pattern in functional-spec.md section 'Field keys'; for example po.line.L1.quantity" }
      - { name: rawValue, type: string, required: false, constraints: "absent when status is unresolved; a decimal string for quantities" }
      - { name: sourceDocumentId, type: id, required: true, references: Document.documentId }
      - { name: page, type: integer, required: false, min: 1, constraints: "required unless status is unresolved" }
      - { name: location, type: string, required: false, max: 80 }
      - { name: quotedText, type: string, required: false, max: 500, constraints: "required unless status is unresolved; the exact words read from the document; shown to the user, never logged" }
      - { name: confidence, type: decimal-string, required: false, min: "0", max: "1", constraints: "absent when unresolved" }
      - { name: status, type: enum, required: true, allowed: [proposed, unresolved] }
    relationships:
      - { to: ExtractionRun, cardinality: "many-to-one", direction: ExtractedValue -> ExtractionRun }
      - { to: Document, cardinality: "many-to-one", direction: ExtractedValue -> Document }

  - name: ConfirmedValue
    owner: ValueReview
    description: The value the case uses for a field, and whether a person has confirmed it.
    identifier: confirmedValueId
    attributes:
      - { name: confirmedValueId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: caseId, type: id, required: true, references: Case.caseId }
      - { name: fieldKey, type: string, required: true }
      - { name: extractedValueId, type: id, required: false, references: ExtractedValue.extractedValueId, constraints: "empty when the value was typed by hand" }
      - { name: moneyAffecting, type: boolean, required: true, constraints: "true for quantity in U1 (FR7.1); set from the field catalogue, never by the caller" }
      - { name: currency, type: string, required: false, constraints: "set on amounts; empty for quantities" }
      - { name: originalValue, type: decimal-string, required: false, constraints: "the first value of the field: the proposed value, or empty when typed by hand" }
      - { name: currentValue, type: decimal-string, required: false }
      - { name: status, type: enum, required: true, allowed: [unconfirmed, confirmed, corrected, unresolved] }
      - { name: version, type: integer, required: true, min: 1, default: 1, constraints: "plus 1 on every change; contract name valueVersion" }
      - { name: confirmedBy, type: id, required: false, references: User.userId }
      - { name: confirmedAt, type: instant, required: false }
    constraints:
      - "unique (caseId, fieldKey)"
      - "status confirmed or corrected requires currentValue, confirmedBy and confirmedAt"
      - "status unconfirmed requires currentValue equal to the proposed value; status unresolved has no currentValue"
    relationships:
      - { to: ExtractedValue, cardinality: "zero-or-one to many", direction: ConfirmedValue -> ExtractedValue }
      - { to: Case, cardinality: "many-to-one", direction: ConfirmedValue -> Case }

  - name: ValueChange
    owner: ValueReview
    description: One row per confirmation, correction or hand entry, so history is kept (FR7.3). added (supporting record).
    identifier: changeId
    attributes:
      - { name: changeId, type: id, required: true, unique: true }
      - { name: confirmedValueId, type: id, required: true, references: ConfirmedValue.confirmedValueId }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: action, type: enum, required: true, allowed: [confirm, correct, enter] }
      - { name: previousValue, type: decimal-string, required: false }
      - { name: newValue, type: decimal-string, required: true }
      - { name: actorId, type: id, required: true, references: User.userId }
      - { name: occurredAt, type: instant, required: true }
    relationships:
      - { to: ConfirmedValue, cardinality: "many-to-one", direction: ValueChange -> ConfirmedValue }

  - name: RuleSet
    owner: ValidationRules
    description: A released, versioned set of deterministic rules.
    identifier: ruleSetVersion
    attributes:
      - { name: ruleSetVersion, type: string, required: true, unique: true, allowed: ["skeleton-1"], constraints: "a new version for any change to any rule; U7 adds its own versions" }
      - { name: releasedAt, type: date, required: true }
      - { name: description, type: string, required: true, max: 200 }

  - name: CheckRun
    owner: ValidationRules
    description: One execution of the rule set on a case's confirmed values.
    identifier: checkRunId
    attributes:
      - { name: checkRunId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: caseId, type: id, required: true, references: Case.caseId }
      - { name: ruleSetVersion, type: string, required: true, references: RuleSet.ruleSetVersion }
      - { name: caseContentVersion, type: integer, required: true, min: 0, constraints: "the case's contentVersion read when the run started" }
      - { name: inputsHash, type: hash, required: true, constraints: "hash of the sorted confirmed inputs; equal inputs give an equal hash" }
      - { name: ranBy, type: id, required: true, references: User.userId }
      - { name: ranAt, type: instant, required: true }
    constraints:
      - "stale is derived, never stored: a run is stale when caseContentVersion is less than the case's current contentVersion"
    relationships:
      - { to: RuleSet, cardinality: "many-to-one", direction: CheckRun -> RuleSet }
      - { to: Case, cardinality: "many-to-one", direction: CheckRun -> Case }

  - name: CheckResult
    owner: ValidationRules
    description: The outcome of one rule inside a run.
    identifier: checkResultId
    attributes:
      - { name: checkResultId, type: id, required: true, unique: true }
      - { name: checkRunId, type: id, required: true, references: CheckRun.checkRunId }
      - { name: ruleId, type: string, required: true, allowed: [PO_INVOICE_QUANTITY] }
      - { name: lineRef, type: string, required: false, constraints: "the matched line a result is about; added so one result is one line" }
      - { name: outcome, type: enum, required: true, allowed: [pass, fail, review, cannot-determine] }
      - { name: comparedValues, type: "map<string,string>", required: true, constraints: "for example poQuantity, invoiceQuantity, difference, all decimal strings" }
      - { name: missingItems, type: "list<string>", required: true, default: [] }
    relationships:
      - { to: CheckRun, cardinality: "many-to-one", direction: CheckResult -> CheckRun }

  - name: CaseException
    owner: ExceptionDiagnosis
    description: One problem found by a failed, review or cannot-determine check result.
    identifier: exceptionId
    attributes:
      - { name: exceptionId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: caseId, type: id, required: true, references: Case.caseId }
      - { name: checkResultId, type: id, required: true, unique: true, references: CheckResult.checkResultId }
      - { name: issue, type: string, required: true, max: 200, constraints: "from the fixed rule catalogue, not free text" }
      - { name: comparedValues, type: "map<string,string>", required: true }
      - { name: unknowns, type: "list<string>", required: true, default: [] }
      - { name: notVerified, type: "list<string>", required: true, constraints: "in U1 always contains buyer-receipt-status (FR9.4)" }
      - { name: likelyOwner, type: string, required: true, max: 80 }
      - { name: nextStep, type: string, required: true, max: 200 }
      - { name: createdAt, type: instant, required: true }
    constraints:
      - "stale is derived: its check run is stale"
      - "exists only for outcomes fail, review and cannot-determine"
    relationships:
      - { to: CheckResult, cardinality: "one-to-one", direction: CaseException -> CheckResult }
      - { to: Case, cardinality: "many-to-one", direction: CaseException -> Case }

  - name: ExplanationStatement
    owner: ExceptionDiagnosis
    description: One cited sentence about an exception. A sentence without a source is never stored.
    identifier: statementId
    attributes:
      - { name: statementId, type: id, required: true, unique: true }
      - { name: exceptionId, type: id, required: true, references: CaseException.exceptionId }
      - { name: text, type: string, required: true, max: 400 }
      - { name: sourceRefs, type: "list<SourceRef>", required: true, min: 1, constraints: "at least one; every SourceRef names a Document of the same case" }
    relationships:
      - { to: CaseException, cardinality: "many-to-one", direction: ExplanationStatement -> CaseException }

  - name: SourceRef
    owner: ExceptionDiagnosis
    description: Value object (not a table of its own) that points at evidence. Same shape as the contract's Source.
    identifier: none
    attributes:
      - { name: documentId, type: id, required: true, references: Document.documentId }
      - { name: page, type: integer, required: true, min: 1 }
      - { name: location, type: string, required: false }
      - { name: quotedText, type: string, required: true, max: 500 }

  - name: Draft
    owner: DraftApproval
    description: A message to the buyer built from confirmed exceptions.
    identifier: draftId
    attributes:
      - { name: draftId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: caseId, type: id, required: true, references: Case.caseId }
      - { name: exceptionIds, type: "list<id>", required: true, min: 1, references: CaseException.exceptionId }
      - { name: subject, type: string, required: true, min: 1, max: 200 }
      - { name: body, type: string, required: true, min: 1, max: 10000 }
      - { name: citations, type: "list<SourceRef>", required: true, constraints: "every factual claim in the body maps to at least one citation" }
      - { name: attachmentDocumentIds, type: "list<id>", required: true, default: [], constraints: "always empty in U1" }
      - { name: proposedContactId, type: id, required: false, references: BuyerContact.contactId }
      - { name: status, type: enum, required: true, allowed: [draft, approval-requested, approved, rejected, voided], default: draft }
      - { name: version, type: integer, required: true, min: 1, default: 1, constraints: "plus 1 on every edit; contract name draftVersion" }
      - { name: createdBy, type: id, required: true, references: User.userId }
      - { name: createdAt, type: instant, required: true }
      - { name: updatedAt, type: instant, required: true }
    relationships:
      - { to: Case, cardinality: "many-to-one", direction: Draft -> Case }
      - { to: CaseException, cardinality: "many-to-many", direction: Draft -> CaseException }
      - { to: BuyerContact, cardinality: "many-to-one (optional)", direction: Draft -> BuyerContact }

  - name: ApprovalRequest
    owner: DraftApproval
    description: A request for the Owner to approve sending one draft, and the Owner's decision.
    identifier: approvalId
    attributes:
      - { name: approvalId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: draftId, type: id, required: true, references: Draft.draftId }
      - { name: caseContentVersion, type: integer, required: true, min: 0, constraints: "the case's contentVersion when approval was requested" }
      - { name: contentHash, type: hash, required: false, constraints: "set at approve time, for the selected recipient" }
      - { name: selectedContactId, type: id, required: false, references: BuyerContact.contactId, constraints: "set at approve time" }
      - { name: addressChecked, type: boolean, required: true, default: false }
      - { name: status, type: enum, required: true, allowed: [requested, approved, rejected, voided], default: requested }
      - { name: requestedBy, type: id, required: true, references: User.userId }
      - { name: requestedAt, type: instant, required: true }
      - { name: decidedBy, type: id, required: false, references: User.userId }
      - { name: decidedAt, type: instant, required: false }
      - { name: reason, type: string, required: false, max: 500, constraints: "required for rejected" }
      - { name: idempotencyKey, type: string, required: false, max: 100, constraints: "added; the key of the approve call that used this approval" }
      - { name: approveBodyDigest, type: hash, required: false, constraints: "added; digest of the approve body, so the same key with the same body returns the first result" }
    constraints:
      - "at most one approval with status requested per draft"
      - "status approved requires decidedBy equal to a user whose role is owner, contentHash and selectedContactId"
      - "status rejected requires reason"
      - "an approval is used at most once: after approved, a second approve is refused"
    relationships:
      - { to: Draft, cardinality: "many-to-one", direction: ApprovalRequest -> Draft }
      - { to: BuyerContact, cardinality: "many-to-one (optional)", direction: ApprovalRequest -> BuyerContact }

  - name: SendAttempt
    owner: EmailDelivery
    description: The record of the single send for one approval.
    identifier: sendAttemptId
    attributes:
      - { name: sendAttemptId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: caseId, type: id, required: true, references: Case.caseId }
      - { name: approvalId, type: id, required: true, unique: true, references: ApprovalRequest.approvalId }
      - { name: recipientAddress, type: email, required: true }
      - { name: status, type: enum, required: true, allowed: [pending, sent, failed, unknown], default: pending }
      - { name: providerMessageId, type: string, required: false }
      - { name: failureReason, type: string, required: false, max: 200, constraints: "code and short sentence; never the message text" }
      - { name: attemptedAt, type: instant, required: true }
    constraints:
      - "unique approvalId: at most one attempt per approval"
      - "status never moves backwards: pending to sent, failed or unknown only"
    relationships:
      - { to: ApprovalRequest, cardinality: "one-to-one", direction: SendAttempt -> ApprovalRequest }

  - name: AuditEntry
    owner: AuditRetention
    description: One append-only line saying who did what and when. Never holds document contents.
    identifier: auditEntryId
    attributes:
      - { name: auditEntryId, type: id, required: true, unique: true }
      - { name: workspaceId, type: id, required: true, references: Workspace.workspaceId }
      - { name: actorId, type: id, required: false, references: User.userId, constraints: "empty for system actions and for refused sign-ins of unknown addresses" }
      - { name: action, type: string, required: true, constraints: "one of the controlled action names in rules.md BR10.4" }
      - { name: caseId, type: id, required: false, references: Case.caseId }
      - { name: outcome, type: enum, required: true, allowed: [success, refused, failed] }
      - { name: refEntityType, type: string, required: false, max: 40, constraints: "added from the contract's refs" }
      - { name: refEntityId, type: id, required: false, constraints: "added from the contract's refs" }
      - { name: requestId, type: string, required: false, constraints: "added; correlates with logs" }
      - { name: occurredAt, type: instant, required: true }
    constraints:
      - "append-only: no operation updates or deletes an entry"
      - "no field may hold document text, GSTIN, bank details, passwords, tokens or message text"
    relationships:
      - { to: Workspace, cardinality: "many-to-one", direction: AuditEntry -> Workspace }
```

## Human-readable summary

U1 uses 23 entities and one value object. Nineteen come from the catalogue (Workspace, User, Buyer, BuyerContact, Case, TimelineEvent, Document, ExtractionRun, ExtractedValue, ConfirmedValue, RuleSet, CheckRun, CheckResult, CaseException, ExplanationStatement, Draft, ApprovalRequest, SendAttempt, AuditEntry). Four are supporting records the catalogue did not name: VerificationToken, Session, Job and ValueChange. SourceRef is a value object.

| Entity | Owner | Key facts in U1 |
|---|---|---|
| Workspace | IdentityWorkspace | AI flag default false; consent record |
| User | IdentityWorkspace | email unique; first user is owner; active only after verification |
| VerificationToken, Session | IdentityWorkspace | supporting; hash-only tokens; 12 h and 30 min expiry |
| Buyer, BuyerContact | Case | contact email is the only allowed recipient |
| Case | Case | nine states, version and contentVersion, send marker with approval id and time |
| TimelineEvent | Case | ids only, no contents |
| Document | DocumentStore | PDF only in U1, hash, 10 MB, one PO and one invoice |
| Job, ExtractionRun, ExtractedValue | Extraction | proposals with source, page, quote, confidence |
| ConfirmedValue, ValueChange | ValueReview | quantity is money-affecting; history row per change |
| RuleSet, CheckRun, CheckResult | ValidationRules | one rule `PO_INVOICE_QUANTITY`; set `skeleton-1` |
| CaseException, ExplanationStatement | ExceptionDiagnosis | template, cited statement |
| Draft, ApprovalRequest | DraftApproval | approval bound to hash and contentVersion |
| SendAttempt | EmailDelivery | one per approval, at most once |
| AuditEntry | AuditRetention | append-only, no contents |

## Refinements to confirm

These are details the catalogue leaves open ("data types, constraints and cardinality of every entity are defined in Functional Design"). None changes an owner, a contract shape or an approved state.

- Supporting records VerificationToken, Session, Job and ValueChange are added under the component that needs them. [assumption]
- Added attributes: `Case.caseNumber`, `Case.sendMarkerApprovalId`, `Case.sendMarkerSetAt` (the first comes from the contract, the other two are needed to match send outcomes and to list old markers); `workspaceId` on BuyerContact, TimelineEvent, ExtractedValue; `jobId` on ExtractionRun; `lineRef` on CheckResult; `notVerified` on CaseException; `idempotencyKey` and `approveBodyDigest` on ApprovalRequest. [assumption]
- The 30-minute idle and 12-hour absolute session values and the 10 MB, 10-file limits are the working values from `requirements.md` NFR2 and FR4.4. [assumption]

## Sources

- `unit-of-work.md` (U1 definition), `unit-of-work-story-map.md` (rows for U1), `requirements.md` (FR1.1, FR4.1, FR6.1, FR8.1, FR10.3, FR10.4, NFR8, NFR9 and the rules they depend on), `components.md` (entity catalogue and case states), `contract-summary.md` (C1 to C9 shapes).
- `functional-design-questions.md` [Q1] two single-page PDFs, [Q2] thin AI setting, [Q3] thin ValueReview and ExceptionDiagnosis.

## Assumptions & Open Questions

- [assumption] Supporting records and added attributes listed under "Refinements to confirm" are accepted by the central controller.
- [assumption] The skeleton holds one PO line and one invoice line matched by an identical line reference, so U1 has no LineMatch entity (U6 adds it).
- Open: whether `Session` and `VerificationToken` should be named in the component catalogue; they stay inside IdentityWorkspace either way.

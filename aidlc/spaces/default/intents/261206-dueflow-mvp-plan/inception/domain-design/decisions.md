# DueFlow MVP: Architecture Decision Log (Domain Design)

Decisions made at this stage. Each has Context, Decision, Consequences and Alternatives Rejected. Stack, deployment topology and infrastructure ADRs come in later stages.

## ADR-001: Backend components (ten at first, eleven after ADR-007), frontend as a separate application

- **Context:** FR/NFR require separate frontend and backend (NFR8), several parallel workers with no shared files, deterministic rules apart from AI (FR8.8), and one owner per entity. [Q1]
- **Decision:** Ten logical backend components chosen in Q1 A, amended to eleven by ADR-007 (Retention); see `components.md`. One owner per entity. The web interface is a separate application that calls the backend only through the API contract.
- **Consequences:** + clear boundaries for parallel work; + deterministic code isolated and fully testable; + AI can be switched off without touching rules. − more interfaces to contract; − some calls cross components that could be one module in a small deployment (grouping is decided in Units Generation).
- **Alternatives Rejected:** four coarse components (workers would share files and AI would sit beside rules); a single backend module (no enforced ownership).

## ADR-002: Case owns the state machine; others request transitions

- **Context:** FR11.1, FR11.2 and FR11.4 need one fixed state set and refusal of any other transition from any caller. Reviews flagged stale checks after a value change. [Q2]
- **Decision:** Case is the only component that changes state. It applies the transition table in `components.md` (nine states, plus markers for pending or unknown send, requested acceptance and deletion). Case keeps a contentVersion that rises on any confirmed value, line match, document or reopen change. CheckRun and ApprovalRequest record the version they used; readers (ValidationRules, ExceptionDiagnosis, DraftApproval) compare it with the current one, so stale checks and voided approvals are derived, not pushed. DraftApproval re-checks the hash and the version at approve time. Owner-only transitions are checked through IdentityWorkspace.
- **Consequences:** + one place to test every transition (100% coverage floor applies to approval rules); + refusal regardless of interface; + no cyclic dependency to void approvals. − Case becomes a dependency of most components; − a correction after sending moves the case back, which is a deliberate friction; − the "stale" label is computed on read, so every reader must apply the same comparison (one shared rule, tested).
- **Document changes and sends (R-09, R-10):** the API layer calls Case first for any document change (state check and contentVersion), then DocumentStore. Marking a send pending requires the approval's contentVersion to still match, and a sweeper in EmailDelivery turns stale pending sends into unknown after 10 minutes so a case cannot stay frozen.
- **Added after review (R-01, R-03):** the markers keep the state set at nine; an unknown send outcome stays in Awaiting approval until the Owner records delivered or not sent.
- **Alternatives Rejected:** shorter state set (Open, Awaiting approval, Sent, Closed): too coarse to enforce FR11.3 and the review gates; each component keeping its own status flags: allows inconsistent states.

## ADR-003: Extracted values are proposals; ConfirmedValue is the fact

- **Context:** FR6.5, FR7.2 and FR8.8 forbid treating model output as fact; money-affecting values need a person's confirmation.
- **Decision:** Extraction owns ExtractedValue (proposal with evidence). ValueReview owns ConfirmedValue, which keeps the original and the corrected value. Checks, exceptions and drafts read only ConfirmedValue.
- **Consequences:** + AI-off manual entry uses the same path; + history for audit. − two records per value.
- **Alternatives Rejected:** one value record with a confirmed flag (mixes AI output and facts, weakens ownership); letting ValidationRules read extraction directly (bypasses confirmation).

## ADR-004: Optimistic version checks for concurrent edits

- **Context:** Open question from requirements: two users editing the same value. [Q3]
- **Decision:** Case, ConfirmedValue and Draft carry a version. A save with an old version is refused and the user sees the newer value and decides.
- **Consequences:** + no silent overwrite of money values; + simple, no lock expiry. − users may need to redo an edit.
- **Alternatives Rejected:** last save wins with history (silent overwrite risk); pessimistic locks (stuck locks, more states).

## ADR-005: Link Google and email accounts with the same verified address

- **Context:** Mockups left the behaviour open. [Q4]
- **Decision:** IdentityWorkspace links the two sign-in methods into one User once the email is verified. Linking is audited.
- **Consequences:** + no duplicate users or workspaces. − relies on provider email verification (Google supplies a verified flag); an unverified Google address is not linked.
- **Alternatives Rejected:** refuse the second method (confusing, creates support work).

## ADR-006: One permission check in IdentityWorkspace

- **Context:** FR2.3 needs Owner-only actions refused through any interface and logged; NFR1 needs tenant isolation. [Q5]
- **Decision:** IdentityWorkspace answers allow or refuse for every action, and provides the workspace context every read and write must carry. The Accounts executive may request acceptance; only the Owner marks accepted, closes, reopens, deletes, approves sends, manages users and sets AI processing.
- **Consequences:** + permissions and isolation testable in one place and by cross-workspace tests; − every component must call it (enforced by tests, not by convention).
- **Alternatives Rejected:** each component checking roles itself (drift); Owner-only for acceptance request (slower for executives, no safety gain since the Owner still decides).

## ADR-007: A separate Retention component deletes a case and all its data

- **Context:** FR13 needs automatic deletion after 90 days, Owner deletion at any time, no data left behind, and a deletion record. Case-scoped data lives in seven components that already call Case, so Case cannot call them back, and AuditRetention must have no outgoing calls. The architecture review found the earlier design (job in Case) would leave orphans. [review R-04]
- **Decision:** Add Retention as an eleventh component that sits on top of the graph. It calls Case.beginDeletion (refused while a send is pending or unknown), then each component's idempotent purge for the case in a fixed order, then Case.finishDeletion, then AuditRetention for the DeletionRecord. A case left in deleting status is resumed by the next run.
- **Consequences:** + acyclic graph; + no orphaned data, with a test that every case-scoped entity is purged; + audit store stays append-only. − one more component than Q1 A named (flagged for the human); − every new case-scoped entity must register a purge (checked by test).
- **Alternatives Rejected:** job in Case (cycles with every case-scoped component); job in AuditRetention (Case/Audit cycle); events with subscribers inside each component (hidden coupling and harder to prove complete).

## ADR-008: Workspace context on every request, enforced by tests

- **Context:** NFR1 requires zero cross-workspace reads and writes, including files and background jobs.
- **Decision:** Every component takes the workspace context from IdentityWorkspace; every case-scoped entity that is read on its own (Document, ExtractionRun, ConfirmedValue, LineMatch, CheckRun, CaseException, Draft, ApprovalRequest, SendAttempt) carries workspaceId itself, so no component needs to call Case to resolve it. The audit log read is gated by an authorized context from IdentityWorkspace. [review R-06, R-07] Background jobs run per workspace. Isolation tests cover every list, read and write for each entity.
- **Consequences:** + isolation is a contract rule, not a convention. − slightly more parameters everywhere; database-level row isolation is a stack decision made later.
- **Alternatives Rejected:** separate database per workspace (operational cost for a small MVP); trusting query filters without tests.

## ADR-009: Approval is bound to a content hash

- **Context:** FR10.5 and NFR10: no send without approval of exact content and recipient; edits void approval; at most one send.
- **Decision:** ApprovalRequest stores a hash of subject, body, attachment hashes, citations and recipient, and the case contentVersion. DraftApproval passes the full message snapshot, approvalId, hash and approver to EmailDelivery, which recomputes the hash, checks through IdentityWorkspace that the approver is an Owner, and checks through Case that the recipient is a saved contact. It writes a pending SendAttempt (unique per approvalId) with its audit entry in one transaction before calling the mail provider, then records sent, failed or unknown. A failed or unknown send needs a new approval. [review R-02]
- **Consequences:** + provable "what was approved was sent"; + a crash after the provider call leaves a visible pending or unknown attempt, never a silent second send. − any edit needs a new approval; − "unknown" needs a human to check the mail provider.
- **Alternatives Rejected:** approving a draft by id only (edits could slip through); automatic retry (violates NFR10).

## ADR-011: Audit entry commits with the action it records

- **Context:** NFR6 requires an audit entry within the same operation as each action, with zero unaudited actions; the review asked how this works across components and for the external send. [review R-05]
- **Decision:** Each component writes its own record and its AuditRetention entry in one transaction, assuming one shared transactional store (to be confirmed in NFR Requirements). If the audit write fails, the action fails. The external send is split in two transactions: pending attempt plus audit entry before the provider call, and the outcome plus audit entry after it; a lost outcome becomes unknown.
- **Consequences:** + no action without an audit entry; + the send is safe and traceable. − all components share one store, so the choice constrains the stack; − the audit write is on the hot path of every action.
- **Alternatives Rejected:** audit through an asynchronous queue (can lose entries, breaks NFR6); a separate audit store written after the action (can leave unaudited actions).

## ADR-010: Technology stack is not decided in Domain Design

- **Context:** The user's unaffirmed preference is React or Next.js, Python and Neon Postgres. The stage rules assign stack and infrastructure to NFR Requirements and Infrastructure Design. Neon's trade-offs (data location, egress, tenant isolation approach) need the NFR targets first.
- **Decision:** Keep the stack open here; the components and states above work with any of the preferred options. The stack and database ADRs are written in NFR Requirements and Infrastructure Design and approved with the contracts.
- **Consequences:** + decision made with measured targets. − the stack is unknown until those stages finish; code generation cannot start before it is approved.
- **Alternatives Rejected:** fixing the stack now (would pre-empt NFR trade-offs); leaving it open until code generation (violates the rule that the validation commands are real before building).

## Sources

- `requirements.md`; `domain-design-questions.md` [Q1]-[Q6]; `components.md`; accepted review findings.

## Assumptions & Open Questions

- [assumption] Google supplies an email-verified flag that is trusted for linking (ADR-005).
- Open: retention job failure handling and idempotency (Functional Design); row-level isolation and database product (NFR Design).

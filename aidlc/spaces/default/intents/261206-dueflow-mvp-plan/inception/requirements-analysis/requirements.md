# DueFlow MVP: Requirements

Business context: `docs/context/PROJECT_BRIEF.md` (reused, not restated). Scope boundary: `ideation/scope-definition/scope-document.md` (S1-S16). Source tags: [desc] initial request, [S#] scope item, [SQ#] scope-definition question, [AQ#] approval-handoff question, [Q#] this stage's questions, [brief §] project brief, [rule] affirmed project rule, [assumption] not yet confirmed.

## 1. Intent analysis

A supplier's accounts team needs to know why a PO-backed invoice is not accepted, with evidence, and to send a safe, human-approved follow-up. DueFlow reads the case documents, extracts values with their source, checks them with deterministic code, explains exceptions with citations, and drafts a message that only the Owner can send. Many companies use it, each isolated. [desc] [brief §7] [S1-S16]

Priority key: **Must** / **Should**. Criticality: **High** where money, outbound messages, security or tenant isolation is affected.

## 2. Functional requirements

### FR1 Accounts and workspaces (Must, High)

- **FR1.1** A visitor can sign up and sign in with email and password; the account is usable only after the email address is verified. [Q1]
  - Given an unverified account, when the user signs in, then access to any workspace data is refused and a verification prompt is shown.
- **FR1.2** A visitor can sign up and sign in with a Google account. [Q1]
- **FR1.3** Sign-up, login and verification-email requests are rate limited per address and per source. [Q1] [assumption: thresholds in NFR2]
- **FR1.4** Every new sign-up creates a new isolated workspace and its first user becomes Owner/Finance head. [SQ9] [assumption: confirm]
- **FR1.5** The Owner can invite further users by email and assign each the Accounts executive or Owner role, and can remove a user. [SQ2] [assumption: invite flow]
- **FR1.6** A user belongs to exactly one workspace in the MVP. [assumption]

### FR2 Roles and permissions (Must, High)

- **FR2.1** Two roles exist: Accounts executive and Owner/Finance head. [SQ2]
- **FR2.2** The Accounts executive can create cases, upload documents, confirm or correct extracted values, edit drafts and request approval.
- **FR2.3** Only the Owner can approve sending a message, accept or close a case, delete a case, manage users, and turn AI processing on or off. [SQ4] [Q5]
  - Given an Accounts executive, when they attempt an Owner-only action through the interface or the API, then the action is refused and the attempt is logged.

### FR3 Buyers and contacts (Must, High)

- **FR3.1** A workspace keeps buyers and, for each, saved buyer contacts (name, email address). [Q2]
- **FR3.2** An approved email can be sent only to a saved buyer contact; the Owner selects one contact from those saved. [Q2]
- **FR3.3** Adding or changing a buyer contact address is recorded in the audit log. [assumption: Accounts executive may add, Owner confirms the address when approving a send]

### FR4 Case intake (Must, High)

- **FR4.1** A user can create an invoice case tied to a buyer and a PO reference. [S3]
- **FR4.2** A user can upload PO, invoice, delivery evidence and buyer receipt/GRN as text PDF, scanned PDF or image (PNG, JPEG), and CSV for PO or invoice lines. [SQ3] [S3]
- **FR4.3** A user can add buyer email text by pasting it or uploading it as a text file. [S3]
- **FR4.4** Limits: 10 MB per file, 10 files per case. [Q3]
  - Given a file over 10 MB or an eleventh file, when it is uploaded, then it is refused with a message naming the limit and nothing is stored.
- **FR4.5** Each upload is checked by content, not file name: unsupported, empty, corrupted, password-protected and duplicate (same content hash in the case) files are refused or flagged with a reason. [corner sweep]
- **FR4.6** Originals are stored unmodified with a content hash and are never overwritten; each is assigned a document type by the user, which can be corrected. [S4] [rule: evidence]

### FR5 AI processing setting (Must, High)

- **FR5.1** AI processing (extraction, explanation, drafting) is off by default for a new workspace. The Owner can turn it on or off in settings after reading a notice saying document text is sent to a hosted AI provider. [Q5]
- **FR5.2** When AI processing is off, no document text leaves the system for an AI provider, and the user enters field values by hand with the same confirmation, checks and approvals. [Q5]
- **FR5.3** Turning the setting on or off is recorded in the audit log. [Q5]

### FR6 Extraction (Must, High)

- **FR6.1** When AI processing is on, the system extracts typed fields and line items from each document: identifiers, dates, quantities, unit prices, totals, tax amounts, GSTIN, PO references. [S4] [brief §7]
- **FR6.2** Every extracted value stores its source document, page or location, the quoted text, a confidence, and its extraction status. [S4] [rule: evidence]
- **FR6.3** A value the system cannot read with enough confidence is marked unresolved and never guessed. [SQ8] [rule]
- **FR6.4** Documents may contain English and Hindi (Devanagari) text; the user interface is English. [Q6]
- **FR6.5** Extraction results are stored as typed records conforming to a versioned schema; no free-form model output is stored as fact. [rule: typed schemas]

### FR7 Human confirmation of money-affecting values (Must, High)

- **FR7.1** Money-affecting fields are: quantities, unit prices, line and invoice totals, tax amounts and rates, currency, and the stated payment due date. [S5] [S9] [desc]
- **FR7.2** No deterministic check runs on, and no draft cites, a money-affecting value until an Accounts executive or Owner confirms or corrects it. [SQ4] [desc]
  - Given an unconfirmed money-affecting value, when checks are requested, then the check is blocked and lists the unconfirmed fields.
- **FR7.3** Each confirmation or correction records the original value, the new value, who acted and when. [S13]

### FR8 Deterministic validation (Must, High)

- **FR8.1** PO vs invoice: PO reference, line matching, quantity, unit price, line totals, invoice total. [S6]
- **FR8.2** Invoice vs delivery evidence and buyer receipt: delivered and received quantities. [S6]
- **FR8.3** Arithmetic: line totals, tax and invoice totals, using exact decimal arithmetic in rupees with a documented rounding rule. [rule: deterministic]
- **FR8.4** Dates: PO expiry and validity, invoice date vs delivery date ordering. [S6]
- **FR8.5** Line matching where descriptions or units differ may be suggested by AI, but the match must be confirmed by a user before quantity or price checks use it. [brief §8] [desc]
- **FR8.6** Partial delivery, split invoice, credit note and partial payment are detected and flagged "needs human review"; the system does not decide them. [SQ3]
- **FR8.7** The same confirmed inputs always produce the same check results; each result names the rule and rule version that produced it. [rule: deterministic] [rule: tests]
- **FR8.8** No check, calculation or date decision is made by an AI model or by text in a prompt. [rule]

### FR9 Exceptions and diagnosis (Must, High)

- **FR9.1** Each failed or flagged check creates an exception with issue, the values compared, their source references, unknowns, likely owner, and a recommended next step. [S7]
- **FR9.2** Every factual statement in an explanation links to a source reference; a statement without one is not shown. [SQ8] [rule]
- **FR9.3** When evidence is incomplete or contradictory, the system shows "cannot determine" with the missing items instead of a conclusion. [SQ8] [rule]
- **FR9.4** Buyer-side receipt and approval status is shown as "not verified" unless supplied evidence in the case proves it, and then cites it. [S10]
- **FR9.5** The payment due date is shown as written on the PO or invoice, with no legal or interest calculation. [S9] [SQ5]

### FR10 Drafts, approval and email (Must, High)

- **FR10.1** The system can draft a follow-up to the buyer from a case's confirmed exceptions, with factual claims cited to the case's evidence. [S11]
- **FR10.2** An Accounts executive or Owner can edit the draft and request approval. [S11]
- **FR10.3** The Owner sees the exact subject, body, attachments, citation links and the single recipient before approving, and can reject with a reason. [SQ4] [AQ1]
- **FR10.4** After the Owner approves, the system sends the message by email to the one selected buyer contact. One message has exactly one recipient (no CC, BCC or lists). [SQ7] [Q2]
- **FR10.5** No message is sent without an Owner approval recorded for that exact content and recipient; editing a message after approval voids the approval. [rule] [desc]
- **FR10.6** The case shows the send result (sent, failed with reason) and failures can be retried only by a new Owner approval. [assumption]
- **FR10.7** A user can add the buyer's reply by pasting or uploading its text. With AI processing on, the system proposes a classification (for example correction request, partial acceptance, objection); the user confirms it before the timeline or checks change. [brief §7]

### FR11 Case lifecycle and sensitive transitions (Must, High)

- **FR11.1** Each case has exactly one state at a time and a timeline of events. The state set and allowed transitions are fixed in Domain Design and recorded in the contract. [S13] [desc]
- **FR11.2** These transitions need Owner approval: sending a message, marking the case accepted, closing the case, deleting the case. [SQ4] [desc]
- **FR11.3** Money-affecting value confirmation (FR7) is a required step before a case can leave its first review state. [desc]
- **FR11.4** A transition not in the contract is refused by the backend regardless of the interface used. [rule: contracts]

### FR12 Audit log (Must, High)

- **FR12.1** The system records who did what and when for: sign-in and role changes, document upload and view, value confirmation and correction, check runs, exception creation, draft edits, approvals and rejections, sends, state changes, deletions, and AI setting changes. [S13] [brief §10.2]
- **FR12.2** Audit entries cannot be edited or deleted by any user and contain no document contents. [Q4]
- **FR12.3** The Owner can view the workspace audit log; the Accounts executive can view the timeline of cases they can access. [assumption]

### FR13 Retention and deletion (Must, High)

- **FR13.1** A closed case and its files are deleted automatically 90 days after it is closed. [Q4]
- **FR13.2** The Owner can delete any case and its files at any time. [Q4]
- **FR13.3** Each deletion leaves a deletion record (case identifier, who or what deleted it, when, reason: manual or automatic) and nothing from the documents. [Q4]
- **FR13.4** Reopening a closed case before the 90 days restarts the clock when it is closed again. [assumption]

### FR14 Test data and evaluation (Must)

- **FR14.1** The project holds 8 to 12 synthetic invoice packs of 3 to 5 files with a human-written ground-truth file per pack, covering: clean match, quantity mismatch, price mismatch, missing document, PO reference mismatch or expired PO, partial delivery or split invoice or partial payment, differing descriptions or units, and conflicting or ambiguous email. [SQ6] [brief §9.1]
- **FR14.2** Redacted real documents may be added only with the design partner's written permission, after redaction of GSTIN, PAN, contacts and bank details, and are stored apart from the repository history. [SQ6] [rule]
- **FR14.3** An evaluation harness reports critical-field accuracy, exception precision and recall, evidence coverage, abstention behavior, and cost and time per case against the ground truth. [SQ8] [brief §16]
- **FR14.4** Ground truth is written by a person, not by the model under test. [brief §9.1]

### FR15 Interface (Must)

- **FR15.1** The web interface lets a user: sign in, switch AI processing (Owner), create and open cases, upload documents, review extracted values beside the source, confirm or correct them, run checks, review exceptions with evidence, edit drafts, request and give approvals, view the timeline, and delete a case (Owner). [S1-S16]
- **FR15.2** The interface shows, next to every extracted or AI-written statement, its source and confidence or "unresolved". [rule]
- **FR15.3** The interface never presents an unconfirmed money-affecting value as confirmed. [rule]

## 3. Non-functional requirements

- **NFR1 Tenant isolation (High).** A user can read or change data only in their own workspace. Every data access path, file path and background job is scoped to a workspace. Automated tests prove that a user of workspace A receives a refusal for every read and write of workspace B's cases, documents, drafts, contacts and audit log, and 0 cross-workspace results from any list or search. [rule] [SQ2] [Q1]
- **NFR2 Security (High).** Passwords are stored only as salted slow hashes; sessions expire after 30 minutes idle and 12 hours absolute [assumption]; login is limited to 5 failed attempts per account per 15 minutes and sign-up to 5 per source per hour [assumption: thresholds]; all traffic is encrypted in transit and all stored files and data encrypted at rest; secrets are never in the repository; every external input is validated against a typed schema; uploaded files are scanned for type and size and never executed. [rule] [brief §10.2]
- **NFR3 Privacy (High).** Document contents, GSTIN and bank details never appear in logs, error messages, analytics or the audit log; real documents are never committed; no customer data is used to train any model; document text goes to an AI provider only when the workspace's AI setting is on and the provider's terms exclude training. [Q5] [rule] [brief §12]
- **NFR4 AI quality gates (High).** On the synthetic golden set: at least 95% exact accuracy on clean critical fields; at least 90% precision on the curated exception set; 100% of factual exception claims carry a source reference; 0 automatic outbound messages; explicit abstention on incomplete or contradictory evidence. Hindi-text results are reported separately from English. All five gates must be met before the MVP is accepted. [SQ8] [Q6] [assumption: Hindi is reported, not gated]
- **NFR5 Performance (Medium).** A typical case of four files within the limits finishes extraction within 2 minutes of upload (95th percentile, measured on the evaluation set); showing a case's page takes under 2 seconds at 95th percentile for a case with 10 files. [Q3] [assumption: page time]
- **NFR6 Auditability (High).** Every action listed in FR12.1 produces an audit entry within the same operation that performs it; 0 such actions occur without an entry (tested). [FR12]
- **NFR7 Correctness of money (High).** All money values use exact decimal arithmetic, never binary floating point, with one documented rounding rule; deterministic rules have 100% test coverage; overall line coverage is at least 80%. [rule] [practices]
- **NFR8 Separation and contracts (High).** The frontend and backend are separate applications, built and tested separately, communicating only through a versioned typed API contract; business rules exist only in the backend. [rule]
- **NFR9 Reproducibility (Medium).** A fresh checkout can install, run, lint, type-check and test the frontend and backend using documented commands; the commands are recorded in `.claude/CLAUDE.md` once the stack is approved. [rule] [practices]
- **NFR10 Reliability of sends (High).** An approved message is sent at most once; a failed send is shown to the user and is never retried without a new Owner approval. [FR10.5] [FR10.6]
- **NFR11 Usability and accessibility (Medium).** Core flows (sign in, upload, review values, approve) are operable by keyboard alone and meet WCAG 2.1 AA contrast and labeling [assumption: target level].
- **NFR12 Observability (Medium).** Errors and AI cost per case (calls, tokens, estimated rupees) are logged without document contents. [brief §12] [rule: no contents]
- **NFR13 Data retention (High).** Retention follows FR13; retention jobs are tested and leave a deletion record each time. [Q4]

## 4. Constraints

- Frontend and backend stay separate; no business rules in the UI or prompts. [rule]
- No RAG, MCP, autonomous agents, ERP/Tally/GST/WhatsApp integrations, legal or interest calculation, or financing. Email sending to one approved recipient is the only outbound integration. [desc] [S3] [SQ5]
- Stack is not decided. The user's unaffirmed preference (React or Next.js, Python, Neon Postgres) is an input to Domain Design and the ADRs. [practices]
- Nothing is implemented until the user approves requirements, architecture and contracts. [rule] [AQ1]

## 5. Out of scope

Everything in `scope-document.md` section 3: legal eligibility, MSMED dates and interest, legal notices, claim submission, TReDS or financing, Tally/GST/e-invoice/ERP integrations, WhatsApp, automatic sending, prediction, CA multi-client view, RAG, MCP, agents, multiple recipients, inbound email ingestion. Also out: users belonging to more than one workspace, SSO beyond Google, mobile apps, UI languages other than English.

## 6. Priority summary

All FR and NFR items above are Must for the MVP except: FR3.3 audit detail and FR13.4 reopening rule (Should), NFR11 (Should), and the Hindi accuracy reporting in NFR4 (Should).

## 7. Corner conditions carried

Empty, oversized, duplicate, corrupted, password-protected and unsupported uploads (FR4.5); a user acting after removal or session expiry (NFR2); two users editing the same value at once (open: last write wins vs lock, decided in Domain Design); a value corrected after a draft cited it (the draft is marked stale and approval voided, FR10.5); a buyer contact changed after approval (approval voided); the AI setting turned off with cases in progress (extraction jobs stop, manual entry continues, FR5.2); closed case deletion while a message send is pending (blocked until the send settles).

## Open questions

- Two users editing the same value concurrently: lock or last write wins. Domain Design.
- Exact case state set and transitions. Domain Design and contract design.
- Rate limit and session numbers marked [assumption]; confirm or change at approval.
- Whether the Accounts executive may add buyer contacts (FR3.3); working reading: yes, Owner confirms the address at send approval.
- Provider, OCR and mail choices, and data residency for stored files. ADRs.
- Whether Hindi extraction accuracy must meet the 95% gate; working reading: reported separately, not gated.

## Sources

- [desc] Initial description: "Prepare the engineering plan for the DueFlow MVP ... Keep human approval for money-affecting extracted values, external messages and sensitive case-state changes."
- [scope] Workflow-selected scope: classic, custom plan dueflow-mvp-engineering-plan.
- `ideation/scope-definition/scope-document.md` and `scope-definition-questions.md` ([SQ1]-[SQ9]).
- `ideation/approval-handoff/approval-handoff-questions.md` ([AQ1]-[AQ4]).
- `inception/practices-discovery/team-practices.md` and affirmed rules in `aidlc/spaces/default/memory/project.md`.
- `requirements-analysis-questions.md` ([Q1]-[Q6]).
- `docs/context/PROJECT_BRIEF.md` (§7, §8, §9, §10, §12, §16).

## Assumptions & Open Questions

- [assumption] First sign-up becomes Owner; users belong to one workspace; invite flow is by email.
- [assumption] Rate limit, session and page-time numbers in NFR2 and NFR5; WCAG 2.1 AA target in NFR11.
- [assumption] Hindi results are reported, not gated, for the 95% accuracy target.
- [assumption] Accounts executive may add buyer contacts; the Owner confirms the address when approving a send.
- [assumption] A deletion record keeps case identifier, actor, time and reason, no document contents.
- Open: see "Open questions" above; all are assigned to Domain Design, contract design or the ADRs.

# DueFlow MVP: Scope Definition

Business context is reused from `docs/context/PROJECT_BRIEF.md`; it is not rewritten here. This document fixes the MVP boundary for the engineering plan.

## 1. MVP definition

DueFlow MVP is the brief's **Phase 1 Narrow MVP** built with production-quality engineering [Q1]: a web application where a supplier's accounts team uploads the documents of a PO-backed invoice case, gets structured extraction with source evidence, deterministic mismatch checks and an evidence-backed exception explanation, and approves a draft follow-up before anything leaves the system. [desc]

Multiple supplier companies can sign up and each works in its own isolated workspace [Q9]. Outbound email is in the MVP, but only after explicit approval and only to a single recipient per message [Q7, Q9].

## 2. In scope (boundary)

| # | Capability | Source |
|---|-----------|--------|
| S1 | Self-service sign-in; each company gets an isolated workspace (tenant isolation on all data and files) | [Q2] [Q9] |
| S2 | Two roles per workspace: Accounts executive and Owner/Finance head | [Q2] [Q4] |
| S3 | Invoice case creation; upload of PO, invoice, delivery evidence, buyer receipt/GRN as text PDF, scanned PDF or image; buyer email as pasted or uploaded text; CSV upload | [Q3] [brief Phase 1] |
| S4 | Structured extraction of key identifiers, dates, quantities, prices, totals, with source file, page/location, confidence and unresolved fields | [desc] [brief §7] |
| S5 | Human confirmation of extracted money-affecting values by the Accounts executive before they feed any check | [Q4] [desc] |
| S6 | Deterministic validation: PO vs invoice, invoice vs delivery/receipt (quantity, unit price, totals, tax arithmetic, PO reference, dates) in plain tested code | [brief §7, §8] |
| S7 | Exception queue: each exception shows issue, source evidence, unknowns, likely owner, recommended next step; abstains on incomplete or contradictory evidence | [Q8] [brief §5.1] |
| S8 | Partial delivery, split invoice, credit note and partial payment are detected and flagged "needs human review", not fully modelled | [Q3] |
| S9 | Display of the payment due date as written on the PO/invoice, with no legal calculation | [Q5] |
| S10 | Buyer-side receipt status shown as "not verified" unless supplied evidence proves it | [brief §3, §5.1] |
| S11 | AI-drafted follow-up to the buyer; Owner/Finance head approves; only then sent by email to a single recipient | [Q4] [Q7] [Q9] |
| S12 | Case state changes that are sensitive (accepting a case, closing it, sending a message) need Owner/Finance head approval; all approvals are audit-logged | [Q4] [desc] |
| S13 | Case timeline and activity/audit log (who viewed, corrected, approved, sent) | [brief Phase 1, §10.2] |
| S14 | Synthetic fixture packs (8-12) with human-written ground truth, plus a small set of redacted real documents if a design partner agrees before sign-off | [Q6] |
| S15 | AI evaluation harness run against the golden set; results reported | [Q8] [brief §16] |
| S16 | Frontend and backend as separate deployable parts with a typed contract between them | [project rules] |

## 3. Out of scope

Legal eligibility, MSMED acceptance date or interest calculation, legal notices, claim submission, TReDS or financing, Tally/GST/e-invoice/ERP integrations, WhatsApp, automatic sending, delay or payment prediction, CA multi-client portfolio view, RAG over case history, MCP servers, autonomous agents, bulk or multi-recipient email, inbound email ingestion. [Q5] [Q1] [brief §13] [desc: "Do not add RAG, MCP, agents, integrations or infrastructure unless a concrete requirement justifies them"]

Email sending (S11) is the only outbound integration, and it exists because of an explicit requirement [Q7].

## 4. Acceptance gates for the MVP

All five are binding, measured on the synthetic golden set [Q8]:
1. At least 95% exact accuracy on clean critical fields.
2. At least 90% precision on the curated exception set.
3. 100% of factual exception claims carry a source reference.
4. Zero automatic outbound messages; every message is human-approved.
5. Explicit abstention on incomplete or contradictory evidence.

Money-affecting extracted values, external messages and sensitive case-state changes always require human approval [desc] [Q4].

## 5. Value stream (supplier view)

```
Upload pack -> Extract (+evidence) -> Executive confirms money fields -> Deterministic checks
   -> Exception diagnosed (cited) -> Draft follow-up -> Owner approves -> Email to one recipient
   -> Reply pasted/uploaded -> Timeline updated, checks re-run -> Case accepted/closed (Owner approval)
```

Text fallback of the diagram above: upload, extract, confirm, check, diagnose, draft, approve, send, track reply, accept or close.

## 6. Prioritisation summary (MoSCoW)

Must: S1-S7, S10-S13, S15, S16. Should: S9, S8 refinements, CSV import depth. Could: redacted real documents (S14 real part). Won't (this release): everything in section 3. Detail and proto-units: `intent-backlog.md`.

## Sources

- [desc] Initial description: "Prepare the engineering plan for the DueFlow MVP ... Keep human approval for money-affecting extracted values, external messages and sensitive case-state changes."
- [scope] Workflow-selected scope: classic, custom plan dueflow-mvp-engineering-plan.
- [Q1]-[Q9] `scope-definition-questions.md` (answers recorded by the user).
- `docs/context/PROJECT_BRIEF.md` (business and product context, reused).

## Assumptions & Open Questions

- [assumption] Self-service sign-up creates a new workspace and its first user becomes Owner/Finance head; further users are invited and assigned a role by the Owner. Not confirmed.
- [assumption] "Send email to a single person" means each approved message has exactly one recipient (no CC/BCC/bulk), chosen or confirmed by the Owner. Whether the recipient may be any address or a pre-registered buyer contact is open.
- [assumption] Open sign-up needs abuse controls (email verification, rate limits). Level of control is open for NFR Requirements.
- [assumption] CSV upload in Phase 1 is for structured PO or invoice lines, not ledger import. Purpose not confirmed.
- [assumption] The brief's legal and rate notes are research notes, not counsel-reviewed, and are not encoded anywhere in the MVP.
- Open: whether redacted real documents may be sent to a hosted LLM/OCR provider (data egress, retention, no-training terms). Decided in NFR Requirements and ADRs.
- Open: tech stack, hosting, OCR/LLM provider, mail provider, auth method (Practices Discovery, Domain Design, ADRs).
- Open: language(s) of source documents beyond English/Indian business English.
- Open: who owns approval of the redaction process for real documents.
- Tension noted: Phase 1 in the brief is a single supplier workspace; the user chose multi-tenant [Q2, Q9]. Accepted as a scope increase; it raises cost across data model, contracts and tests.

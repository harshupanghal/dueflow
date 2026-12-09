# DueFlow MVP: Initiative Brief

## Intent and problem

Small PO-based suppliers cannot quickly tell why a buyer has not accepted an invoice. DueFlow reads the PO, invoice, delivery and receipt evidence and buyer emails, finds discrepancies with source evidence, and prepares the next action for human approval. Problem, customer and market are taken from `docs/context/PROJECT_BRIEF.md` and are not restated or re-researched. [desc]

## Market validation

Not repeated by instruction [desc]. The brief's own caveat stands: willingness to pay is unproven (business risk, outside this engineering plan).

## Feasibility and risk highlights

No standalone feasibility study (folded into Domain Design and ADRs). Risks acknowledged [AH-Q2]:

| # | Risk | Mitigation direction |
|---|------|----------------------|
| 1 | Wrong money value accepted silently | Executive confirmation, evidence on every value, abstention |
| 2 | Buyer-side status not visible | Label "not verified" unless evidenced |
| 3 | Invoice privacy; AI-provider data egress | Redaction, retention, provider terms, tenant isolation (NFRs, ADRs) |
| 4 | Legal creep (MSMED eligibility, interest) | Out of scope; due date shown only as written |
| 5 | Extraction accuracy vs 95%/90% gates | Golden set and eval early; abstain when unsure |
| 6 | Scope growth: open multi-tenant sign-up, email sending | Explicit requirements and contracts before build; abuse controls in NFRs |
| 7 | Unproven willingness to pay | Business validation, not engineering |

## Scope boundary

Phase 1 Narrow MVP with production-quality engineering: isolated multi-company workspaces, two roles, upload of PO/invoice/delivery/receipt/buyer email, extraction with evidence, deterministic checks, exception queue, approved draft sent by email to a single recipient, audit log, synthetic golden set plus eval. Out: legal calculations, financing, ERP/Tally/GST integrations, WhatsApp, auto-send, RAG, MCP, agents. Full list: `../scope-definition/scope-document.md`. [Q1-Q9 of scope-definition]

## Concept visuals

Not produced: Rough Mockups is not in this plan. UI/UX design happens in Refined Mockups after requirements.

## Plan and team

One central controller owns scope, architecture decisions and contracts; bounded workers build units on separate branches after approval. No team-formation stage. No fixed deadline [AH-Q3]. Sole approver of requirements, architecture and contracts: the user [AH-Q1]. Nothing is implemented until those approvals are given [desc].

Sequence (15 stages): Scope Definition (done), Approval & Handoff, Practices Discovery, Requirements Analysis, Refined Mockups, Domain Design, Units Generation, Contract Design, Functional Design, NFR Requirements, NFR Design, Infrastructure Design, Code Generation, Build and Test, CI Pipeline. Code Generation starts only after the approvals above.

## Go/no-go recommendation

Go to Inception. [AH-Q4] Decision recorded by the user.

## Sources

- [desc] Initial description of the engineering plan request.
- `../scope-definition/scope-document.md`, `../scope-definition/intent-backlog.md`.
- [AH-Q1]-[AH-Q4] `approval-handoff-questions.md`.
- `docs/context/PROJECT_BRIEF.md`.

## Assumptions & Open Questions

- Open: data egress of redacted real documents to a hosted AI provider.
- Open: stack, hosting, OCR/LLM provider, mail provider, auth method.
- Open: open sign-up abuse controls; email recipient rules (single recipient per message is the working reading).
- [assumption] First sign-up per company becomes Owner.
- Not available as inputs because stages are out of plan: intent-statement and stakeholder-map (Intent Capture), wireframes (Rough Mockups). The brief and scope document replace them.

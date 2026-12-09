# Approval & Handoff Questions

Scope and backlog were approved in Scope Definition. These questions close Ideation before Inception starts. Market research, feasibility, team formation and mockups are not in this plan (the brief and later stages cover them).

## Q1. [Product] Who approves the requirements, architecture and interface contracts?

You asked that nothing is implemented until you approve the workflow plan, MVP requirements, architecture and interface contracts. Naming the approver avoids ambiguity at those gates.

- A. You are the sole approver of requirements, architecture and contracts
- B. You approve, after review by a named second person (specify who)
- X. Other (please specify)

[Answer]: A

## Q2. [Delivery] Are these top risks acknowledged as the basis for Inception?

1. A wrong money value is accepted silently (mitigation: human confirmation, abstention, evidence on every value).
2. Buyer-side receipt or payables status is not visible (mitigation: label "not verified").
3. Privacy of invoices: GSTIN, prices, bank data, especially if redacted real documents reach a hosted AI provider (mitigation: redaction, retention rules, provider terms, tenant isolation).
4. Legal creep into MSMED eligibility or interest (mitigation: out of scope, due date shown only as written).
5. Extraction accuracy on scans and the 95%/90% gates may not be met (mitigation: eval set early, abstain).
6. Scope growth from multi-tenant open sign-up plus email sending (mitigation: explicit requirements and contracts before build; abuse controls decided in NFRs).
7. Commercial willingness to pay is unproven (a business risk, outside this engineering plan).

- A. Acknowledged; carry all into Inception
- B. Acknowledged, with changes (say what to add, remove or re-rank)
- X. Other (please specify)

[Answer]: A

## Q3. [Delivery] What time and resource limits apply?

Decides how aggressively Inception and Units Generation should trim scope.

- A. No fixed deadline; quality and approvals come first, work is split into small units
- B. Fixed deadline (please give the date) with scope trimmed to fit
- X. Other (please specify)

[Answer]: A

## Q4. [Delivery] Go or no-go for Inception?

Scope document and backlog are approved. Next stages: Practices Discovery, Requirements Analysis, UI/UX design, Domain Design, Units, Contract Design.

- A. Go: continue to Practices Discovery
- B. Go, but first change something (please specify)
- C. No-go: stop here
- X. Other (please specify)

[Answer]: A

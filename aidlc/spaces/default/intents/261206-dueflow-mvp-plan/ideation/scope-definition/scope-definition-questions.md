# Scope Definition Questions

Context: `docs/context/PROJECT_BRIEF.md` is the business/product source. These questions only settle the MVP boundary; stack, hosting and OCR/LLM provider are decided later (Practices Discovery, Domain Design, ADRs).

## Q1. [Product] How big is the "production-shaped MVP"?

The brief describes a 10-hour Phase 0 prototype (one case, demo only) and a Phase 1 "Narrow MVP" (single supplier workspace, multiple cases, upload + CSV, exception queue, approval-based drafts, activity log). Everything downstream (requirements, contracts, units) depends on which one we build.

- A. Phase 1 Narrow MVP, built with production-quality engineering (tests, validation, audit log, secure storage)
- B. Phase 0 single-case slice only, but built with production-quality structure so it can grow
- C. Phase 1 plus a CA/accountant multi-client view
- X. Other (please specify)

[Answer]: A

## Q2. [Product] Who uses it, and how are users separated?

Decides whether the MVP needs login, roles and data isolation between companies.

- A. One supplier company per deployment; named users with login and two roles (Accounts executive, Owner/Finance head)
- B. Multiple supplier companies in one deployment (multi-tenant), with roles
- C. Single local user, no login (demo style)
- X. Other (please specify)

[Answer]: B

## Q3. [Product] Which inputs must the MVP handle?

The brief lists PO, invoice, delivery challan/POD, GRN/buyer receipt, buyer email, e-way/e-invoice copy, plus CSV exports. Partial delivery, split invoices, credit notes and partial payments are listed as test cases.

- A. Text and scanned PDFs plus images of PO, invoice, delivery evidence and buyer receipt, plus pasted/uploaded buyer email text; partial delivery and credit notes are detected and flagged "needs human review", not fully modelled
- B. Same as A, and also fully model partial delivery, split invoices, credit notes and partial payments
- C. Text-based PDFs and pasted email text only (no scans or images)
- X. Other (please specify)

[Answer]: A

## Q4. [Product] Who must approve what?

You asked for human approval on money-affecting extracted values, external messages and sensitive case-state changes. Who is allowed to give each approval?

- A. Accounts executive confirms or corrects extracted money values; only the Owner/Finance head approves sending any outbound message and closing or accepting a case
- B. Any workspace user can give every approval, all recorded in the audit log
- C. Accounts executive approves everything; Owner only views
- X. Other (please specify)

[Answer]: A

## Q5. [Product] What is explicitly out of the MVP?

The brief puts these outside v1: legal eligibility, MSMED due-date and interest calculation, legal notices, TReDS/financing, Tally/GST/e-invoice/ERP integration, WhatsApp, automatic sending, delay prediction, RAG over case history, MCP/agent tooling.

- A. All of these are out; the MVP shows buyer-side receipt status only as "not verified" unless the supplied evidence proves it
- B. Out, except a read-only display of the supplier's own stated payment due date from the PO/invoice (no legal calculation)
- X. Other (please specify)

[Answer]: B

## Q6. [Product] What data may be used to build and test it?

Real invoices contain GSTIN, prices and bank details; the brief expects synthetic fixtures first and permissioned real examples later.

- A. Synthetic fixtures only for the MVP (8-12 packs with human-written ground truth); real design-partner documents are a later phase
- B. Synthetic fixtures first, plus a small set of redacted real documents if a design partner agrees before MVP sign-off
- X. Other (please specify)

[Answer]: B

## Q7. [Developer] How do outbound messages leave the system?

The brief says no automatic sending and a human approves every draft.

- A. The MVP only produces an approved draft that the user copies or downloads; no email or messaging integration
- B. After approval the system sends email through a configured mail provider
- X. Other (please specify)

[Answer]: B

## Q8. [Quality] Are the brief's internal quality targets binding acceptance gates?

The brief suggests: 95% exact accuracy on clean critical fields, at least 90% precision on the curated exception set, 100% source references for factual exception claims, zero automatic outbound messages, and abstention on incomplete or contradictory evidence.

- A. Yes, all five are MVP acceptance gates, measured on the synthetic golden set
- B. Yes for source references, zero auto-send and abstention; accuracy and precision are reported targets, not blockers
- X. Other (please specify)

[Answer]: A

## Q9. [Product] Follow-up: multi-tenancy and email sending go beyond the brief's Phase 1. Keep them in the MVP?

Your answers to Q1 (Phase 1 MVP, which the brief describes as a single supplier workspace), Q2 (multiple supplier companies in one deployment) and Q7 (send email through a mail provider) each go further than Phase 1. Multi-tenancy adds tenant isolation to every data path and test; email sending adds a provider integration, credentials handling and bounce/failure states. Confirming now keeps the requirements honest.

- A. Keep both: multi-tenant isolation and approved email sending are MVP must-haves
- B. Keep multi-tenant, but make email sending a Should-have (copy/download first, send if time allows)
- C. Keep email sending, but start with one company and design the data model tenant-ready
- D. Make both Should-haves; MVP is single company with copy/download, designed tenant-ready
- X. Other (please specify)

[Answer]: X. "anyone can login and everyone will have their isolated environement, for now we can send email to single person"

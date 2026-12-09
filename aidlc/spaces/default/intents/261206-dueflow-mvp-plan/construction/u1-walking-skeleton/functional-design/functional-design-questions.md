# Functional Design Questions: U1 Walking Skeleton

Only gaps that earlier stages left open are asked here. Everything the approved requirements, components and contracts already settle is carried forward as written (see "Settled by earlier stages" at the end).

## Q1. [Product owner] Which documents does the skeleton case upload?

The Unit definition says "upload one clean PDF" and also "run one deterministic check (PO against invoice quantity)". A check of the PO quantity against the invoice quantity needs both a PO and an invoice, and each document has its own document type (PO, invoice) in the contract. One PDF alone cannot supply both without a combined file.

A. Two single-page synthetic PDFs of one case: a PO and an invoice, each uploaded with its own document type. This is the smallest set that lets the check run and keeps document types, hashes and evidence the same as in later Units.
B. One synthetic PDF with the PO on page 1 and the invoice on page 2, uploaded as one document. The skeleton would then need a document type that covers two roles, which the contract does not have.
C. One invoice PDF only, and the PO quantity is typed in by hand. The check would not exercise extraction evidence on the PO side.
X. Other (please specify)

[Answer]: A

## Q2. [Product owner] How does AI processing get switched on in the skeleton?

Requirements say AI processing is off by default for a new workspace (FR5.1) and that only the Owner can turn it on (FR2.3). Extraction in the skeleton needs it on. The full setting, consent notice screen and consent record belong to U2, but the contract already defines `GET` and `PUT /workspace/ai-processing`.

A. U1 builds a thin version of that contract operation: Owner-only, stores the flag and the consent notice version sent with it, writes an audit entry, no notice text screen beyond a plain confirmation. The default stays off, so the walking skeleton proves the real rule. U2 completes it.
B. The skeleton workspace is created with AI processing already on through a development-only setting. This is simpler but the default-off rule is not exercised until U2.
C. No switch in U1: extraction always runs against the recorded provider response and ignores the setting. This breaks FR5.2 for the skeleton path.
X. Other (please specify)

[Answer]: A

## Q3. [Architect] Where do the thin value confirmation and the thin exception live?

The Unit table lists these thin components for U1: IdentityWorkspace, Case, DocumentStore, Extraction, ValidationRules, DraftApproval, EmailDelivery, AuditRetention. It does not list ValueReview or ExceptionDiagnosis. Yet the U1 responsibilities include "confirm values", and the contract requires a draft to be created from `exceptionIds` (`POST /cases/{id}/drafts`) and exposes `GET /cases/{id}/exceptions`. So the skeleton needs a small version of each.

A. U1 creates thin ValueReview and ExceptionDiagnosis modules. ValueReview: confirm or correct one value at a time with original value, new value, who and when; no bulk confirm, no line-match screen, one-to-one match by identical line reference. ExceptionDiagnosis: one exception per failed check result, with a template statement that cites the two source values; no AI explanation. U6 and U8 extend these modules without changing their signatures.
B. U1 puts the thin confirmation inside Case and builds no exception record; the draft cites the failed check result directly. This departs from the approved contract for drafts, so the contract would need a change from the central controller.
X. Other (please specify)

[Answer]: A

## Settled by earlier stages (not asked again)

- One backend with separate component modules and a separate frontend, linked only by the API contract (NFR8).
- Money and quantities are decimal strings with exact decimal arithmetic; one rounding rule (FR8.3, NFR7).
- Money-affecting values (quantity, unit price, totals, tax, currency, due date) must be confirmed before a check runs (FR7.2). The skeleton check compares quantity, so quantity confirmation is on the path.
- Case state moves follow the "Case states" table in `components.md`; a transition not in the table is refused (FR11.4).
- Edit conflicts use a version number and refuse an old version (Domain Design Q3).
- Every sent message needs Owner approval bound to the content hash and contentVersion; at most once; no retry without a new approval (FR10.5, NFR10).
- Email verification and approved sends go to the local test mailbox in the skeleton (C8 default implementation).
- The AI provider sits behind an adapter and tests use a recorded response (Unit definition, C7).

## Assumptions & Open Questions

- [assumption] The skeleton uses the first sign-up as Owner and no Accounts executive flows beyond what the contract's permission table requires; invites and role changes are U2.
- [assumption] The recorded provider response and the synthetic PO and invoice used by the skeleton are small test files owned by U1 and are replaced by U14 fixtures later.
- [assumption] The skeleton keeps one invoice line and one PO line, matched by the same line reference. Several lines and differing descriptions are U6 and U7.
- None else.

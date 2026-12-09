<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-07T00:30:00Z — read "upload one clean PDF" as two single-page PDFs (PO and invoice), because the PO-vs-invoice check needs both; user chose this (Q1 A).
- 2026-12-07T00:30:00Z — defined a field key pattern (`po.line.<lineRef>.quantity`) and rule name `PO_INVOICE_QUANTITY`; the contract leaves fieldKey opaque, so U5, U6 and U7 inherit this from U1.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-12-07T00:30:00Z — added thin ValueReview and ExceptionDiagnosis to U1 although the Unit table does not list them; the user chose this (Q3 A) because the U1 path confirms values and the draft contract needs exceptionIds.
- 2026-12-07T00:30:00Z — added supporting entities VerificationToken, Session, Job and ValueChange and a few attributes that the catalogue does not name; listed for the central controller in entities.md.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
- 2026-12-07T00:30:00Z — kept lifecycle actions (accept, close, reopen, resolve send) refused in U1 rather than half-built; U11 completes them behind the same signatures.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
- 2026-12-07T00:30:00Z — contract `reason` codes (ai_processing_off, documents_missing, case_state, hash_mismatch) are not yet in the contract; the central controller should add them as additive details.

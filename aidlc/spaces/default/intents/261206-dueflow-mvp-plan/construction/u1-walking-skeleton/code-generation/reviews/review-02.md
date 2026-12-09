## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07T16:15:40Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | backend/app/extraction/service.py > start_extraction | Starting extraction does not check that the case is in `documents-ready`. It also accepts a case that has only a PO or only an invoice (`if not docs`), and it raises `extraction_running` instead of returning the job that is already running. The functional rule BR3.2 requires all three: state documents-ready, both documents present (refusal reason `documents_missing`), and the existing job returned. As built, extraction can be started on a case that is already in checks-complete or approved. That sends document text to the AI provider again and can add values to a case that has already been approved. Tests only cover `no_documents` and `extraction_running`. | Check the case state and the presence of both PO and invoice before enqueuing. Return the active job when one exists. Use the BR3.2 reason names. Add tests for a case in a later state, for a missing PO, and for a missing invoice. | Resolved (reviewer) |
| R-02 | Major | backend/app/extraction/service.py > _validate (traceable check) | Traceability is a substring test. `_norm(raw_value) in quote.replace(",", "")` accepts a value whenever its digits appear anywhere in the quote. For example raw value `10` is accepted with the quote "Quantity 100" or with a quote that only holds a PO number or a date. A wrong quantity can therefore be stored as `proposed` with a real quote that does not state it. This weakens the requirement that every AI-extracted claim is traceable to its evidence. A human still has to confirm each value, so the failure is not silent. | Match the raw value as a whole token inside the quote (number boundaries, no adjacent digit or decimal point). Otherwise store the value as unresolved. Add tests for `10` against `100`, `1` against `11`, and `5` against `2025`. | Resolved (reviewer) |
| R-03 | Minor | backend/app/extraction/service.py > _validate and _store_results | BR3.4 says a required catalogue field the provider omits must be stored as `unresolved`. Only keys the provider returns or lists as unresolved are stored. For example a missing `po.poReference` or an omitted line leaves no row and no signal for the reviewer. | Add the missing required keys as unresolved after validation, or record in the design why omission is acceptable. | Resolved (reviewer) |
| R-04 | Minor | backend/app/approval/drafts.py > approve_and_send; backend/app/delivery/send_once.py > MessageSnapshot | The send snapshot is built with `attachments=[]`, while the approval claim hashes the draft's `attachment_document_ids`. U1 drafts never carry attachments, so nothing breaks now. If a later Unit adds attachments, the claim hash and the send hash will differ. The send would then be refused as `content_changed`, or the approved attachments would not be sent. | Build the snapshot attachments from the draft's `attachment_document_ids` and their content hashes, or add a guard that fails when a draft has attachments. | Resolved (reviewer) |
| R-05 | Minor | backend/app/extraction/service.py > _upsert_confirmed | The lookup of the existing ConfirmedValue filters on case_id and field_key but not on workspace_id. The case id comes from the job, so there is no leak today. Every other tenant read goes through `scoped()`. | Use `scoped()` or add the workspace_id filter. | Resolved (reviewer) |
| R-06 | Minor | backend/app/extraction/service.py > `_quote_states_value` (quantity branch) | A quantity passes if any number token in the quote equals the value. A provider claiming `1` with a quote such as "Line 1 Widget qty 100", or `5` with a quote containing a date such as "2025-05-12" (token `05`), is stored as traceable although the quote's quantity differs. The R-02 cases are fixed, but this residual gap stays and the quantity is still shown as unconfirmed for the Owner. | Either record it as a known limitation of BR3.3 in the code summary, or tighten it (for example, reject tokens inside date patterns or require the quote to be a labelled quantity). Not blocking. | New |
| R-07 | Minor | backend/app/approval/drafts.py > `approval_view` (`attachments=[]`) and backend/app/approval/approve.py > `message_hash` | The approval preview always shows `attachments=[]`, while the content hash now includes the draft's attachment hashes (`message_hash` also selects documents with no workspace filter). No U1 code path sets attachments (drafts are created with `[]`), so there is no current effect, but the Owner would approve a hash that covers attachments the screen does not show. | Before attachments are enabled, list them in the preview from `attachment_snapshot` and scope the `message_hash` read. Not blocking for U1. | New |
| R-08 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/construction/u1-walking-skeleton/functional-design/rules.md > open item (line 553) and docs/contracts/openapi.json | The reason codes `documents_missing`, `case_state` and `ai_processing_off` are named in BR3.2 and rules.md but are not yet in the contract text; the OpenAPI file defines no error `details` shape. This is not a conflict (BR3.2 itself prescribes `details.reason documents_missing`, and the spec lists adding them as an open item for the central controller), but the controller should add them so the contract and the code agree. | Central controller to add the reason enumeration to the contract as additive details. No change needed in the code. | New |

> R-01 Reviewer note: `start_extraction` now checks both PO and invoice exist (409 `conflict`, `details.reason` `documents_missing`, `missing` lists the types), returns the active queued or running job instead of raising, and refuses a case not in `documents-ready` as `transition_refused` (`case_state`). Tests `test_r01_*` cover a later state, a missing PO, a missing invoice, and the second start returning the first job; no job and no provider call on refusal.

> R-02 Reviewer note: `_quote_states_value` requires a whole number token (thousands commas read as part of the number, no adjacent digit or decimal point). Parametrized tests cover `10` vs `100`, `1` vs `11`, `5` vs `2025`, `100` vs `1,100` and `0.100`, plus accepted forms.

> R-03 Reviewer note: `_add_omitted_required` stores `unresolved` for an omitted `poReference` and for any omitted line quantity seen in either document; placeholder `unreadable-` lines get no invented counterpart. Covered by the `test_r03_*` tests.

> R-04 Reviewer note: `attachment_snapshot` builds the send snapshot from the draft's ids and content hashes, and fails closed (`approval_blocked`) when an id is not a document of this workspace and case. The send hash uses sorted hashes, like the claim hash. Tests in `test_approval_api.py` (`test_r04_*`) cover equal hashes, unresolved attachment and cross-case attachment.

> R-05 Reviewer note: `_existing_confirmed` reads through `scoped(session, ctx, ConfirmedValue, ...)`.

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| docker compose -f infra/docker-compose.test.yml up -d --wait | testdb container healthy | Test database available. |
| pytest tests/u1 with coverage (not volume) | 506 passed, 1 deselected; TOTAL 98% (2924 stmts, 27 missed); extraction/service.py 99% | All green; overall coverage above the 80% floor. |
| bash ../scripts/coverage_floor.sh | 100% on approve.py, binding.py, transitions.py, send_once.py, po_invoice_quantity.py, quantity.py (305 stmts, 0 missed) | The money, date and approval 100% floor holds. |
| npx vitest run src | 5 files, 43 tests passed | Frontend unaffected and green. |

Changed-test check: the three edited tests are legitimate. `no_documents` became `documents_missing` as BR3.2 prescribes. The one-active-job test now expects the first job returned, as BR3.2 says ("return that job"). The re-run test sets `documents-ready` first, as BR3.2 requires; its overwrite assertions (corrected value kept, unresolved value refreshed) are unchanged. No threshold or floor was lowered. The whole-token rule on PO references is correct (`PO-10` is rejected in "PO-100", `PO-100` is accepted) and is covered by `test_r02_reference_must_be_a_whole_token_too`.

### Summary

All five prior findings are fixed with tests, the changed tests follow BR3.2, and the test, coverage-floor and frontend runs pass. Only minor residual items remain: a looser quantity match inside the quote, the preview not showing attachments, and the reason codes still to be added to the contract.

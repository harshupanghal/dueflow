## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07T15:55:49Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | backend/app/extraction/service.py > start_extraction | Starting extraction does not check that the case is in `documents-ready`. It also accepts a case that has only a PO or only an invoice (`if not docs`), and it raises `extraction_running` instead of returning the job that is already running. The functional rule BR3.2 requires all three: state documents-ready, both documents present (refusal reason `documents_missing`), and the existing job returned. As built, extraction can be started on a case that is already in checks-complete or approved. That sends document text to the AI provider again and can add values to a case that has already been approved. Tests only cover `no_documents` and `extraction_running`. | Check the case state and the presence of both PO and invoice before enqueuing. Return the active job when one exists. Use the BR3.2 reason names. Add tests for a case in a later state, for a missing PO, and for a missing invoice. | New |
| R-02 | Major | backend/app/extraction/service.py > _validate (traceable check) | Traceability is a substring test. `_norm(raw_value) in quote.replace(",", "")` accepts a value whenever its digits appear anywhere in the quote. For example raw value `10` is accepted with the quote "Quantity 100" or with a quote that only holds a PO number or a date. A wrong quantity can therefore be stored as `proposed` with a real quote that does not state it. This weakens the requirement that every AI-extracted claim is traceable to its evidence. A human still has to confirm each value, so the failure is not silent. | Match the raw value as a whole token inside the quote (number boundaries, no adjacent digit or decimal point). Otherwise store the value as unresolved. Add tests for `10` against `100`, `1` against `11`, and `5` against `2025`. | New |
| R-03 | Minor | backend/app/extraction/service.py > _validate and _store_results | BR3.4 says a required catalogue field the provider omits must be stored as `unresolved`. Only keys the provider returns or lists as unresolved are stored. For example a missing `po.poReference` or an omitted line leaves no row and no signal for the reviewer. | Add the missing required keys as unresolved after validation, or record in the design why omission is acceptable. | New |
| R-04 | Minor | backend/app/approval/drafts.py > approve_and_send; backend/app/delivery/send_once.py > MessageSnapshot | The send snapshot is built with `attachments=[]`, while the approval claim hashes the draft's `attachment_document_ids`. U1 drafts never carry attachments, so nothing breaks now. If a later Unit adds attachments, the claim hash and the send hash will differ. The send would then be refused as `content_changed`, or the approved attachments would not be sent. | Build the snapshot attachments from the draft's `attachment_document_ids` and their content hashes, or add a guard that fails when a draft has attachments. | New |
| R-05 | Minor | backend/app/extraction/service.py > _upsert_confirmed | The lookup of the existing ConfirmedValue filters on case_id and field_key but not on workspace_id. The case id comes from the job, so there is no leak today. Every other tenant read goes through `scoped()`. | Use `scoped()` or add the workspace_id filter. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| `cd backend && .venv/bin/python -m pytest tests/u1/smoke -q --no-cov` | First run: 1 passed, 1 error (test database not reachable on port 5433). After `docker compose -f infra/docker-compose.test.yml up -d --wait`: 2 passed. | The error was only the missing test database. Docker is available and the database started healthy. |
| `cd backend && .venv/bin/python -m pytest tests/u1 -q --cov=app --cov-branch --cov-report=term-missing:skip-covered --cov-fail-under=0 -m "not volume"` | 473 passed, 1 deselected; TOTAL 98% (2890 statements, 28 missed; 476 branches, 23 partial). | Matches code-summary (98.43%). The 80% floor is met. |
| `cd backend && bash ../scripts/coverage_floor.sh` | All 6 floor modules at 100% line and branch (`approve.py`, `binding.py`, `transitions.py`, `send_once.py`, `po_invoice_quantity.py`, `quantity.py`); TOTAL 100%. | The money, date and approval floor is met. The module list was not reduced. Only a few `pragma: no cover` lines exist, and none are in the floor modules. |
| `cd frontend && npx vitest run src` | 5 files, 43 tests passed. React warnings appear in the log. | Matches the summary. |
| `backend/.venv/bin/python scripts/secret_scan.py` | rc 0 (the system `python3` lacks detect_secrets and fails; the venv run passes). | No secret found. `.env` files hold only `.env.example`. |
| traceability.json file check | Every path the script flagged exists. | No broken targets found. |

### Summary

The money, approval, send-once and tenant paths read as sound. Approval is a compare-and-set claim with idempotent replay. The send is written as pending before the provider call and an unknown outcome is never retried. The six floor modules are at 100%, and all four recorded commands pass. Two Majors remain, within the READY limit of two: extraction start ignores the case state and the both-documents rule (BR3.2), and the evidence check accepts any quote that contains the digits of the value. Both should be fixed before the later Units build on this code.

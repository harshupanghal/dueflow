# Project status and changes since the AI-DLC documents

Last updated 2026-12-19. AI-DLC is paused. The approved documents under `aidlc/` were **not** edited;
where they differ from this file, this file and the code describe what exists.

## What works

Sign up, email verification, sign in, password reset; invite, roles and removal; buyers and contacts;
cases with search and filters; upload of PDF, image or CSV; AI extraction (Gemini or Anthropic) with
sources, or typed entry; value confirmation; line matching; deterministic checks and cited exceptions;
drafted message, Owner approval and a single send (SMTP or a local file mailbox); buyer replies and
buyer-email claims; accept, close, reopen, delete and 90-day retention; case history; audit log.

## Payment Intelligence (new module, 2026-12-21)

The first module beyond invoice-exception resolution, per the audit's roadmap
(`docs/audits/2026-12-19-vision-alignment-audit.md` §8 priority 6): `POST /v1/payments/statements`
parses an uploaded bank-statement CSV, and deterministically reconciles each transaction against
the workspace's cases (reference match on the invoice number in the statement's narration, else an
exact-amount-and-date fallback within 45 days — no AI, no tolerance). Results are `matched`,
`amount-mismatch`, `unmatched` or `ambiguous` (never auto-picked when more than one case
qualifies). New tables (`payment_statement`, `bank_transaction`, `payment_match`, migration
`0010`) are workspace-scoped, not case-scoped — a statement reconciles against many cases at once
and is not itself a case action, so it does not extend `Document`/`CaseException`, which are both
tied to exactly one case. A minimal `/payments` page lists uploaded statements with their
reconciliation counts. Built directly (no AI-DLC, no Factory), with the user's explicit approval
of scope and endpoints; `aidlc/.../contract-design/contract-summary.md` was extended with the new
paths/schemas (same precedent as the buyer-replies addition) rather than left to drift from the
served API.

Not yet built: a UI to resolve an `ambiguous` or `amount-mismatch` outcome, re-matching when a
case's invoice is edited after a statement was reconciled (no staleness tracking), multi-currency,
partial-payment ledgers, and any bank/API connector (CSV upload only).

## Not built or not proven

| Gap | Note |
|---|---|
| Evaluation of the synthetic packs (FR14.3, NFR4) | Harness built (`backend/evals/`, 2026-12-19); not yet run for real. No accuracy figures exist: it needs a real `AI_API_KEY` and the packs are still `review-pending` (no sign-off) |
| Google sign-in (FR1.2) | Waits for a client ID and a dependency approval |
| Message attachments (FR10.3) | Drafts carry none; the SMTP sender refuses if any appear. Backlog F4 |
| Scanned and Hindi documents | OCR is built; barely tried on real scans |
| Deployment | Image and Render blueprint built (`Dockerfile`, `render.yaml`, 2026-12-21; see `docs/deploy.md`), but never actually deployed — no live URL, database or domain exist yet. Still no backups or monitoring once it is |
| Independent code and security review | Not run on the quick-build work |

## Changes against the approved documents

- **Gemini** added as a second AI provider (approved 2026-12-10).
- **OCR** with local Tesseract; **AI proposes, user confirms** for buyer-email claims (2026-12-10).
- **API additions:** `GET /v1/cases/{id}/replies`, invitation acceptance with token and password only,
  password reset, line matches, buyer email, audit log. `docs/contracts/openapi.json` is generated
  from the code and is current; `contract-summary.md` under `aidlc/` is not.
- **Invitations** expire after 7 days; removed users are kept with status `removed`.
- **Colour:** cobalt accent and navy navigation replace the teal "Ledger" accent (2026-12-10).
- **Layout:** the frontend uses `pages/`, `features/` and `components/`; there is no `layouts/`.
- **Email (2026-12-11):** real sending over SMTP when `SMTP_HOST` is set, limited by `EMAIL_ALLOWLIST`;
  system emails have an HTML version. Approved buyer messages stay plain text.
- **Email provider and diagnostics (2026-12-21):** production SMTP moved from a personal Gmail
  account to Resend (`docs/deploy.md` "Email") after Gmail silently dropped verification/reset
  mail with no error the app could see. A new `SMTP_FROM` setting lets the SMTP login (Resend's
  fixed `resend` username) differ from the sending address (`backend/app/delivery/smtp_mail.py`);
  `SMTP_FROM` is unset, defaulting to `SMTP_USER`, for an unchanged Gmail setup. Added structured
  log lines — `mail_provider_selected` at startup (`smtp` or `file`) and `verification_mail_sent`/
  `reset_mail_sent`/`invite_mail_sent` on every successful send (no address or content, same
  allow-listed log fields as everything else) — so a silent delivery failure is now distinguishable
  from a misconfigured provider.
- **Demo database (2026-12-11):** separate and persistent, port 5434.
- **Buyer replies** appear in case history but not in the audit log (the audit action list is unchanged).
- **Exceptions (2026-12-19, migration `0009`):** `CaseException` now carries `category`, `severity`
  and `uncertainty`, set once at creation from the rule and its result (`exceptions/wording.classify`,
  same deterministic, no-AI pattern as the existing wording); `likelyOwner` is a real value (e.g.
  "Buyer's AP / procurement team", "Buyer's receiving / warehouse team", or the supplier's own
  accounts team for an invoice-arithmetic error) instead of the former hardcoded placeholder
  `"to be determined"`. A `status` (`open`→`addressed`) and `resolutionOutcome` (`follow-up-sent`)
  are set automatically once an approved message citing the exception is actually sent
  (`exceptions.service.mark_addressed`, called from `approval/send_flow.py`); there is still no
  workflow to resolve an exception beyond that one automatic step. The `GET /v1/cases/{id}/exceptions`
  response gains these fields; no contract regeneration was needed (`additionalProperties: true`).
  This was the audit's (`docs/audits/2026-12-19-vision-alignment-audit.md`) recommended smallest
  next step toward the broader MSME-intelligence-layer vision; the canonical event-timeline/provenance
  unification and the NFR4 evaluation harness remain open (see that audit, §8 and §10).
- **Evaluation harness (2026-12-19, U15, FR14.3/NFR4):** `backend/evals/` runs the golden fixture
  packs through the real app (upload, extraction, confirmation, line matching, checks, exceptions)
  and reports critical-field accuracy, exception precision/recall, evidence coverage, abstention
  behaviour, and AI cost/time per case, with Hindi packs reported apart from the rest. It is a tool,
  not a CI gate: `python -m evals.cli` needs a real `AI_API_KEY` (never used in `verify.sh` or the
  test suite) and is not run automatically. `backend/tests/evals/` tests the harness itself with a
  recorded provider, proving the wiring, not real accuracy. No run against the real packs has
  happened yet (they are still `review-pending`), so NFR4's five gates remain unmeasured.
- **Deployment (2026-12-21):** a production `Dockerfile` and Render `render.yaml` exist
  (`docs/deploy.md`), serving the built frontend and the API from one origin
  (`app/main.py` mounts `frontend/dist`) with the worker alongside in the same container. Not yet
  deployed anywhere; no live database, domain or secrets exist.

## Running the demo

1. `bash scripts/demo.sh`, then open http://localhost:5173. Ctrl-C stops it; data is kept.
2. Settings come from `backend/.env`: AI key and model, SMTP, allowlist.
3. Use the sample pack `data/fixtures/packs/pk02-quantity-mismatch-en/` (`po.pdf`, `invoice.pdf`,
   `delivery-challan.pdf`, `grn.pdf`), each in its matching slot.
4. The Gemini free tier allows 20 requests a day.
5. Email links point to `localhost`, so they open only on this computer.

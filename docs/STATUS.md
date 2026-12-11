# Project status and changes since the AI-DLC documents

Last updated 2026-12-11. AI-DLC is paused. The approved documents under `aidlc/` were **not** edited;
where they differ from this file, this file and the code describe what exists.

## What works

Sign up, email verification, sign in, password reset; invite, roles and removal; buyers and contacts;
cases with search and filters; upload of PDF, image or CSV; AI extraction (Gemini or Anthropic) with
sources, or typed entry; value confirmation; line matching; deterministic checks and cited exceptions;
drafted message, Owner approval and a single send (SMTP or a local file mailbox); buyer replies and
buyer-email claims; accept, close, reopen, delete and 90-day retention; case history; audit log.

## Not built or not proven

| Gap | Note |
|---|---|
| Evaluation of the synthetic packs (FR14.3, NFR4) | Not built; no accuracy figures exist. Backlog F1 |
| Google sign-in (FR1.2) | Waits for a client ID and a dependency approval |
| Message attachments (FR10.3) | Drafts carry none; the SMTP sender refuses if any appear. Backlog F4 |
| Scanned and Hindi documents | OCR is built; barely tried on real scans |
| Deployment | Local only; no HTTPS, backups or monitoring |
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
- **Demo database (2026-12-11):** separate and persistent, port 5434.
- **Buyer replies** appear in case history but not in the audit log (the audit action list is unchanged).

## Running the demo

1. `bash scripts/demo.sh`, then open http://localhost:5173. Ctrl-C stops it; data is kept.
2. Settings come from `backend/.env`: AI key and model, SMTP, allowlist.
3. Use the sample pack `data/fixtures/packs/pk02-quantity-mismatch-en/` (`po.pdf`, `invoice.pdf`,
   `delivery-challan.pdf`, `grn.pdf`), each in its matching slot.
4. The Gemini free tier allows 20 requests a day.
5. Email links point to `localhost`, so they open only on this computer.

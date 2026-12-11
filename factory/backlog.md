# Backlog

`/factory next` builds the first unchecked item and checks it off with its job id.

<!-- One task per line, in this form:
- [ ] <feature text> | target=aidlc/<unit> | unit=<unit> | task=<task-id> | req=<id,id>
A line without all four fields is not run. The target is never main. -->

Re-synced 2026-12-11 after the quick build (see `docs/STATUS.md`). All open tasks use one unit
branch, `aidlc/mvp-followups`, so each task builds on the ones before it.

## Done outside the Factory

- U12 T1 (job 001) was merged by hand.
- U12 T2 to T8 (shell, account pages, cases, case page, timeline, settings, audit log) are covered by
  the screens built directly in `frontend/src/pages` and `frontend/src/features`. Their old task cards
  described a different file layout and were removed so they are not rebuilt (see Git history).

## Queue

- [ ] **F1: Evaluation harness.** A command under `backend/evals/` that runs the synthetic packs in `data/fixtures/packs` through extraction and the checks and compares the results with each `ground-truth.yaml`. Report critical-field accuracy, exception precision and recall, evidence coverage, abstention, and cost and time per case, with Hindi reported separately. Owned files: `backend/evals/**`, `backend/tests/evals/**`. Acceptance: a recorded-response mode runs with no AI key and no network and is covered by tests; live mode runs only when asked for by a flag; ground truth is read, never written or generated; packs marked `review-pending` are listed as not yet usable in the totals; no document text is logged. | target=aidlc/mvp-followups | unit=mvp-followups | task=F1 | req=FR14.3,FR14.4,NFR4
- [ ] **F2: Correct a document's type.** A person can change the type assigned to an uploaded document (for example a file put in the wrong slot) while the case still allows uploads. The original file is never modified. Owned files: `backend/app/documents/{router,service}.py`, `frontend/src/features/case/DocumentSlot.tsx`, `DocumentsPanel.tsx`, their tests, and the regenerated contract files. Acceptance: the change is refused if the target type is already filled or the case does not allow uploads; extracted values from that document are discarded and checks become stale; the action is audited; another workspace gets not-found. Needs a new API route: record it in `docs/STATUS.md`. | target=aidlc/mvp-followups | unit=mvp-followups | task=F2 | req=FR4.6,FR12.1,NFR1
- [ ] **F3: Owner-only screens and not-found page.** An Accounts executive sees no Team or Audit entries and gets a plain "Owner only" page at those addresses without any API call; unknown addresses show a not-found page with a link to Cases. The backend stays the authority. Owned files: `frontend/src/App.tsx`, `src/routes/**`, `src/components/AppShell.tsx`, two new pages, their tests. | target=aidlc/mvp-followups | unit=mvp-followups | task=F3 | req=FR2.3,FR15.1
- [ ] **F4: Attachments on an approved message.** The person preparing a draft can attach documents of the case; the Owner sees them before approving; the sender attaches exactly the approved bytes and refuses if a hash differs. Owned files: `backend/app/approval/**`, `backend/app/delivery/**`, `frontend/src/features/case/ApprovalPanel.tsx`, `ApproveDialog.tsx`, their tests. Acceptance: changing attachments voids an approval; no attachment is ever silently dropped; `send_once.py` and `approve.py` stay at 100% coverage. | target=aidlc/mvp-followups | unit=mvp-followups | task=F4 | req=FR10.3,FR10.4,FR10.5,NFR10
- [ ] **F5: Security headers and bundle size gate.** Referrer-Policy, nosniff and a content security policy for the preview build, a first-load size check, and both added to `scripts/verify.sh` without changing its existing stages. Owned files: `frontend/vite.config.ts`, `frontend/scripts/**`, `scripts/verify.sh`. | target=aidlc/mvp-followups | unit=mvp-followups | task=F5 | req=NFR2,NFR5
- [ ] **F6: Keyboard and accessibility pass.** Keyboard-only tests for sign in, create case, upload, value review and approval, and `docs/quality/web-app-core-checklist.md`. Fix only what the tests find. Owned files: frontend test files, that checklist, and the components the tests show to be broken. | target=aidlc/mvp-followups | unit=mvp-followups | task=F6 | req=NFR11

## Waiting on a person (not run by `/factory next`)

- Google sign-in (FR1.2): needs an OAuth client ID and approval of the `google-auth` dependency.
- Hosting and deployment: needs a target environment and an explicit request.
- Fixture sign-off: all 10 packs are `review-pending` until a named person reviews them (affects F1 totals).

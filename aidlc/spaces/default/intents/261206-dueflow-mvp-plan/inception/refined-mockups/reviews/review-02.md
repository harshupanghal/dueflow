## Review

**Verdict:** READY
**Reviewer:** aidlc-product-lead-agent
**Date:** 2026-12-06T16:24:13Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/mockups.md > Screen map, S4-S9 (and interaction-spec.md > Confirmation and destructive actions) | FR11.2 and FR2.3 make "mark case accepted" and "close case" Owner-approved transitions, and FR13.1 starts the 90-day deletion clock at close. No screen, button, dialog or state shows how a case is accepted or closed, how a close is reopened (FR13.4), or that a closed case will be auto-deleted on a date. Delete case appears only as a dialog in the spec, not on any screen. Engineering would have to invent the sensitive-transition UI. | Add the Owner actions Accept, Close, Reopen and Delete to the Case page (S4 header or S9), with their confirmation dialogs, the visible "will be deleted on <date>" notice on closed cases, and the Accounts-executive view of these actions (hidden or disabled with reason). | Resolved (reviewer) |
| R-02 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/interaction-spec.md > F3 step 2 and mockups.md > S8 | Approvals "warnings block or flag Approve" but the spec never says which warning blocks and which only informs. "AI processing off" is listed as an approval warning, yet FR5.2 says AI-off work goes through the same approvals, so this warning has no requirement origin. The "Approve is disabled when a warning blocks it" rule leaves a developer guessing. | Table each warning (stale checks, unconfirmed cited values, contact added or changed, AI off) as Blocks or Informs with its source requirement (FR7.2, FR10.5, FR3.3, FR5.2). Remove the AI-off warning or tag it as an assumption and ask the human to confirm it. | Resolved (reviewer) |
| R-03 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/mockups.md > S5 and interaction-spec.md > F1 | FR8.5 requires a user to confirm AI-suggested line matches (differing descriptions or units) before quantity or price checks use them. No screen or flow covers line matching, though it gates FR8.1 and FR8.2. | Add a line-matching review step (PO line vs invoice line vs delivery line, suggested or manual when AI is off, Confirm or Change) and say Run checks is blocked until it is done. | Resolved (reviewer) |
| R-04 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/mockups.md > S6 | FR9.3 requires "cannot determine" with the missing items when evidence is incomplete, and FR9.2 hides any statement without a source. S6 shows only PASS, FAIL, REVIEW and an "Unknown" line. There is no cannot-determine result state, and the Checks tab does not state what happens to an unsourced statement. | Add a "Cannot determine" row and exception state listing missing items, and state the rule that an uncited explanation is not rendered. | Resolved (reviewer) |
| R-05 | Major | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/interaction-spec.md > F2 step 2 and mockups.md > S7 | The Draft screen lets the drafter pick the recipient, but FR3.2 says the Owner selects the one saved contact, and FR3.3 says the Owner confirms the address at approval. S8 shows a read-only "To" with only a "New contact" tag. Who chooses the recipient, and whether the Owner can change or confirm it, is unresolved and affects the voiding rule in FR10.5. | Decide and show one model: either the drafter proposes and the Owner confirms or changes the recipient in S8, or the Owner alone selects. Mark the choice for the human and align F2, F3, S7 and S8. | Resolved (reviewer) |
| R-06 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/mockups.md > Global states ("session expired ... keeps draft text locally") | Keeping draft text in the browser is not in any requirement and may conflict with NFR3 (document contents kept out of unmanaged places). It is tagged neither as an assumption nor as an open question. | Tag it as an assumption with a reason, or drop it and use "unsaved changes lost" wording. | Resolved (reviewer) |
| R-07 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/mockups.md > S5 ("Confirm selected") | Bulk confirm of money-affecting values weakens the per-value human confirmation intent of FR7.2 and FR15.3, and low-confidence or unresolved rows are not excluded. | Say whether bulk confirm is allowed, and if so exclude Unresolved and low-confidence rows, or remove it. | Resolved (reviewer) |
| R-08 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/interaction-spec.md > F1 step 5 | FR7.2 says a blocked check "lists the unconfirmed fields". The spec only disables Run checks, which gives the user no list. | Add the blocked-state message that lists the unconfirmed or unresolved fields with links to them. | Resolved (reviewer) |
| R-09 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/accessibility-checklist.md > A11, A12 | A11 (44 px touch targets) is a stricter target than WCAG 2.1 AA, so it is a new requirement without origin. A12 lets the user "extend" the session, which collides with the 12-hour absolute limit in NFR2. | Label A11 as a design goal, not an AA gate, and word A12 to extend only within the absolute limit. | Resolved (reviewer) |
| R-10 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/mockups.md > S1, S10, S11 and interaction-spec.md > Responsive rules | Q1 answer B says every screen is fully responsive, but only the Cases, Review values and Approvals screens have phone behavior. Drafts, Checks, Settings, Audit log and sign-in are not described at phone or tablet width. Sign-in also lacks a rate-limit state (FR1.3), and S10 omits an invite-expiry and pending-invite state. | Add one line of phone and tablet behavior for each remaining screen, plus the rate-limit state and pending-invite state. | Resolved (reviewer) |
| R-11 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/mockups.md > S4a Case actions | The Accounts executive can "Request acceptance", and "Reopen case" is Owner only. FR2.3 does not list either: it names only approve send, accept, close, delete, manage users and AI toggle as Owner-only, and it has no request-acceptance capability. | Either add the request-acceptance and reopen permissions to the Assumptions section with their origin, or remove "Request acceptance" from the executive's menu. Raise it for Domain Design. | New |
| R-12 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/mockups.md > S1 Sign in and sign up | "Google and email accounts with the same address are linked after verification" is marked `[open: see Assumptions]`. The Assumptions section carries account linking forward, but the behaviour is not stated for Domain Design. | State the intended behaviour in one line so Domain Design does not have to guess. Examples are auto-link after verification, or refuse and tell the user. | New |
| R-13 | Minor | aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/refined-mockups/mockups.md > S5 Review values | The bulk-confirm threshold is deferred to "Domain Design/ADR", so QA cannot test it yet. This is a known deferral and does not block READY. | Give the threshold a requirement ID or a placeholder number when it is decided, and make sure Domain Design picks it up. | New |

> R-01 Reviewer note: S4a and F6 now cover Accept, Close, Reopen and Delete with confirmation dialogs, the 90-day deletion date banner and the typed case number.

> R-02 Reviewer note: S8 has a Blocks/Informs warning table with an origin per row. AI-off is stated as not a warning (FR5.2).

> R-03 Reviewer note: S5a line matching (FR8.5) is added. It has a manual path when AI is off and a rule that Run checks needs every PO line matched, changed or marked "no match".

> R-04 Reviewer note: S6 and the states table add a "Cannot determine" result with the missing items. An uncited explanation shows "Explanation unavailable: no cited evidence" (FR9.2, FR9.3).

> R-05 Reviewer note: The drafter proposes one saved contact and the Owner makes the final selection (S7, S8, F2, F3). It is tagged [assumption] for the human to confirm at the gate, and it matches FR3.2 and FR3.3.

> R-06 Reviewer note: Global states say unsaved edits are lost on session expiry, a warning shows beforehand, and no draft or document text stays in the browser after sign-out.

> R-07 Reviewer note: Bulk confirm is limited to Unconfirmed rows above the threshold, still recorded per value, and tagged [assumption].

> R-08 Reviewer note: The blocked Run checks message lists each unconfirmed field with a link to its row (S5, F1).

> R-09 Reviewer note: A11 is now labelled a design goal, not an AA gate. A12 ties the session extension to the absolute session limit (NFR2).

> R-10 Reviewer note: The phone and tablet table covers S1 to S11. The rate-limited state (S1) and the pending and expired invite states (S10) are added.

### Summary

All ten prior findings are fixed: every requirement the review checked has a screen or state, and the Blocks/Informs, "cannot determine" and line-matching gaps are closed. Only small traceability notes remain. The recipient model and bulk confirm are tagged [assumption] for you to confirm at the gate.

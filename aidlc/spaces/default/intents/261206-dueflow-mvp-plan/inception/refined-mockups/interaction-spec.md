# DueFlow MVP: Interaction Specification

## Principles

1. The UI shows state and evidence; it never decides. Checks, state changes and permissions come from the backend (project rule: no business rules in UI components).
2. Nothing money-affecting looks confirmed until a person confirmed it. Unconfirmed, Confirmed, Corrected and Unresolved are always visible chips with text, not color alone.
3. Anything that sends, closes, accepts or deletes needs an explicit, separate step by the Owner.

## Key flows

### F1 Create and fill a case
1. New case (buyer, PO) -> Documents tab.
2. Upload files, set each document type -> optional paste of buyer email.
3. If AI processing is on: Extract runs per file; each file shows progress and then "Ready" or "Needs attention". If off: Review values opens empty rows for manual entry.
4. Review values -> select a value, see its source highlighted -> Confirm or Edit (edit asks for nothing but the new value; original is kept in the record).
5. Match lines (S5a): every PO line is matched, changed or marked "no match".
6. Run checks. When any money-affecting value is Unconfirmed or Unresolved, or a line is unmatched, the button stays available but returns a message listing each such field or line with a link to it (FR7.2); nothing runs.

### F2 Exceptions to draft
1. Checks tab lists results and exceptions with evidence links.
2. Create draft (disabled while checks are stale) -> Draft tab: the drafter proposes one saved buyer contact, edits the text, requests Owner approval. The Owner makes the final selection at approval (F3). [assumption]
3. Any later edit of the draft, the contact, or a cited value voids the request and shows "Approval request withdrawn: content changed".

### F3 Owner approval
1. Approvals list (badge count) -> preview of the exact message.
2. The Owner confirms or changes the single recipient from saved contacts. Warnings: stale checks and unconfirmed cited values block Approve; a contact added or changed since the last send informs and requires the Owner to tick "I checked this address". AI processing off is not a warning (FR5.2).
3. Approve and send -> confirm dialog stating the single recipient address -> result state on the case: Sent, Failed (reason), Outcome unknown (no automatic retry; new approval needed).

### F4 Buyer reply
Timeline -> Add buyer reply -> paste or upload -> (AI on) proposed classification with Accept or Change -> user confirms -> timeline updated; checks marked stale if the reply changes values.

### F6 Accept, close, reopen, delete (Owner)
Case Actions menu (mockups S4a). Mark accepted, Close and Delete each open a confirmation dialog naming the case and the effect; Close shows the automatic deletion date (90 days later); Delete needs the case number typed and states a deletion record is kept. Reopen removes the closed banner. The Accounts executive sees these items disabled with "Owner only". Every action is audited.

### F5 Account and workspace
Sign up -> verify email -> workspace created, user becomes Owner. Owner invites by email -> invitee follows link, signs in with email or Google, joins as the assigned role. Removing or demoting the last Owner is refused with a message.

## States per screen

| Screen | Loading | Empty | Error | Success | Partial / special |
|---|---|---|---|---|---|
| Cases | skeleton rows | first-use prompt | retry banner | list | filter returns none: "No matches" |
| Documents | per-file progress | drop zone | per-file reason | file chip | some files refused, others kept |
| Review values | skeleton panes | "No extracted values yet" or manual rows (AI off) | source not renderable: shows text-only fallback | values with chips | low confidence or unresolved rows highlighted |
| Checks | spinner on Run | "Run checks" prompt | rule engine error: message and retry | pass/fail/review rows | stale banner; "Cannot determine" rows list missing items; uncited explanation shows "Explanation unavailable: no cited evidence" |
| Drafts | skeleton | "No drafts" | save failed, keeps text | saved | approval withdrawn banner |
| Approvals | skeleton | "Nothing waiting" | retry | n/a | warnings |
| Settings > AI processing | n/a | off by default | save failed | on with consent record | turning off stops running extractions |

## Confirmation and destructive actions

- Delete case (Owner): dialog names the case and states files are removed and a deletion record is kept; requires typing the case number.
- Remove user (Owner): dialog; refused if last Owner.
- Turn AI processing on: consent notice with checkbox; recorded with user and notice version.

## Keyboard

All actions reachable by Tab, Enter, Space and Esc; two-pane review supports arrow keys to move between values and a shortcut to move focus between panes (visible hint). Focus order follows reading order; dialogs trap focus and restore it on close.

## Responsive rules

Desktop 1024+: two panes side by side. Tablet 600-1023: panes side by side narrower, document pane collapsible. Phone under 600: single column; selecting a value expands the source beneath it; tables become cards; tabs scroll horizontally; the Approvals preview is a full screen with Approve and Reject fixed at the bottom.

## Sources

- `mockups.md`, `requirements.md` (FR4-FR13, NFR10, NFR11), [Q1]-[Q4].

## Assumptions & Open Questions

- [assumption] Typing the case number to confirm deletion is acceptable friction.
- [assumption] Offline: read-only banner, no queued actions.
- Open: concurrent edit behavior of the same value (lock or last write wins) is decided in Domain Design.

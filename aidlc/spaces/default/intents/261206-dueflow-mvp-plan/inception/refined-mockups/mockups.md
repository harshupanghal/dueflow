# DueFlow MVP: Mockups

Fully responsive (desktop, tablet, phone) [Q1]. Wireframes are text layouts at screen level; widths: desktop 1024+, tablet 600-1023, phone under 600. Requirements referenced by ID.

## Screen map

```
Sign in / Sign up -> Verify email -> Workspace home (Cases)
Cases -> Case page (tabs: Documents | Review values | Checks & exceptions | Drafts | Timeline)
Owner only: Approvals | Settings (users, buyers & contacts, AI processing) | Audit log
```

Text fallback: sign in, verify, then Cases list; the Case page has five tabs; Owners also see Approvals, Settings and Audit log.

## S1 Sign in and sign up (FR1.1-FR1.3)

```
+------------------------------------+
| DueFlow                            |
| [ Continue with Google ]           |
| ---------- or ----------           |
| Email    [______________]          |
| Password [______________] [show]   |
| [ Sign in ]   Forgot password?     |
| New here? Create a workspace       |
+------------------------------------+
```
States: error (wrong credentials, same message for unknown email), rate-limited (too many attempts or sign-ups, says when to retry, FR1.3), locked (too many attempts, says when to retry), unverified (shows "Verify your email" with resend). Google and email accounts with the same address are linked after verification [open: see Assumptions].

## S2 Cases list (FR4.1, FR11.1)

```
+--------------------------------------------------------------+
| Cases    [Search]  [State v]  [Buyer v]        [ + New case ] |
| Case        Buyer      PO        State                 Updated |
| INV-2048    Acme       PO-77     Needs value review    2m ago  |
| INV-2051    Beta       PO-81     Awaiting Owner        1h ago  |
+--------------------------------------------------------------+
```
Empty state: "No cases yet. Create your first case." Phone: cards instead of table rows.

## S3 New case (FR4.1)

Fields: Buyer (pick or create), PO reference, Invoice number (optional). Buttons: Create, Cancel. Error: missing buyer.

## S4 Case page: Documents tab (FR4.2-FR4.6)

```
+--------------------------------------------------------------+
| INV-2048 | Acme | State: Needs value review                   |
| [Documents] Review values  Checks  Drafts  Timeline          |
| Drop files here or [Choose]  PDF PNG JPG CSV TXT, 10 MB, 10  |
| PO.pdf          type [PO v]          Uploaded   [Remove]     |
| Invoice.pdf     type [Invoice v]     Uploaded   [Remove]     |
| Challan.jpg     type [Delivery v]    Uploaded   [Remove]     |
| [ Paste buyer email text ]                                   |
+--------------------------------------------------------------+
```
Errors per file: too large, unsupported, empty, corrupted, password-protected, duplicate. Partial uploads keep the accepted files.

## S4a Case actions: accept, close, reopen, delete (FR2.3, FR11.2, FR13)

In the case header, an Actions menu shows only what the current state allows.

```
INV-2048 | Acme | State: Checks complete        [ Actions v ]
   Owner sees: Request acceptance... | Mark accepted... | Close case... | Reopen case... | Delete case...
   Accounts executive sees the same items disabled with the reason "Owner only", except Request acceptance.
Closed case banner: "Closed on 2 Dec. Files and data will be deleted automatically on 1 Mar. [Reopen case]"
```
- Mark accepted, Close and Delete open a confirmation dialog naming the case and the effect; Delete states that files and data are removed and a deletion record (who, when, reason) is kept, and requires typing the case number.
- Close dialog shows the automatic deletion date (90 days after closing).
- Reopen is Owner only; reopening removes the banner and restarts the clock at the next close (FR13.4).
- The state names are working labels; the real state set comes from Domain Design.

## S5 Case page: Review values tab, two panes (FR6.2, FR7, FR15.2)

```
+---------------------------+----------------------------------+
| Values (Invoice)          | Source: Invoice.pdf  p.1         |
| Invoice no  INV-2048  [ok]|  ......................          |
| Qty line 1  1,000 [!] 0.93|  Qty: [1,000] <- highlighted     |
| Unit price  480.00 [ ]    |  ......................          |
| Total       4,80,000 [ ]  |                                  |
| Due date    unresolved [?]|                                  |
| [Confirm selected]  [Edit]| [prev page] [next page]          |
+---------------------------+----------------------------------+
```
Each row: value, confidence, status chip (Unconfirmed, Confirmed, Corrected, Unresolved). Money-affecting rows show an "Unconfirmed" chip until confirmed. Phone: panes stack; tapping a value opens the source below it.

- **Bulk confirm:** "Confirm selected" is allowed only for rows that are Unconfirmed and above the confidence threshold set in Domain Design/ADR; Unresolved and low-confidence rows are never included and must be confirmed one at a time. Each confirmation is still recorded per value (FR7.3). [assumption: needs your confirmation]
- **Blocked checks:** when Run checks is requested with Unconfirmed or Unresolved money-affecting values, a message lists each field with a link to its row, for example "3 values need confirmation: Qty line 1, Unit price, Total" (FR7.2).

### S5a Line matching (FR8.5)

```
+--------------------------------------------------------------+
| Match lines            Suggested by AI (or empty when AI off)|
| PO line             Invoice line            Delivery line    |
| 10 Bolt M8 x 40 ... = Bolt M8x40 steel ...  = Challan item 1 |
|   [ Confirm match ] [ Change ] [ No match ]                  |
+--------------------------------------------------------------+
```
Every PO line must be matched, changed or marked "no match" before Run checks is enabled. With AI processing off, the user matches by hand from dropdowns. Confirmed matches are recorded with user and time.

## S6 Case page: Checks and exceptions tab (FR8, FR9)

```
+--------------------------------------------------------------+
| Checks   Rule set v1.2   [ Run checks ]   Stale: no          |
| PASS  PO reference matches                                   |
| FAIL  Quantity: PO 1,000 vs received 950   [View evidence]   |
| REVIEW Partial delivery detected - needs human review        |
| CANNOT DETERMINE  Delivery date: no source document          |
|   Missing: delivery challan date. Add a document or confirm. |
| Buyer receipt status: NOT VERIFIED (source: buyer email 4 Dec)|
| Exception E1: Quantity mismatch                              |
|   Evidence: PO p1, Challan p1, Buyer email                   |
|   Unknown: buyer GRN number    Likely owner: Buyer receiving |
|   Next step: ask buyer to reconcile   [ Create draft ]       |
+--------------------------------------------------------------+
```
Stale banner when a confirmed value or a line match changed after checks ran: "Values changed since these checks. Run checks again." Create draft is disabled while stale, and existing exceptions and drafts are marked Stale.

"Cannot determine" is a result state beside PASS, FAIL and REVIEW; it lists the missing items. An explanation sentence with no source reference is never rendered (FR9.2); instead the exception shows "Explanation unavailable: no cited evidence" and the missing items.

## S7 Case page: Drafts tab (FR10.1, FR10.2)

```
+--------------------------------------------------------------+
| Draft 1  (cites E1)   Proposed recipient: [r@acme v]         |
| Subject [______________________________]                    |
| Body    [..............................]  [1] [2] citations   |
| Attachments: Challan.jpg                                     |
| [ Save ]  [ Request Owner approval ]                         |
+--------------------------------------------------------------+
```
The drafter proposes one saved buyer contact; the Owner confirms or changes it on the approval screen (S8) and is the one who selects the final recipient (FR3.2). [assumption: recipient model, confirm at approval] AI off: draft starts from a plain template filled from the check results, never from a model. Editing after approval is requested voids the request and says so.

## S8 Owner: Approvals list and preview (FR10.3, FR10.4, FR10.5)

```
Approvals (2)      Case      Type          Requested by   Age
                   INV-2048  Send email    Priya          5m
+--------------------------------------------------------------+
| Approve sending - INV-2048                                   |
| To: [ Acme receiving <r@acme.example> v ]  [New: added 1d]   |
| Subject / Body (exact text)   Attachments   Citations [1][2] |
| Warnings: none  | Checks are current                         |
| [ Reject with reason ]               [ Approve and send ]    |
+--------------------------------------------------------------+
```
The Owner picks the single recipient from saved contacts only. Warnings, each Blocks or Informs:

| Warning | Effect | Origin |
|---|---|---|
| Checks are stale | Blocks Approve | FR7, FR10.5 |
| Draft cites an unconfirmed value | Blocks Approve | FR7.2 |
| Contact added or changed since the last send | Informs; the Owner must tick "I checked this address" | FR3.3 (assumption) |
| Content changed after the request | Request withdrawn, Approve unavailable | FR10.5 |

AI processing off is not a warning; AI-off work uses the same approval (FR5.2). After send: Sent, Failed with reason, or Outcome unknown (no auto retry; a new approval is needed).

## S9 Case page: Timeline tab (FR11.1, FR10.7)

Chronological events (uploaded, confirmed, check run, approval, sent, reply added, state change) with actor and time. "Add buyer reply" opens a paste or upload box; with AI on, a proposed classification is shown with Accept or Change.

## S10 Owner: Settings (FR1.5, FR3, FR5)

Tabs: Users (invite, role, remove; pending invites show Pending or Expired with Resend; at least one Owner always remains), Buyers and contacts (add, edit; changes flagged on approvals), AI processing (off by default; turning on shows the consent notice with a checkbox, records who accepted and the notice version).

## S11 Owner: Audit log (FR12)

Filterable table: time, actor, action, case, outcome. Contains no document contents. Export is out of the MVP.

## Phone and tablet behavior of every screen

| Screen | Tablet (600-1023) | Phone (under 600) |
|---|---|---|
| S1 Sign in | centered card | full-width card, large fields |
| S2 Cases | table | cards with state and buyer |
| S3 New case | form | single column form |
| S4 Documents | list with drop zone | list; "Choose files" and camera upload button |
| S4a Actions | menu | bottom sheet menu |
| S5 Review values | side-by-side, source collapsible | values list; selecting expands the source beneath |
| S5a Line matching | three columns | each PO line as a card with its two matches below |
| S6 Checks | list | list; evidence opens full screen |
| S7 Drafts | form | form; subject and body stacked |
| S8 Approvals | list and preview | full-screen preview, Approve and Reject fixed at the bottom |
| S9 Timeline | list | list |
| S10 Settings | tabs | tabs scroll; each tab single column |
| S11 Audit log | table, horizontal scroll if needed | cards with time, actor, action |

## Global states

Loading (skeletons), empty (first-use prompts), error (plain message plus retry, no stack traces), offline (banner, actions disabled), session expired (sign in again; unsaved edits on the page are lost, with a warning shown shortly before expiry; no document or draft text is kept in the browser after sign-out).

## Sources

- `requirements.md` (FR1-FR15, NFR2, NFR11), `requirements-analysis-questions.md` and the review findings accepted at that gate (R-02, R-04, R-05, R-06, R-08 are reflected as states and warnings here).
- [Q1]-[Q4] in `refined-mockups-questions.md`.

## Assumptions & Open Questions

- [assumption] Account linking, password reset by emailed link and invite expiry are shown as screens or states but not yet specified as requirements; they are carried to Domain Design and contracts.
- [assumption] "Outcome unknown" for a send is shown to the Owner and needs a new approval; accepted review finding R-08.
- Open: exact tab and navigation labels are working names.
- Open: component library choice, decided with the stack in the ADRs.

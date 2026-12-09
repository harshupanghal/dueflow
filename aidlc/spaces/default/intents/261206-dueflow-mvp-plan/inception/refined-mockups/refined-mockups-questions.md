# Refined Mockups Questions

User stories and rough mockups are not in this plan; the screens are designed from the approved requirements (`requirements.md`). Only choices that change the design are asked.

## Q1. [Design] Which devices is the first design for?

- A. Desktop and laptop first; usable on a tablet; phone shows cases and approvals read-only
- B. Fully responsive for desktop, tablet and phone for every screen
- X. Other (please specify)

[Answer]: B

## Q2. [Design] How should the case review screen show an extracted value next to its source?

Requirements FR6.2 and FR15.2 require every value to show its source, confidence or "unresolved".

- A. Two panes: the list of extracted values on the left, the source document on the right; selecting a value highlights where it came from
- B. One column: each value has an expandable source snippet beneath it
- X. Other (please specify)

[Answer]: A

## Q3. [Design] What accessibility level applies?

Requirements NFR11 assumes WCAG 2.1 AA.

- A. WCAG 2.1 AA, all core flows usable by keyboard alone
- B. Same as A, plus screen-reader testing on core flows before the MVP is accepted
- X. Other (please specify)

[Answer]: A

## Q4. [Design] How does the Owner give an approval to send a message?

Requirements FR10.3 says the Owner sees subject, body, attachments, citations and the single recipient.

- A. A separate Approvals list for the Owner, opening a full preview with a stale-data warning and Approve or Reject
- B. Approve inline on the case page beneath the draft
- X. Other (please specify)

[Answer]: A

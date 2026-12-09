# Domain Design Questions

Inputs: `requirements.md` (FR1-FR15, NFR1-NFR13) and the accepted review findings from Requirements and Refined Mockups. The tech stack is not chosen in this stage (it belongs to NFR Requirements and Infrastructure Design); your stack preference stays recorded in `evidence.md` and is weighed there with the Neon trade-off.

## Q1. [Boundaries] How finely should the backend be split into building blocks?

- A. Ten focused components: Identity and Workspace, Case, Document Store, Extraction, Value Review, Validation Rules, Exception and Diagnosis, Draft and Approval, Email Delivery, Audit and Retention (recommended: one clear owner per rule and entity, easy to give to separate workers)
- B. Four coarse components: Accounts, Case Management, AI Pipeline, Messaging (fewer pieces, but workers would share files)
- X. Other (please specify)

[Answer]: A

## Q2. [States] Which case states and transitions do you want?

- A. New, Documents ready, Values review, Ready for checks, Checks complete, Awaiting approval, Sent, Accepted, Closed (recommended; reopening Closed goes back to Checks complete; deletion removes the case and leaves a record)
- B. A shorter set: Open, Awaiting approval, Sent, Closed
- X. Other (please specify)

[Answer]: A

## Q3. [Concurrency] What happens when two users edit the same value at once?

- A. The second save is refused with a message showing the newer value, and the user chooses (recommended; nothing is overwritten silently)
- B. Last save wins, and the earlier value is kept in the history
- X. Other (please specify)

[Answer]: A

## Q4. [Accounts] What if a Google account and an email account have the same address?

- A. Link them into one user once the email is verified (recommended; simple for users)
- B. Refuse the second method and tell the user to use the first one
- X. Other (please specify)

[Answer]: A

## Q5. [Permissions] Who may request acceptance and reopen a closed case?

- A. Accounts executive may request acceptance; only the Owner marks accepted, closes and reopens (recommended; matches the mockups)
- B. Only the Owner may do all of these
- X. Other (please specify)

[Answer]: A

## Q6. [Confirmation] What confidence level allows bulk confirm of money values?

- A. 0.90 or higher, never for unresolved values (recommended; configurable later)
- B. No bulk confirm; every money value is confirmed one at a time
- X. Other (please specify)

[Answer]: A

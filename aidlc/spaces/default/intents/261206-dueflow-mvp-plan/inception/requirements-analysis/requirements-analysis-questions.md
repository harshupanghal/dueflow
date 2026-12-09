# Requirements Analysis Questions

Scope, roles, inputs, approvals, quality gates and out-of-scope items are already settled in Scope Definition and are not asked again. These questions close the remaining gaps that change requirements.

## Q1. [Product] How do people sign in?

You said anyone can sign in and gets an isolated workspace. Open sign-up invites fake accounts and spam, so the way people prove who they are changes the security requirements.

- A. Email and password, with email verification before first use and rate limits on sign-up and login
- B. Sign in with a Google account only (no passwords stored by us)
- C. Both A and B
- X. Other (please specify)

[Answer]: C

## Q2. [Product] Who can be the single recipient of an approved email?

Emails are sent only after the Owner approves, to one person per message.

- A. Any address the user types on the case; the Owner sees and confirms the exact address at approval
- B. Only a buyer contact saved on the case or buyer record; the Owner picks from those
- X. Other (please specify)

[Answer]: B

## Q3. [Product] What upload limits apply?

Limits decide storage, processing time and abuse controls.

- A. Up to 10 MB per file and 10 files per case; a typical four-file case should finish extraction within 2 minutes
- B. Up to 25 MB per file and 20 files per case; extraction within 5 minutes
- X. Other (please specify)

[Answer]: A

## Q4. [Compliance] What happens to documents and data over time?

Invoices carry GSTIN, prices and bank details.

- A. A workspace Owner can delete a case and all its files at any time; files are otherwise kept until deleted; the audit log keeps who did what but not document contents
- B. Cases and files are deleted automatically after 90 days; the audit log keeps who did what but not document contents
- X. Other (please specify)

[Answer]: X. "90 days period if case closed, owner can also delete, but a record of it" (closed cases are deleted automatically 90 days after closing; the Owner can delete any case earlier; a deletion record is kept)

## Q5. [Compliance] May tenant documents be sent to a hosted AI provider?

AI extraction and drafting need a model. Hosted providers receive the document text.

- A. Yes, to a provider with no-training and no-retention terms, after the workspace Owner accepts a clear consent notice at sign-up
- B. Only if the workspace Owner turns AI processing on in settings; when off, the user types the field values by hand
- C. No tenant documents leave our own infrastructure; only synthetic and redacted test documents may go to a provider
- X. Other (please specify)

[Answer]: B

## Q6. [Product] Which document languages must be handled?

- A. English text only (including Indian business English); UI in English
- B. English plus Hindi (Devanagari) text in documents; UI in English
- X. Other (please specify)

[Answer]: B

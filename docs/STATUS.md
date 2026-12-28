# Project status and changes since the AI-DLC documents

Last updated 2026-12-28. AI-DLC is paused. The approved documents under `aidlc/` were **not** edited;
where they differ from this file, this file and the code describe what exists.

## What works

Sign up, email verification (with a new-link request), sign in, Google sign-in, password reset; invite, roles and removal; buyers and contacts;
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

A person can assign, reassign or clear the case on any credit from the statement page
(`PUT /v1/payments/transactions/{id}/match`, 2026-12-21).

**Payment status on the case (2026-12-22).** `GET /v1/cases/{id}/payments` and a Payments tab on
the case page close the loop from the bank back to the invoice: every credit linked to the case
(by reconciliation or by a person), the confirmed invoice total, the amount received and what is
still due. Status is `unpaid`, `part-paid`, `paid`, `overpaid` or `total-unknown` (no confirmed
total: shown as unknown, never guessed), computed by the pure money rule
`app/payments/case_status.py` (exact decimals, half-up, no tolerance; added to the 100% coverage
floor). Several part payments, across statements, add up. Read-only: it never links, unlinks or
changes a case state. The route was added to `contract-summary.md` like the other payment routes.

**Matching again (2026-12-27).** A stored match keeps the status it had when it was made. When cases or
invoices change later, the statement page says how many receipts would be matched differently now and
"Match again" (`POST /v1/payments/statements/{id}/recheck`, audited) applies it. A case a person chose
stays and only its amount is compared again; a match they cleared or a receipt they split is not
touched. Rule: `recheck` in `payments/reconcile.py`. Nothing changes until a person asks.

Not yet built: multi-currency, and a direct line to a bank. Receipts also come from Razorpay and Zoho Books
(see "Data from other programs").

**Receivables (2026-12-22).** `GET /v1/payments/receivables` and a Receivables panel at the top of
the Payments page: every case with its buyer, invoice, total, received, outstanding and payment
status, longest-owed first, with workspace totals (invoiced, received, outstanding, overpaid) and
the outstanding amount by days since the invoice date (0-30, 31-60, 61-90, over 90). A status
filter narrows the list, never the totals. Age is whole days since the confirmed invoice date,
"today" in India time (fixed +05:30), shown only while money is due; it is elapsed time, never a
due date (MSMED dates and interest stay out of scope). Money owed on a case with no confirmed
invoice date is counted but not aged, and said so. Pure rules in
`app/payments/receivables_rules.py` (written test-first, on the 100% coverage floor); three
queries whatever the number of cases; no paging yet (fine at pilot scale). It lives on the
Payments page, not the cases list, because `case` importing `payments` would close a package
cycle (payments -> documents -> case).

**Credit notes, TDS and buyer deductions (2026-12-25, migration `0013`).** Roadmap phase 1, "credit
notes/deductions". A person records on the Payments tab why the bank received less than the invoice
(`POST /v1/cases/{id}/adjustments`, `DELETE .../adjustments/{adjustmentId}`): type, amount, date,
optional reference and note. Outstanding is now invoice total minus received minus these, on the
case and in Receivables. An invoice cleared partly or wholly this way has the new status `settled`,
never `paid`. DueFlow computes no tax and proposes nothing; input is refused, never rounded.
Together they cannot pass a confirmed invoice total, the same entry twice is refused, and a removed
entry is kept with who removed it. Any member may do it in any case state (like linking a bank
credit); it never moves the case and sends nothing. Audited (`adjustment-recorded`,
`adjustment-removed`) and in the case history (timeline kind `adjustment`). Pure rules in
`app/payments/adjustment_rules.py`, on the 100% coverage floor. Not covered: a
statement line still reads `amount-mismatch` when a deduction explains the difference (the case shows
it as settled).

**One receipt split across invoices (2026-12-25, migration `0014`).** Roadmap phase 1, "partial
allocations". On the statement page a person splits a credit across 1 to 20 cases
(`PUT /v1/payments/transactions/{id}/allocations`); the match status is then `split`. The form starts
with the cases the bank reference named and shows what each still owes; amounts are typed, never
proposed. Parts may add up to less than the receipt (the rest is shown as not allocated), never more.
A receipt is either linked whole or split, never both, so nothing is counted twice; assigning one
case or clearing the match removes the split. The case's Payments tab shows its part and the whole
receipt. Table `payment_allocation`; pure rule `app/payments/allocation_rules.py` on the 100% floor.

**Fixed with these:** deleting a case that had a linked bank credit failed (500), and the 90-day
retention purge would have failed the same way: `payment_match` still pointed at the case. The credit
now stays on its statement and becomes unmatched (`app/payments/purge.py`).

## Procurement Intelligence (new module, 2026-12-25, migration `0015`)

Roadmap section E module 3 / phase 2, "quotation ingestion, side-by-side comparisons, quote-to-PO
checks". A `/procurement` page: a person names a purchase, adds one quotation per supplier (typed
terms plus a CSV of lines) and sees them item by item; then uploads their own purchase order as a
CSV and sees where it differs from the quotation. Seven routes under `/v1/procurement` and the tables
`vendor`, `purchase`, `quotation`, `purchase_order`, `procurement_line`. It is the buying side and has
no link to cases. No AI and no messages to suppliers.

- **It never recommends a supplier.** "Lowest" is a fact about a price, given only among quotations
  that have not expired and are for the same unit and quantity; a total is lowest only when, besides,
  every item is quoted by all and tax and freight are stated. What is not stated is shown as not
  stated, never counted as zero.
- **Order check:** exact, no tolerance (price, quantity, tax rate, unit, items on one side only,
  ordered after expiry). Findings are recomputed from the stored lines on every read and name the
  file rows.
- A CSV row that cannot be read exactly refuses the whole file and is named. Items are matched by
  item code only (letter case and spacing ignored), so the supplier's codes must be yours.
- Any member may add or remove; a removed quotation or order is kept with who and when.
- PDF and image quotations: added later the same day, see above.
- Shared code moved, behaviour unchanged: amount parsing to `rules/money.py`, dates to
  `rules/dates.py`, CSV reading to `documents/csv_table.py`.

**Vendor history and delivery variance (2026-12-25, migration `0016`).** On an order a person records
each delivery (date, challan or GRN number, quantity per item; part deliveries add up). The order is
complete on the day its last item reached the ordered quantity, and late when that is after the
expected date: order date plus the calendar days the supplier quoted. Without quoted days nothing is
called late. `/procurement/vendors/{id}` lists the supplier's orders with their delivery outcome and
how its quoted price for each item moved; the Procurement page counts orders by outcome. Facts and
counts only, no score or prediction. Tables `order_receipt`, `order_receipt_line`; pure rules
`app/procurement/delivery.py` and `price_history.py` on the 100% floor. A removed quotation leaves the
price history, so a revised quotation replaces the earlier price there.

## Order & Fulfilment Intelligence (new module, 2026-12-25, migration `0017`)

The fourth module of the product roadmap: "Which customer orders are at risk and why?" On `/orders` a
person adds a customer order (buyer, order number, dates and a CSV of items and quantities). DueFlow
follows it until the last item is recorded as delivered. New tables: `sales_order`,
`sales_order_line`, `order_milestone`, `order_dispatch`, `order_dispatch_line`, `material_list`,
`material_line`, `order_supply`. Package `app/fulfilment` may import `app/procurement`, never the
reverse. No AI, and nothing is sent to anyone.

- **Reasons, not a score.** An order needs attention only for facts true today, each with its days or
  quantity: past the promised date and not fully dispatched; dispatched but delivery not recorded
  after that date; a planned step overdue or planned after the promise; material short; a linked
  supplier order overdue or expected after the material is needed. The list shows the longest past
  its promise first. Nothing is predicted.
- **Unknown stays unknown.** Without a promised date an order is "No promised date", never late or
  fine. A dispatch counts as delivered only once a person records the date it arrived, with an
  optional proof number.
- **Material readiness** (stock is shared between orders since the next module). The latest imported
  list (needed, available, and the day it was counted) is added to what linked supplier orders
  received after that day and still owe. Quantities are only added when item code and unit are the
  same. Once a person records the material as ready on or after
  that day, the older list and the supplier orders raise no more reasons.
- **Someone is responsible.** Any member can take or clear an order; naming someone else needs
  `manage-users` (the Owner). A person removed from the workspace no longer counts.
- Invoice cases with the same buyer and order number are linked from the order. They are matched when
  the page is read; nothing is stored between the two.

Removed orders and dispatches are kept with who removed them, and every change is audited. The rules
are in `app/fulfilment/attention.py` and `materials.py`, on the 100% coverage floor. Not covered:
production planning, machine data, documents attached as proof (only their number), paging,
notifications, and creating an order from an invoice case or its PO.

## Inventory & Production Signals (new module, 2026-12-25, migration `0018`)

The fifth module of the product roadmap: "Could material or capacity constraints affect
commitments?" On `/stock` a person imports two exports: a stock count (item and quantity) and a list
of the hours still to work (order number, work centre, hours). DueFlow shows what is short and which
customer orders it touches, and the same reasons appear on those orders. New tables: `stock_list`,
`stock_row`, `work_list`, `work_row`, `work_centre`. Package `app/inventory` holds the imports and
`app/signals` the page; `fulfilment` may import `inventory`, never the reverse. No AI, no machine
connection, no planning.

- **Nothing is counted twice** (this closes a gap of the module before it). Counted stock and
  everything received after the count go to the order promised first; what a purchase order still owes
  is shared the same way among the orders linked to it. An order whose material is recorded as ready
  keeps its share. This is only how DueFlow counts; nothing is reserved.
- **Without a stock count** each order still uses the stock on its own material list. When two orders
  need the same item, both may mean the same stock, so the order says that it cannot tell.
- **Capacity.** For each promised date, all hours promised by then are compared with the hours the
  work centre has up to that date. When they do not fit, no sequence of the work could make them fit;
  when they do fit, that is not a promise that they will be done. Hours a day and days a week are
  typed by a person; until then nothing is called short.
- **Not checked** is a list of its own: orders without a material list, orders the work list does not
  name, and rows that fit no order or fit several (never guessed).
- Material counts as settled once it is recorded as ready *or* production as finished, on or after the
  day of the list.

Rules: `app/fulfilment/materials.py`, `app/inventory/capacity.py`, `matching.py`, on the 100% floor. Not
covered: public holidays and overtime, the order of steps between work centres, items made in-house
(only bought material is followed), negative stock (the file is refused), and removing an import (a
newer one replaces it).

## Compliance document readiness (2026-12-25, migration `0019`)

"Which required records are missing, inconsistent or expiring?" The **Records** page (`/records`) and
package `app/compliance`. New tables: `required_record`, `record_copy`, `case_document_choice`. No AI
and no tax or legal conclusion: a person says what is required.

- **Company and supplier records** (licences, certificates): each has copies with the number and dates
  a person typed from the file. Standing: no copy, expired, not valid yet, end date not recorded, ends
  soon (each record's own reminder days) or valid. A renewal counts only when it follows without a gap.
  The reminder is shown on the page; nothing is sent.
- **Case documents**: which of the four documents a case lacks (the workspace chooses which are
  needed), a PO or invoice number that differs between the case and its documents, dates in an
  impossible order, an invoice number on two cases (not across April-to-March years) and one file on two
  cases. A value AI read and nobody confirmed is compared but marked; what was not read is listed.
- **Exception pack**: a ZIP for a period of invoice dates with `cases.csv`, `findings.csv`,
  `records.csv`, `files.csv` and the originals of cases with something to look at (up to 100 MB; what
  is left out is named). Amounts appear only when a person confirmed them.
- Removing a copy or a record **deletes its files** (the row stays, with who and when).
  `documents.service.sweep_orphans` knows the files of live copies.

Rules: `app/compliance/expiry.py` and `case_checks.py`, on the 100% floor. Not covered: reading dates
from the file, changing a record's name or reminder days (take it off and add it again), records of a
buyer, other accounting formats, and reminders by email.

## Business Intelligence (2026-12-25, no migration)

"What operational patterns affect cash, margin and customer performance?" The **Overview** page
(`/overview`) and package `app/insights`. It only reads what the other modules recorded: no AI, no
prediction, no score, and every figure opens the records it was counted from.

- **Needs attention**: what each module already says is waiting (customer orders, cases, supplier
  orders, records, bank receipts), side by side. This is also where an expiring record is seen without
  opening the Records page.
- **Customers and cash**: share of what was invoiced and of what is due, the median days from invoice
  to full payment (only from 5 paid invoices on, else "too little history") and invoices with
  exceptions out of those checked. A false alarm or a missing input is not counted.
- **Costs and margin**: items whose last two purchase orders have different prices, and for an order
  dispatched in full its bought material at the last purchase price against its invoices' taxable value.
  One unknown leaves the order out, with the reason. Labour, overhead and freight are not known, so it
  is never called profit.
- **What keeps happening**: a check failing for one buyer, a document missing, a supplier late or a
  step late in two or more records, out of how many.

Rules: `app/insights/patterns.py` and `margin.py`, on the 100% floor. Not covered:
forecasts, and the material price on the day it was used.

**Fixed on the way:** receivables, the case's payment status and bank matching used an invoice total AI
had read even when nobody had confirmed it. They now use confirmed totals only, as the contract says;
such a case shows "total unknown" until someone confirms it.

## Company Knowledge (2026-12-25, migration `0020`)

"Where is the relevant policy, SOP or past resolution?" The **Knowledge** page (`/knowledge`) and package
`app/knowledge`. New tables: `company_document`, `document_passage`. No AI, no new service.

- **Documents**: anyone adds a PDF, PNG or JPEG; only an Owner approves or removes it
  (`manage-knowledge` in `platform/authz.py`), and only an approved one is searched. A newer document of
  the same title replaces the old one when approved; the old one stays in the list, marked, until someone
  removes it. A document for "Owners only" does not exist for anyone else: not in the list, the search,
  the counts or by its address.
- **Search** quotes the passage word for word with its document, page and approval date, and finds past
  resolutions by the exception, the note, how it ended, the buyer and the case's numbers. A source is shown
  only when it holds more than half of the words asked for. Otherwise it says that nothing covers it,
  names the words found nowhere and says how much was searched and which pages could not be read.
- Removing a document deletes its file and its text (the row stays, with who and when).

Rules: `app/knowledge/words.py` and `ranking.py`, on the 100% floor. Limits worth knowing:

- It matches words (with common English endings), **not meaning**: "holiday" does not find "leave".
  Hindi words match only as written. Search by meaning would need an AI or embedding service.
- The original file is encrypted like every upload, but the text it is searched by is stored in the
  database as plain text, as buyer replies and quoted values already are.
- Text is read while the person waits, so a scan can have up to 5 pages. No Word files.
- Not covered: written answers, review dates for documents, and buyer replies or emails as sources.

## One person, several workspaces (2026-12-25, migration `0021`)

Replaces FR1.6 at the user's request; the reasons, the rejected alternative and the security rules
are in `docs/decisions/2026-12-25-several-workspaces.md`. One address may belong to several
workspaces, with its own role in each, one password and one verified state. A session is for one
workspace; changing it opens a new session and is audited.

- **Signing in** goes to "Choose a workspace" only when there is a choice (several workspaces, or an
  invitation waiting), otherwise to Cases. The sidebar names the workspace and the role, and
  switches or creates another. Other open tabs of the browser follow the switch.
- **Google** never needs a workspace name beforehand: an address without an account is asked for
  one on the next screen, and is offered its invitations first.
- **Invitations** may go to an address that already has an account; that person joins without
  choosing a password again. A new person chooses one or continues with Google.
- **Signing up with an address in use** still looks the same on screen, and now sends that address a
  message saying it has an account (new system mail `account-exists`).
- **Closed hole:** if someone registered another person's address without verifying it, that password
  stops working when the real owner comes in through Google.
- **Going back:** the database refuses to undo `0021` once an address is in two workspaces.
- **Not tried:** the real Google button, which needs a client ID and an allowed origin; the steps
  after it are covered by tests.

## Settings: profile, deleting a workspace, linked sheets (2026-12-25, migration `0022`)

Decision note: `docs/decisions/2026-12-25-settings-deletion-sources.md`.

- **Profile:** a name for the person, their password (the current one is needed; other sessions
  end), and their workspaces with the role in each.
- **Workspace:** an Owner renames it, or deletes it by typing its name. It closes for everyone at
  once, an Owner can restore it for 7 days, and then its files and every row of it are erased by the
  worker's maintenance, so the worker must be running.
- **Data sources:** an Owner links a Google Sheet or a CSV file on the public web as the stock count
  or the work hours. Anyone there presses Refresh to read it again. "Read every morning" (2026-12-27,
  migration `0023`) is off until an Owner turns it on for a link: the worker then reads that sheet
  once a day from 06:00 India time, and a failure shows on its line. Not built: sheets that need a sign-in, bank statements from a link, databases and ERP systems.

## Import from Tally (2026-12-25, no migration)

Two files a person exports from Tally as XML (Data Interchange) can be used. DueFlow does not connect
to Tally. Decision: `docs/decisions/2026-12-25-tally-import.md`.

- **Sales orders** (Orders, "Import from Tally"): the orders are shown first, and a person chooses
  which to add and for which buyer. Each goes through the same route as an order from a CSV.
  Cancelled and optional vouchers are skipped. An order whose quantity, date or party is not certain
  is shown with the reason and cannot be added from the file.
- **Stock Summary** (Stock, "Import"): used like a CSV stock count. An item without a closing
  quantity is left out, not counted as none; an item below zero refuses the file and is named. Export
  it item by item: Tally does not mark stock groups, so a group would be read as an item.
- **Not tried with a real export.** The reader follows the tags Tally is known to write, tested with
  made-up files. Try one real file of each before relying on it.
- Not covered: invoices, receipts and ledgers, other accounting software, a live connection.

## Supplier quotations and orders from a PDF or scan (2026-12-25, no migration)

A quotation or a purchase order can be added from a PDF, PNG or JPEG as well as a CSV. The lines are
read, shown under the document's own words, corrected by a person, and only then added, through the
same check as a CSV. Decision: `docs/decisions/2026-12-25-quotation-pdf.md`.

- **No AI.** Poppler or, for a scan, Tesseract says where each word stands
  (`extraction/page_words.py`); fixed rules rebuild the table (`documents/word_table.py`) and read
  the figures (`procurement/page_lines.py`). Both rule modules are on the 100% floor.
- **A figure in doubt stays blank**, with the reason. When the document prints an amount for the
  line, quantity times price must equal it, or the line says so.
- **Nothing goes missing quietly:** lines inside the table that are not items, and pages without
  lines, are listed. A scan carries a warning to check every digit.
- The table needs titles for quantity, unit price, and item or description. Otherwise the file is
  refused and a CSV is asked for. The PDF itself is not kept, as a CSV is not.
- Limits: 20 pages, 5 of them scans, 200 lines. Terms (number, dates, freight) are still typed.

## One history across modules (2026-12-25, no migration)

The audit log covers every module, but showed ids. It now names the person and the record, links to
the record's page, and narrows by part of the business or by person. The stored entries still hold
ids only: names are looked up while reading (`audit/subjects.py`), so a renamed record shows its new
name and a deleted one none. `audit/areas.py` puts every action in one part of the business; a test
fails for an action without one. Still for Owners only.

## Sign-up and system email (2026-12-25, no migration, no API change)

- Sign-up, a new verification link, password reset and invitations answer first and send their
  email afterwards. Against a mail server that never answers, sign-up went from over 45 seconds to
  0.2 seconds. Sending an approved message to a buyer still waits for the result, on purpose.
- The pages say a link is on its way and to check spam; they no longer say it was sent.
- A Gmail App Password works with or without its spaces.
- Not solved by code: Render's free plan blocks Gmail's ports, so mail from there needs Resend with
  a verified domain, or a paid plan (`docs/deploy.md` "Email").

## Documents in S3 (2026-12-28, no migration)

Uploaded documents go to a private S3 bucket where one is set (AWS); your computer, the tests and
Render keep using a folder. Same names, same encryption. The first release after `terraform apply`
moves what is on the server. How: `docs/deploy-aws.md` "Documents"; why:
`docs/decisions/2026-12-28-documents-in-s3.md`.

- One new dependency: `boto3`.
- New refusal reason `not_stored` for a file that is fine but could not be saved.
- **Fixed on the way:** the sweep for stored files that no record points to (BR2.6) was written and
  tested but never ran. It now runs once a day where a bucket is used.
- Tried with a stand-in for S3 and in the production image. **Not yet used with the real S3.**

## Security review (2026-12-27, no migration)

The whole backend, the web server settings and the release pipeline were read once for: who may do
what, one workspace seeing another, files made to do harm, sign-in, and costs a stranger could cause.
Every query was checked for its workspace; none was found that could show another workspace's records.

Found and fixed:

- **A file could freeze the server.** A 10 MB file of spaces, uploaded as a stock list, would have kept
  the Tally check busy for days. Two other patterns had the same weakness on hostile PDFs.
- **A request had no size limit**, even before sign-in. Now 1 MB, and what the files need on the
  routes that take files (`max_body_size`, part of FastAPI; a test names any route that forgets it).
- **Password checks could use up the memory** (64 MB each, 40 at once). Now four at a time, and a
  made-up reset link is refused before one is made.
- **A page or picture could claim a giant size.** Scans are drawn at most 7,000 pixels long, a JPEG is
  held to the same 50 megapixels as a PNG, and two scans are read at a time.
- **Anyone can open a workspace, and all share one mailbox and one AI account.** Per workspace and
  hour: 30 approved messages, 60 readings of documents, 60 replies. The page says when to try again.
- **Pages could be shown inside another site.** They no longer can, and a content policy limits what
  they load to their own files and Google's sign-in. The API's own pages (`/docs`) are local only.

Known and left:

- The test tools (`vitest`, `jsdom`) have published weaknesses; they are not part of the product, and
  the repaired versions are a large upgrade. Nothing the product itself installs from npm has any.
- `pillow` has one with no repaired version yet, in a function DueFlow does not use.
- Not done: an attempt to break in from outside, and a review by another person.

## Data from other programs (2026-12-28, migrations 0024 to 0027, no AI)

On local branches, not merged or released. Setting up: `docs/data-imports.md`; reasons and limits:
`docs/decisions/2026-12-28-data-imports.md`. **No import was tried with a real account.**

- **Connected accounts** (a part of Settings): an Owner connects, renews or removes one. Keys are
  sealed (`connections/vault.py`) and never come back to the browser.
- **Zoho Books:** sales orders, stock, customers, vendors, invoices (as cases) and customer payments.
- **Razorpay:** payments and refunds by month. A receipt has the provider's own number, so it is never
  added twice; one that looks like a bank receipt already there is marked "maybe" and left unticked.
- **Tally:** a program people download (`imports/program/dueflow_tally.py`, standard library only) sends
  stock and sales orders with a key that can only hand in. The newest of each waits, encrypted.
- **Mailbox:** in a case, the emails of that buyer's saved contacts. Nothing is stored until it is added.
- **GST numbers** on buyers and suppliers: form and check digit always, the register through the
  workspace's own Cashfree account, each time a person asks.
- **E-invoice:** the signed code in an uploaded PDF, proven with the government's keys and shown beside
  the values of the case. It changes no value.
- **Google Drive:** an icon in every file field, where the server is set up for it.

## A saved email into a case (2026-12-27, no migration, no AI)

"Read an email" on a case's Documents and Replies tabs opens an `.eml` file: who sent it, when, the
text without the messages it answers, and its files. Nothing is stored until a person edits the text,
gives each wanted file a type and adds it. The page says when the sender is not a contact of the buyer,
and that a saved email proves nothing about who sent it. HTML is reduced to text, an email inside the
email stays closed, Outlook `.msg` files are refused in words. Reader: `documents/email_file.py`.

Since 2026-12-28 the same panel can read a connected mailbox (next part).

## Questions in plain words (2026-12-27, no migration, no AI)

Tab "Ask a question" on `/overview` (`app/ask`, `POST /v1/ask`). A closed set of 16 kinds of question
(who owes what and for how long, late or short orders, one order, late suppliers, waiting approvals,
open differences, records that end, stock and last price of an item, invoiced and received in a period)
is recognised by fixed rules in `ask/understand.py` and answered with the same functions the screens
use, each answer with its records and with what is not known. Every word of the question must be
accounted for; one unexpected word, such as "not", gives no answer but names the word and offers the
questions that can be asked. Nothing leaves DueFlow and nothing is stored. See
`docs/decisions/2026-12-27-questions-without-ai.md`. Not covered: free questions, other languages,
follow-up questions.

## Overview by period and month (2026-12-27, no migration)

`/overview` can show one period (this or last month, last 3 months, this or last financial year, April
to March) instead of all history, and has a tab "Month by month" with the last twelve months: invoiced,
received, and supplier and customer orders due and late. Rules in `insights/periods.py`: each thing
belongs to the period of its own date; a case without a confirmed invoice date belongs to none, and the
page says how many there are. What is owed is always as of today.

## Files with a message (2026-12-27, no migration)

A draft can carry up to 5 of its case's documents, 15 MB together (FR10.3). Nothing is attached unless
a person ticks it. The Owner sees each file's name and size and can open it before approving; the
approval is bound to the files' content, so a file that is gone, damaged or from another case stops the
send. `approval/attachments.py` owns this. New optional field `attachmentDocumentIds` on
`PUT /v1/drafts/{draftId}`; `ApprovalPreview.attachments` was already in the contract.

## Delivery on AWS (2026-12-26, no migration, no API change)

- Live since 2026-12-27 at https://duefloww.duckdns.org: Terraform for one server in Mumbai (`infra/terraform/`),
  its services and scripts (`infra/server/`), and a release workflow that builds once, waits for
  approval, backs up, releases and goes back by itself (`.github/workflows/release.yml`). It does
  nothing until its GitHub variables are set. Steps: `docs/deploy-aws.md`; reasons:
  `docs/decisions/2026-12-26-aws-delivery.md`.
- The production image now runs as an ordinary user, which also applies to Render.

## Interface (2026-12-25, no migration, no API change)

The app was hard to read: every part sat in its own card, long pages held everything at once, and forms were always open. What changed:

- **One white page.** Card boxes are gone (`components/Panel.tsx` is now a plain section). Space and thin lines separate parts. Labels sit above their fields.
- **Navigation** is a light sidebar in four groups: Overview and Approvals, Selling, Making, Company. On a phone it opens from the menu button.
- **Tabs** (`components/PageTabs.tsx`) split long pages. The address remembers the tab (`?part=`), and what is typed in another tab is kept.
- **Adding something** opens a panel at the side (`components/SidePanel.tsx`), so lists stay in view. Row actions that are seldom needed are quieter.
- **Case page:** the separate progress row is gone; finished parts carry a tick on their tab. A value is corrected after pressing "Correct". The buyer's email box and the hand-entered value open on request.
- **Amounts are grouped the Indian way** (`1,18,000.00`) by `components/money.ts`. It only adds commas to the text the backend sends; it never calculates or rounds.
- **The AI processing switch moved** from Cases to the Team page.
- **Fixed:** helper text was meant to be grey but showed at full strength on every page.

### Second pass on the same day: data-heavy pages, icons and the landing page

Pages with a lot of data were still hard to read. What changed:

- **One kind of list everywhere** (`components/Records.tsx` and `DataTable.tsx`). A row is one record on one or two lines, with only the columns needed to choose. The whole row opens the record, or a side panel with the detail.
- **Finding a row:** lists of more than 8 rows get search, named parts with counts ("Material short 36"), sorting by column and pages of 20 (10 or 25 in a few places). These work in the browser on what the backend sent; no figure is calculated there.
- **Bars** (`components/StackBar.tsx`) show how a figure divides. The figures stand beside them or are read out.
- **On a phone** a row becomes a short stack of labelled facts. Four tables still scroll sideways: the quotation comparison (the item stays in view), a supplier order's differences, and a case's receipts and adjustments.
- **Forms** for an order's dispatches and material, quotations, supplier orders and stock imports open in the side panel.
- **Icons** come from `@phosphor-icons/react` 2 (MIT), through `components/Icon.tsx` only.
  *Need:* the old set was drawn by hand, one path at a time, and looked uneven. *Trade-off:* one more dependency, and each icon carries the shapes of all six weights; icons are imported one by one, so only those used are shipped. *Alternatives:* Lucide and Tabler, which have no matching filled style for the current page and status marks.

### Third pass: logo, landing page and sign-in pages

- **Logo:** a D in which two papers come in and one answer comes out (`components/Brand.tsx`). `src/assets/favicon.svg` is the same drawing for the browser tab: change both together. Each page now names its tab, and `index.html` carries a description.
- **Landing page:** three papers are read row by row until they disagree, and the visitor picks what goes wrong. Below: four questions answered with the product's own lists, a stuck invoice in four steps that follow the scroll, every module, the questions an owner asks first, and one repeated request ("Create your workspace"). The companies and figures are invented. By the user's decision (2026-12-25) the page does not label them; it still makes no claims about customers or results.
- **Motion** is plain CSS and small hooks (`features/landing/useMotion.ts`), with no new dependency. It stops off screen, can be paused, and is off for people whose system asks for less motion.
- **Sign-in, sign-up, reset, join and verify** share one frame (`components/AuthLayout.tsx`). Google comes first where it is set up, a new password shows its length rule while it is typed, and each ending (sent, done, failed) has its own screen and next step.
- **Loading:** the pages behind sign-in are now a second file (`routes/appPages.ts`), so a visitor's first download is about a quarter smaller. A page left open over a new release reloads itself once.

Limits: it follows the approved colours and typeface, but the page layouts differ from the approved mockups. Light theme only.

## Not built or not proven

| Gap | Note |
|---|---|
| Evaluation of the synthetic packs (FR14.3, NFR4) | Harness built (`backend/evals/`, 2026-12-19); not yet run for real. No accuracy figures exist: it needs a real `AI_API_KEY` and the packs are still `review-pending` (no sign-off) |
| Scanned and Hindi documents | OCR is built; barely tried on real scans |
| Deployment | Live on AWS (see "Delivery on AWS"). Restoring a backup has not been tried on the real server |
| Independent code and security review | A security review was made by the same assistant that wrote the code (2026-12-27, see "Security review"). Nobody else has reviewed it |

## Changes against the approved documents

- **Gemini** added as a second AI provider (approved 2026-12-10).
- **OCR** with local Tesseract; **AI proposes, user confirms** for buyer-email claims (2026-12-10).
- **API additions:** `GET /v1/cases/{id}/replies`, invitation acceptance with token and password only,
  password reset, line matches, buyer email, audit log. `docs/contracts/openapi.json` is generated
  from the code and is current; `contract-summary.md` under `aidlc/` is not.
- **Invitations** expire after 7 days; removed users are kept with status `removed`.
- **Colour:** cobalt accent replaces the teal "Ledger" accent (2026-12-10); the navigation is light since 2026-12-25.
- **Layout:** the frontend uses `pages/`, `features/` and `components/`; there is no `layouts/`.
- **Email (2026-12-11):** real sending over SMTP when `SMTP_HOST` is set (to any address since 2026-12-24, when the `EMAIL_ALLOWLIST` recipient limit was removed at the user's request; failures now log a `mail_reason`, see `docs/deploy.md`);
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
- **Auth and email fixes (2026-12-22):** verification and reset mail never arrived from Render
  because Render's free plan blocks outbound SMTP ports; mail now goes over Resend's HTTPS API when
  `RESEND_API_KEY` is set (`backend/app/delivery/resend_mail.py`). `APP_ORIGIN` is now required
  outside `ENVIRONMENT=local` and a trailing slash is dropped: unset, it silently defaulted to
  `http://localhost:5173`, so the Origin check refused every sign-up and sign-in on the hosted app
  (the page said "You do not have permission to do that.", now a message naming the real cause).
  New `POST /v1/auth/verify-email/resend`, offered on the sign-up confirmation screen and when
  sign-in is refused for an unverified address; before it, an account whose first email was lost
  could never be verified.
- **Google sign-in (FR1.2, 2026-12-22):** built as the approved U12 design says: Google's sign-in
  script on the sign-in and sign-up pages, client ID from `VITE_GOOGLE_CLIENT_ID`, one call to
  `POST /v1/auth/google`. The backend checks the token's RS256 signature against Google's keys
  (`cryptography`, already a dependency; `httpx` is now declared directly but was already locked).
  One additive change to C1, recorded in `contract-summary.md`: an optional `workspaceName`, sent
  only from sign-up, so a new address gets a workspace it named (FR1.4); from the sign-in page an
  address with no account gets 422 instead. Accounts are linked by verified email; no Google
  subject id is stored. Setup: `docs/deploy.md` "Google sign-in".
- **Exception resolution (2026-12-22, migration `0012`):** a person records how an exception
  actually ended: `buyer-accepted`, `invoice-corrected` or `not-an-issue`, with an optional
  note (`PUT /v1/exceptions/{id}/resolution`), and can reopen it (`DELETE` on the same path).
  "Addressed" (a follow-up was sent) never meant the buyer agreed; `resolved` is that answer,
  always with who and when. Any member may do it once checks have run (`resolve-exception` in
  `allowedActions` for ready-for-checks, checks-complete, sent, accepted); refused while a message
  awaits approval and on a closed case. Nothing is sent and the case state never moves. Audited
  (`exception-resolved`, `exception-reopened`) and shown in the case history (timeline kind
  `exception`). A new draft cannot cite a resolved exception. Known gap: a draft created
  *before* its exception was resolved still cites it; the Owner sees the text when approving.
  Reopening returns to `open` even if a follow-up was sent earlier (the history still shows it).
- **Demo database (2026-12-11):** separate and persistent, port 5434.
- **Buyer replies** appear in case history but not in the audit log (the audit action list is unchanged).
- **Exceptions (2026-12-19, migration `0009`):** `CaseException` now carries `category`, `severity`
  and `uncertainty`, set once at creation from the rule and its result (`exceptions/wording.classify`,
  same deterministic, no-AI pattern as the existing wording); `likelyOwner` is a real value (e.g.
  "Buyer's AP / procurement team", "Buyer's receiving / warehouse team", or the supplier's own
  accounts team for an invoice-arithmetic error) instead of the former hardcoded placeholder
  `"to be determined"`. A `status` (`open`→`addressed`) and `resolutionOutcome` (`follow-up-sent`)
  are set automatically once an approved message citing the exception is actually sent
  (`exceptions.service.mark_addressed`, called from `approval/send_flow.py`); a person can now
  also resolve or reopen an exception (next entry). The `GET /v1/cases/{id}/exceptions`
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
2. Settings come from `backend/.env`: AI key and model, SMTP, Google client ID.
3. Use the sample pack `data/fixtures/packs/pk02-quantity-mismatch-en/` (`po.pdf`, `invoice.pdf`,
   `delivery-challan.pdf`, `grn.pdf`), each in its matching slot.
4. The Gemini free tier allows 20 requests a day.
5. Email links point to `localhost`, so they open only on this computer.

# Import from Tally

Date: 2026-12-25. Status: built, for the user to confirm when merging.

**Context.** The approved requirements left Tally out of the first version; the project brief puts
"Tally export" in the assisted pilot and says to start with files the user uploads. The customers we
aim at keep their sales orders and stock in Tally.

**Decision.** Read two XML exports with fixed code: sales order vouchers and the item-wise Stock
Summary. A person exports the file and uploads it. Orders are shown and chosen before any is added.

**Rejected.**
- *A live connection to Tally's local port.* It needs software on the customer's machine and an
  opened port, which the brief advises against before a pilot.
- *Receipts, invoices and ledgers.* They touch payments, where bank statements from a link are also
  still undecided. Ask first.
- *Adding every order in the file at once.* Orders are sensitive records, and party names in Tally
  often differ from the buyer names here.

**Consequences.** One new route, `POST /v1/orders/tally-drafts`, which saves nothing. No new
dependency: the standard XML reader is used, and a file that defines entities is refused.
`documents/tally.py` joins the 100% coverage list. It has only been tested with made-up files, since
no real export was available.

# Supplier quotations from a PDF or scan

Date: 2026-12-25. Status: built, for the user to confirm when merging.

**Context.** Suppliers send quotations as PDFs or photos. Until now someone had to retype the lines
into a CSV before they could be compared.

**Decision.** Read the table by where the words stand on the page, with fixed code on our own
machine, and show the lines to a person before anything is saved. The checked lines are sent as a CSV
through the existing route, so there is still one way in and one set of checks.

**Rejected.**
- *AI reading.* It handles more layouts, but prices would come from a model, it needs the workspace's
  consent and a key, and it sends a supplier's prices to a third party. It can be added later behind
  the same checking screen.
- *Saving what was read and correcting it afterwards.* An unchecked price could then be compared.
- *A table-reading library.* A new dependency for what Poppler and Tesseract, already installed for
  scans, give us.

**Consequences.** One new route, `POST /v1/procurement/line-drafts`, which saves nothing. Layouts
without clear titles are refused rather than guessed. The PDF is not stored. Two modules join the
100% coverage list, which only tightens it.

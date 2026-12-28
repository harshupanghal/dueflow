# Data from other programs

Asked for by the user on 2026-12-28: "build all the things, all the data import options which we can".
Built: everything on the list that needs no outside approval. Setting each up: `docs/data-imports.md`.

## Rules for all of them

- **Ordinary programming interfaces, no MCP and no AI.** An import has to do the same thing each time
  and be checked by tests. MCP lets a model choose what to call, which is for conversations.
- **A person sees it and chooses it.** Nothing arrives in orders, stock, payments or a case by itself.
  Everything goes through the import that files already use, with the same checks.
- **Keys** are sealed with the same encryption as documents, never sent back to a browser, and only an
  Owner adds or removes them. What a provider answers in words is not repeated, as it may hold a key.
- **DueFlow only reads.** It writes nothing in any of these programs.

## Choices

| Source | Chosen | Not chosen, and why |
|---|---|---|
| Zoho Books | Its sign-in page, reading rights only | Typed keys: they would open everything |
| Razorpay | Its monthly settlement list; a receipt is known by its payment number and never added twice; one that looks like a bank receipt already there is marked, not guessed | Live notices (webhooks): a receipt would arrive without a person |
| Tally | A program in the office sends outwards, with a key that can only hand in | Connecting to Tally's port: the brief forbids an open port. Community MCP servers for Tally: unknown code with full access to the books |
| Email | IMAP with an app password, only the saved contacts of that buyer | "Connect your Gmail": Google wants a paid security review each year |
| GST number | Form and check digit ourselves; the register through the customer's own Cashfree account | Reading the GST portal: needs a password and a captcha |
| E-invoice | Reading the code in the PDF and proving the signature here | Asking the portal: needs a GST login. Photos of invoices: left out for now |
| Google Drive | Google's own window in the browser, access to chosen files only | Access for the server: stored tokens to a whole Drive |

Correction: `2026-12-25-settings-deletion-sources.md` turned down Google Drive because of Google's
review and stored tokens. Neither applies to this way: the scope `drive.file` needs no such review, and
no token is stored.

Left out: Account Aggregator (needs a registered financial company), ERP databases, supplier orders
from Zoho Books, reading a mailbox without a person.

## New dependency, for the user to confirm

`zxing-cpp` (Apache-2.0, one compiled package, nothing under it) reads QR codes. *Need:* neither the
standard library nor the PDF tools can. *Trade-off:* compiled code that reads files from outside, so it
only gets pages that DueFlow has drawn itself, up to a set size. *Not chosen:* `pyzbar` needs a system library
and is hardly maintained; OpenCV is many times larger; a web service would see the invoices.

## Known limits

- Tested with made-up answers in the shape the providers document. No real account was available.
- The requests to Tally follow its developer reference; whether every version of TallyPrime answers
  them the same way is unknown. What cannot be read is refused in words.
- An app password opens the whole mailbox, whatever DueFlow looks at.
- The government changes the key for e-invoices from time to time, and it has to be added by hand.

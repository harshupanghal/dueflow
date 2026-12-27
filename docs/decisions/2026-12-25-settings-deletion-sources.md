# Settings: profile, deleting a workspace, linked sheets

Asked for by the user on 2026-12-25: "add option for profile and delete workspace option and option to add external data source". The user chose two things: deletion takes effect for good after 7 days, and for data sources "add what we can for now easily".

One page, `/settings`, with three parts. It is reached from the sidebar, and from the person's own name at the bottom of it.

## Profile

- A name, shown instead of the address in the sidebar. It belongs to the address, so it is the same in every workspace (`app_user.display_name`).
- Changing the password needs the current one. Every other session of the address ends, and mailed reset links stop working. Five wrong attempts in 15 minutes and it waits.
- Someone who only uses Google has no password. A link to their address lets them set one; after that both ways work.

## Deleting a workspace

- An Owner types its exact name. From then on it is closed for everyone: its sessions end, invitations to it cannot be taken, and every route of it answers 403 `workspace_closed`. The gate is one dependency, `identity/deps.py` (`Authed`), so a new route is covered without anyone thinking of it.
- For 7 days any of its Owners can restore it, exactly as it was, from "Choose a workspace".
- Then `lifecycle/erase.py` (run by the worker's maintenance) deletes its files and every row of it, audit log included. The tables are found from the models, not listed by hand, and a test fails if a table is neither covered nor known to be shared.

Alternative rejected: erasing at once. One wrong press by one Owner would destroy the work of a whole team.

Not covered: copies in a database provider's own backups live as long as that provider keeps them.

## Linked sheets

- An Owner links a Google Sheet or any CSV file on the public web, as the stock count or the work hours. Everyone in the workspace can press Refresh.
- The rows go through the same import and the same checks as an uploaded file. Nothing is written to the sheet. Since 2026-12-27 an Owner can have a link read once a day; it is off until then.
- If the sheet says the same as last time, nothing is imported, so an old count does not start to look new. A failed reading says why, and the rows from before still count.
- Whoever holds such a link can open the sheet. It is therefore never sent back to the browser, logged or audited; the page shows only the host.

**A link from a person must not become a way into our own network** (`sources/fetch.py`): https on the usual port only, every address behind the name must be public, the connection goes to the very address that was checked, each redirect is checked again, no proxy settings or credentials are used, 10 MB and about 20 seconds at most, 30 readings an hour per workspace.

Alternatives rejected: signing in to Google Drive (needs a Google review of the app and stored tokens), and database or ERP connections (stored passwords, and a separate decision on each system).

**Bank statements are left out on purpose.** A growing sheet read twice would count the same receipts twice, and a sheet that anyone with the link can open is the wrong place for bank data. They are still uploaded as a file.

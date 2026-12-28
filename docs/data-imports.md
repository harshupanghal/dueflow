# Bringing data in from other programs

How to switch each one on. Why they are built this way: `docs/decisions/2026-12-28-data-imports.md`.
None of them has been tried with a real account yet; try each with a test account first. This copy of
DueFlow is for synthetic data only (`docs/deploy.md`, "Moving off synthetic data").

In DueFlow an Owner connects accounts under **Settings → Connected accounts**. Never
send anyone, or paste into a chat, a key or password from this page.

| Source | What it brings | Set up by | Where it shows |
|---|---|---|---|
| Zoho Books | Sales orders, stock, customers, vendors, invoices, customer payments | The server, then an Owner | Orders, Stock, Buyers, Suppliers, Cases, Payments |
| Razorpay | Payments and refunds, by month | An Owner | Payments |
| Tally | Stock and sales orders | An Owner, plus a program on the Tally computer | Stock, Orders |
| Mailbox | Emails of a buyer's saved contacts | An Owner | A case, "Read an email" |
| GST number check | Whether a number is in use, and whose | An Owner; the form of a number is checked without it | Buyers, Suppliers |
| E-invoice code | The signed values in an e-invoice PDF | Nothing | A case, beside the invoice |
| Google Drive | Any file, wherever a file is chosen | The server | An icon in every file field |

## Zoho Books

1. At <https://api-console.zoho.in> add a **Server-based application**. Authorised redirect URI:
   `<APP_ORIGIN>/connect/zoho`, for example `https://duefloww.duckdns.org/connect/zoho`.
2. Give the server `ZOHO_CLIENT_ID` and `ZOHO_CLIENT_SECRET`:
   - your computer: both in `backend/.env`;
   - AWS: `zoho_client_id` in `terraform.tfvars` and `terraform apply`, then
     `bash put-secrets.sh ZOHO_CLIENT_SECRET`, then a release;
   - Render: both under Environment.
3. An Owner presses **Connect** and agrees at Zoho. DueFlow asks for reading only.

An account outside India works when the app in the Zoho console allows its data centre. Supplier orders
are not brought in.

## Razorpay

Dashboard → **Account and settings → API keys → Generate key**. An Owner types both parts. A key that
starts with `rzp_test_` works with test payments. The key could do more than read; DueFlow only reads.

## Tally

DueFlow never connects to a computer in the office. A small program there asks Tally and sends the
answer.

1. An Owner presses **Connect** beside Tally, downloads `dueflow_tally.py` and makes a key. The key is
   shown once and can only hand something in.
2. The computer needs Python 3.9 or newer, and TallyPrime open with the company loaded. In TallyPrime:
   **Help → Settings → Connectivity**, act as **Both**, port 9000.
3. Run `python dueflow_tally.py`. The first time it asks for the address of DueFlow and the key, and
   keeps them in `dueflow-tally.json` beside it. Whoever can read that file can send to your DueFlow.
4. For every day: Windows **Task Scheduler → Create Basic Task**, daily, start `python` with the path
   of the program.
5. What arrives waits, encrypted, under **Stock → Use what Tally sent** and **Orders → Import from
   Tally**. Only the newest of each is kept.

It sends the stock and the sales orders of the last 30 days (`--days 60` for more). If Tally is on
another port: `--port 9001`. A lost key: make another, the old one stops. Exporting the XML by hand
still works as before.

## Mailbox

Needs an **app password**, never your own password, and a provider that allows IMAP: Gmail
(`imap.gmail.com`, with two-step sign-in on), Zoho Mail (`imap.zoho.in`), most hosts. Outlook.com and
Microsoft 365 no longer allow it. DueFlow looks only in the inbox, only for the saved contacts of the
buyer of that case, 180 days back, and changes nothing there. An app password opens the whole mailbox,
so prefer one that is used for orders and invoices only.

## GST number check

The form of a number, with its check digit, is always checked, at no cost. To ask whether it is in use,
connect a Cashfree **Secure ID** account: Developers → API keys, and allow the address of the server
there. Cashfree charges your account for each check. DueFlow never asks for a GST portal password.

## E-invoice code

Nothing to set up. The code is proven with the government's public keys, kept in
`backend/app/einvoice/keys.json`. New invoices are signed with a new key from time to time. Then the
page says DueFlow does not have the key: add the new one from <https://einvoice1.gst.gov.in> (Public
Key) to that file and release. Codes signed by other invoice portals say the same.

## Google Drive

Uses the client ID of Google sign-in (`docs/deploy.md`, "Google sign-in") and one key more.

1. In the **same project** in Google Cloud Console, enable the **Google Picker API** and the **Google
   Drive API**.
2. Add the scope `drive.file` to the consent screen. It covers only files a person picks, and Google
   does not ask for a security review for it.
3. Credentials → **Create API key**. Limit it to your web address and to the Google Picker API. It is
   visible in the browser, as Google means it to be; the limits are what protects it.
4. Give it to the web app and build again:
   - your computer: `VITE_GOOGLE_API_KEY=…` in `backend/.env`;
   - AWS: `google_api_key` in `terraform.tfvars`, `terraform apply`, run the `gh variable set
     GOOGLE_API_KEY` line it prints, then a release;
   - Render: `VITE_GOOGLE_API_KEY` under Environment.

The file goes from Drive to the browser and on like any chosen file. DueFlow's server gets no access
to the Drive. Google Docs and Slides come as PDF, Sheets as CSV.

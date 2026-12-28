# Deploying DueFlow

This is the Render setup. The AWS setup is in `docs/deploy-aws.md`; the parts below about email,
Google sign-in and synthetic data hold for both.

Status: not yet deployed. This is the procedure for the first live deployment, decided
2026-12-21: Render (managed PaaS), Neon (managed Postgres), synthetic/demo data only for now.
`docs/STATUS.md` records when a real deployment exists and what changed since this was written.

## Architecture: one service, not three

The API, the background worker and the built frontend all run in **one** container
(`Dockerfile`, `infra/start-prod.sh`), not as separate services. Two reasons, found by reading the
code rather than assumed:

- The frontend calls the API with `fetch(path, { credentials: 'same-origin' })`
  (`frontend/src/api/client.ts`). The session cookie is not sent cross-origin, so the frontend and
  API must be served from the same domain. `app/main.py` mounts the built frontend as static files
  and serves it from the same FastAPI app as `/v1/*`, so there is one origin and no CORS needed.
- The API and the worker (`app.worker`) both read and write the same document store
  (`LocalEncryptedStore`, local disk). On one container that is just the filesystem; splitting them
  into two Render services would need the documents in S3 first (see "Scaling past one instance"
  below).

## Prerequisites

- A [Render](https://render.com) account, with this repository's GitHub connected.
- A [Neon](https://neon.tech) Postgres project (or any Postgres reachable with `sslmode=require`;
  Neon was the team's own stated preference, never previously confirmed — this deployment confirms
  it).
- A domain you control, for DNS.
- A [Resend](https://resend.com) account for SMTP (see "Email" below) and a domain to verify with
  it, or at least its own sandbox sender for a first test.
- An `AI_API_KEY` for the provider you choose (Anthropic by default, or Gemini). The free Gemini
  tier (20 requests/day, noted in `docs/STATUS.md`) works for a first pilot on the free plan below;
  budget for a paid key once usage grows past that.

### Starting free

`render.yaml` is set to Render's **free** web-service plan with no persistent disk, so the
blueprint never asks for payment details. The tradeoff, accepted deliberately for a first
synthetic-data pilot, not an oversight:

- **No persistent disk** → `DOCUMENT_ROOT`/`MAILBOX_ROOT` live on the container's own ephemeral
  filesystem. Uploaded documents (and anything in the local mailbox) are lost on every redeploy
  or restart. Fine while every document is a synthetic fixture you can re-upload; not fine once
  real supplier documents exist (see "Moving off synthetic data").
- **The service spins down after inactivity** and wakes on the next request (with a delay). Since
  the worker runs in the same container as the API (see above), it pauses too while spun down —
  so extraction, the retention job, and anything else the worker does only run while something is
  actively hitting the API.
- When you outgrow this (want files to survive a restart, or the worker to run continuously),
  move to a paid plan and add back a `disk:` block — the version of `render.yaml` before this one
  had exactly that, in git history.

## First deploy

1. **Database.** Create a Neon project and database. Copy its connection string; it must include
   `sslmode=require`. `app/settings.py` refuses a non-local `DATABASE_URL` unless `DATA_CLASS` is
   also set to `synthetic` and `sslmode=require`/`verify` is present — that is intentional (NFR3.3)
   and is not a bug to work around.
2. **Secrets.** Generate `SESSION_SECRET` and `FILE_KEY_k1` the same way as
   `backend/.env.example` documents:
   ```bash
   python3 -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"
   ```
   Run it twice (once per secret). Save `FILE_KEY_k1` somewhere outside Render too: it is the only
   key that can decrypt stored documents, and losing it makes every stored file unreadable forever.
3. **Render.** In the Render dashboard, "New Blueprint", point it at this repository; it reads
   `render.yaml`. Fill in every `sync: false` value it asks for: `DATABASE_URL`, `SESSION_SECRET`,
   `FILE_KEY_k1`, `AI_API_KEY`, `APP_ORIGIN` (your domain, e.g. `https://app.example.com`),
   `RESEND_API_KEY` and `SMTP_FROM` (see "Email" below).
4. **Domain.** Add your custom domain in the Render service's settings and point its DNS (a CNAME
   or Render's given A/AAAA records) at Render. Render issues and renews the TLS certificate
   automatically; there is nothing else to configure for HTTPS.
5. **Deploy.** Render builds the `Dockerfile` and starts the container. `infra/start-prod.sh` runs
   `alembic upgrade head` before starting the API and worker, so the first deploy also creates the
   schema. Watch the Render logs for the migration and the "extraction_finished"/worker heartbeat
   lines that confirm both processes are up.
6. **Verify.** `GET https://<your-domain>/health` should return 200 (it's Render's own health
   check too, already set in `render.yaml`). Then sign up through the real UI and run one case with
   a synthetic fixture pack end to end, the same way `docs/STATUS.md` "Running the demo" describes
   locally.

## Email

**Use Resend's HTTPS API: set `RESEND_API_KEY` (your Resend API key) and `SMTP_FROM`.** Render's
free web services block outbound traffic on the SMTP ports (25, 465 and 587), so SMTP from Render's
free plan never connects: before 2026-12-22 every verification and reset email was lost that way,
with only a `verification_mail_failed` log line to show for it. The API on port 443 is not blocked.
When `RESEND_API_KEY` is set it wins over any `SMTP_*` settings; the startup log line
`mail_provider_selected` says which provider is in use (`resend`, `smtp` or `file`), and a hosted
service with no provider at all also logs `mail_not_configured`. Resend's dashboard shows delivery
status per message: check it first if a message seems to have gone nowhere.

`SMTP_FROM` is the address mail appears to come from, and must be at a domain you've verified with
Resend (Resend walks you through adding its DNS records); until a domain is verified, Resend only
accepts `SMTP_FROM=onboarding@resend.dev`, and even then only delivers to the email address on
your own Resend account. Any other recipient is refused (logged as `verification_mail_failed`
with `error_kind=rejected`), so verify a domain before anyone else signs up.

SMTP still works on a host or plan that allows it: `SMTP_HOST=smtp.resend.com`, `SMTP_PORT=587`,
`SMTP_USER=resend` (Resend's fixed username), `SMTP_PASSWORD=<API key>`, with `RESEND_API_KEY`
unset. A personal Gmail account (`SMTP_HOST=smtp.gmail.com`, an App Password, `SMTP_FROM` unset)
also still works but is not recommended: Gmail gives no per-message delivery visibility. **Not on
Render's free plan**, where Gmail's only ports are blocked. The App Password works with or without
the spaces Google shows it with; DueFlow removes them for a Gmail host.

**Which to choose on Render:**

| You have | Set |
|---|---|
| A domain | `RESEND_API_KEY` and `SMTP_FROM` at that domain, after verifying it in Resend. Works on the free plan |
| No domain, a paid Render plan | The Gmail settings above: paid plans allow 465 and 587 |
| No domain, the free plan | Neither works for people other than you. Google sign-in needs no email |

Sign-up, a new link, password reset and invitations answer before their email is sent (since
2026-12-25), so a blocked mail server no longer holds the page for up to a minute. The page says a
link is on its way, not that it arrived: a failure is only in the log. A restart while a message is
being sent loses it, and the person asks for a new link.

If a verification email is lost anyway, the person can ask for a new link from the sign-up
confirmation screen or from the sign-in page (`POST /v1/auth/verify-email/resend`), or sign in with
Google, which verifies the address itself.

Mail goes to any address: there is no recipient allow-list (removed 2026-12-24 at the user's
request; an `EMAIL_ALLOWLIST` still set anywhere is ignored, and can be deleted). Buyer-facing
mail still leaves only after an Owner approves it. Seeded and fixture buyer contacts use
`example.test` addresses, which no mail server delivers to.

**Reading a mail failure in the logs.** Every failure line (`verification_mail_failed`,
`verification_mail_attempt_failed`, `reset_mail_failed`, `invite_mail_failed`,
`approved_send_failed`) carries `mail_reason` and, when the server gave one, `smtp_code` or
`provider_status` and `provider_error`; never the address or message text. The startup line
`mail_provider_selected` names the provider, SMTP host and port, and the sending domain.

| `mail_reason` | Usually means |
|---|---|
| `connect_failed`, `timeout` | The mail server cannot be reached: wrong host or port, or outbound SMTP blocked (Render's free plan blocks 25/465/587; use `RESEND_API_KEY`) |
| `tls_failed` | Encryption could not be set up: port 465 needs implicit TLS, 587 needs STARTTLS |
| `auth_failed` (`smtp_code` 535) | Wrong login: for Gmail an App Password, not the account password; for Resend SMTP the user `resend` and the API key |
| `sender_refused` | The From address is not allowed for this login or domain (`SMTP_FROM`) |
| `recipient_refused` (`smtp_code` 550) | The receiving server rejects that address |
| `data_refused` | The server refused the message itself, often as spam |
| `provider_refused` with `provider_status` 403 and `provider_error` `validation_error` | Resend: the sending domain is not verified, or `onboarding@resend.dev` was used for someone other than the Resend account's own address |
| `provider_refused` 401/429, `provider_error` 5xx | Resend: bad or missing API key, rate limit, Resend outage |
| `send_interrupted`, `bad_response` | The connection dropped mid-send: the message may or may not have gone (never retried) |

## Google sign-in

1. In Google Cloud Console → APIs & Services → Credentials, create an **OAuth client ID** of type
   **Web application**. Under **Authorized JavaScript origins** add your `APP_ORIGIN` (the address
   Render shows for your service, such as `https://<your-service>.onrender.com`) and, for local
   work, `http://localhost:5173`. No redirect URI is needed: Google's sign-in script returns the
   identity token to the page, which sends it to `POST /v1/auth/google`.
2. Set the client ID twice in Render, with the same value: `GOOGLE_CLIENT_ID` (the API checks every
   token was issued for it) and `VITE_GOOGLE_CLIENT_ID` (built into the web app; Render passes it
   to the Docker build). Render does not ask for values that were
   added to `render.yaml` after the service was created: enter both by hand under Environment.
   Then redeploy so the web app is rebuilt. The client secret is not used.
3. Locally, put `GOOGLE_CLIENT_ID=<id>` in `backend/.env` and run `bash scripts/demo.sh`, which
   passes it to both the API and the web app. Add `http://localhost:5173` and `http://localhost` as
   authorized JavaScript origins of the same client.

With either value empty there is no Google button (or the API answers 404). A Google address that
matches an existing account signs into it, verifying it if it was not yet verified; a new address
is asked for the workspace name on the next screen, or offered the invitations waiting for it.

## Zoho Books and files from Google Drive

`ZOHO_CLIENT_ID`, `ZOHO_CLIENT_SECRET` and `VITE_GOOGLE_API_KEY`: see `docs/data-imports.md`. Enter them
by hand under Environment, then redeploy. Left empty, neither is offered.

## Moving off synthetic data

`DATA_CLASS=synthetic` is a deliberate, code-enforced gate (`app/settings.py`, NFR3.3), not
something to flip casually. Before setting `DATA_CLASS` to anything else (the setting only accepts
exactly `synthetic` today for a non-local database — accepting real data needs its own code change
and decision, not just an env var edit), read `docs/quality/real-documents-procedure.md` and make
sure: backups exist for the Neon database, the 90-day retention job is verified to actually run in
this environment, and someone has explicitly decided your org is ready to hold real customer
documents. This is a product and compliance decision — raise it explicitly before proceeding, not
as a side effect of a deploy.

## Scaling past one instance

The current design (one container, local disk) works for one Render instance. If you ever need to
run more than one instance, or split the worker into its own service, the documents need to be in
S3 instead of on that disk. That is built (2026-12-28) and used on AWS: set `DOCUMENT_BUCKET`,
`AWS_DEFAULT_REGION` and AWS access for the bucket. On Render nothing is set, so nothing changed.

## What is still missing after this first deploy

- **Persistent storage and an always-on worker.** Deliberate for now on the free plan — see
  "Starting free" above, not forgotten.
- **Backups.** Neon has its own backup/point-in-time-recovery options depending on plan — confirm
  which one you're on; this deployment does not configure anything extra.
- **Monitoring.** Render's own dashboard gives basic uptime/logs; no external error tracking or
  alerting is wired up.
- **CI/CD.** `.github/workflows/ci.yml` still only verifies; Render's own GitHub auto-deploy
  (`autoDeploy: true` in `render.yaml`) is what actually ships `main` to production. There is no
  staging environment yet.
- **Independent security review.** `docs/STATUS.md` already notes this was never run.

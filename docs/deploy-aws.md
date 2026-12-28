# Running DueFlow on AWS

One Linux server in Mumbai, created by Terraform and released to by GitHub Actions after a person
approves. Why this shape: `docs/decisions/2026-12-26-aws-delivery.md`. Render (`docs/deploy.md`)
keeps working until you turn it off. Synthetic documents only, as on Render ("Moving off synthetic
data" there).

```
push to main → ci (all checks) → image built once (ARM) → you approve → backup → new version
                                                                          └ not healthy → previous version again
```

| Piece | Where |
|---|---|
| Server, network, permissions, buckets for documents and backups, alarms, cost warning | `infra/terraform/` |
| What runs on the server: app, database, HTTPS; release, backup and restore scripts | `infra/server/` |
| Build, approval, release | `.github/workflows/release.yml` |
| Settings and secrets | AWS Parameter Store, `/dueflow/production/…`, never in Git |

## First time

Do the steps in order; nothing goes live before step 8.

### 1. AWS account

1. Create it at <https://aws.amazon.com/free/> and choose the free plan. New customers get credit
   for up to 6 months; the account closes when it ends unless you move to the paid plan. Put a
   reminder in your calendar for month five.
2. Turn on two-step sign-in for the account's owner: account name → **Security credentials** → **Assign MFA device**.

Never send anyone, or paste into a chat, a key or password from any step here.

### 2. Tools on your computer (Ubuntu)

```bash
sudo snap install aws-cli --channel=v2/stable --classic
```
```bash
wget -O- https://apt.releases.hashicorp.com/gpg | sudo gpg --dearmor -o /usr/share/keyrings/hashicorp.gpg && echo "deb [signed-by=/usr/share/keyrings/hashicorp.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/hashicorp.list && sudo apt update && sudo apt install terraform
```

Sign in through the browser (no key is stored; choose region `ap-south-1`):

```bash
aws login
```

If Terraform later says it finds no credentials, run
`eval "$(aws configure export-credentials --format env)"` and repeat the command.

### 3. A domain

HTTPS and Google sign-in need a name, not a number. Use a domain you own, or a free name such as
`yourname.duckdns.org` from <https://www.duckdns.org>. You point it at the server in step 5.

### 4. Create the server

```bash
cd infra/terraform
bash start.sh
cp terraform.tfvars.example terraform.tfvars
nano terraform.tfvars
terraform apply
```

`terraform apply` lists everything it will create and waits for `yes`. AWS then mails you a
**Subscription Confirmation**: open its link, or no alarm reaches you. The site alarm will say the
site is down until step 8 is done.

### 5. Point the domain

`terraform output server_address` prints the address. Set it as the domain's **A record** (on
DuckDNS: the *current ip* box).

### 6. Passwords and keys

```bash
bash put-secrets.sh
```

It makes the database password, the session secret and the document key, and asks for the Gmail App
Password and the AI key without showing them. Then save a copy of the document key, for example in a
password manager. Without it, stored documents and their backups cannot be read:

```bash
aws ssm get-parameter --region ap-south-1 --with-decryption --name /dueflow/production/FILE_KEY_k1 --query Parameter.Value --output text
```

### 7. GitHub: approval first, then the switch

1. Repository → **Settings → Environments → New environment** → `production`. Tick **Required
   reviewers** and add yourself; under **Deployment branches** allow only `main`. **Do this before
   the next line:** without it a release does not wait for anyone.
2. Run the lines that `terraform output -raw github_settings` prints. The last one switches releases on.
3. Recommended: **Settings → Rules → Rulesets** → for `main`, require the status checks `verify`
   and `infrastructure`.

For Google sign-in, add `https://<your domain>` to the client's **Authorized JavaScript origins**.

### 8. First release

```bash
gh workflow run release
```

1. When its **image** job is done, make the image readable by the server: your GitHub profile →
   **Packages → dueflow → Package settings → Change visibility → Public**. Once only. It holds the
   same code as the public repository and no secret.
2. Open the run under **Actions** and press **Review deployments → Approve**.
3. Open `https://<your domain>`, create a workspace and check that the email arrives.

Then stop Render: suspend the service there, so one push does not release to two places. The data in
Neon is not copied over.

## Day to day

- **Release:** push to `main`, wait for the checks, approve under **Actions**. There are some seconds
  without the site while versions change.
- **Undo a release:** `git revert` the commit and release again.
- **Change a setting:** edit `terraform.tfvars` and `terraform apply`, or
  `bash put-secrets.sh SMTP_PASSWORD` for a secret; then `gh workflow run release`. Zoho Books and
  Google Drive: `docs/data-imports.md`. Never change
  `POSTGRES_PASSWORD` or `FILE_KEY_k1` by hand: the database and the stored documents depend on them.
- **A shell on the server:** EC2 console → the server → **Connect → Session Manager**. No SSH port is open.
- **Logs:** in that shell, `cd /opt/dueflow/current && sudo docker compose --env-file .env --env-file release.env logs app --since 1h`.
  The mail table in `docs/deploy.md` explains `mail_reason`.

## When a release fails

A version that does not become healthy within three minutes is replaced by the previous one, and the
run in GitHub goes red. The previous version then runs on a database that may already have the new
version's changes; that works as long as migrations only add things, which is how ours are written.
If the run says the previous version did not start either, read the logs as above and, if the data is
the problem, restore the backup made just before the release.

If only "Check the site from outside" fails, the release itself worked: look at the domain's A
record first, then at `logs web` for the certificate.

## Documents

Uploaded documents are in a private S3 bucket, encrypted by the app before they leave it. The app
gets access to that bucket only, for an hour at a time (`infra/server/files-access.sh`); an email
comes when it could not be renewed for 20 minutes. Why: `docs/decisions/2026-12-28-documents-in-s3.md`.

**Moving a server that kept them in its folder** (once): `terraform apply` in `infra/terraform`,
then release. Read the plan first: it adds the bucket, a role, two settings, a region setting and an
alarm, changes the server's permissions, and must not replace or destroy anything. The release
backs up, copies the documents, starts the new version, tries the bucket, and only then empties the
folder. If the bucket cannot be reached it stops before changing anything. Released without the
`terraform apply`, documents simply stay in the folder.

**Going back to a version from before 2026-12-28** (by `git revert`): that version reads the folder,
so copy the documents back first, in a shell on the server:

```bash
cd /opt/dueflow/current && sudo bash -c '. ./lib.sh; f="$(docker volume inspect -f "{{.Mountpoint}}" dueflow_files)/documents"; aws s3 sync "s3://$(setting DOCUMENT_BUCKET)" "$f" && chown -R 10001:10001 "$f"'
```

## Backups

Every night at 02:30 (India) and before every release: the database, to a private S3 bucket, kept 14
days. A deleted document stays in its own bucket for the same 14 days, and a restore brings back
those deleted since the backup. An email comes when no backup was saved for 30 hours. The server can
write and read backups but not delete them.

```bash
sudo bash /opt/dueflow/current/restore.sh
```

lists them; with a name after it, puts that one back. It asks first, and saves what is there now
before replacing it. Try it once before you need it.

## Cost

Mumbai prices, December 2026, before credit: server about $8, its disk about $2, its public address
about $4 a month. Documents, backups, alarms and settings are within the always-free amounts or cost cents. You
get an email at 80% of the budget in `terraform.tfvars` (15 dollars unless you change it), counted
before credit.

## Taking it all down

Copy any backup you want to keep. Turn off **termination protection** on the server in the EC2
console, remove `prevent_destroy` in `backups.tf` and `documents.tf`, empty both buckets, then `terraform destroy`. The
server's disk is kept on purpose: delete it under **EC2 → Volumes**, or it goes on costing.

## What it does not do

- One server: if it fails, the site is down until it is back. AWS restarts it on a healthy machine by itself.
- Ubuntu installs its security updates by itself but restarts only when you do it. The database and
  web server images (`postgres:16`, `caddy:2`) are refreshed at each release.
- There is no staging site. `scripts/demo.sh` is the place to try things.

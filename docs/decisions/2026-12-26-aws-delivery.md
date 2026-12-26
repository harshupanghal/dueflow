# Delivery on AWS

Decided by the user on 2026-12-26: AWS's free plan, one Linux server, with the practices used in
production rather than a server set up by hand. Render's free plan is slow, sleeps, and blocks the
ports Gmail needs.

| Need | Chosen | Not chosen, and why |
|---|---|---|
| Run the app | One EC2 `t4g.small` with Docker Compose | ECS, Kubernetes, a load balancer: they use up the free credit in weeks and serve many servers; we have one |
| Database | PostgreSQL on the same server, backed up to S3 | RDS: about as much again per month. Moving later is a dump and a new `DATABASE_URL` |
| Create it | Terraform | By hand in the console: nobody can review or repeat it |
| Build and release | GitHub Actions, already in use; approval through its environments | Jenkins or CodePipeline: another service to run or pay for |
| Reach AWS from GitHub | A token per release (OIDC), for one role that can run one document on one server | Access keys in GitHub: they do not expire and could be stolen |
| Reach the server | Systems Manager | SSH: an open port and keys to look after |
| Secrets | Parameter Store | Secrets Manager: charges per secret for rotation we do not use |
| HTTPS | Caddy | nginx with certbot: two programs and a renewal job for the same result |

Consequences:

- New tools: Terraform, Caddy. New running parts: none beyond the app, its database and the web server.
- The image runs as an ordinary user, on Render as well.
- A failed release returns to the previous version without undoing its migration, so a migration must
  keep the version before it working: add first, remove one release later.
- The repository is public. No setting is in it, release output names no setting and shows no
  application log, and the role trusts the repository by its number, not only its name.
- Real documents are still refused (`DATA_CLASS=synthetic`).

# Infrastructure Design Questions — u1-walking-skeleton

Team practice so far: the code runs locally and in CI only; a deployment approach is designed here and deployed only when you ask. The stack is fixed (FastAPI backend and worker, React frontend, Neon PostgreSQL for the running app, Docker PostgreSQL for tests, local encrypted file folder, file-based test mailbox). These questions settle what is left.

## Question 1: How far does the hosting design go?

A. Design the local setup fully (how to run everything on one machine with Neon) and write down the production shape only as a short, labelled "when you decide to deploy" section: components, sizing, cost range and the open decisions, with no host chosen (Recommended). Nothing is provisioned.
B. Choose a concrete host now (for example a small container host plus a static host) and design it in detail, still not deployed.
X. Other (please specify)

[Answer]: A. Local design in full; production shape only as a labelled sketch, nothing provisioned.

## Question 2: Where does continuous integration run?

The repository has no commits and no remote yet. The team rule is that lint, type-check and tests must pass in CI before merge.

A. GitHub Actions, with the workflow file designed now and added once you create the GitHub repository; until then `scripts/verify.sh` is the same check run locally (Recommended).
B. Another CI service (name it).
C. No hosted CI for now: only the local `scripts/verify.sh`, run before each squash-merge.
X. Other (please specify)

[Answer]: A. GitHub Actions, workflow designed now and added once the repository exists; scripts/verify.sh until then.

## Question 3: Secrets in development and CI

Needed secrets: the Neon connection string, the AI provider key, the file-encryption key and the session secret.

A. Local `.env` file (gitignored) for development, and the CI service's encrypted secrets store for CI; CI tests use only the Docker database and the recorded AI response, so CI needs no Neon or AI key at all (Recommended).
B. A hosted secrets manager from the start: more setup, no benefit while only you run it.
X. Other (please specify)

[Answer]: A. Local .env for development; CI secrets store for CI; CI needs no Neon or AI key.

## Question 4: Environments

A. Two real environments now: local development (Neon plus local files) and CI (Docker database, no network); staging and production are described as a design only, with the rule that they differ from local only in size and in the real mail provider (Recommended).
B. Add a hosted staging environment now.
X. Other (please specify)

[Answer]: A. Local and CI now; staging and production as design only.

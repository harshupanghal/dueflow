# NFR Requirements Questions — u1-walking-skeleton

The inception NFRs (NFR1 to NFR13) already carry most targets. These questions settle what they leave open: the technology stack and the command that proves the walking skeleton works.

## Question 1: Backend language and framework

The backend holds every business rule, money and date calculation, and the case state machine. It is one application (Units Generation Q2).

A. Python with FastAPI and Pydantic typed schemas (Recommended): matches the brief's suggestion, gives OpenAPI for contract C1 for free, strong PDF and AI libraries, `Decimal` for exact money.
B. TypeScript on Node (Fastify or NestJS): one language across frontend and backend, but exact decimal money needs an extra library.
X. Other (please specify)

[Answer]: A. Python with FastAPI.

## Question 2: Frontend

The frontend is a separate application that calls the backend only through the API contract (NFR8).

A. React with Vite, a plain single-page app (Recommended): no server-side layer, so the frontend and backend stay cleanly separate and every rule stays in the backend.
B. Next.js: more features, but its server layer invites business logic and data access into the frontend, which NFR8 forbids.
X. Other (please specify)

[Answer]: A. React with Vite. Each page has its own URL through client-side routing (React Router), not one single page.

## Question 3: Database

All data is scoped by workspace (NFR1); retention and deletion must be exact (NFR13).

A. PostgreSQL, run locally in Docker for development and CI (Recommended): the same engine from the first Unit, so tenant-isolation and transaction behaviour (BR7.6 claim transaction) are tested for real. Where it is hosted, including Neon, is decided in Infrastructure Design, weighing the data-egress trade-off for invoice data.
B. SQLite for U1, PostgreSQL later: no Docker needed now, but the claim transaction and isolation tests would later have to be redone on a different engine.
X. Other (please specify)

[Answer]: Use Neon (the user holds an API key) to run the app; PostgreSQL in local Docker for automated tests (answered in follow-up: A). Synthetic data only on Neon in U1; key only from an environment variable.

## Question 4: AI provider and PDF reading in U1

U1 extracts quantities from two single-page text PDFs. Tests use a recorded provider response, never a live call. The AI setting must gate every call (BR3.1, NFR3).

A. One provider adapter, Anthropic Claude as the first provider, plus a text-layer PDF library; scanned-image OCR is deferred to a later Unit (Recommended).
B. A provider-neutral adapter with a second provider stub from the start: more work in the skeleton for no U1 benefit.
X. Other (please specify)

[Answer]: A. One adapter, Anthropic Claude first; text-layer PDFs only.

## Question 5: The verification command for the skeleton

This is the command that proves the whole slice works, and the human-approved gate for the skeleton. It needs a human decision.

A. One command that runs backend lint, type-check and tests (including an API-level end-to-end test of the full flow, using the recorded AI response and a local test mailbox), then the frontend lint, type-check, unit tests and build (Recommended).
B. A, plus a browser end-to-end test (Playwright) that clicks through sign-in, upload, confirm and approve: closer to what a user sees, but adds a dependency and a heavier setup.
X. Other (please specify)

[Answer]: A. One command for backend and frontend checks, with an API-level end-to-end test.

## Question 6: Targets for U1

For U1 I would carry the inception targets as they stand: sessions 30 minutes idle and 12 hours absolute, 5 failed logins per account per 15 minutes, 5 sign-ups per source per hour, extraction within 2 minutes (p95), a case page under 2 seconds (p95), at-most-once send, and logs with no document contents or GSTIN.

A. Accept these targets for U1 (Recommended).
B. I want to change some of them (say which).
X. Other (please specify)

[Answer]: A. Accept these targets for U1.

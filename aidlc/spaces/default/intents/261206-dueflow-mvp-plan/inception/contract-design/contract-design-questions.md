# Contract Design Questions

Boundaries to pin down: (1) the web interface (U12, U13) to the backend, the only public API; (2) the module interfaces inside the one backend application (Case operations, purge, audit write, message snapshot); (3) the adapters to the AI provider and the mail provider. No stack is chosen here, so formats are stack-neutral (OpenAPI for the web API, typed shared schemas for module interfaces).

## Q1. [API style] How should the web interface talk to the backend, and how are changes versioned?

- A. JSON over HTTPS in the REST style, described by an OpenAPI file, with the version in the path (`/v1`); within a version only additive changes (new optional fields, new endpoints) are allowed, and a breaking change needs a new version and your approval (recommended)
- B. GraphQL (flexible queries, but harder to test permissions and approvals one action at a time)
- X. Other (please specify)

[Answer]: A

## Q2. [Long jobs] Extraction can take up to 2 minutes. How does the interface learn it finished?

- A. The upload or "Extract" request returns a job id immediately and the interface polls a status endpoint every few seconds (recommended: simplest, easy to test, works with any stack)
- B. The backend pushes updates over a live connection (nicer, but more moving parts for the MVP)
- X. Other (please specify)

[Answer]: A

## Q3. [Sign-in transport] How does the interface prove who the user is on each request?

- A. A secure session cookie set by the backend (not readable by page scripts), with a CSRF token on every state-changing request (recommended: fits the 30-minute idle and 12-hour limits and keeps tokens out of browser storage)
- B. A bearer token kept in the browser and sent in a header (simpler for other clients, but easier to steal)
- X. Other (please specify)

[Answer]: A

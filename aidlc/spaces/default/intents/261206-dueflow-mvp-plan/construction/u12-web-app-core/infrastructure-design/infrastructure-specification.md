# Infrastructure Specification — u12-web-app-core

**Collaborator:** aidlc-aws-platform-agent

U12 adds screens to the frontend application. It adds no server, database or cloud resource. Everything here follows U1's local-only decision (`u1-walking-skeleton/infrastructure-design/`); staging and production hosting stay design-only and open. No questions were needed: the choices follow U1 and the NFR Design of this Unit.

## Deployment

| Facet | Choice | Rationale |
|-------|--------|-----------|
| Compute model | None added. The frontend runs as U1's Vite dev server on port 5173 and is built to static files (`vite build`) by `scripts/verify.sh`. | The application is one static bundle; there is no server-side code in the frontend (NFR8). |
| Networking | Unchanged: the browser talks to `http://localhost:5173`; Vite proxies `/v1` to the backend so cookies are same-origin. Google's script host is the only third-party origin and only on the sign-in and sign-up pages. | Same-origin cookies and CSRF behaviour as in U1. |
| Security headers (local) | The Vite **preview** server (serving the built `dist/`) sends all the headers below, set in `frontend/vite.config.ts` (`preview.headers`, with a small preview middleware for the two `Cache-Control` values). The Vite **dev** server sends only `Referrer-Policy` and `X-Content-Type-Options`: it cannot run under the strict script policy, because the React plugin injects an inline preamble and hot reload uses a websocket, and `Cache-Control` is not set on it. | The policy is tested on the build that would ship, before any host exists (NFR2.10, NFR2.11). |
| Security headers (production, design only) | The static host must send the same headers. A host that cannot set them is not acceptable for real data; the choice is the central controller's, with the same open decision as U1 (which host, which provider). | Real security headers come from the host, not the page; meta tags only cover the referrer. |
| Storage | None. No browser storage of tokens, passwords or data (NFR2.8). | Requirement. |
| Environments | `local` and `ci`, as U1. CI builds the frontend and runs its tests; it needs no Google client ID and no secret. | CI never touches hosted data (U1). |
| Build-time settings | `VITE_GOOGLE_CLIENT_ID` (optional; empty hides the Google button), added to `frontend/.env.example` as a placeholder with an empty default. `VITE_API_PROXY_TARGET` (existing). | A client ID is public by design, so it is a build setting, not a secret; the file in the repository holds no real value. |
| Infrastructure as code | None. | Nothing to provision. |
| Resource sizing | Developer laptop; production static hosting needs no compute. Size budget of the build: 300 KB first load (NFR5.3). | NFR5.3. |
| Cost | No new cost. MUI is open source (MIT). | None. |

### Headers the pages must carry

| Header | Value | Why |
|--------|-------|-----|
| `Content-Security-Policy` | One policy for the whole application (it is a single-page app with one HTML file, so the header cannot differ per page): `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`. When the build has `VITE_GOOGLE_CLIENT_ID` set, the build adds Google's sources to the same directives (script, frame, connect and style sources for Google's sign-in script) so one policy covers the whole app; without the setting the policy has no Google source at all. | Strict scripts. Styles allowed inline only because MUI's styling library injects them at runtime (decision in `nfr-design/security-design.md`, flagged to the central controller). Consequence of one policy: when Google is configured, its script host is allowed on every page, though the interface loads it only on the sign-in and sign-up pages. The exact Google sources are not fixed in this design; Code Generation reads Google's current documentation and records them, and the controller approves them. |
| `Referrer-Policy` | `no-referrer` for the whole application | The application has no need to send a referrer; covers the token pages (NFR2.10). |
| `X-Content-Type-Options` | `nosniff` | Stops content sniffing. |
| `Cache-Control` | `no-store` for the HTML page; long-lived immutable for hashed asset files; not set on the dev server | A stale page must not be served; hashed chunks never change. Two values need a small preview middleware that chooses by path. |

## Infrastructure Services

| Service | Role | Configuration | Notes |
|---------|------|---------------|-------|
| Vite dev and preview server | Local frontend host and header test bed | Headers above in `frontend/vite.config.ts`; proxy as in U1 | Production host is not decided here. |
| npm registry | Package source | Pinned by `package-lock.json`; `npm ci` in CI | MUI packages added by Code Generation after controller approval (NFR8.4). |
| Google sign-in script | Optional third-party sign-in | Loaded on demand on two pages; client ID from `VITE_GOOGLE_CLIENT_ID` | Off when unset. |
| GitHub Actions | CI | U1's workflow; the frontend stages are in `cicd-pipeline.md` | No change to secrets. |

## Shared Infrastructure

| Shared Resource | Owner Unit | Consumer Units | Access Boundary |
|-----------------|------------|----------------|-----------------|
| `frontend/vite.config.ts` (headers, chunking) | U12 after merge | U13 | The central controller approves changes; U13 adds no headers of its own. |
| `frontend/package.json` and lock file | U1 | U12, U13 | The central controller approves each new dependency (MUI family, `eslint-plugin-react`). |
| `frontend/.env.example` | U1 | U12, U13 | Add-only; a new setting has a placeholder. |
| `scripts/verify.sh` | U1 | all | The central controller owns changes; U12 requests the size-budget step in the frontend build stage. |

## Design decision to infrastructure

| Design decision | Infrastructure |
|-----------------|----------------|
| Size budget, route splitting (NFR5.3) | Build manifest enabled in `vite.config.ts`; size script run in `scripts/verify.sh` after `vite build` |
| Referrer, CSP, headers (NFR2.10, NFR2.11) | Header table above, set on the Vite preview server and checked there; production host later. NFR2.12 and NFR2.13 are met in code and tests, not by headers (the policy is a second layer for NFR2.12) |
| Google script (NFR2.11, NFR2.14) | `VITE_GOOGLE_CLIENT_ID` setting; extra policy sources on two pages |
| Memory-only tokens and no logging (NFR2.8, NFR3.9, NFR3.10) | No infrastructure; tests and lint |
| Dependencies (MUI, `eslint-plugin-react`) | `package.json` and lock file; `npm audit` at stage 10 |

## Known limits

| Limit | Owner | Closed by |
|-------|-------|-----------|
| Production host and its header support are not chosen | Central controller | Production checklist before any real document is stored |
| `style-src 'unsafe-inline'` weakens the style policy | Central controller | Nonce hardening if the host can set one per response |
| Header values for Google are from memory of Google's documentation and must be re-checked | Developer | Code Generation, against current Google documentation |

## Sources

- U1 `infrastructure-specification.md`, `cicd-pipeline.md`; `nfr-design/security-design.md`, `performance-design.md`, `logical-components.md`; `nfr-requirements/tech-stack-decisions.md`; `frontend/vite.config.ts`.

## Assumptions & Open Questions

- [assumption] Vite's preview server can send the headers through `preview.headers` and a small middleware for the two cache values; the dev server uses `server.headers` for the two light headers only.
- [assumption] Setting `VITE_GOOGLE_CLIENT_ID` is the only difference between a build with and without Google.
- Open, for the central controller: the production static host; whether to harden `style-src` with a nonce.

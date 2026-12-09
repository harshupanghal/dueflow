# CI/CD Pipeline — u12-web-app-core

**Collaborator:** aidlc-aws-platform-agent

U12 changes no stage order of U1's pipeline (`scripts/verify.sh` is the single definition of a good build, run locally and by the GitHub Actions workflow). It adds checks inside the frontend stages. There is still no deployment stage.

## Changes to the frontend stages

| Order (U1 numbering) | Stage | What U12 adds | Gate (fails the run if) |
|----------------------|-------|---------------|-------------------------|
| 11 | Frontend install | `npm ci` installs MUI, its styling packages and `eslint-plugin-react` from the lock file | Install fails or the lock file is out of date |
| 13 | Frontend lint, format, type-check | `eslint` now also runs `react/no-danger` and the console-data ban | Any finding |
| 14 | Frontend tests | Adds the unit's component, keyboard, contrast, polling and storage tests; all use the mock server | Any test fails |
| 15 | Frontend build | `vite build` with the manifest enabled, then the size script: sums the gzip size of the chunks for `/login` and `/cases` and compares with 300 KB | Over budget |
| 15b | Header check | After the build, a small script starts the preview server on `dist/`, requests the HTML page and one hashed asset, and asserts the header table in `infrastructure-specification.md` (policy text, referrer, nosniff and the two cache values) | A header is missing or different |
| 10b | Dependency audit (frontend) | `npm audit --omit=dev --audit-level=high` covers the new packages | Any high or critical finding. U1's allowlist file covers `pip-audit` only; this Unit adds no frontend allowlist, so a finding that has no fix is surfaced to the central controller, who may decide to add a reviewed allowlist then |

The header check is a separate step after stage 15, never part of stage 14, because the tests run before the build and the preview server serves only the built files. It is registered in `scripts/verify.sh` as stage `15b`, in the same style as the existing `10b`. The frontend half of the dependency audit is stage `10b` in `verify.sh`.

## Deployment strategy and rollback

None in this Unit. The build output is static files; a later deployment stage would publish them and roll back by republishing the previous build. Not designed further here.

## Environment promotion and secrets

- No promotion: local and CI only.
- CI needs no secret for this Unit. `VITE_GOOGLE_CLIENT_ID` is unset in CI, so the Google button is absent in the CI build and tests mock the script.

## Dependency approval gate

The MUI family and `eslint-plugin-react` are added to `frontend/package.json` only after the central controller has approved the Code Generation plan for this Unit. A pull request that adds any other dependency fails review.

## Sources

- U1 `cicd-pipeline.md`; `nfr-design/performance-design.md`, `security-design.md`; `infrastructure-specification.md` (this folder).

## Assumptions & Open Questions

- [assumption] The size script and the header check are small scripts in `frontend/` using only the Node standard library.
- The header check is its own step (15b), decided here.

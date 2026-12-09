# Project-Level Rules

> Project-specific specialisation and corrections. Loaded after `org.md` and
> `team.md` as strict-additive guidance.
> Populated by practices-discovery and the self-learning loop.
>
> Use sparingly: most teams don't need a project layer. Reach for it
> only when this specific project needs stable, durable guidance beyond the
> team practice (for example, package-specific release checks or an additional
> regression suite for a legacy component).

## Way of Working

<!-- Project-specific specialisation. Example: -->
<!-- This monorepo requires package-scoped branch names and a package owner -->
<!-- review in addition to the team's normal merge policy. -->
<!-- A project that merges into another branch than team.md names says so on its own line, read before team.md's: -->
<!-- - **Integration branch**: develop -->

## Walking Skeleton

<!-- Project-specific specialisation. Example: -->
<!-- The walking skeleton must exercise the legacy service adapter as well -->
<!-- as the new service boundary. -->

## Testing Posture

<!-- Project-specific specialisation. -->

## Guard Policy

<!-- Project-specific. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

<!-- Project-specific specialisation. -->

## Code Style

<!-- Project-specific specialisation. -->

## Tech Stack

<!-- Technology choices locked for this project. -->

## Decided

<!-- Decisions made in earlier stages that should not be re-asked. -->
<!-- Format: DECIDED: [decision] (Stage [slug], [date]) -->

## Scope Overrides

<!-- Custom scope rules for this project. -->

## Forbidden

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: - NEVER [behavior] (affirmed [date]) -->
<!-- Example: - NEVER throw exceptions across service layer boundaries (affirmed 2026-05-17) -->

- NEVER weaken tests just to make a build pass. (affirmed 2026-12-06)

- NEVER add dependencies, services, MCP servers or agents without explaining the need and trade-off. (affirmed 2026-12-06)

- NEVER commit secrets, `.env` files, real customer documents or unredacted personal or bank information. (affirmed 2026-12-06)

- NEVER change approved API contracts, domain states, data ownership or security boundaries without an explicit decision update. (affirmed 2026-12-06)

- NEVER send an outbound message automatically; every message needs human approval. (affirmed 2026-12-06)

- NEVER start Code Generation before the user approves requirements, architecture and contracts. (affirmed 2026-12-06)

- NEVER have multiple workers edit the same files concurrently. (affirmed 2026-12-06)

## Mandated

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: - ALWAYS [behavior] (affirmed [date]) -->
<!-- Example: - ALWAYS use Result<T,E> for fallible operations in service layer (affirmed 2026-05-17) -->

- ALWAYS keep the frontend and backend separate. (affirmed 2026-12-06)

- ALWAYS use typed request and response schemas and validate all external input. (affirmed 2026-12-06)

- ALWAYS use deterministic code for financial and date calculations. (affirmed 2026-12-06)

- ALWAYS keep business rules out of UI components and LLM prompts. (affirmed 2026-12-06)

- ALWAYS make every AI-generated factual claim traceable to evidence, expose uncertainty and abstain when necessary. (affirmed 2026-12-06)

- ALWAYS require human approval for money-affecting extracted values, outbound communication and sensitive case-state changes. (affirmed 2026-12-06)

- ALWAYS add or update tests with every behavior change. (affirmed 2026-12-06)

- ALWAYS use separate Git worktrees and branches for parallel changes, with one bounded task per worker. (affirmed 2026-12-06)

- ALWAYS have the central controller own product scope, architecture decisions and shared contracts. (affirmed 2026-12-06)

- ALWAYS isolate each tenant's data and files (multi-tenant workspaces). (affirmed 2026-12-06)

- ALWAYS meet 80% line coverage overall and 100% coverage on the money, date and approval rules before merge. (affirmed 2026-12-06)

- ALWAYS pass lint, type-check and tests in CI before merge. (affirmed 2026-12-06)

## Corrections

<!-- Project-specific corrections from human feedback. -->
<!-- Format: NEVER/ALWAYS [behavior] (learned [date]) -->
- ALWAYS keep platform/ free of imports from domain packages, and keep domain packages free of import cycles; new cycles are violations. (learned 2026-12-09) <!-- cid:261206-dueflow-mvp-plan:functional-design:17da9132311483c35045c225937061e76ee7dab19819fb68ac246a53d6adde00 -->
- ALWAYS keep routers free of database access (sqlalchemy and the ORM models); policy.py and transitions.py stay pure. (learned 2026-12-09) <!-- cid:261206-dueflow-mvp-plan:functional-design:7267b2d87e1bae8965d1e4e94017cc9002ced75205ea5e79fe3251288c4cd561 -->
- ALWAYS give each shared behaviour one owner; reuse it, never duplicate it per feature. (learned 2026-12-09) <!-- cid:261206-dueflow-mvp-plan:functional-design:6b62a101a27f50e1ec1b3cc6cb5a8fef0f8c8be96f2210e1ee23f044976492d9 -->
- ALWAYS keep frontend pages thin and organised by feature: a feature never imports another feature, only api/client.ts calls fetch, and components use the theme, never inline style blocks. (learned 2026-12-09) <!-- cid:261206-dueflow-mvp-plan:functional-design:e486c76a174620d643e64a83fb15480c65266634dbc7742e39678e614722dbf6 -->
- ALWAYS treat frontend permission checks (allowedActions, useCan) as UI visibility and interaction only; backend authorization is the authoritative security enforcement, so never rely on frontend checks for security. (learned 2026-12-09) <!-- cid:261206-dueflow-mvp-plan:functional-design:35270654da435d184dc98784822d1cda9b32155bba7a99ef7b5da9be411f8430 -->
- ALWAYS keep new and modified files within the size limits: pages 120 lines, UI components 200, other source files 300; tests, migrations and generated files are exempt. (learned 2026-12-09) <!-- cid:261206-dueflow-mvp-plan:functional-design:b602a86ae03e0b9d9b74fcfd3d25c365c5520595ae9e4f1840eb55d025f28593 -->
- NEVER edit scripts/structure-baseline.json to make a check pass; only a person approves an exception in scripts/structure-exceptions.json, with a reason and an approver. (learned 2026-12-09) <!-- cid:261206-dueflow-mvp-plan:functional-design:9999a8e458a327b057bbc454fd21458acac66546f622a4a724cf1edef815f2e9 -->

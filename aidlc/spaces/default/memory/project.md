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

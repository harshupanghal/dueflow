# Discovered Rules

Only hard constraints the human has stated (`.claude/CLAUDE.md` and the user's request).

## Mandated

- ALWAYS keep the frontend and backend separate.
- ALWAYS use typed request and response schemas and validate all external input.
- ALWAYS use deterministic code for financial and date calculations.
- ALWAYS keep business rules out of UI components and LLM prompts.
- ALWAYS make every AI-generated factual claim traceable to evidence, expose uncertainty and abstain when necessary.
- ALWAYS require human approval for money-affecting extracted values, outbound communication and sensitive case-state changes.
- ALWAYS add or update tests with every behavior change.
- ALWAYS use separate Git worktrees and branches for parallel changes, with one bounded task per worker.
- ALWAYS have the central controller own product scope, architecture decisions and shared contracts.
- ALWAYS isolate each tenant's data and files (multi-tenant workspaces).
- ALWAYS meet 80% line coverage overall and 100% coverage on the money, date and approval rules before merge.
- ALWAYS pass lint, type-check and tests in CI before merge.

## Forbidden

- NEVER weaken tests just to make a build pass.
- NEVER add dependencies, services, MCP servers or agents without explaining the need and trade-off.
- NEVER commit secrets, `.env` files, real customer documents or unredacted personal or bank information.
- NEVER change approved API contracts, domain states, data ownership or security boundaries without an explicit decision update.
- NEVER send an outbound message automatically; every message needs human approval.
- NEVER start Code Generation before the user approves requirements, architecture and contracts.
- NEVER have multiple workers edit the same files concurrently.

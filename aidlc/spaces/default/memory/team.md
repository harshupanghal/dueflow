# Team-Level Rules

> This team's affirmed practices and corrections. Loaded after `org.md` as
> strict-additive guidance.
> Populated by the practices-discovery affirmation gate. Edit at the gate,
> not directly.

## Way of Working

- **Integration branch**: main
- One `main` branch. Each unit of work is built on its own branch in a separate working copy (Git worktree), reviewed, then squash-merged into `main` as one commit named by the Bolt slug.
- One central controller owns scope, architecture decisions and shared contracts, and resolves integration conflicts. Workers never edit the same files concurrently.

## Walking Skeleton

- The first Unit is the thinnest working end-to-end slice: sign in, upload a case, extract, one deterministic check and one approval. It is verified before other Units start.
- The skeleton is checked with a recorded, human-authorized verification command, followed by the human's skeleton checkpoint approval.

## Testing Posture

- **Methodology**: custom
- **Ordering**: Write tests first for the deterministic rules (money, dates, validation, approvals), and write tests right after implementation for every other layer.
- **Methodology evidence**: The user chose the mixed approach (Q3 A). No code exists yet (greenfield). `.claude/CLAUDE.md` requires deterministic financial and date code and tests with every behavior change.
- Coverage floor before merge: 80% line coverage overall and 100% on the money, date and approval rules (Q4 A).
- AI evaluation results against the golden set are reported separately and never replace coverage.

## Guard Policy

<!-- Affirmed by the team. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless project.md or the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

- No deployment practice for now: the code runs locally and in CI only (Q5 A).
- The deployment approach is designed in Infrastructure Design and deployed only when the user asks.

## Code Style

- Use each language's standard formatter, linter and type checker, configured once the stack is approved (Q6 A).
- Lint, type-check and tests must pass in CI before merge.
- Typed request and response schemas, small single-purpose modules and thin controllers, as in `.claude/CLAUDE.md`.
- The stack itself is not decided here. See `evidence.md` for the unaffirmed preference.
## Forbidden

<!-- Team-specific forbidden patterns -->

## Mandated

<!-- Team-specific mandates -->

## Corrections

<!-- Self-learning loop appends here. -->

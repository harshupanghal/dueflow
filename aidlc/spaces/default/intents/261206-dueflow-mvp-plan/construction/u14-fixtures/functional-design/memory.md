<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-08T09:20:00Z — Read C10's `fixtures/<pack-id>/` as relative to `data/fixtures/packs/` because the person chose that location (Q1 A) and `data/fixtures/u1/` already exists.
- 2026-12-08T09:20:00Z — Reused U1's field-key pattern and UPPER_SNAKE rule-name style so ground truth lines up with U5 and U7 without a rename.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-12-08T09:20:00Z — No frontend-components.md: U14 is a `spec` Unit with no UI.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
- 2026-12-08T09:20:00Z — Put review state and hash in INDEX.yaml rather than in ground-truth.yaml so C10's ground-truth shape stays unchanged; cost is one extra file the controller must approve.
- 2026-12-08T09:20:00Z — Put the unreadable-field abstention in a non-money field (GRN number, pk03) so unconfirmed money values never block the checks the pack exists to test.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
- 2026-12-08T09:20:00Z — Retention values for real documents (12 months or 90 days after acceptance, 5 working days to delete) are my proposal; the person asked for a period but gave none.
- 2026-12-08T09:20:00Z — Rule names are provisional until U7 fixes its rule set; pk06 and pk07 expected outcomes depend on how U7 reports partial delivery and unit differences.

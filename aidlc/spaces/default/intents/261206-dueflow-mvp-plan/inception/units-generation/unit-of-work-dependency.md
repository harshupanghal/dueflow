# DueFlow MVP: Unit Dependencies

Topology only. This file says what can depend on what; it does not choose a build order or a critical path.

## Dependency graph

```mermaid
graph TD
  U1 --> U2
  U1 --> U3
  U1 --> U4
  U1 --> U7
  U1 --> U9
  U4 --> U9
  U2 --> U11
  U3 --> U11
  U1 --> U12
  U4 --> U5
  U5 --> U6
  U6 --> U8
  U7 --> U8
  U8 --> U10
  U9 --> U10
  U12 --> U13
  U14 --> U15
  U5 --> U15
  U8 --> U15
  U4 --> U11
  U5 --> U11
  U6 --> U11
  U7 --> U11
  U8 --> U11
  U9 --> U11
  U10 --> U11
```

Text fallback: U1 is the base for U2, U3, U4, U7, U9 and U12. U4 leads to U5, then U6, then U8 (with U7); U9 needs U1 and U4. U10 needs U8 and U9. U11 needs U2, U3 and U4 to U10. U13 needs U12. U15 needs U14, U5 and U8. U14 has no dependency.

## Edge block

```yaml
units:
  - name: u1-walking-skeleton
    kind: service
    depends_on: []
  - name: u2-identity-workspace
    kind: service
    depends_on: [u1-walking-skeleton]
  - name: u3-audit-log
    kind: service
    depends_on: [u1-walking-skeleton]
  - name: u4-case-intake
    kind: service
    depends_on: [u1-walking-skeleton]
  - name: u5-extraction
    kind: service
    depends_on: [u4-case-intake]
  - name: u6-value-review
    kind: service
    depends_on: [u5-extraction]
  - name: u7-validation-rules
    kind: library
    depends_on: [u1-walking-skeleton]
  - name: u8-exceptions-diagnosis
    kind: service
    depends_on: [u6-value-review, u7-validation-rules]
  - name: u9-email-delivery
    kind: service
    depends_on: [u1-walking-skeleton, u4-case-intake]
  - name: u10-draft-approval
    kind: service
    depends_on: [u8-exceptions-diagnosis, u9-email-delivery]
  - name: u11-case-lifecycle-retention
    kind: service
    depends_on: [u2-identity-workspace, u3-audit-log, u4-case-intake, u5-extraction, u6-value-review, u7-validation-rules, u8-exceptions-diagnosis, u9-email-delivery, u10-draft-approval]
  - name: u12-web-app-core
    kind: ui
    depends_on: [u1-walking-skeleton]
  - name: u13-web-review-approval
    kind: ui
    depends_on: [u12-web-app-core]
  - name: u14-fixtures
    kind: spec
    depends_on: []
  - name: u15-evaluation-harness
    kind: library
    depends_on: [u14-fixtures, u5-extraction, u8-exceptions-diagnosis]
```

## Integration points

| From | To | Integration | Contract owner |
|---|---|---|---|
| U12, U13 | backend Units | the versioned API contract (Contract Design); built against a mock server | central controller |
| U1 | all backend Units | module interfaces created in the skeleton (Case transitions, workspace context, audit write, purge) | central controller |
| U4, U5, U6, U7, U8, U9, U10 | U11 | idempotent `purge case` operation per component; Case begin and finish deletion | central controller |
| U2, U3 | U11 | permission checks for Owner-only actions; deletion records | central controller |
| U1 | U9, U10, U11 | Case operations: request transition, set send marker (contentVersion guard), record outcome, list stale markers; BuyerContact lookup comes from U4 | central controller |
| shared files (wiring, contract, migrations, hooks, frontend shell) | all Units | add-only registration points defined in U1; changes only through the central controller | central controller |
| U10 | U9 | message snapshot, approvalId, content hash, approver | central controller |
| U5 | Case reply (U4) | after U4 saves a reply, U5 registers the step that proposes a classification (job) and stores it through the Case reply operations; U4 never calls U5 | central controller |
| U6 | Case (U4, U11) | contentVersion bump and transition requests | central controller |
| U14 | U15 | pack and ground-truth file format | U14 |

## Parallel development opportunities

After U1 is verified and approved: U2, U3, U4, U7 and U12 have no edge between them and can be built at the same time, each in its own worktree, touching shared files only through the registration points. U9 waits for U4. After U4: U5. After U5: U6, and U15 once U14 and U8 are done. U13 can start as soon as U12 is done. U11 must wait for U2, U3 and U4 to U10. U14 writes no code and may start at any time, even before U1 is verified. The central controller chooses the build order and which worker takes each Unit in Construction and records the choice; this plan does not.

## Skeleton

U1 is the integrated slice. It runs before any other Unit that writes code (U14 writes only fixtures) because it creates the module layout and a thin working version of each piece on the path (sign in, upload, extract, one check, one approval, send into a local test mailbox), with the units above deepening it. Its real check is the Construction Verification Command you will choose before it is built.

## Sources

- `unit-of-work.md`, `components.md` dependency graph, ADR-007 and ADR-009, `team-practices.md`.

## Assumptions & Open Questions

- [assumption] Component call dependencies (components.md) and Unit dependencies differ: a Unit depends on another only when its code or tests need the other's code.
- [assumption] U7 can be developed against U1's interfaces with its own test data, without waiting for U6; U9 against U1's Case operations and U4's contacts.
- [assumption] U1's preconditions (approved stack, commands and verification command) are met before any Unit is built.
- None else.

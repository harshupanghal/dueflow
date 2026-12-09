# DueFlow MVP: Requirement-to-Unit Map

No user stories were produced in this plan, so rows are keyed by the functional requirement IDs from `requirements.md` (a requirement with sub-requirements is traced through its `FR{n}.{m}` IDs). Reached through: interface (the screens in U12 and U13 and the API contract).

Where U1 appears it builds only the thin version for the skeleton; the complete behavior belongs to the other Unit named on the row.

## Functional requirements

| ID | Units | Directories |
|---|---|---|
| FR1.1 | U1; U2 | u1-walking-skeleton; u2-identity-workspace |
| FR1.2 | U2 | u2-identity-workspace |
| FR1.3 | U2 | u2-identity-workspace |
| FR1.4 | U2 | u2-identity-workspace |
| FR1.5 | U2 | u2-identity-workspace |
| FR1.6 | U2 | u2-identity-workspace |
| FR2.1 | U2 | u2-identity-workspace |
| FR2.2 | U2; U12 | u2-identity-workspace; u12-web-app-core |
| FR2.3 | U2; U11 | u2-identity-workspace; u11-case-lifecycle-retention |
| FR3.1 | U4; U12 | u4-case-intake; u12-web-app-core |
| FR3.2 | U4; U10 | u4-case-intake; u10-draft-approval |
| FR3.3 | U3; U4 | u3-audit-log; u4-case-intake |
| FR4.1 | U1; U4 | u1-walking-skeleton; u4-case-intake |
| FR4.2 | U4 | u4-case-intake |
| FR4.3 | U4 | u4-case-intake |
| FR4.4 | U4 | u4-case-intake |
| FR4.5 | U4 | u4-case-intake |
| FR4.6 | U4 | u4-case-intake |
| FR5.1 | U2; U12 | u2-identity-workspace; u12-web-app-core |
| FR5.2 | U5; U6 | u5-extraction; u6-value-review |
| FR5.3 | U2; U3 | u2-identity-workspace; u3-audit-log |
| FR6.1 | U1; U5 | u1-walking-skeleton; u5-extraction |
| FR6.2 | U5 | u5-extraction |
| FR6.3 | U5 | u5-extraction |
| FR6.4 | U5 | u5-extraction |
| FR6.5 | U5 | u5-extraction |
| FR7.1 | U6 | u6-value-review |
| FR7.2 | U6; U13 | u6-value-review; u13-web-review-approval |
| FR7.3 | U6 | u6-value-review |
| FR8.1 | U1; U7 | u1-walking-skeleton; u7-validation-rules |
| FR8.2 | U7 | u7-validation-rules |
| FR8.3 | U7 | u7-validation-rules |
| FR8.4 | U7 | u7-validation-rules |
| FR8.5 | U6; U13 | u6-value-review; u13-web-review-approval |
| FR8.6 | U7 | u7-validation-rules |
| FR8.7 | U7 | u7-validation-rules |
| FR8.8 | U7 | u7-validation-rules |
| FR9.1 | U8 | u8-exceptions-diagnosis |
| FR9.2 | U8 | u8-exceptions-diagnosis |
| FR9.3 | U8 | u8-exceptions-diagnosis |
| FR9.4 | U8 | u8-exceptions-diagnosis |
| FR9.5 | U7 | u7-validation-rules |
| FR10.1 | U10 | u10-draft-approval |
| FR10.2 | U10 | u10-draft-approval |
| FR10.3 | U1; U10; U13 | u1-walking-skeleton; u10-draft-approval; u13-web-review-approval |
| FR10.4 | U1; U9 | u1-walking-skeleton; u9-email-delivery |
| FR10.5 | U9; U10 | u9-email-delivery; u10-draft-approval |
| FR10.6 | U9; U11 | u9-email-delivery; u11-case-lifecycle-retention |
| FR10.7 | U4; U5 | u4-case-intake; u5-extraction |
| FR11.1 | U11 | u11-case-lifecycle-retention |
| FR11.2 | U11 | u11-case-lifecycle-retention |
| FR11.3 | U6; U11 | u6-value-review; u11-case-lifecycle-retention |
| FR11.4 | U11 | u11-case-lifecycle-retention |
| FR12.1 | U3 | u3-audit-log |
| FR12.2 | U3 | u3-audit-log |
| FR12.3 | U3; U12 | u3-audit-log; u12-web-app-core |
| FR13.1 | U11 | u11-case-lifecycle-retention |
| FR13.2 | U11 | u11-case-lifecycle-retention |
| FR13.3 | U11 | u11-case-lifecycle-retention |
| FR13.4 | U11 | u11-case-lifecycle-retention |
| FR14.1 | U14 | u14-fixtures |
| FR14.2 | U14 | u14-fixtures |
| FR14.3 | U15 | u15-evaluation-harness |
| FR14.4 | U14 | u14-fixtures |
| FR15.1 | U12; U13 | u12-web-app-core; u13-web-review-approval |
| FR15.2 | U13 | u13-web-review-approval |
| FR15.3 | U13 | u13-web-review-approval |

## Non-functional requirements (cross-cutting)

| ID | Units | Directories |
|---|---|---|
| NFR1 | U2 | u2-identity-workspace |
| NFR2 | U2 | u2-identity-workspace |
| NFR3 | U3 | u3-audit-log |
| NFR4 | U15 | u15-evaluation-harness |
| NFR5 | U5; U13 | u5-extraction; u13-web-review-approval |
| NFR6 | U3 | u3-audit-log |
| NFR7 | U7 | u7-validation-rules |
| NFR8 | U1 | u1-walking-skeleton |
| NFR9 | U1 | u1-walking-skeleton |
| NFR10 | U9 | u9-email-delivery |
| NFR11 | U12; U13 | u12-web-app-core; u13-web-review-approval |
| NFR12 | U5 | u5-extraction |
| NFR13 | U11 | u11-case-lifecycle-retention |

Every Unit applies NFR1, NFR3, NFR6 and NFR7 through its own tests; the Unit named above owns the shared mechanism.

## Screens and who builds them

| Screen | Unit |
|---|---|
| S1 Sign in and sign up | U12 (minimal version in U1) |
| S2 Cases list, S3 New case | U12 |
| S4 Documents | U12 (minimal upload in U1) |
| S4a Case actions | U12 (backend in U11) |
| S5 Review values | U13 (minimal version in U1) |
| S5a Line matching | U13 |
| S6 Checks and exceptions | U13 (one check in U1) |
| S7 Drafts | U13 |
| S8 Approvals | U13 (minimal approval in U1) |
| S9 Timeline | U12 |
| S10 Settings | U12 |
| S11 Audit log | U12 |

## Implementation order within each Unit

For each Unit, tests for the deterministic and approval rules come first (practices), then the module, then the contract tests, then the isolation test for that Unit's data. U1 builds the repository layout and the contract skeleton first, then the thin path from sign-in to send.

## Coverage verification

All 67 FR sub-requirements and all 13 NFRs have at least one Unit. Every Unit has at least one row: U1 (FR1.1, FR4.1, FR6.1, FR8.1, FR10.3, FR10.4, NFR8, NFR9), U2, U3, U4, U5, U6, U7, U8, U9, U10, U11, U12, U13, U14, U15.

## Sources

- `requirements.md`, `unit-of-work.md`, `mockups.md` (screens S1-S11).

## Assumptions & Open Questions

- [assumption] NFRs are listed as cross-cutting rows so each has an owner of its shared mechanism.
- None else.

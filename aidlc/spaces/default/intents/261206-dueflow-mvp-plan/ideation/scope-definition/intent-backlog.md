# DueFlow MVP: Intent Backlog (proto-units)

Prioritised with MoSCoW. Proto-units are candidates only; Units Generation fixes the final split. Frontend and backend stay separate.

| ID | Proto-unit | Scope items | Priority | Depends on | Risk first? |
|----|-----------|-------------|----------|------------|-------------|
| PU1 | Tenancy, auth, roles, audit log (backend) | S1, S2, S12, S13 | Must | none | Yes: isolation is a security boundary |
| PU2 | Case and document intake, file storage (backend) | S3, S10 | Must | PU1 | |
| PU3 | Extraction and evidence model (backend) | S4, S5 | Must | PU2 | Yes: AI accuracy and money risk |
| PU4 | Deterministic validation rules (backend) | S6, S8, S9 | Must | PU3 | Yes: financial correctness |
| PU5 | Exception diagnosis and draft generation (backend) | S7, S11 (draft) | Must | PU4 | |
| PU6 | Approval workflow and email send (backend) | S11 (send), S12 | Must | PU1, PU5 | Yes: outbound communication |
| PU7 | Web UI: workspace, case, evidence review, approvals (frontend) | S1-S3, S5, S7, S11-S13 | Must | contracts from PU1-PU6 | |
| PU8 | Synthetic fixtures, ground truth and eval harness | S14, S15 | Must | PU3 interfaces | Yes: needed to prove gates |
| PU9 | Fresh-checkout commands and CI | S16 | Must | none | |

## Sequencing preference

Risk-first, then dependency-first: contracts and the evidence/extraction model are agreed before UI work; PU8 fixtures are built in parallel with PU3 so accuracy can be measured early. [assumption: user did not state a sequencing preference; confirm at approval]

## Deferred (Should/Could/Won't)

- Should: richer partial-delivery and credit-note handling beyond flagging; CSV import depth.
- Could: redacted real documents in the golden set (only if a design partner agrees before sign-off).
- Won't: see `scope-document.md` section 3.

## Sources

- `scope-document.md` and `scope-definition-questions.md` in this folder; [Q1]-[Q9].

## Assumptions & Open Questions

- [assumption] The sequencing preference above is the engineer's recommendation, not a stated user choice.
- Open: final unit boundaries and the unit dependency graph are settled in Units Generation.

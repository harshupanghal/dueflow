# U14 Fixtures: Functional Design Questions

Unit: u14-fixtures (synthetic invoice packs and ground truth). Four questions the approved documents do not settle. Everything else follows `contract-summary.md` C10 (pack format) and `requirements.md` FR14.1, FR14.2 and FR14.4.

## Q1. [Developer] Where do the packs live in the repository?

Context: contract C10 says `fixtures/<pack-id>/`, but the repository already has `data/fixtures/u1/` (the walking-skeleton files) and an empty `data/evals/`. The evaluation harness (U15) will read the packs from the path chosen here.

A. `data/fixtures/packs/<pack-id>/`, next to the existing `data/fixtures/u1/`, which stays untouched. C10's folder is read as relative to `data/fixtures/packs/`.
B. A new top-level `fixtures/<pack-id>/`, exactly as C10 is written.
C. `data/fixtures/<pack-id>/`, directly beside `u1/`.
X. Other (please specify)

[Answer]: A

## Q2. [Quality] Which 10 packs do we build?

Context: FR14.1 asks for 8 to 12 packs of 3 to 5 files that cover 8 scenarios, with Hindi text. A pack carries one `scenario` value in C10, so the 8 scenarios give 8 packs, and the rest are extra variants.

A. 10 packs: one per scenario (8), plus a Hindi clean match and a mixed English and Hindi quantity mismatch. Hindi text appears in 4 packs, so Hindi can be reported separately (NFR4).
B. 8 packs, one per scenario, with Hindi text added inside 3 of them (no extra Hindi-only packs).
C. 12 packs: two per scenario for the four highest-risk scenarios (quantity mismatch, price mismatch, partial delivery or split or partial payment, conflicting email), one each for the others, with Hindi in 4 of them.
X. Other (please specify)

[Answer]: A

## Q3. [Product] Who writes and signs off the ground truth?

Context: FR14.4 says ground truth is written by a person, not by the model under test. The extraction model never sees the ground-truth file. I can draft the invented documents and the expected values, but the file must be a human's statement.

A. I draft each pack and its `ground-truth.yaml`. You check every expected value against the documents and record your name in a `reviewedBy` field. A pack without it is not used by the evaluation.
B. You write every `ground-truth.yaml` yourself from the documents I draft. I only draft the documents.
X. Other (please specify)

[Answer]: A

## Q4. [Compliance] Where do redacted real documents go?

Context: FR14.2 allows redacted real documents only with the design partner's written permission, stored apart from the repository history. No real document exists today.

A. A folder outside the repository on each machine (path given by an environment variable), plus a committed `permissions.md` listing, for each document, only a label, its content hash and the date of the written permission. The folder is also listed in `.gitignore` as a second guard.
B. A separate private storage location owned by the central controller (not on developer machines); the repository holds only the same label and hash list.
X. Other (please specify)

[Answer]: B, with these requirements in the person's words: (1) store redacted real documents in access-controlled private storage, outside the Git repository and developer working directories; (2) require explicit written permission from the design partner before ingestion; (3) keep permissions.md in the repository with only document label, content hash and permission date; (4) never commit actual documents, original documents or sensitive metadata; (5) enforce least-privilege access, encryption at rest and in transit, and auditable access; (6) define retention periods and secure deletion procedures; (7) use synthetic fixtures for routine development and automated testing; (8) ensure real documents cannot accidentally enter CI artifacts, logs, backups accessible to unauthorized users, or Git history. Document the storage ownership, access process and compliance responsibilities.

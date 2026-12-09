# Security Requirements — u14-fixtures

Scope: the synthetic golden set (packs, generator, pack checks) and the handling of redacted real documents. U14 is a `spec` Unit: it has no running service, no user accounts and no tenant data, so sign-in, sessions and tenant isolation (NFR1) do not apply. What does apply is privacy of any real document (NFR3), safe handling of files that other code will open (NFR2), and retention (NFR13). Every requirement inherits an inception NFR ID and adds a sub-number. Targets come from `requirements.md` and the rules `BR1` to `BR5` in `functional-design/rules.md`.

## Secrets and supply chain (NFR2)

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR2.1 | No secret, token, key, real identifier or real contact detail appears in any pack, generator file, font file or register. The secret scan of `scripts/verify.sh` must cover `data/fixtures/` and pass; whether it does today is not yet verified, and Code Generation checks the scan's paths and asks the central controller to widen them if `data/` is excluded. The invented GSTIN pattern (`00SYNTH...`, BR2.2) must not be reported as a secret; if the scanner reports it, the central controller adds the pattern to the scan baseline once, with a comment, rather than loosening the scan. | `scripts/verify.sh` secret-scan stage is green with `data/fixtures/` included; a deliberate test string planted in a temporary file under `data/fixtures/` is reported by the scan (checked once at Code Generation, then not committed). |
| NFR2.2 | Each new package (`fpdf2`, `uharfbuzz`, `Pillow` and their dependencies) is pinned in the backend lock file and passes the dependency audit stage of `scripts/verify.sh`. They are installed only from the optional `fixtures` dev group, so the running backend does not carry them. | Lock file lists exact versions; the dependency-audit stage is green; a test imports none of them from `app/`. |
| NFR2.3 | The Devanagari font file has its licence text beside it (`data/fixtures/fonts/`) and its SHA-256 recorded in the same folder, so a swapped font is noticed. | Test: the recorded hash equals the file's hash; the licence file exists. |
| NFR2.4 | Generated PDFs contain no active content: no JavaScript, open action, launch action, embedded file or external link. Other code (the backend upload check, the extraction step) opens these files, and a golden-set file must never carry a payload. | Test over every committed PDF, reading its object tree with `pypdf` (not searching raw bytes, which compressed streams and page text could match by chance): no catalog or page entry named `/JavaScript`, `/JS`, `/OpenAction`, `/AA`, `/Launch`, `/EmbeddedFiles` or a `/URI` action. |
| NFR2.5 | The generator and the pack checks read documents only as data: no `eval`, no shell call, no network call, no write outside `data/fixtures/packs/`. | A test over the syntax tree of the generator and the check modules that fails on `eval`, `exec`, `subprocess` and network imports (the approved ruff configuration has no rule for this, see NFR7.2 in `tech-stack-decisions.md`); a test runs the generator in a temporary folder and checks it writes only there. |
| NFR2.6 | The ground-truth file is never uploaded to a case, passed to extraction or diagnosis, or written into a document (BR3.6). | Test: the packs' upload helper lists documents by the `documents` entries of the index and never includes `ground-truth.yaml`. |

## Privacy of real documents (NFR3)

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR3.1 | Every committed document is invented and marked (BR2.1); all identifiers come from the reserved patterns (BR2.2). Synthetic packs are the only data used for routine development, CI and automated tests (BR5.5). | Pack-check test over every document; CI configuration lists no path outside `data/fixtures/` as test input for the packs. |
| NFR3.2 | No real document, no copy of one, no hash of a stored one and no partner-identifying text is in the repository or its history. The register `data/fixtures/permissions.md` holds only label, content hash, permission date, and for a deleted one the deletion date and reason (BR5.3). The register's own hashes are not hashes of any file in the repository. | Register-shape test (rejects any other column); a test fails if the SHA-256 of any tracked file under `data/` equals a register hash. |
| NFR3.3 | Real documents live only in private storage owned by the central controller, with: access limited to named people with read-only rights; encryption at rest and in transit; every access recorded without document content; the access record reviewed at least monthly (BR5.4). | A checklist in `docs/quality/real-documents-procedure.md`, signed off by the central controller before the first real document is accepted (BR5.8). No real document is accepted without it. |
| NFR3.4 | A redacted real document is redacted in the content itself (not covered or hidden), for GSTIN, PAN, contact details and bank details, and a second person confirms it (BR5.2). | The procedure records both names and the date for each document in the private storage record (not in the repository). |
| NFR3.5 | The design partner's written permission names the evaluation of the documents with a hosted AI provider, because the evaluation sends document text to that provider. Without that wording, a real document is used only for human reading, never for an automated evaluation. The provider's terms must exclude training on the data (NFR3). | The procedure's permission checklist has this wording as a required line; the central controller confirms it per document. |
| NFR3.6 | An evaluation on real documents is a manual run inside the private environment that reads documents in place and writes aggregate scores only: counts and percentages, no values, no excerpts, no file names, no document-derived text in logs or error messages (BR5.5). This is a requirement on the harness (U15) as well; U14 states it and the procedure enforces it by approval. | U15 test over the report writer for real-document mode: no field value appears in its output; the procedure names who may start such a run. |
| NFR3.7 | Real documents never enter CI artifacts, logs, caches or backups readable by people without approval. CI has no access to the private storage, and no CI job mounts or downloads it. | Review rule recorded in the procedure; CI configuration contains no reference to the private storage location. |

## Retention and deletion of real documents (NFR13)

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR13.1 | A real document is deleted by the earliest of: permission withdrawn, 12 months after the permission date, 90 days after MVP acceptance (working values, BR5.6). Deletion completes within 5 working days of the trigger and covers the document, its ground truth, every copy and, on the same schedule, backups. | A register test with a controllable clock lists every `active` row past its 12-month date; the monthly access review includes that list. |
| NFR13.2 | Secure deletion removes the storage object and all its versions and destroys any per-object encryption key; the central controller confirms it and the register row becomes `deleted` with date and reason (BR5.3, BR5.6). | Register test: a `deleted` row has both a date and one of the four reasons; an `active` row has neither. |
| NFR13.3 | An overdue deletion is escalated to the central controller and recorded in the access record; it is never silently extended. Only the 12-month trigger can be computed from the register (its permission date), so it is the only one tested by code. The other triggers (permission withdrawn, 90 days after MVP acceptance, the 5-working-day limit, backup expiry) are checked by the monthly review against a checklist in the procedure, which also asks the controller for the withdrawal and acceptance dates. | Procedure checklist signed at each monthly review; the register test covers the 12-month trigger. |
| NFR3.8 | A suspected leak of a real document (found in the repository, a log, a CI artifact or an unauthorized place) is handled the same working day: use stops, the central controller is told, the item is removed everywhere including history where it was committed, a deletion row is recorded, and the design partner is informed as the permission requires (BR5.1, BR5.8). | The procedure has an incident section with these steps and a named owner; the central controller confirms it before the first real document. |

## Integrity of the golden set (NFR2, NFR4)

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR2.7 | Packs cannot change silently: the index hashes equal the files on disk, a changed pack loses its review (BR2.5, BR4.2, BR4.3), and only the central controller changes the pack set (BR4.4). | Pack-check test compares index hashes with disk; a test edits a temporary copy of a reviewed pack and sees it become `review-pending`. |

## Threats considered

| Threat | Handling |
|--------|----------|
| A real document is committed by mistake | Register-shape test, hash-equality test, marker test on every committed document (a document without the synthetic marker fails), secret scan, central controller reviews every change under `data/fixtures/` (BR4.4) |
| A real document leaks through CI artifacts, logs or a backup | NFR3.6 and NFR3.7; real documents are never in CI |
| A malicious or booby-trapped PDF enters the golden set | NFR2.4 active-content test; documents are generated, not downloaded |
| A swapped font or package carries a payload | NFR2.2 and NFR2.3: pinned versions, audit, font hash |
| The extraction model sees the expected answers | NFR2.6; ground truth is read by the harness only after the run (BR3.6) |
| A review is applied to changed content | NFR2.7 hash binding |
| A real document is sent to a provider without permission | NFR3.5 |
| A document outlives its permission | NFR13.1 to NFR13.3 |

## Sources

- `requirements.md` NFR2, NFR3, NFR4, NFR13, FR14.2; `contract-summary.md` C10; `functional-design/rules.md` BR1 to BR5 and `functional-spec.md` of this Unit.
- `nfr-requirements-questions.md` [Q1] (fpdf2, Pillow, committed font), [Q2] (generator beside the packs, checks in backend tests), [Q3] (100% on the check modules).
- Functional Design [Q4] (private storage and its eight requirements).
- U1 `security-requirements.md` for the secret scan, dependency audit and verification stages already in `scripts/verify.sh`.

## Assumptions & Open Questions

- [assumption] The list of PDF names in NFR2.4 is a working list; the pack check uses it as a deny-list and the central controller may extend it.
- [assumption] NFR3.5 (permission names evaluation with a hosted AI provider) is added here because the extraction step sends document text to a provider (NFR3); it is not stated in FR14.2.
- [assumption] The 12-month and 90-day periods and the monthly access review carry over from the Functional Design as working values; the central controller confirms them before the first real document.
- Open: if the secret scanner reports the invented GSTIN pattern, the central controller updates the scan baseline (a controller-owned file).
- Open: the private storage product and its location (central controller, Infrastructure Design); this document states only what it must provide.

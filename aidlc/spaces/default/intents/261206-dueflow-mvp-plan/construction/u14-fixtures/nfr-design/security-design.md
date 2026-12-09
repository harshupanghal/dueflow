# Security Design — u14-fixtures

How the security, privacy and retention requirements of `nfr-requirements/security-requirements.md` are met. U14 is a `spec` Unit: its parts are files, a generator, a package of pure check functions and a written procedure, not a running service. Only the security design applies to this kind (performance, scalability, reliability, observability and logical-components documents are tagged for service, ui and library Units). Design level only: names of modules and checks, no implementation code. No design question was needed: every choice is settled by `functional-design/` and by the answers [Q1] to [Q3] of NFR Requirements.

## Design principles

1. **Layers, so one failure is not a leak.** A real document is kept out by permission, redaction, private storage, the marker test, the register test, the secret scan and review by the central controller. Each layer is independent.
2. **Fail closed.** A pack that cannot prove its review, its marker or its hash is not used. A register row with an unknown column fails the check.
3. **Pure checks, thin readers.** Decision logic is pure functions over plain values (so 100% coverage is practical, NFR7.3); file reading is a small outer layer.
4. **Nothing from a document goes into output.** Checks print pack ids, document names and counts only.

## Building blocks

| Block | Where | Responsibility |
|---|---|---|
| Generator | `data/fixtures/packs/tools/` | Draws the documents of each pack from its definition, with the committed font, fixed dates and fixed seeds (NFR9.2). Writes only inside the folder it is given. Not part of the running application. |
| Check package `fixture_checks` | `backend/fixture_checks/` | Pure rule modules and readers, listed below. Outside `app/`, so it is not shipped with the application. |
| Pack-check tests | `backend/tests/fixtures_packs/` | Call the checks over the real packs and over small deliberately broken temporary packs (so every failure path is exercised). |
| Index and ground truth | `data/fixtures/packs/INDEX.yaml`, `<pack>/ground-truth.yaml` | Data only. |
| Register | `data/fixtures/permissions.md` | Label, content hash, permission date, deletion date and reason (BR5.3). |
| Procedure | `docs/quality/real-documents-procedure.md` | Permission checklist, redaction, access, retention, deletion, incident handling (BR5.8, NFR3.3 to NFR3.8, NFR13). |
| Private storage | outside the repository, owned by the central controller | Holds real documents and their ground truth. Chosen outside this Unit. |

### Modules of `fixture_checks`

| Module | Pure or reader | Checks |
|---|---|---|
| `money` | pure | Decimal parsing of amounts, line total, tax rounding half up to 2 decimals, totals (BR2.3). No `float`. |
| `dates` | pure | Date order and validity per pack (BR2.4). |
| `groundtruth` | pure | Shape, completeness, cited pages exist, rule names known, no fieldKey both value and abstention (BR3.1 to BR3.5). |
| `packset` | pure | Counts, scenarios, Hindi count, formats, file counts and sizes, folder and id (BR1.1 to BR1.5, NFR5.1). |
| `review` | pure | Pack hash from sorted file hashes; usable pack rule; voiding a review on change (BR4.1 to BR4.3, NFR2.7). |
| `identifiers` | pure | Synthetic marker present in the extracted text or metadata given to it; GSTIN, PAN, email patterns; and the repository-wide scan for GSTIN-shaped and PAN-shaped tokens that do not match the reserved patterns (BR2.1, BR2.2, NFR3.1, NFR3.2). |
| `pdfpolicy` | pure | The deny-list decision over a plain description of a PDF's features (see NFR2.4 below). All decision logic of the control sits here, so it is inside the 100% floor. |
| `imagepolicy` | pure | Signature and trailing-data rules for PNG and JPEG bytes (NFR2.4). |
| `uploads` | pure | The list of files to upload for a pack, taken only from the index's document list; never includes ground truth (NFR2.6). |
| `register` | pure | Strict register shape, state rules, rows past 12 months at a given date, and the change rule between two versions of the register (BR5.3, NFR3.2, NFR13). |
| `repoguard` | pure | Decides, from a list of tracked paths with their file signatures and hashes, whether any file is a document type outside the allowed locations or equals a register hash (NFR3.2). |
| `readers` | reader | Reads files and the git file list, computes hashes and file signatures, checks the font hash, and hands plain values to the pure modules. No decisions. |
| `pdfreader` | reader over `pypdf` | Converts a PDF into the plain feature description that `pdfpolicy` judges (names present, annotation and action types, action chains followed). No decisions. |

The 100% line and branch floor applies to every pure module above. `readers` and `pdfreader` hold only I/O and library calls and no decisions; they are covered by tests on temporary folders and built booby-trapped files, under the overall 80% floor. A test keeps them honest: a syntax-tree check fails if either contains a conditional that decides pass or fail (they may only return data). [assumption: the central controller may add them to the floor list.]

## Design per requirement

### Secrets and supply chain

| Requirement | Design |
|---|---|
| NFR2.1 no secret or real identifier | Every committed text is invented. The synthetic GSTIN, PAN and email patterns of BR2.2 are matched by `identifiers`; a value outside them fails. The secret scan stage covers `data/fixtures/`. At Code Generation the scan's path scope is read once, and a planted test string in a temporary file under `data/fixtures/` must be reported; if `data/` is excluded the central controller is asked to widen it. If the scanner flags the invented GSTIN form, one baseline entry with a comment is requested, never a looser scan. |
| NFR2.2 pinned, audited packages | New packages sit in the optional `fixtures` extra, are pinned in `backend/requirements.lock` and pass the dependency audit stage. A test checks that no module under `backend/app/` imports `fpdf`, `uharfbuzz` or `PIL`, so the application code never needs them. Because the project has one lock file that compiles `dev` and `fixtures` together, whether the packages reach a production image depends on how that image installs: the design requires that it installs with no extras, which Infrastructure Design confirms (stated as an assumption below, not verified here). |
| NFR2.3 font provenance | The font folder holds the font, its licence text and a one-line hash file. `readers` computes the font's SHA-256 and a pure comparison in `review` decides; the generator runs the same comparison before drawing and refuses on a difference. |
| NFR2.4 no active content | `pdfreader` opens each PDF with `pypdf` and walks the structure, not the raw bytes, following indirect references and every action chain (`/Next`) with a cycle guard and a depth limit; a file it cannot fully walk is reported as unsafe. It hands `pdfpolicy` a plain description, and `pdfpolicy` refuses on: a catalog `/OpenAction`, `/AA` or `/AcroForm` (with or without XFA); a `/JavaScript`, `/EmbeddedFiles` or `/RichMedia` entry; any page or form-field `/AA`; any annotation of type FileAttachment, RichMedia, Movie, Sound or Screen; any action of type JavaScript, Launch, URI, SubmitForm, ImportData, GoToR, GoToE, Rendition or Named other than the page-navigation names; an `/Encrypt` entry. Image documents: `imagepolicy` requires that the file signature matches the extension and that no bytes follow the PNG end chunk or the JPEG end marker (a file that is also another format is refused). Tests run on tiny booby-trapped PDFs and images built in a temporary folder, one per refusal, so each refusal is proved to fire. |
| NFR2.5 generator and checks read data only | An import-and-call test parses the syntax tree of the generator and of `fixture_checks` and fails on `eval`, `exec`, `compile`, `__import__`, `os.system`, `os.popen`, and on imports of `subprocess`, `multiprocessing`, `ctypes`, `importlib`, `socket`, `ssl`, `urllib`, `http`, `ftplib`, `smtplib`, `requests`, `httpx` and `aiohttp`. A second test runs the generator against a temporary folder and compares the folder listing before and after to prove it writes nowhere else. |
| NFR7.2 pure checks | A syntax-tree test fails if a pure module imports `os`, `sys`, `pathlib`, `io`, `shutil`, `tempfile`, `time`, `random`, `secrets`, `pypdf` or `PIL`, or calls `open`, `datetime.now`, `date.today` or `datetime.today`. Only `readers` and `pdfreader` may touch files or libraries, and only they may read the clock source; the date a rule needs is always a parameter. |

### Isolation of ground truth and integrity of the golden set

| Requirement | Design |
|---|---|
| NFR2.6 ground truth never reaches the model | The index lists, for every pack, its document names and their hashes separately from `ground-truth.yaml`. The `uploads` module returns "the files to upload for a pack" from that document list only. A test asserts that every name in a pack's upload list is a hashed document entry of the index, that none is `ground-truth.yaml` under any name or equals its hash, and that nothing else is listed. That the harness (U15) takes the ground truth only through a second, separate call used after the run is U15's test, which U14 requires. |
| NFR2.7 packs cannot change silently | The pack hash is the SHA-256 of the text made of one line per file, sorted by relative path (forward slashes, byte order): `<path>` TAB `<file SHA-256>` NEWLINE (line feed only), over the documents and `ground-truth.yaml`. A golden-value test fixes the exact construction on a small made-up pack, because U15 recomputes it. The index stores it as `reviewedHash`. `review` recomputes it; a mismatch makes the pack `review-pending`. A test edits a temporary copy of a reviewed pack (one byte in a document, then one value in ground truth) and expects `review-pending` both times. Changing the pack set is a controller change (BR4.4). |

### Privacy of real documents (defence in depth)

| Layer | Design | Requirement |
|---|---|---|
| 1 Permission | The procedure's checklist requires the written permission to name the document set, the purpose, evaluation with a hosted AI provider, the retention period and who may withdraw. The central controller keeps it outside the repository. No row is added to the register without it. | NFR3.5, BR5.1 |
| 2 Redaction | Content-level redaction of GSTIN, PAN, contacts and bank details; a second named person confirms; both names and the date are recorded in the private storage record, not in the repository. | NFR3.4, BR5.2 |
| 3 Private storage | Owned by the central controller; read-only access for named people; encryption at rest and in transit; per-access record without content; monthly review by the controller. The product and its location are chosen by the controller; the design states what it must provide. | NFR3.3, BR5.4 |
| 4 No real data in routine work | CI and tests read only `data/fixtures/`. CI has no credentials for the private storage and no job references its location. A test fails if any CI configuration sets a pack-root setting to anything other than `data/fixtures/packs`. The further check that no CI configuration file mentions the storage location name needs that name, which exists only when the controller picks the storage. BR5.8's precondition for the first real document is therefore widened here: the procedure must name the storage location variable and this test must exist and pass before the first real document is accepted. | NFR3.1, NFR3.7, BR5.5 |
| 5 Evaluation in place, aggregate only | A real-document run is manual, started by an approved person inside the private environment. The harness (U15) takes the pack root as a setting and writes only counts and percentages. U14 supplies the requirement; U15 supplies the test that its real-document report contains no field value, excerpt or file name. | NFR3.6, BR5.5 |
| 6 Repository guards | These cut the chance of an accident; they are not proof against a person who deliberately forges a marker, which only the controller's review (f) covers. (a) Register shape: a markdown table with exactly the columns label, content hash, permission date, state, deletion date, deletion reason; anything else fails. (b) Hash test over the whole repository: no tracked file anywhere (from the git file list, any name or extension) has a SHA-256 equal to a register hash. (c) Marker test: every document under `data/fixtures/packs/` carries the synthetic marker. For text PDFs it is checked in the extracted text. For scanned PDFs and images it is drawn into the pixels by the generator, and recorded in the file's metadata (PDF `/Subject`, PNG text chunk, JPEG comment), which the test reads; a pack file with no metadata marker fails. A pack folder may hold only the files the index lists for it plus `ground-truth.yaml`; an extra file fails. (d) Path guard over the whole repository: a tracked file whose content signature (first bytes, not its name) is PDF, PNG, JPEG, TIFF, GIF, or a zip-based office format must be inside `data/fixtures/packs/<pack>/`, `data/fixtures/u1/`, the font folder, or an explicit allowlist the controller keeps; a renamed `.dat` or `.txt` PDF is caught by its signature. (e) Token scan over all tracked text: any token shaped like a GSTIN (15 characters, state code, PAN, entity, Z, check) or a PAN that does not match the reserved synthetic patterns fails, so a plain-text document with real identifiers is caught anywhere; known false positives go on a controller-kept allowlist. A real document that is plain text with no identifiers is the residual risk, covered by (f). (f) The secret scan, and the central controller reviews every change under `data/` and every new file type (BR4.4). | NFR3.2, BR5.3 |
| 7 Retention and deletion | See below. | NFR13 |
| 8 Incident handling | See below. | NFR3.8 |

### Retention, deletion and incidents

| Requirement | Design |
|---|---|
| NFR13.1 retention triggers | `register` has a pure function `rows_past_retention(rows, today)` returning `active` rows whose permission date plus 12 months is before `today`; the date comes in as a parameter, so the test controls the clock. Triggers that arrive as events (permission withdrawn, redaction defect found, project ended, 90 days after MVP acceptance) are acted on when they happen, not at the next monthly review: on receiving one the controller opens a deletion entry in the private storage's access record with its due date (trigger date plus 5 working days) and starts deletion at once. The monthly review is the backstop that catches a missed trigger: it lists rows past 12 months, past a stated trigger, or past a due date, and records the review date and result. This is how the 5-working-day limit is met by a person, not by a schedule alone. The verification command also runs `rows_past_retention` with today's date: it prints a warning for a row within 30 days of its 12-month date and fails for a row past it, so a missed date shows up in CI the next day. |
| NFR13.2 secure deletion | Procedure steps: remove the storage object and all versions; destroy the per-object key where the storage supports it; expire or purge backups on the same schedule; the controller confirms in writing; the register row becomes `deleted` with the deletion date and one of four reasons: `permission-withdrawn`, `retention-ended`, `redaction-defect`, `project-ended`. In one snapshot, `register` enforces that a `deleted` row has both fields and an `active` row has neither. Between two versions, a pure function `register_change_ok(old, new)` enforces that no label is removed or reused, that a `deleted` row is unchanged, and that no row goes from `deleted` to `active`; CI runs it against the register of the target branch. |
| NFR13.3 overdue deletion | The monthly review lists overdue rows (past 12 months or past a stated trigger by more than 5 working days); each is escalated to the controller and noted in the access record. Never silently extended. |
| NFR3.8 incident | Steps in the procedure: stop using the item; tell the central controller the same working day; remove it from the place it was found, and from history where it was committed (a history rewrite is done by the controller, never by a worker); also remove it from forks, local clones, open pull request diffs and branches, CI caches and artifacts, and any log or chat where it was pasted, and ask each holder to confirm; record a `deleted` register row if it was a registered document, or an incident entry in the access record if it was not; inform the design partner as the permission requires; add a check that would have caught it. Named owner: the central controller. |

### Output hygiene

| Requirement | Design |
|---|---|
| NFR12.1 (carried from the stack decisions) | Check functions return structured results with pack id, rule id and counts; the reporting layer prints those fields only. A test feeds a pack containing a unique canary string in one document and asserts the string never appears in any output or exception message. |

## Failure behaviour

| Failure | Behaviour |
|---|---|
| A pack check fails in CI | The verification command stops; nothing is merged. |
| The index and the disk disagree | The pack is reported as not usable; the harness skips it and reports why. Never treated as passed. |
| The font hash differs | The generator refuses to run. |
| A PDF cannot be fully walked | `pdfreader` reports it as unsafe and `pdfpolicy` refuses it, never as safe. |
| The register cannot be parsed | The register check fails; no real-document run starts. |

## Sources

- `nfr-requirements/security-requirements.md` (NFR2.1 to NFR2.7, NFR3.1 to NFR3.8, NFR13.1 to NFR13.3) and `tech-stack-decisions.md` (NFR7.1 to NFR7.3, NFR9, NFR12.1, package choices and the controller-owned change list).
- `functional-design/rules.md` (BR1 to BR5) and `functional-spec.md` (workflows W1 to W6, pack checks).
- `contract-summary.md` C9 and C10 (pack and ground-truth shape).
- `nfr-requirements-questions.md` [Q1] to [Q3].

## Assumptions & Open Questions

- [assumption] The `pypdf` structure names used in the `pdfreader` design are those of the PDF specification; the exact attribute access in `pdfreader` is settled at Code Generation against the pinned `pypdf` version.
- [assumption] The pack hash line format (path, TAB, SHA-256) is this design's choice; U15 reads the stored `reviewedHash` and recomputes it with the same format, which the central controller confirms because U15 depends on it.
- [assumption] The CI-configuration test for the private storage variable name needs that name, which exists only once the controller picks the storage; until then the test is written against a placeholder name in the procedure.
- Open: the private storage product, location and access list (central controller, Infrastructure Design).
- [assumption] A production image installs the backend with no extras; Infrastructure Design confirms it (NFR2.2).
- [assumption] The metadata marker for scanned and image documents is an accident guard, not a forgery guard (layer 6).
- Open: the shared-file changes requested from the central controller at Code Generation, now complete: (1) `backend/pyproject.toml`: a `fixtures` extra; `include = ["app*", "fixture_checks*"]` in `[tool.setuptools.packages.find]` so the package is importable like `app`; `fixture_checks` in `[tool.coverage.run] source`; (2) `backend/requirements.lock` regenerated; (3) `scripts/verify.sh`: `--extra fixtures` in the stage-3 compile and install; stage 8 becomes `pytest tests/u1 tests/fixtures_packs ... --cov=app --cov=fixture_checks`; the generator path added to the ruff and mypy runs; a secret-scan baseline entry if needed; (4) `backend/coverage-floor-modules.txt`: one line per pure module in the same form as the existing lines (a path relative to `backend/`): `fixture_checks/money.py`, `fixture_checks/dates.py`, `fixture_checks/groundtruth.py`, `fixture_checks/packset.py`, `fixture_checks/review.py`, `fixture_checks/identifiers.py`, `fixture_checks/pdfpolicy.py`, `fixture_checks/imagepolicy.py`, `fixture_checks/uploads.py`, `fixture_checks/register.py`, `fixture_checks/repoguard.py`, and `scripts/coverage_floor.sh` checked to handle a package besides `app`.
- Carried requirements: NFR7.3 (the floor) is met by the list in (4); NFR12.1 (output hygiene) by the canary-string test above. Both are requirements of `tech-stack-decisions.md` and are covered here although they are not in the traceability list, which follows `security-requirements.md`.

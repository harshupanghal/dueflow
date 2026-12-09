# Code Generation Plan — u14-fixtures

## Summary

- Builds: the golden set of 10 invented invoice packs with a generator, the `fixture_checks` package that guards them, and the register and procedure for redacted real documents.
- Touches: new `backend/fixture_checks/`, `backend/tests/fixtures_packs/`, `data/fixtures/packs/` (index, 10 packs, generator), `data/fixtures/fonts/`, `data/fixtures/permissions.md`, `docs/quality/real-documents-procedure.md`; and five controller-owned shared files (Step 11).
- Tests: about 90 tests (pytest), from 5 to 8 per module plus boundary, determinism, booby-trapped-file and whole-pack tests; the pure check modules are held to 100% line and branch coverage.

## Assumptions

Nothing upstream is added beyond the approved design. Two points depend on your decision at this approval:

- The Devanagari font (Noto Sans Devanagari, SIL Open Font Licence) must be downloaded once from its upstream project (Step 6). This is the only network download; the file, its licence text and its SHA-256 are then committed. If you prefer to supply the font file yourself, say so and Step 6 uses your file.
- The five shared-file changes in Step 11 are controller-owned. Approving this plan is your approval, as central controller, of exactly those changes and no others.

## Testing contract

Methodology custom: tests are written first for the deterministic rules (money, dates, ground-truth validation, review hash, register, PDF and image policy, repository guard, upload list), and right after implementation for every other layer (identifiers scan wiring, pack-set checks, readers, generator, whole-pack checks). Strategy standard, scope classic: 5 to 8 tests per module, key boundaries, existing suite stays green, 80% overall, 100% on the pure modules listed in Step 11.

## Implementation steps

Requirement mapping: FR14.1, FR14.2, FR14.4; NFR2.1 to NFR2.7, NFR3.1 to NFR3.8, NFR4.1, NFR4.2, NFR5.1, NFR5.2, NFR7.1 to NFR7.3, NFR9.1, NFR9.2, NFR12.1, NFR13.1 to NFR13.3; rules BR1.1 to BR5.8 of `functional-design/rules.md`.

- [x] **Step 1: Project structure.** Create `backend/fixture_checks/` (package, `__init__.py`, empty modules named in `nfr-design/security-design.md`: `money`, `dates`, `groundtruth`, `packset`, `review`, `identifiers`, `pdfpolicy`, `imagepolicy`, `uploads`, `register`, `repoguard`, `readers`, `pdfreader`), `backend/tests/fixtures_packs/`, `data/fixtures/packs/tools/`, `data/fixtures/fonts/`, `data/fixtures/packs/`. Traces: NFR9.1.
- [x] **Step 2: Test runner ready.** Add the optional `fixtures` extra (`fpdf2`, `uharfbuzz`, `Pillow`) and the package and coverage settings to `backend/pyproject.toml` (shared file, see Step 11), install into the existing backend virtual environment, and confirm the unit-scoped command of `unit-test-instructions.md` runs (collects zero tests, exits cleanly). Traces: NFR9.1, NFR2.2.
- [x] **Step 3: Tests first, then code, for the deterministic rules.** For each module, write its failing tests, then the minimal code to pass, then tidy while green:
  - `money` (Decimal parsing, line total, tax rounding half up to 2 decimals including 20.979 to 20.98, totals; BR2.3, NFR7.1);
  - `dates` (BR2.4);
  - `groundtruth` (shape, every printed field listed, cited pages exist, rule names known, no key in both values and abstentions; BR3.1 to BR3.5);
  - `review` (pack hash from sorted `<path> TAB <sha256>` lines with a golden-value test, usable-pack rule, review voided by change, font hash comparison; BR4.1 to BR4.3, NFR2.3, NFR2.7);
  - `register` (strict shape, state rules, `rows_past_retention` with a clock parameter, `register_change_ok(old, new)`, four deletion reasons; BR5.3, NFR3.2, NFR13.1, NFR13.2);
  - `pdfpolicy` and `imagepolicy` (deny-list over plain feature descriptions; signature and trailing-data rules; NFR2.4);
  - `uploads` (list from the index only, never ground truth; NFR2.6);
  - `repoguard` (document types by content signature outside allowed places, register-hash equality; NFR3.2).
- [x] **Step 4: Code, then tests, for the other modules.** `identifiers` (synthetic marker, reserved GSTIN, PAN and email patterns, repository-wide token scan; BR2.1, BR2.2, NFR3.1), `packset` (counts, scenarios, Hindi count by Devanagari characters, formats, sizes, folder names; BR1.1 to BR1.5, NFR5.1), `readers` (file reading, hashing, git file list, font hash, no decisions), `pdfreader` (`pypdf` walk that follows references and action chains with a cycle guard and depth limit, returns plain data; NFR2.4). Tests on temporary folders and on small booby-trapped PDFs and images built in the test, one per refusal.
- [x] **Step 5: Boundary tests.** Syntax-tree tests: pure modules import no file, clock, random or library modules and call no `open`; the generator and the check package call no `eval`, `exec`, `compile`, `__import__`, `os.system`, `os.popen` and import no process, network or dynamic-import module; money code has no `float`; the reader modules return data and raise no policy errors; `app/` imports none of `fpdf`, `uharfbuzz`, `PIL`. Traces: NFR2.2, NFR2.5, NFR7.1, NFR7.2.
- [x] **Step 6: Font.** Download Noto Sans Devanagari Regular once (SIL Open Font Licence) into `data/fixtures/fonts/`, with its licence text and a one-line SHA-256 file. Traces: NFR2.3.
- [x] **Step 7: Generator** in `data/fixtures/packs/tools/`: a `money` module (Decimal only), the 10 pack definitions of the catalogue in `functional-design/functional-spec.md` (scenario, parties, lines, dates, defect, email text), a text-PDF renderer (`fpdf2` with `uharfbuzz` shaping, fixed creation date and metadata, the synthetic marker on every page and in the PDF subject), a scan and image renderer (`Pillow`: 150 dpi raster, fixed-seed skew, noise and one stain, marker in the pixels and in PDF subject, PNG text chunk or JPEG comment), CSV and email text writers (marker as first line), a ground-truth emitter that lists every printed field with document and page, the expected exceptions and abstentions of the catalogue, and an index writer. It refuses to run when the font hash differs, and writes only inside the folder it is given. Traces: FR14.1, BR1.1 to BR3.5, NFR9.2.
- [x] **Step 8: Generate the packs.** Run the generator into `data/fixtures/packs/`: 10 pack folders (`pk01-clean-match-en` to `pk10-quantity-mismatch-mixed`), each with 3 to 5 documents and `ground-truth.yaml`; `INDEX.yaml` with every pack at `review-pending` and no `reviewedBy`; `README.md` with the generator command. The packs are not signed off here: sign-off is yours (BR4.1). Traces: FR14.1, FR14.4.
- [x] **Step 9: Whole-pack tests.** Run every check over the real packs: counts and scenarios, Hindi in at least 4 packs, formats (scanned PDF, PNG, CSV, email text each present), arithmetic and dates recomputed, ground truth complete and cited pages exist, markers and reserved identifiers, active-content and image checks on every committed file, index hashes equal disk, upload lists, regeneration twice into temporary folders gives identical hashes, canary-string output test. Traces: BR1 to BR4, NFR2.4, NFR2.6, NFR2.7, NFR4.1, NFR5.2, NFR9.2, NFR12.1.
- [x] **Step 10: Register and procedure.** Create `data/fixtures/permissions.md` (the empty register with its fixed columns) and `docs/quality/real-documents-procedure.md`: ownership by the central controller; permission checklist naming hosted-AI evaluation, purpose, retention and who may withdraw; content-level redaction and second-person check; private storage requirements (named read-only access, encryption at rest and in transit, access record reviewed monthly); in-place aggregate-only evaluation; retention (12 months, 90 days after MVP acceptance, withdrawal) with event-driven deletion due in 5 working days and the monthly backstop; secure deletion; incident handling; the storage-location variable that the CI test must find before the first real document. Traces: FR14.2, BR5.1 to BR5.8, NFR3.3 to NFR3.8, NFR13.
- [x] **Step 11: Shared files (controller-owned; approved only by this plan).** (1) `backend/pyproject.toml`: the `fixtures` extra, `fixture_checks*` in package discovery, `fixture_checks` in coverage `source`; (2) `backend/requirements.lock`: regenerated with `--extra fixtures`; (3) `scripts/verify.sh`: `--extra fixtures` in the stage-3 compile, sync and lock check, stage 8 runs `tests/u1 tests/fixtures_packs` with `--cov=app --cov=fixture_checks`, the generator path added to the ruff and mypy runs, and a daily-style retention warning step is not added (the retention check runs inside the test run); (4) `backend/coverage-floor-modules.txt`: `fixture_checks/money.py`, `dates.py`, `groundtruth.py`, `packset.py`, `review.py`, `identifiers.py`, `pdfpolicy.py`, `imagepolicy.py`, `uploads.py`, `register.py`, `repoguard.py`; (5) a secret-scan baseline entry only if the scan reports the invented GSTIN form after the scan's path scope has been read once and a planted test string was seen to be reported. No other shared file is touched. Traces: NFR2.1, NFR2.2, NFR7.3, NFR9.1.
- [x] **Step 12: Check.** Run the Unit's test command, the per-module 100% floor, `ruff`, `mypy --strict` including the generator path, and the secret scan; run `scripts/verify.sh` when Docker is available. Report any shortfall instead of relaxing a target. Traces: NFR7.3, NFR9.1.
- [x] **Step 13: Documentation and records.** `code-summary.md`, `unit-test-instructions.md` kept as written, `traceability.json`, and the Unit's `source-manifest.json` listing every created or changed path.

## Out of scope

The evaluation harness (U15), sign-off of ground truth (yours), real documents, the private storage product, the minor items the reviewers left open in earlier stages (traceability entries for NFR12.1 and NFR7.3 in NFR Design, a scheduled retention job, a bounded rule for the reader modules): the third is built as stated in Step 5; the first two are noted in `code-summary.md` for you to decide.

## Sources

- `functional-design/` (`functional-spec.md`, `rules.md`, `entities.md`), `nfr-requirements/`, `nfr-design/security-design.md`, `contract-summary.md` C9 and C10, `unit-of-work.md`.
- `aidlc engine testing-posture render` (methodology custom, strategy standard).
- NFR Requirements answers [Q1] to [Q3] and Functional Design answers [Q1] to [Q4].

## Testing Contract

```json
{
  "version": 1,
  "methodology": "custom",
  "source": "team",
  "ordering": "Write tests first for the deterministic rules (money, dates, validation, approvals), and write tests right after implementation for every other layer.",
  "scope": "classic",
  "test_strategy": "standard",
  "project_type": "greenfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "- **Methodology**: custom\n- **Ordering**: Write tests first for the deterministic rules (money, dates, validation, approvals), and write tests right after implementation for every other layer.\n- **Methodology evidence**: The user chose the mixed approach (Q3 A). No code exists yet (greenfield). `.claude/CLAUDE.md` requires deterministic financial and date code and tests with every behavior change.\n- Coverage floor before merge: 80% line coverage overall and 100% on the money, date and approval rules (Q4 A).\n- AI evaluation results against the golden set are reported separately and never replace coverage."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "custom",
    "runner_step": "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
      "Custom ordering - Write tests first for the deterministic rules (money, dates, validation, approvals), and write tests right after implementation for every other layer.",
      "Implementation and tests - preserve that exact ordering; do not convert it to layer-local TDD.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:9efa75d31873039470ebb433d8581757ac035c9a8ce08e99b956c4f20d5d9885",
  "contract_sha256": "sha256:76501edeb8fa01f567c6d4cf37505d2c3d4f679829ede95dfa21eae5893f3629"
}
```

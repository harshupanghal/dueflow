# Technology Stack Decisions — u14-fixtures

U14 uses the approved stack (Python 3.12, `pytest`, `ruff`, `mypy` strict, `pypdf`, `pyyaml`, `scripts/verify.sh`). Decided with you in `nfr-requirements-questions.md` (Q1 to Q3). Each new dependency has its need and trade-off stated, as the project rules require. Versions are pinned in the backend lock file when Code Generation installs them.

## Requirements this stack must meet

| ID | Requirement | Check |
|----|-------------|-------|
| NFR4.1 | The golden set supports the AI quality gates: at least 8 usable (reviewed, unchanged) packs, every scenario covered, Hindi packs identifiable so Hindi can be reported separately, and ground truth complete for every printed field (BR1.1 to BR1.3, BR3.2, BR4.2). | Pack-check test; the evaluation harness (U15) refuses to call the gate passed with fewer than 8 usable packs. |
| NFR4.2 | Ground truth is human-written and signed off; the model under test never receives it (BR3.6, BR4.1). | Pack-check test of the sign-off fields; upload-helper test (NFR2.6). |
| NFR5.1 | Every pack stays within the case limits of the product so measured extraction time is representative: 3 to 5 files, each at most 10 MB; working targets: each document at most 1 MB and the whole golden set at most 20 MB in the repository. | Pack-check test on file count and sizes. |
| NFR5.2 | Generating all packs takes at most 60 seconds and running all pack checks at most 30 seconds on the CI machine, so they do not slow `scripts/verify.sh` noticeably. | Timing assertion in the generator test and a note in the verification output; a breach is reported, not silently ignored. |
| NFR7.1 | All money and quantity arithmetic in the generator's money module and in the check modules uses `Decimal` and the one rounding rule (round half up to 2 decimals, the rule U7 documents); never binary floating point (BR2.3). Ruff has no rule that bans `float`, so the ban is a test. Drawing code that uses Pillow's float angles and noise is outside the ban because it handles no money. | A test reads the syntax tree of the check modules and of the generator's `money.py` and fails on `float(...)`, a float literal or a `/` on money values; unit tests including the pk01 rounding case (20.979 becomes 20.98). |
| NFR7.2 | The money, date and ground-truth checks are pure functions (no file or network access inside the rule); file reading sits in a thin outer layer. The generator and the check modules import no network or process library (`socket`, `urllib`, `http`, `requests`, `httpx`, `subprocess`) and call no `eval` or `exec`. | Import-boundary test over the syntax tree, as for the rule modules of U1 (ruff has no such per-folder ban in the approved configuration, so it is a test). |
| NFR7.3 | Coverage: the overall 80% floor is unchanged, and the pack-check modules for money arithmetic, dates, ground-truth shape and cited pages, review hashes and the real-document register have 100% line and branch coverage ([Q3] A). The check modules live in a new importable package `backend/fixture_checks/` (outside `app/`, so they are not part of the running application), and the pytest files in `backend/tests/fixtures_packs/`. Coverage today measures only `app`, and the floor list holds only `app/...` paths, so measuring the new package needs three controller-owned changes: add `fixture_checks` to the coverage `source` in `backend/pyproject.toml`, add its modules to `backend/coverage-floor-modules.txt`, and add the new tests to the test stage of `scripts/verify.sh`. They are proposed to the central controller. | `scripts/verify.sh` per-module 100% stage fails if any listed module is below 100%. |
| NFR9.1 | A fresh checkout installs the generator's packages with the same install step as the backend (a new `fixtures` extra, installed together with `dev`: stage 3 of `scripts/verify.sh` compiles the lock with `--extra dev` only today, so it needs `--extra fixtures` too, and `backend/requirements.lock` is regenerated), regenerates the packs with one documented command and runs the pack checks inside `scripts/verify.sh`; no manual setup, no system library. | A clean clone runs `scripts/verify.sh` green; the generator command is documented in `data/fixtures/packs/README.md`. |
| NFR9.2 | Regeneration is deterministic: fixed PDF creation dates and metadata, a fixed random seed for scan noise and stains, a fixed font file. Running the generator twice with the pinned versions on one machine produces byte-identical files. The committed files, not a regeneration, are what a review binds to (BR2.5). | Test: generate twice into temporary folders and compare hashes. |
| NFR12.1 | The generator and the checks print pack ids, document names and counts only. For a real-document run, no field value, excerpt or file name taken from a document appears in any output or log (NFR3.6). | Test over the check output for synthetic packs; U15 test for real-document mode. |

## Choices

| Area | Choice | Why | Alternatives rejected |
|------|--------|-----|-----------------------|
| Language | Python 3.12, the backend's language | One toolchain, one install, `Decimal` for exact money, `pypdf` and `pyyaml` already present | A separate language for tooling: a second install and no reuse of the backend's deterministic money code |
| PDF drawing and Hindi shaping | `fpdf2` with `uharfbuzz` text shaping (Q1 A) | Devanagari letters join into clusters and must be shaped or the document is not a fair test; both packages ship binary wheels, so no system library | Hand-written PDFs (current `make_fixtures.py`): cannot draw Devanagari. Hand-made Hindi files: not regenerable. A headless browser or WeasyPrint: heavy system dependency, against NFR9 |
| Scanned PDF and image documents | `Pillow`: draw the page, then rasterise at 150 dpi with a fixed-seed slight skew, noise and one stain over the GRN number, and save as PNG or as an image-only PDF | Deterministic, no OCR or camera, and a controlled unreadable field for the abstention test (BR3.5) | Real scans: would be real documents. Random noise without a seed: not reproducible |
| Devanagari font | Noto Sans Devanagari (SIL Open Font Licence), one regular-weight file committed in `data/fixtures/fonts/` with licence text and hash | Open licence, wide support, same font on every machine so output is identical | A system font: differs per machine. A font downloaded at run time: network and supply-chain risk |
| Reading generated documents in checks | `pypdf` (already in the backend dev dependencies) for the text layer; ground-truth and index files with `pyyaml` (already present) | No new dependency for checks | A second PDF library: not needed |
| Where the code lives | Generator in `data/fixtures/packs/tools/`; check modules in `backend/fixture_checks/`; pack-check tests in `backend/tests/fixtures_packs/`; run by the backend test stage of `scripts/verify.sh` (Q2 A) | One install and one command; the generator sits beside the files it makes; the checks sit where coverage and lint already run | A new top-level `tools/fixtures/` with its own stage: a second install and a new stage. Note: Q2 A still changes shared files (see the next list), which was not obvious when it was asked |
| Lint and types | The same `ruff` and `mypy --strict` runs. They run from `backend/` and check only that folder, so the generator in `data/fixtures/packs/tools/` is outside them today; the runs get an extra path argument for it (a change to `scripts/verify.sh`, proposed to the central controller). `fixture_checks/` is inside `backend/` and is covered already | The generator is code and must meet the same standard | Leaving it unchecked |
| Tests | `pytest` | As the backend | None |

## New dependencies, need and trade-off

| Package | Need | Trade-off |
|---------|------|-----------|
| `fpdf2` (brings `fonttools` and `defusedxml`) | draw text PDFs with an embedded font | more packages in the dev group; used only by the generator, never by the running backend. Licence: recalled as LGPL-3.0, not yet checked; as a development tool that is not shipped with the product this is expected to be acceptable, and the central controller confirms it at install |
| `uharfbuzz` | shape Devanagari text so letter clusters are correct | a compiled wheel (binary); supported on common platforms, and the wheel avoids system libraries. Licence recalled as Apache-2.0 (to confirm at install) |
| `Pillow` | draw pages as pixels, make scans and images | a large, widely used package with a history of security fixes: pinned and covered by the dependency audit stage. Licence recalled as HPND, a permissive licence (to confirm at install) |

All three sit in an optional `fixtures` group of the backend dev dependencies, so the running application does not include them (NFR2.2).

## Needs on your machine

Nothing beyond what U1 already lists (Python 3.12, Docker for the test database). No system fonts or libraries are needed.

## Sources

- `requirements.md` NFR2 to NFR5, NFR7, NFR9, NFR12; `contract-summary.md` C9 and C10; `functional-design/rules.md` and `functional-spec.md` of this Unit.
- `nfr-requirements-questions.md` [Q1] to [Q3].
- U1 `tech-stack-decisions.md` and `scripts/verify.sh`, `backend/coverage-floor-modules.txt`, `data/fixtures/u1/make_fixtures.py` (the existing hand-written generator, left unchanged).

## Assumptions & Open Questions

- [assumption] `fpdf2` with `uharfbuzz` shapes Devanagari correctly in the versions pinned at install; a visible check of one Hindi page by the reviewer at sign-off (W2) confirms it, and a different library is chosen through the central controller if it does not.
- [assumption] Size and time targets in NFR5.1 and NFR5.2 are working values for the central controller to confirm.
- [assumption] Byte-identical regeneration (NFR9.2) holds on one machine with pinned versions; across platforms it may differ, which is why review binds to committed bytes.
- Open: these changes touch controller-owned shared files, and Code Generation asks the central controller for each rather than editing them: (1) `backend/pyproject.toml`: a `fixtures` extra and `fixture_checks` in the coverage `source`; (2) `backend/requirements.lock`, regenerated; (3) `scripts/verify.sh`: `--extra fixtures` in the stage-3 lock compile and install, the new tests in the stage-8 pytest run, the generator path in the ruff and mypy runs, and the secret-scan baseline if needed; (4) `backend/coverage-floor-modules.txt`: the new check modules. Without (1) and (3) the 100% floor of NFR7.3 cannot be measured.
- Open: the package licences above were recalled, not read from the packages; the central controller confirms them when the packages are installed.

# Code Summary - u14-fixtures

## Built
- `backend/fixture_checks/`: 11 pure check modules (money, dates, groundtruth, packset, review, identifiers, pdfpolicy, imagepolicy, uploads, register, repoguard) and 2 reader modules (readers, pdfreader).
- `data/fixtures/packs/tools/`: deterministic generator (fixed seeds, fixed PDF dates). Output: 10 packs, 43 documents, 10 ground-truth files, `INDEX.yaml` (all `review-pending`), `README.md`.
- `data/fixtures/fonts/`: Noto Sans Devanagari with licence, hash file and provenance note.
- `data/fixtures/permissions.md` (empty register) and `docs/quality/real-documents-procedure.md`.
- `backend/tests/fixtures_packs/`: 15 test files plus 2 helpers.
- Shared files: `pyproject.toml` (optional `fixtures` extra, package list, coverage source), `requirements.lock`, `coverage-floor-modules.txt`, `scripts/verify.sh`, `scripts/secret-baseline.json`, `tests/u1/scripts/test_coverage_floor.py`.

## Results
- `tests/fixtures_packs`: 247 passed, 1 skipped.
- Full backend run (`tests/u1` + `tests/fixtures_packs`, not volume): 753 passed, 1 skipped; total coverage 98.91% (floor 80%).
- 100% floor (`scripts/coverage_floor.sh`): all 17 modules at 100% line and branch, including the 11 new ones.
- ruff check and format: clean. mypy strict (backend plus generator): no issues in 151 files.
- Secret scan: clean after adding SHA-256 content hashes (INDEX.yaml, test_review.py) to the baseline; additive only.
- Generator rerun leaves committed packs unchanged.

## Not executed
- `DUEFLOW_REGISTER_BASE` register-change test: skipped, needs a base ref.
- Full `scripts/verify.sh`: stops at stage 3 (lock check). Cause is upstream drift: a fresh resolve picks anthropic 2.18.0 while the lock pins 2.17.0; nothing from this unit differs. Not changed, as it is another unit's pin. Stages 4 to 9 were run by hand with the same settings; stages 10 to 15 not run.

## Deviations
- Latin text uses Helvetica / Pillow default font because Noto Sans Devanagari has no Latin glyphs.
- fpdf2 always writes `/OpenAction`; the renderer blanks it so the PDF policy stays strict.
- Ground truth for pk02 and pk10 also lists the arithmetic-forced PO_INVOICE_LINE_TOTAL and PO_INVOICE_TOTAL failures; pk10 also INVOICE_RECEIPT_QUANTITY (BR3.4). pk07 unit-price cannot-determine left to U7.
- `writtenBy: person` is emitted by the generator and becomes true at sign-off.
- Git file listing is done in tests (checks may not import subprocess, NFR2.5). Repo-guard allowlist is a test constant.
- Extra files beyond the plan: test helpers `packchecks.py`, `pdfbuild.py`, generator modules, font and pack READMEs.
- Rule names remain provisional.

## Open items
- Refresh `requirements.lock` for the anthropic drift (owner of the lock).
- Pack sign-off by a person; all packs stay `review-pending`.

# Unit Test Instructions — u14-fixtures

Scope: the `fixture_checks` package and the golden-set packs only. Commands run from the workspace root as written and need the backend virtual environment (`backend/.venv`) with the `dev` and `fixtures` extras installed (`bash scripts/verify.sh` stage 3 does this).

## Framework and configuration

`pytest` with `pytest-cov` (already in the backend `dev` extra). Tests live in `backend/tests/fixtures_packs/`. No database, no network, no AI call. The shared settings in `backend/pyproject.toml` (strict markers) apply.

## Run this Unit's tests

Tests only, without coverage (the command that must work before the first test is written):

```bash
backend/.venv/bin/python -m pytest backend/tests/fixtures_packs -q --no-cov
```

Tests with coverage of the new package, reported but not failing on a threshold:

```bash
cd backend && .venv/bin/python -m pytest tests/fixtures_packs -q --cov=fixture_checks --cov-branch --cov-report=term-missing
```

The 100% floor of the pure modules, as a command of its own (it exits non-zero on a shortfall; nothing follows it):

```bash
cd backend && .venv/bin/python -m coverage report --include="fixture_checks/money.py,fixture_checks/dates.py,fixture_checks/groundtruth.py,fixture_checks/packset.py,fixture_checks/review.py,fixture_checks/identifiers.py,fixture_checks/pdfpolicy.py,fixture_checks/imagepolicy.py,fixture_checks/uploads.py,fixture_checks/register.py,fixture_checks/repoguard.py" --fail-under=100 --show-missing
```

Regenerating the packs (not a test; used by the determinism test and by authors):

```bash
backend/.venv/bin/python data/fixtures/packs/tools/generate.py --out data/fixtures/packs
```

## Expected coverage targets

- 100% line and branch on the eleven pure modules named above (NFR7.3).
- `readers` and `pdfreader`: covered by tests on temporary folders and built booby-trapped files; they fall under the project-wide 80% floor, which Build and Test measures on the full suite. A Unit-scoped run does not judge that floor and its threshold is not changed here.

## Mocking and stubbing

No mocks of the rules: pure modules are called with plain values. Reader tests use temporary folders (`tmp_path`) and small files made in the test. PDFs with active content, image polyglots, broken registers and altered packs are built in the test, never committed. The date a rule needs is always passed in; no test patches the clock.

## Test data

The real packs under `data/fixtures/packs/` are read-only inputs to the whole-pack tests. Broken variants are made in a temporary copy. The regeneration test writes to a temporary folder and compares hashes. No real document and no private storage is touched.

## Test list (about 90 tests, standard strategy)

| Module or area | Tests |
|---|---|
| `money` | 8 (exact decimals, rounding 20.979 to 20.98, totals, invalid input, negative and zero, many lines) |
| `dates` | 6 |
| `groundtruth` | 8 |
| `review` | 8 (golden hash value, mismatch, usable pack, change voids review, font hash) |
| `register` | 8 (shape, states, 12-month clock, change between versions, reasons) |
| `pdfpolicy`, `imagepolicy` | 10 |
| `uploads`, `repoguard` | 8 |
| `identifiers`, `packset` | 10 |
| `readers`, `pdfreader` | 8 |
| boundary (syntax-tree) tests | 6 |
| whole-pack tests over the 10 packs | 10 |

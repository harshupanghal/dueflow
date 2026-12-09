# U14 Fixtures: NFR Requirements Questions

The stack is already approved (Python 3.12 backend, `pypdf` and `pyyaml` in the backend dev dependencies, `scripts/verify.sh` as the one verification command). Three questions remain that the approved documents do not settle. Each new dependency states its need and trade-off, as the project rules require.

Context for Q1 and Q3: the existing generator `data/fixtures/u1/make_fixtures.py` writes PDFs by hand with the Helvetica font and Latin-1 text, so it cannot draw Hindi (Devanagari) text, and it cannot make a scanned PDF or an image. The design needs both (BR1.3, BR1.4).

## Q1. [Developer] How do we draw Hindi text, scanned pages and images?

Hindi letters join into clusters, so a library must shape the text, or conjunct letters print wrongly and the document is not a fair test.

A. Add `fpdf2` (with `uharfbuzz` for shaping) and `Pillow` as development-only dependencies, and commit one open-licence Devanagari font (Noto Sans Devanagari, SIL Open Font Licence) under `data/fixtures/fonts/`. The generator draws every document, and the scanned PDF and the image are made by turning a drawn page into pixels. Cost: three new packages (all with binary wheels, no system libraries) and one font file of about 0.5 MB. Benefit: every pack regenerates from its definition.
B. No new dependency. Keep the hand-written PDF writer for English packs, and make the four Hindi packs and the scanned and image documents by hand once (for example from a word processor) and commit the files. Benefit: nothing to install. Cost: Hindi packs cannot be regenerated or corrected by script; a change means redrawing by hand.
C. Use a headless browser or WeasyPrint to turn HTML into PDF. Benefit: best Hindi shaping and layout. Cost: a heavy system dependency (a browser or the Pango libraries) that a fresh checkout must install, which works against the one-command checkout rule (NFR9).
X. Other (please specify)

[Answer]: A

## Q2. [Developer] Where do the generator and the pack checks live, and how do they run?

A. The generator in `data/fixtures/packs/tools/` (next to the packs it makes) and the pack-check tests in `backend/tests/fixtures_packs/`, run by the existing backend test stage of `scripts/verify.sh`. One install, one command. The new packages sit in a separate optional group of the backend dev dependencies (`fixtures`), installed by the same install step.
B. Generator and checks together in a new top-level folder `tools/fixtures/` with their own dependency file and their own stage in `scripts/verify.sh`. The backend install stays smaller. Cost: a second install and a new verification stage, which changes a shared script.
X. Other (please specify)

[Answer]: A

## Q3. [Quality] How must the pack checks be covered by tests?

The deterministic checks (money arithmetic, dates, ground-truth shape and cited pages, review hashes, the real-document register) decide whether the golden set can be trusted.

A. Same as the other rule modules: 100% line and branch coverage on those check modules, and the overall 80% floor unchanged. The check modules are added to `backend/coverage-floor-modules.txt`, which the central controller owns, so the addition is proposed to the controller.
B. Only the overall 80% floor; no per-module floor for the pack checks.
X. Other (please specify)

[Answer]: A

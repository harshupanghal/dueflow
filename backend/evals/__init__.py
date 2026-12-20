"""The NFR4/FR14.3 evaluation harness: runs the golden fixture packs through the real app.

Never imported by ``app/`` (same rule as ``fixture_checks``). Not part of CI: it needs a real AI
provider (``AI_API_KEY``), which ``scripts/verify.sh`` and the test suite never use. Run it by hand
with ``python -m evals.cli`` once the packs are signed off (``data/fixtures/packs/README.md``).
"""

"""scripts/coverage_floor.sh and coverage-floor-modules.txt (NFR7.3)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from tests.u1.scripts.loader import REPO_ROOT

SCRIPT = REPO_ROOT / "scripts" / "coverage_floor.sh"
MODULES_FILE = REPO_ROOT / "backend" / "coverage-floor-modules.txt"

EXPECTED = {
    "app/rules/quantity.py",
    "app/rules/po_invoice_quantity.py",
    "app/approval/binding.py",
    "app/approval/approve.py",
    "app/delivery/send_once.py",
    "app/case/transitions.py",
    "app/payments/reconcile.py",
    "app/payments/case_status.py",
    "app/payments/adjustment_rules.py",
    "app/payments/allocation_rules.py",
    "app/payments/receivables_rules.py",
    "app/rules/money.py",
    "app/rules/dates.py",
    "app/rules/gstin.py",
    "app/einvoice/signed_code.py",
    "app/procurement/compare.py",
    "app/procurement/order_check.py",
    "app/procurement/delivery.py",
    "app/procurement/price_history.py",
    "app/procurement/page_lines.py",
    "app/documents/word_table.py",
    "app/documents/tally.py",
    "app/imports/zoho_records.py",
    "app/imports/receipt_rows.py",
    "app/fulfilment/materials.py",
    "app/fulfilment/attention.py",
    "app/inventory/capacity.py",
    "app/inventory/matching.py",
    "app/compliance/expiry.py",
    "app/compliance/case_checks.py",
    "app/insights/patterns.py",
    "app/insights/margin.py",
    "app/insights/periods.py",
    "app/ask/kinds.py",
    "app/ask/understand.py",
    "app/knowledge/words.py",
    "app/knowledge/ranking.py",
    # U14 golden-set checks
    *(
        f"fixture_checks/{name}.py"
        for name in (
            "money",
            "dates",
            "groundtruth",
            "packset",
            "review",
            "identifiers",
            "pdfpolicy",
            "imagepolicy",
            "uploads",
            "register",
            "repoguard",
        )
    ),
}


def _modules() -> set[str]:
    lines = MODULES_FILE.read_text().splitlines()
    return {ln.strip() for ln in lines if ln.strip() and not ln.lstrip().startswith("#")}


def test_module_list_names_the_money_date_approval_and_fixture_check_modules() -> None:
    assert _modules() == EXPECTED


def _run_floor(backend: Path, *, full: bool) -> subprocess.CompletedProcess[str]:
    (backend / "app").mkdir(parents=True, exist_ok=True)
    (backend / "app" / "branchy.py").write_text(
        "def pick(flag):\n    if flag:\n        return 1\n    return 2\n"
    )
    (backend / "coverage-floor-modules.txt").write_text("app/branchy.py\n")
    driver = "import sys; sys.path.insert(0, '.')\nfrom app.branchy import pick\npick(True)\n"
    if full:
        driver += "pick(False)\n"
    (backend / "driver.py").write_text(driver)
    env = {**os.environ, "PYTHON": sys.executable, "FLOOR_BACKEND_DIR": str(backend)}
    subprocess.run(  # noqa: S603
        [sys.executable, "-m", "coverage", "run", "--branch", "--source=app", "driver.py"],
        cwd=backend,
        check=True,
        env=env,
        capture_output=True,
    )
    return subprocess.run(  # noqa: S603
        ["/bin/bash", str(SCRIPT)],
        cwd=backend,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_floor_script_fails_below_100_percent(tmp_path: Path) -> None:
    result = _run_floor(tmp_path, full=False)
    assert result.returncode != 0
    assert "branchy.py" in result.stdout


def test_floor_script_passes_at_100_percent(tmp_path: Path) -> None:
    result = _run_floor(tmp_path, full=True)
    assert result.returncode == 0, result.stdout + result.stderr

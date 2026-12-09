"""scripts/pip_audit_gate.py: fail on findings that have a fix unless allow-listed."""

from __future__ import annotations

from pathlib import Path

from tests.u1.scripts.loader import load_script

gate = load_script("pip_audit_gate")


def _report(*vulns: dict) -> dict:
    return {"dependencies": [{"name": "pkg", "version": "1.0", "vulns": list(vulns)}]}


def test_finding_with_fix_fails() -> None:
    report = _report({"id": "PYSEC-1", "fix_versions": ["1.1"], "aliases": ["CVE-1"]})
    assert [f.vuln_id for f in gate.findings(report, set())] == ["PYSEC-1"]


def test_finding_without_fix_does_not_fail() -> None:
    report = _report({"id": "PYSEC-2", "fix_versions": [], "aliases": []})
    assert gate.findings(report, set()) == []


def test_allow_listed_finding_by_id_or_alias_is_accepted() -> None:
    report = _report({"id": "PYSEC-3", "fix_versions": ["2.0"], "aliases": ["CVE-3"]})
    assert gate.findings(report, {"PYSEC-3"}) == []
    assert gate.findings(report, {"CVE-3"}) == []


def test_parse_allowlist_ignores_comments_and_blank_lines(tmp_path: Path) -> None:
    path = tmp_path / "allow.txt"
    path.write_text("# reviewed by the central controller\n\nCVE-9  # no exploit path in U1\n")
    assert gate.parse_allowlist(path) == {"CVE-9"}
    assert gate.parse_allowlist(tmp_path / "missing.txt") == set()


def test_main_exit_codes(tmp_path: Path) -> None:
    clean = _report()
    bad = _report({"id": "PYSEC-4", "fix_versions": ["9"], "aliases": []})
    allow = tmp_path / "allow.txt"
    allow.write_text("")
    assert gate.evaluate(clean, allow) == 0
    assert gate.evaluate(bad, allow) == 1
    allow.write_text("PYSEC-4 # reviewed\n")
    assert gate.evaluate(bad, allow) == 0

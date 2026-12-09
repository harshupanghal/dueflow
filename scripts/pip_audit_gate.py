#!/usr/bin/env python3
"""Backend dependency audit gate (verify.sh stage 10).

``pip-audit`` has no severity filter, so the gate is "a fix is available": any finding that has a
fixed version fails the run unless its id (or an alias) is listed in ``scripts/audit-allowlist.txt``,
a reviewed file owned by the central controller. A finding with no fix does not block.

Usage: python scripts/pip_audit_gate.py   (audits the current Python environment)
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = REPO_ROOT / "scripts" / "audit-allowlist.txt"


@dataclass(frozen=True)
class Finding:
    package: str
    version: str
    vuln_id: str
    fix_versions: tuple[str, ...]


def parse_allowlist(path: Path) -> set[str]:
    if not path.exists():
        return set()
    ids: set[str] = set()
    for raw in path.read_text().splitlines():
        entry = raw.split("#", 1)[0].strip()
        if entry:
            ids.add(entry)
    return ids


def findings(report: dict[str, Any], allowed: set[str]) -> list[Finding]:
    out: list[Finding] = []
    for dep in report.get("dependencies", []):
        for vuln in dep.get("vulns", []):
            ids = {vuln["id"], *vuln.get("aliases", [])}
            if vuln.get("fix_versions") and not (ids & allowed):
                out.append(Finding(dep["name"], dep["version"], vuln["id"], tuple(vuln["fix_versions"])))
    return out


def evaluate(report: dict[str, Any], allowlist: Path) -> int:
    bad = findings(report, parse_allowlist(allowlist))
    for f in bad:
        print(f"pip-audit: {f.package} {f.version} has {f.vuln_id}; fixed in {', '.join(f.fix_versions)}")
    return 1 if bad else 0


def main() -> int:
    proc = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "pip_audit", "--format", "json", "--progress-spinner", "off", "--skip-editable"],
        capture_output=True,
        text=True,
        check=False,
    )
    if not proc.stdout.strip():
        print(f"pip-audit: no report produced: {proc.stderr.strip()}")
        return 2
    return evaluate(json.loads(proc.stdout), ALLOWLIST)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Secret scan (verify.sh stage 4): detect-secrets over the working tree, compared with a baseline.

Works before the first commit: the file list is "tracked plus untracked, minus gitignored" taken from
git, so untracked files are covered and ignored paths (``.env``, build output) are skipped. A finding
fails the run unless the reviewed baseline already lists it (same file and secret hash, any line).

Usage: python scripts/secret_scan.py [--write-baseline]
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE = REPO_ROOT / "scripts" / "secret-baseline.json"
# Lock files hold integrity hashes that look like secrets and are not.
SKIP_SUFFIXES = ("package-lock.json",)
# AI-DLC's own tooling and its machine-written audit record (content hashes, session ids) are not
# application code and change on every run; a baseline of them would churn. Everything else is scanned.
SKIP_PREFIXES = (".claude/", "aidlc/")


def candidate_files(root: Path) -> list[str]:
    out = subprocess.run(  # noqa: S603
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],  # noqa: S607
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    files = sorted({name for name in out.split("\0") if name})
    return [
        f
        for f in files
        if (root / f).is_file() and not f.endswith(SKIP_SUFFIXES) and not f.startswith(SKIP_PREFIXES)
    ]


def _scan(root: Path, skip: Path | None = None) -> dict[str, list[dict[str, Any]]]:
    files = candidate_files(root)
    if skip is not None:  # the baseline file holds secret hashes; it is not scanned
        files = [f for f in files if (root / f).resolve() != skip.resolve()]
    if not files:
        return {}
    proc = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "detect_secrets", "scan", *files],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    results: dict[str, list[dict[str, Any]]] = json.loads(proc.stdout)["results"]
    return results


def _flatten(results: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    return [{"filename": name, **item} for name, items in results.items() for item in items]


def new_findings(
    found: list[dict[str, Any]], known: dict[str, list[dict[str, Any]]]
) -> list[dict[str, Any]]:
    """Findings whose (file, secret hash) is not in the baseline; line moves do not count."""
    return [
        f
        for f in found
        if not any(k["hashed_secret"] == f["hashed_secret"] for k in known.get(f["filename"], []))
    ]


def write_baseline(root: Path, path: Path) -> None:
    path.write_text(json.dumps({"results": _scan(root, path)}, indent=2, sort_keys=True) + "\n")


def run(root: Path, baseline: Path) -> int:
    known = json.loads(baseline.read_text())["results"] if baseline.exists() else {}
    fresh = new_findings(_flatten(_scan(root, baseline)), known)
    for f in fresh:
        print(f"secret-scan: new finding {f['type']} in {f['filename']}:{f['line_number']}")
    return 1 if fresh else 0


def main(argv: list[str]) -> int:
    if "--write-baseline" in argv:
        write_baseline(REPO_ROOT, BASELINE)
        print(f"secret-scan: baseline written to {BASELINE.relative_to(REPO_ROOT)}")
        return 0
    return run(REPO_ROOT, BASELINE)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

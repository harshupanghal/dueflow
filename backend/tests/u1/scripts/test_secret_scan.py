"""scripts/secret_scan.py: fails on a new finding, honours a reviewed baseline, skips gitignored paths."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from tests.u1.scripts.loader import load_script

scan = load_script("secret_scan")

# Built at run time so this test file itself holds no secret-looking literal.
FAKE_AWS_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)  # noqa: S603, S607


def _repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    (tmp_path / ".gitignore").write_text(".env\nignored_dir/\n")
    return tmp_path


def test_candidate_files_skip_gitignored_and_include_untracked(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / ".env").write_text(f"KEY={FAKE_AWS_KEY}\n")
    (root / "ignored_dir").mkdir()
    (root / "ignored_dir" / "x.py").write_text("x = 1\n")
    (root / "app.py").write_text("y = 2\n")
    files = scan.candidate_files(root)
    assert "app.py" in files
    assert ".env" not in files
    assert not any(f.startswith("ignored_dir") for f in files)


def test_new_finding_fails_and_baseline_accepts_it(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "config.py").write_text(f'aws_key = "{FAKE_AWS_KEY}"\n')
    baseline = tmp_path / "baseline.json"
    assert scan.run(root, baseline) == 1  # a new finding fails the run
    scan.write_baseline(root, baseline)
    assert scan.run(root, baseline) == 0  # the reviewed baseline now covers it
    (root / "other.py").write_text(f'token = "{FAKE_AWS_KEY[:-1]}Z"\n')
    assert scan.run(root, baseline) == 1  # a different new secret still fails


def test_clean_tree_passes_without_baseline(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "ok.py").write_text("value = 1\n")
    assert scan.run(root, tmp_path / "missing-baseline.json") == 0


def test_compare_ignores_line_moves() -> None:
    found = [{"filename": "a.py", "hashed_secret": "h1", "line_number": 40, "type": "X"}]
    known = {"a.py": [{"hashed_secret": "h1", "line_number": 3, "type": "X"}]}
    assert scan.new_findings(found, known) == []
    assert len(scan.new_findings(found, {})) == 1


def test_baseline_file_is_valid_json_after_write(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "ok.py").write_text("value = 1\n")
    path = tmp_path / "b.json"
    scan.write_baseline(root, path)
    assert "results" in json.loads(path.read_text())

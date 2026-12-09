"""Tests for factory/tools/factory_guard.py. Every test builds a disposable repository in tmp_path.

Run: backend/.venv/bin/python -m pytest factory/tests -q
"""

# ruff: noqa: S603, S607
# (the tests run git and Python on purpose, in disposable repositories)
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import factory_guard as fg  # noqa: E402

UNIT = "u-test"
TARGET = f"aidlc/{UNIT}"


def run(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    )  # noqa: S603, S607
    return proc.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "proj"
    path.mkdir()
    run(path, "init", "-q", "-b", "main")
    run(path, "config", "user.name", "Test")
    run(path, "config", "user.email", "test@example.invalid")
    (path / "app.txt").write_text("base\n")
    (path / "other.txt").write_text("other\n")
    run(path, "add", "app.txt", "other.txt")
    run(path, "commit", "-q", "-m", "base")
    run(path, "branch", TARGET)
    return path


def new_job(repo: Path, **over: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "feature": "Add a greeting",
        "slug": None,
        "target": TARGET,
        "unit": UNIT,
        "task": "T1",
        "requirements": ["FR1.1"],
        "worktree_root": repo.parent / "wt",
    }
    args.update(over)
    return fg.job_init(repo, **args)


def build(job: dict[str, Any], name: str = "greeting.txt", text: str = "hello\n") -> None:
    wt = Path(job["worktree"])
    (wt / name).parent.mkdir(parents=True, exist_ok=True)
    (wt / name).write_text(text)
    run(wt, "add", name)
    run(wt, "commit", "-q", "-m", f"add {name}")


def finish(
    repo: Path,
    job: dict[str, Any],
    *,
    verdicts: dict[str, str] | None = None,
    decision: str | None = "APPROVE",
    status: str = "STATUS: READY",
    rnd: int = 1,
) -> Path:
    folder = fg.jobs_dir(repo) / job["id"]
    (folder / "spec.md").write_text("# Greeting\n\n> Feature: x\n")
    (folder / "build.md").write_text(f"{status}\n\n# Build\n")
    marks = {"code": "PASS", "security": "PASS", "ux": "PASS", "ui": "PASS"} | (verdicts or {})
    (folder / f"round-{rnd}").mkdir(exist_ok=True)
    for name, verdict in marks.items():
        text = verdict if verdict.startswith("garbage") else f"VERDICT: {verdict}"
        if verdict != "absent":
            (folder / f"round-{rnd}" / f"review-{name}.md").write_text(
                f"{text}\n\n## Findings\nNone.\n"
            )
    if decision is not None:
        (folder / "decision.md").write_text(f"{decision}\n\n## Why\nok\n")
    stored = json.loads((folder / "job.json").read_text())
    stored["round"] = rnd
    (folder / "job.json").write_text(json.dumps(stored))
    return folder


def ready_job(repo: Path) -> dict[str, Any]:
    job = new_job(repo)
    build(job)
    finish(repo, job)
    return job


def refused(repo: Path, job_id: str, match: str, **kw: Any) -> None:
    tip, main_tip = run(repo, "rev-parse", TARGET), run(repo, "rev-parse", "main")
    with pytest.raises(fg.GateError, match=match):
        fg.integrate(repo, job_id, **kw)
    assert run(repo, "rev-parse", TARGET) == tip, (
        "a refused integration must not move the unit branch"
    )
    assert run(repo, "rev-parse", "main") == main_tip


# ------------------------------------------------------------- branch protection


@pytest.mark.parametrize("target", ["main", "master", "HEAD", "refs/heads/main"])
def test_main_is_refused_as_target(repo: Path, target: str) -> None:
    with pytest.raises(fg.GateError, match="never integrate into main|not a unit branch"):
        new_job(repo, target=target)
    assert not any(fg.jobs_dir(repo).glob("*")), "a refused job leaves no job folder"


def test_missing_and_empty_target_are_refused(repo: Path) -> None:
    with pytest.raises(fg.GateError, match="does not exist"):
        new_job(repo, target="aidlc/u-nope", unit="u-nope")
    with pytest.raises(fg.GateError, match="no target"):
        new_job(repo, target="")


def test_target_must_match_unit_and_have_trace_ids(repo: Path) -> None:
    run(repo, "branch", "aidlc/u-other")
    with pytest.raises(fg.GateError, match="does not match unit"):
        new_job(repo, target="aidlc/u-other")
    with pytest.raises(fg.GateError, match="task id and at least one requirement"):
        new_job(repo, task="")
    with pytest.raises(fg.GateError, match="task id and at least one requirement"):
        new_job(repo, requirements=[])


def test_tampered_job_target_is_refused_at_integration(repo: Path) -> None:
    job = ready_job(repo)
    folder = fg.jobs_dir(repo) / job["id"]
    stored = json.loads((folder / "job.json").read_text())
    stored["target"] = "main"
    (folder / "job.json").write_text(json.dumps(stored))
    main_tip = run(repo, "rev-parse", "main")
    with pytest.raises(fg.GateError, match="never integrate into main"):
        fg.integrate(repo, job["id"])
    assert run(repo, "rev-parse", "main") == main_tip


# ------------------------------------------------------------- isolation


def test_job_gets_own_worktree_branch_and_leaves_main_checkout_alone(repo: Path) -> None:
    (repo / "app.txt").write_text("user edit, uncommitted\n")
    (repo / "scratch.txt").write_text("untracked\n")
    before_branch = run(repo, "branch", "--show-current")
    first, second = new_job(repo), new_job(repo, feature="Add farewell")
    assert first["id"] != second["id"] and first["worktree"] != second["worktree"]
    assert first["branch"] != second["branch"]
    assert run(Path(first["worktree"]), "rev-parse", "HEAD") == run(repo, "rev-parse", TARGET)
    assert run(repo, "branch", "--show-current") == before_branch
    assert (repo / "app.txt").read_text() == "user edit, uncommitted\n"
    assert (repo / "scratch.txt").exists()
    assert first["targetBase"] == run(repo, "rev-parse", TARGET)


def test_existing_branch_or_worktree_is_not_reused(repo: Path) -> None:
    run(repo, "branch", "factory/001-add-a-greeting")
    with pytest.raises(fg.GateError, match="already exists"):
        new_job(repo)
    assert not (fg.jobs_dir(repo) / "001-add-a-greeting").exists()
    (repo.parent / "wt" / "002-add-a-greeting").mkdir(parents=True)
    with pytest.raises(fg.GateError, match="already exists"):
        new_job(repo)


# ------------------------------------------------------------- review gates


@pytest.mark.parametrize(
    ("verdicts", "match"),
    [
        ({"security": "CHANGES"}, "not all PASS"),
        ({"ux": "absent"}, "MISSING"),
        ({"ui": "garbage first line"}, "MALFORMED"),
    ],
)
def test_failed_missing_or_malformed_reviews_block_integration(
    repo: Path, verdicts: dict[str, str], match: str
) -> None:
    job = new_job(repo)
    build(job)
    finish(repo, job, verdicts=verdicts)
    refused(repo, job["id"], match)


def test_changes_cannot_be_overridden_by_a_human_approval(repo: Path) -> None:
    job = new_job(repo)
    build(job)
    finish(repo, job, verdicts={"code": "CHANGES"}, decision="ESCALATE")
    refused(repo, job["id"], "not all PASS", human_approval="looks fine to me")


def test_check_round_reports_each_state(repo: Path) -> None:
    job = new_job(repo)
    folder = finish(repo, job, verdicts={"code": "CHANGES", "ui": "absent"})
    assert fg.round_status(folder, 1) == {
        "code": "CHANGES",
        "security": "PASS",
        "ux": "PASS",
        "ui": "MISSING",
    }
    assert fg.round_status(folder, 2) == dict.fromkeys(fg.REVIEWERS, "MISSING")


def test_only_the_final_round_counts(repo: Path) -> None:
    job = new_job(repo)
    build(job)
    folder = finish(repo, job, verdicts={"code": "CHANGES"}, rnd=1)
    finish(repo, job, rnd=2)
    assert fg.round_status(folder, 1)["code"] == "CHANGES"
    record = fg.integrate(repo, job["id"])
    assert record["commit"] == run(repo, "rev-parse", TARGET)


# ------------------------------------------------------------- approval


@pytest.mark.parametrize("decision", [None, "REJECT", "approve", "APPROVED"])
def test_unapproved_jobs_are_not_integrated(repo: Path, decision: str | None) -> None:
    job = new_job(repo)
    build(job)
    finish(repo, job, decision=decision)
    refused(repo, job["id"], "decision.md")


def test_escalated_job_needs_a_human_and_then_integrates(repo: Path) -> None:
    job = new_job(repo)
    build(job)
    finish(repo, job, decision="ESCALATE")
    refused(repo, job["id"], "human must approve")
    refused(repo, job["id"], "human must approve", human_approval="   ")
    record = fg.integrate(repo, job["id"], human_approval="approved by the owner in chat")
    assert record["decision"] == "ESCALATE, approved by a human"
    assert record["humanApproval"] == "approved by the owner in chat"


def test_blocked_or_missing_build_is_refused(repo: Path) -> None:
    job = new_job(repo)
    build(job)
    finish(repo, job, status="STATUS: BLOCKED")
    refused(repo, job["id"], "STATUS: READY")


def test_job_without_a_review_round_is_refused(repo: Path) -> None:
    job = new_job(repo)
    build(job)
    (fg.jobs_dir(repo) / job["id"] / "build.md").write_text("STATUS: READY\n")
    refused(repo, job["id"], "no review round")


# ------------------------------------------------------------- safe integration


def test_successful_squash_into_the_unit_branch(repo: Path) -> None:
    (repo / "app.txt").write_text("user edit, uncommitted\n")
    main_tip, branch_before = run(repo, "rev-parse", "main"), run(repo, "branch", "--show-current")
    job = new_job(repo)
    build(job, "a.txt", "one\n")
    build(job, "b.txt", "two\n")
    finish(repo, job)
    old_tip = run(repo, "rev-parse", TARGET)
    record = fg.integrate(repo, job["id"])
    new_tip = run(repo, "rev-parse", TARGET)
    assert record["commit"] == new_tip and record["parent"] == old_tip
    assert run(repo, "rev-list", "--parents", "-n1", new_tip).split()[1:] == [old_tip], (
        "single-parent squash"
    )
    assert run(repo, "rev-list", "--count", f"{old_tip}..{new_tip}") == "1"
    assert (
        run(repo, "show", f"{new_tip}:a.txt") == "one"
        and run(repo, "show", f"{new_tip}:b.txt") == "two"
    )
    message = run(repo, "log", "-1", "--format=%B", new_tip)
    assert message.startswith("T1: Greeting [factory ")
    for trailer in (
        f"Unit: {UNIT}",
        "Task: T1",
        "Requirements: FR1.1",
        f"Factory-Job: {job['id']}",
        f"Job-Head: {record['jobHead']}",
        "Decision: APPROVE",
    ):
        assert trailer in message
    # main, the checked-out branch and the user's uncommitted work are untouched
    assert run(repo, "rev-parse", "main") == main_tip
    assert run(repo, "branch", "--show-current") == branch_before
    assert (repo / "app.txt").read_text() == "user edit, uncommitted\n"
    # evidence: the SHA is preserved and the manifest hash in the commit matches the file
    folder = fg.jobs_dir(repo) / job["id"]
    saved = json.loads((folder / "integration.json").read_text())
    assert (
        saved["commit"] == new_tip and saved["requirements"] == ["FR1.1"] and saved["task"] == "T1"
    )
    manifest = json.loads((folder / "evidence-manifest.json").read_text())
    assert f"Factory-Evidence: sha256:{manifest['sha256']}" in message
    assert set(manifest["files"]) >= {
        "spec.md",
        "build.md",
        "decision.md",
        "job.json",
        "round-1/review-code.md",
    }
    assert json.loads((folder / "job.json").read_text())["stage"] == "merged"


def test_target_that_moved_without_conflict_still_integrates(repo: Path) -> None:
    job = new_job(repo)
    build(job, "a.txt", "one\n")
    finish(repo, job)
    run(repo, "worktree", "add", "-q", str(repo.parent / "side"), TARGET)
    side = repo.parent / "side"
    (side / "other.txt").write_text("changed elsewhere\n")
    run(side, "commit", "-q", "-am", "unit moved on")
    run(repo, "worktree", "remove", str(side))
    record = fg.integrate(repo, job["id"])
    tip = record["commit"]
    assert run(repo, "show", f"{tip}:other.txt") == "changed elsewhere"
    assert run(repo, "show", f"{tip}:a.txt") == "one"


def test_conflicting_change_is_refused_and_leaves_the_branch_untouched(repo: Path) -> None:
    job = new_job(repo)
    build(job, "app.txt", "job version\n")
    finish(repo, job)
    run(repo, "worktree", "add", "-q", str(repo.parent / "side"), TARGET)
    side = repo.parent / "side"
    (side / "app.txt").write_text("unit version\n")
    run(side, "commit", "-q", "-am", "conflicting edit")
    run(repo, "worktree", "remove", str(side))
    refused(repo, job["id"], "conflicts")
    assert not (fg.jobs_dir(repo) / job["id"] / "integration.json").exists()


def test_governance_and_factory_paths_are_refused(repo: Path) -> None:
    for forbidden in ("aidlc/x.md", ".claude/agents/x.md", "factory/tools/x.py"):
        job = new_job(repo, feature=f"touch {forbidden}")
        wt = Path(job["worktree"])
        (wt / forbidden).parent.mkdir(parents=True, exist_ok=True)
        (wt / forbidden).write_text("x\n")
        run(wt, "add", forbidden)
        run(wt, "commit", "-q", "-m", "forbidden")
        finish(repo, job)
        refused(repo, job["id"], "governance or factory files")


def test_target_checked_out_anywhere_is_refused(repo: Path) -> None:
    job = ready_job(repo)
    side = repo.parent / "side"
    run(repo, "worktree", "add", "-q", str(side), TARGET)
    refused(repo, job["id"], "checked out in a worktree")


def test_dirty_worktree_and_empty_change_are_refused(repo: Path) -> None:
    job = ready_job(repo)
    (Path(job["worktree"]) / "uncommitted.txt").write_text("x\n")
    refused(repo, job["id"], "uncommitted changes")
    empty = new_job(repo, feature="No change")
    finish(repo, empty)
    refused(repo, empty["id"], "no change")


def test_job_cannot_be_integrated_twice(repo: Path) -> None:
    job = ready_job(repo)
    fg.integrate(repo, job["id"])
    refused(repo, job["id"], "already integrated")


def test_cleanup_only_after_integration(repo: Path) -> None:
    job = ready_job(repo)
    with pytest.raises(fg.GateError, match="no integration.json"):
        fg.cleanup(repo, job["id"])
    assert Path(job["worktree"]).is_dir()
    fg.integrate(repo, job["id"])
    fg.cleanup(repo, job["id"])
    assert not Path(job["worktree"]).exists()
    assert (
        subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", job["branch"]],  # noqa: S603, S607
            capture_output=True,
            check=False,
        ).returncode
        != 0
    )


# ------------------------------------------------------------- command line and lock


def test_cli_exit_codes(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        fg.main(
            [
                "--repo",
                str(repo),
                "job-init",
                "--feature",
                "x",
                "--target",
                "main",
                "--unit",
                "u",
                "--task",
                "T",
                "--req",
                "R",
            ]
        )
        == 3
    )
    assert "refused" in capsys.readouterr().err
    job = new_job(repo)
    finish(repo, job, verdicts={"ui": "CHANGES"})
    assert fg.main(["--repo", str(repo), "check-round", "--job", job["id"], "--round", "1"]) == 1
    finish(repo, job)
    assert fg.main(["--repo", str(repo), "check-round", "--job", job["id"], "--round", "1"]) == 0
    assert fg.main(["--repo", str(repo), "check-round", "--job", job["id"], "--round", "2"]) == 2


def test_cli_works_from_inside_a_job_worktree(repo: Path) -> None:
    job = new_job(repo)
    wt = Path(job["worktree"])
    assert fg.main_repo(wt) == repo.resolve() or fg.main_repo(wt) == repo


def lock_cmd(repo: Path, *cmd: str, timeout: str = "30") -> subprocess.Popen[str]:
    script = Path(fg.__file__)
    return subprocess.Popen(  # noqa: S603
        [
            sys.executable,
            str(script),
            "--repo",
            str(repo),
            "db-lock",
            "--timeout",
            timeout,
            "--holder",
            "t",
            "--",
            *cmd,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def test_db_lock_serialises_two_holders_and_times_out(repo: Path, tmp_path: Path) -> None:
    marker = tmp_path / "events"
    code = (
        "import sys,time\n"
        "f=open(sys.argv[1],'a')\n"
        "f.write(sys.argv[2]+' start\\n');f.flush()\n"
        "time.sleep(1.5)\n"
        "f.write(sys.argv[2]+' end\\n');f.close()\n"
    )
    first = lock_cmd(repo, sys.executable, "-c", code, str(marker), "A")
    deadline = time.time() + 10
    while not marker.exists() and time.time() < deadline:
        time.sleep(0.05)
    waiting = lock_cmd(repo, sys.executable, "-c", code, str(marker), "B")
    impatient = lock_cmd(repo, sys.executable, "-c", "print('should not run')", timeout="0.5")
    _, err = impatient.communicate(timeout=20)
    assert impatient.returncode == 3 and "test database is in use" in err
    assert first.wait(timeout=20) == 0 and waiting.wait(timeout=20) == 0
    assert marker.read_text().split("\n")[:-1] == ["A start", "A end", "B start", "B end"], (
        "no overlap"
    )


def test_db_lock_returns_the_command_exit_code_and_releases(repo: Path) -> None:
    assert (
        fg.db_lock(repo, [sys.executable, "-c", "raise SystemExit(7)"], timeout=5, holder="t") == 7
    )
    assert fg.db_lock(repo, [sys.executable, "-c", "pass"], timeout=5, holder="t") == 0


# ------------------------------------------------------------- structure check gate


def with_checker(repo: Path) -> None:
    """Give the unit branch the real checker and an empty-tree baseline, as in the real repository."""
    real = Path(fg.__file__).resolve().parents[2] / "scripts" / "structure_check.py"
    run(repo, "checkout", "-q", TARGET)
    (repo / "scripts").mkdir(exist_ok=True)
    (repo / "scripts" / "structure_check.py").write_text(real.read_text())
    subprocess.run(
        [
            sys.executable,
            str(repo / "scripts" / "structure_check.py"),
            "--root",
            str(repo),
            "--write-baseline",
        ],
        check=True,
        capture_output=True,
    )
    run(repo, "add", "scripts")
    run(repo, "commit", "-q", "-m", "add structure checker")
    run(repo, "checkout", "-q", "main")


def test_compliant_job_passes_the_structure_gate(repo: Path) -> None:
    with_checker(repo)
    record = fg.integrate(repo, ready_job(repo)["id"])
    assert record["structureCheck"] == "passed"


def test_an_oversize_new_file_blocks_integration(repo: Path) -> None:
    with_checker(repo)
    job = new_job(repo)
    build(job, "backend/app/case/big.py", "\n".join(f"x{i} = {i}" for i in range(400)) + "\n")
    finish(repo, job)
    refused(repo, job["id"], "structure check failed")


def test_a_job_cannot_weaken_the_baseline_checker_or_exceptions(repo: Path) -> None:
    with_checker(repo)
    for name in ("structure-baseline.json", "structure-exceptions.json", "structure_check.py"):
        job = new_job(repo, feature=f"edit {name}")
        build(job, f"scripts/{name}", "{}\n")
        finish(repo, job)
        refused(repo, job["id"], "governance or factory files")


def test_missing_checker_on_the_target_is_recorded_not_hidden(repo: Path) -> None:
    record = fg.integrate(repo, ready_job(repo)["id"])
    assert record["structureCheck"].startswith("skipped")

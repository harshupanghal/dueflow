#!/usr/bin/env python3
"""Software Factory guard: the Git steps that must be exact, kept out of prose.

The orchestrating session calls these commands; it never runs ``git merge`` itself.

    factory_guard.py job-init     create a job, its branch and worktree from the unit branch
    factory_guard.py check-round  read the four review verdicts of one round
    factory_guard.py integrate    squash an approved job into its unit branch, never into main
    factory_guard.py cleanup      remove the worktree and branch of an integrated job
    factory_guard.py db-lock      run a command while holding the shared test-database lock

Rules enforced here (and tested in factory/tests):
  * The target must be ``aidlc/<unit>``. ``main``, ``master`` and a missing branch are refused,
    and there is no fallback.
  * A job branch is created from the target in its own worktree. The main checkout, its branch and
    its uncommitted changes are never touched: integration moves the target branch with a
    compare-and-swap ``update-ref`` and refuses when the target is checked out anywhere.
  * Integration needs ``STATUS: READY``, four ``VERDICT: PASS`` files in the final round, and an
    ``APPROVE`` decision (or ``ESCALATE`` plus a recorded human approval). Unresolved CHANGES are
    never integrated.
  * A job may not change ``aidlc/``, ``.claude/`` or ``factory/``.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess  # noqa: S404
import sys
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

FORBIDDEN_TARGETS = {"main", "master", "HEAD"}
TARGET_RE = re.compile(r"^aidlc/(?P<unit>[a-z0-9][a-z0-9._-]*)$")
FORBIDDEN_PATHS = (
    "aidlc/",
    ".claude/",
    "factory/",
    "scripts/structure_check.py",
    "scripts/structure-baseline.json",
    "scripts/structure-exceptions.json",
)
REVIEWERS = ("code", "security", "ux", "ui")


class GateError(Exception):
    """A rule refused the operation. The message says what to fix."""


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(  # noqa: S603
        ["git", "-C", str(repo), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    if check and proc.returncode != 0:
        raise GateError(
            f"git {' '.join(args)} failed: {proc.stderr.strip() or proc.stdout.strip()}"
        )
    return proc


def main_repo(start: Path) -> Path:
    """The main checkout (parent of the shared git dir), even when started from a worktree."""
    common = git(start, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
    return Path(common).parent


def jobs_dir(repo: Path) -> Path:
    return repo / "factory" / "jobs"


def read_first_line(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").splitlines()[0].strip()
    except (OSError, IndexError):
        return ""


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------- target rules


def validate_target(repo: Path, target: str, unit: str | None = None) -> str:
    """Return the tip SHA of a valid unit branch or raise GateError. Never falls back to main."""
    if not target or not target.strip():
        raise GateError("no target branch given: a factory job needs --target aidlc/<unit>")
    if target in FORBIDDEN_TARGETS or target.removeprefix("refs/heads/") in FORBIDDEN_TARGETS:
        raise GateError(f"target '{target}' is refused: factory jobs never integrate into main")
    match = TARGET_RE.match(target)
    if not match:
        raise GateError(f"target '{target}' is not a unit branch: it must look like aidlc/<unit>")
    if unit is not None and match.group("unit") != unit:
        raise GateError(f"target '{target}' does not match unit '{unit}'")
    proc = git(
        repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{target}^{{commit}}", check=False
    )
    if proc.returncode != 0:
        raise GateError(f"target branch '{target}' does not exist: create it from main first")
    return proc.stdout.strip()


def branches_checked_out(repo: Path) -> dict[str, str]:
    """Map branch name to the worktree path that has it checked out."""
    out: dict[str, str] = {}
    path = ""
    for line in git(repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            path = line.removeprefix("worktree ")
        elif line.startswith("branch refs/heads/"):
            out[line.removeprefix("branch refs/heads/")] = path
    return out


# ---------------------------------------------------------------- job-init


def slugify(text: str) -> str:
    words = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-").split("-")
    return "-".join(w for w in words if w)[:40].strip("-") or "job"


def claim_job_id(repo: Path, slug: str) -> tuple[str, Path]:
    jobs = jobs_dir(repo)
    jobs.mkdir(parents=True, exist_ok=True)
    for _ in range(50):
        numbers = [int(p.name[:3]) for p in jobs.iterdir() if p.is_dir() and p.name[:3].isdigit()]
        job_id = f"{max(numbers, default=0) + 1:03d}-{slug}"
        folder = jobs / job_id
        try:
            folder.mkdir()  # atomic: only one session can claim a number
        except FileExistsError:
            continue
        return job_id, folder
    raise GateError("could not claim a job number")


def job_init(
    repo: Path,
    *,
    feature: str,
    slug: str | None,
    target: str,
    unit: str,
    task: str,
    requirements: Sequence[str],
    worktree_root: Path | None = None,
) -> dict[str, Any]:
    if not feature.strip():
        raise GateError("a job needs a feature text")
    if not task.strip() or not [r for r in requirements if r.strip()]:
        raise GateError("a job needs a task id and at least one requirement id (traceability)")
    base_sha = validate_target(repo, target, unit)
    job_id, folder = claim_job_id(repo, slugify(slug or feature))
    branch = f"factory/{job_id}"
    root = worktree_root or repo.parent / f"{repo.name}-factory"
    worktree = (root / job_id).resolve()
    try:
        if (
            git(
                repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", check=False
            ).returncode
            == 0
        ):
            raise GateError(f"branch {branch} already exists: another job owns it")
        if worktree.exists():
            raise GateError(f"worktree path {worktree} already exists: another job owns it")
        root.mkdir(parents=True, exist_ok=True)
        git(repo, "worktree", "add", "-b", branch, str(worktree), target)
    except GateError:
        folder.rmdir()
        raise
    job: dict[str, Any] = {
        "id": job_id,
        "feature": feature,
        "branch": branch,
        "worktree": str(worktree),
        "target": target,
        "targetBase": base_sha,
        "unit": unit,
        "task": task,
        "requirements": [r.strip() for r in requirements if r.strip()],
        "stage": "spec",
        "round": 0,
        "reviews": dict.fromkeys(REVIEWERS, "pending"),
    }
    write_job(folder, job)
    return job


def write_job(folder: Path, job: dict[str, Any]) -> None:
    tmp = folder / "job.json.tmp"
    tmp.write_text(json.dumps(job, indent=2) + "\n", encoding="utf-8")
    tmp.replace(folder / "job.json")


def load_job(repo: Path, job_id: str) -> tuple[Path, dict[str, Any]]:
    folder = jobs_dir(repo) / job_id
    try:
        job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GateError(f"job {job_id} has no readable job.json") from exc
    if job.get("id") != job_id:
        raise GateError(f"job.json id does not match folder {job_id}")
    return folder, job


# ---------------------------------------------------------------- reviews


def round_status(folder: Path, number: int) -> dict[str, str]:
    """Verdict per reviewer: PASS, CHANGES, MISSING or MALFORMED."""
    result: dict[str, str] = {}
    for name in REVIEWERS:
        path = folder / f"round-{number}" / f"review-{name}.md"
        if not path.is_file():
            result[name] = "MISSING"
            continue
        first = read_first_line(path)
        result[name] = (
            first.removeprefix("VERDICT: ")
            if first in ("VERDICT: PASS", "VERDICT: CHANGES")
            else "MALFORMED"
        )
    return result


# ---------------------------------------------------------------- integrate


def evidence_manifest(folder: Path) -> dict[str, str]:
    files = ["job.json", "spec.md", "build.md", "decision.md"]
    files += sorted(p.name for p in folder.glob("rework-*.md"))
    files += sorted(str(p.relative_to(folder)) for p in folder.glob("round-*/review-*.md"))
    return {name: sha256_file(folder / name) for name in files if (folder / name).is_file()}


def spec_title(folder: Path, fallback: str) -> str:
    for line in (
        (folder / "spec.md").read_text(encoding="utf-8").splitlines()
        if (folder / "spec.md").is_file()
        else []
    ):
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def integrate(repo: Path, job_id: str, *, human_approval: str | None = None) -> dict[str, Any]:
    folder, job = load_job(repo, job_id)
    target = str(job.get("target", ""))
    target_sha = validate_target(repo, target, str(job.get("unit", "")))
    branch = str(job["branch"])
    if (folder / "integration.json").exists():
        raise GateError(f"job {job_id} is already integrated")
    if read_first_line(folder / "build.md") != "STATUS: READY":
        raise GateError("build.md is missing or does not start with STATUS: READY")
    number = int(job.get("round", 0))
    if number < 1:
        raise GateError("no review round has run")
    verdicts = round_status(folder, number)
    if any(v != "PASS" for v in verdicts.values()):
        raise GateError(f"final review round {number} is not all PASS: {verdicts}")
    decision = read_first_line(folder / "decision.md")
    if decision == "ESCALATE":
        if not (human_approval and human_approval.strip()):
            raise GateError("the approver escalated: a human must approve (--human-approval)")
    elif decision != "APPROVE":
        raise GateError("decision.md is missing or its first line is not APPROVE")
    if (
        git(
            repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", check=False
        ).returncode
        != 0
    ):
        raise GateError(f"job branch {branch} does not exist")
    worktree = Path(str(job["worktree"]))
    if not worktree.is_dir():
        raise GateError(f"worktree {worktree} is missing")
    if git(worktree, "branch", "--show-current").stdout.strip() != branch:
        raise GateError("the job worktree is not on its job branch")
    if git(worktree, "status", "--porcelain").stdout.strip():
        raise GateError(
            "the job worktree has uncommitted changes: the builder must commit or discard them"
        )
    if target in branches_checked_out(repo):
        raise GateError(f"{target} is checked out in a worktree: integration would leave it stale")
    changed = git(repo, "diff", "--name-only", f"{target}...{branch}").stdout.split()
    if not changed:
        raise GateError("the job branch makes no change relative to the target")
    bad = [p for p in changed if p.startswith(FORBIDDEN_PATHS)]
    if bad:
        raise GateError(
            f"the job changes governance or factory files, which jobs may not: {bad[:5]}"
        )
    structure = structure_check(repo, target, worktree)
    merge = git(repo, "merge-tree", "--write-tree", "--no-messages", target, branch, check=False)
    if merge.returncode != 0:
        raise GateError("the job conflicts with the current target branch: rework or rebase it")
    tree = merge.stdout.strip().splitlines()[0]
    job_head = git(repo, "rev-parse", branch).stdout.strip()
    manifest = evidence_manifest(folder)
    manifest_sha = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    (folder / "evidence-manifest.json").write_text(
        json.dumps({"sha256": manifest_sha, "files": manifest}, indent=2) + "\n", encoding="utf-8"
    )
    approval = "APPROVE" if decision == "APPROVE" else "ESCALATE, approved by a human"
    message = (
        f"{job['task']}: {spec_title(folder, str(job['feature']))} [factory {job_id}]\n\n"
        f"Unit: {job['unit']}\nTask: {job['task']}\nRequirements: {', '.join(job['requirements'])}\n"
        f"Factory-Job: {job_id}\nFactory-Branch: {branch}\nJob-Head: {job_head}\n"
        f"Decision: {approval}\nFactory-Evidence: sha256:{manifest_sha}\n"
    )
    new_sha = git(repo, "commit-tree", tree, "-p", target_sha, "-m", message).stdout.strip()
    git(repo, "update-ref", "-m", f"factory {job_id}", f"refs/heads/{target}", new_sha, target_sha)
    try:
        verify_integration(repo, target, target_sha, new_sha, branch, job_head)
    except GateError:
        git(repo, "update-ref", f"refs/heads/{target}", target_sha, new_sha, check=False)
        raise
    record = {
        "job": job_id,
        "unit": job["unit"],
        "task": job["task"],
        "requirements": job["requirements"],
        "target": target,
        "commit": new_sha,
        "parent": target_sha,
        "jobHead": job_head,
        "decision": approval,
        "humanApproval": human_approval if decision == "ESCALATE" else None,
        "evidenceSha256": manifest_sha,
        "structureCheck": structure,
    }
    (folder / "integration.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    job["stage"] = "merged"
    write_job(folder, job)
    return record


def structure_check(repo: Path, target: str, worktree: Path) -> str:
    """Run the TARGET branch's structure checker and baseline against the job's tree.

    The job cannot weaken the check: it may not change the checker, the baseline or the exceptions
    (forbidden paths), and the copies used here come from the target branch, not from the job.
    Returns "passed", or "skipped: ..." when the target has no checker yet.
    """
    names = ("structure_check.py", "structure-baseline.json", "structure-exceptions.json")
    with tempfile.TemporaryDirectory() as tmp:
        for name in names:
            shown = git(repo, "show", f"{target}:scripts/{name}", check=False)
            if shown.returncode == 0:
                (Path(tmp) / name).write_text(shown.stdout, encoding="utf-8")
        if not (Path(tmp) / "structure_check.py").is_file():
            return "skipped: the target branch has no scripts/structure_check.py"
        proc = subprocess.run(  # noqa: S603
            [
                sys.executable,
                str(Path(tmp) / "structure_check.py"),
                "--root",
                str(worktree),
                "--baseline",
                str(Path(tmp) / "structure-baseline.json"),
                "--exceptions",
                str(Path(tmp) / "structure-exceptions.json"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    if proc.returncode != 0:
        raise GateError(
            f"the structure check failed (new violations or a missing baseline):\n{proc.stdout}{proc.stderr}"
        )
    return "passed"


def verify_integration(
    repo: Path, target: str, old: str, new: str, branch: str, job_head: str
) -> None:
    if git(repo, "rev-parse", f"refs/heads/{target}").stdout.strip() != new:
        raise GateError("verification failed: the target branch does not point at the new commit")
    if git(repo, "rev-parse", f"{new}^").stdout.strip() != old:
        raise GateError(
            "verification failed: the new commit's parent is not the previous target tip"
        )
    if git(repo, "rev-list", "--parents", "-n", "1", new).stdout.split()[1:] != [old]:
        raise GateError("verification failed: the commit is not a single-parent squash")
    if git(repo, "diff", "--quiet", old, new, check=False).returncode == 0:
        raise GateError("verification failed: the commit changes nothing")
    if git(repo, "merge-base", "--is-ancestor", old, job_head, check=False).returncode == 0 and (
        git(repo, "rev-parse", f"{new}^{{tree}}").stdout
        != git(repo, "rev-parse", f"{job_head}^{{tree}}").stdout
    ):
        raise GateError("verification failed: the squashed tree differs from the job branch tree")


# ---------------------------------------------------------------- cleanup


def cleanup(repo: Path, job_id: str) -> dict[str, str]:
    folder, job = load_job(repo, job_id)
    if not (folder / "integration.json").is_file():
        raise GateError("only an integrated job is cleaned up: no integration.json")
    worktree = str(job["worktree"])
    if Path(worktree).is_dir():
        git(repo, "worktree", "remove", worktree)  # refuses when the worktree has changes
    git(repo, "branch", "-D", str(job["branch"]))
    return {"removedWorktree": worktree, "removedBranch": str(job["branch"])}


# ---------------------------------------------------------------- db lock


def db_lock(repo: Path, command: Sequence[str], *, timeout: float, holder: str) -> int:
    """Run ``command`` while holding the one lock for the shared test database (port 5433)."""
    git_dir = Path(
        git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
    )
    with (git_dir / "factory-testdb.lock").open("a+") as handle:
        deadline = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    handle.seek(0)
                    raise GateError(
                        f"the test database is in use ({handle.read().strip() or 'unknown holder'})"
                    ) from None
                time.sleep(0.2)
        handle.seek(0)
        handle.truncate()
        handle.write(json.dumps({"holder": holder, "pid": os.getpid(), "command": list(command)}))
        handle.flush()
        try:
            return subprocess.run(list(command), check=False).returncode  # noqa: S603
        finally:
            handle.seek(0)
            handle.truncate()
            fcntl.flock(handle, fcntl.LOCK_UN)


# ---------------------------------------------------------------- cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--repo", type=Path, default=Path.cwd(), help="any path inside the repository"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("job-init")
    init.add_argument("--feature", required=True)
    init.add_argument("--slug")
    init.add_argument("--target", default="")
    init.add_argument("--unit", required=True)
    init.add_argument("--task", required=True)
    init.add_argument("--req", action="append", default=[])
    init.add_argument("--worktree-root", type=Path)
    rnd = sub.add_parser("check-round")
    rnd.add_argument("--job", required=True)
    rnd.add_argument("--round", type=int, required=True)
    integ = sub.add_parser("integrate")
    integ.add_argument("--job", required=True)
    integ.add_argument("--human-approval")
    clean = sub.add_parser("cleanup")
    clean.add_argument("--job", required=True)
    lock = sub.add_parser("db-lock")
    lock.add_argument("--timeout", type=float, default=1800.0)
    lock.add_argument("--holder", default="unknown")
    lock.add_argument("cmd", nargs=argparse.REMAINDER)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        repo = main_repo(args.repo)
        if args.command == "job-init":
            reqs = [r for chunk in args.req for r in chunk.split(",")]
            out: Any = job_init(
                repo,
                feature=args.feature,
                slug=args.slug,
                target=args.target,
                unit=args.unit,
                task=args.task,
                requirements=reqs,
                worktree_root=args.worktree_root,
            )
        elif args.command == "check-round":
            folder, _ = load_job(repo, args.job)
            out = round_status(folder, args.round)
            print(json.dumps(out))
            return (
                0
                if all(v == "PASS" for v in out.values())
                else (1 if "CHANGES" in out.values() else 2)
            )
        elif args.command == "integrate":
            out = integrate(repo, args.job, human_approval=args.human_approval)
        elif args.command == "cleanup":
            out = cleanup(repo, args.job)
        else:
            cmd = [c for c in args.cmd if c != "--"] if args.cmd[:1] == ["--"] else args.cmd
            if not cmd:
                raise GateError("db-lock needs a command after --")
            return db_lock(repo, cmd, timeout=args.timeout, holder=args.holder)
    except GateError as exc:
        print(f"factory-guard: refused: {exc}", file=sys.stderr)
        return 3
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

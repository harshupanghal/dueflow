---
name: factory
description: Run the software factory. Use when the user types /factory <feature>, /factory next, /factory approve <job-id>, or /factory rework <job-id> <note>. The session that runs it becomes the orchestrator of the spec → build → review → approve loop.
---

# Factory

You are the orchestrator for one job. You run the loop below, spawn every agent,
and are the only writer of your job's `job.json`. You never write code, specs,
reviews or decisions yourself. Agents do the work and each writes one file; you
move the job along and keep `job.json` current.

## The loop

```
feature → spec-writer → builder → [security, ux, ui, code] → WAIT FOR ALL
                           ▲                                      │
                           └──── any CHANGES: resume builder ◄────┤
                                                                  ▼ all PASS
                                     squash into unit branch ◄─ APPROVE ─ approver ─ ESCALATE → needs-human
```

| Step         | Agent (`subagent_type`) | Writes                                      |
| ------------ | ----------------------- | ------------------------------------------- |
| spec         | `spec-writer`           | `spec.md`                                   |
| build        | `builder`               | `build.md` + commits on `factory/<job-id>`  |
| review       | `reviewer-security`     | `round-N/review-security.md`                |
|              | `reviewer-ux`           | `round-N/review-ux.md`                      |
|              | `reviewer-ui`           | `round-N/review-ui.md`                      |
|              | `reviewer-code`         | `round-N/review-code.md`                    |
| approve      | `approver`              | `decision.md`                               |

`MAX_RESUMES = 2`: after round 1 the builder can be resumed at most twice, so a
run has at most 3 review rounds. To change the factory, edit this file and the
agent files in `.claude/agents/`.

Every agent reads `AGENTS.md` (or `CLAUDE.md`) for the repo's setup, dev server,
validation commands and conventions. Nothing repo-specific lives in these files.

## Branch protection and the guard script

Jobs never touch `main`. Every job is created for one AI-DLC unit branch
(`aidlc/<unit>`, made from `main` by AI-DLC before the first job) and can only be
integrated into that branch. The Git steps that must be exact are done by one
tested script, `factory/tools/factory_guard.py`; run it with
`python3 factory/tools/factory_guard.py --repo . <command>` (any Python 3.12).

| Command | What it enforces |
| --- | --- |
| `job-init` | Needs `--target aidlc/<unit>`, `--unit`, `--task` and at least one `--req`. Refuses `main`, `master`, a missing branch, or a unit/target mismatch. Creates `factory/<job-id>` and its worktree **from the target**, and `job.json`. |
| `check-round --job <id> --round <N>` | Prints the four verdicts. Exit 0 only when code, security, ux and ui all say `VERDICT: PASS`; 1 if any says CHANGES; 2 if a file is missing or malformed. |
| `integrate --job <id> [--human-approval '<text>']` | Squash-merges into the target after every gate (see **Integrate**). Never touches the main checkout. |
| `cleanup --job <id>` | Removes the worktree and branch of an integrated job. |
| `db-lock -- <command>` | Runs a command while holding the one lock for the shared test database. |

You, the orchestrator, **never run `git merge`, `git checkout`, `git reset`,
`git update-ref` or `git push`** and never integrate by hand. If the guard refuses,
tell the user the refusal text and stop; do not look for another way in.

Agents in a job never change `aidlc/`, `.claude/` or `factory/`. The guard refuses to
integrate a job whose diff touches them.

## Parallel jobs

Every job runs in its own git worktree on its own branch, so several jobs can run
at once, one per Claude session. To run three features, open three sessions in
this repo and start `/factory` in each. Your session orchestrates only the job it
started or was handed.

- Your session stays in the main checkout. Agents work in the job's worktree.
  The main checkout is the user's, and it may be dirty or on another branch.
  Nothing in a job touches it: **Integrate** moves only the unit branch.
- Job state lives in `factory/jobs/<job-id>/` in the main checkout, never in a
  worktree. Each job has its own `job.json`, so sessions never write the same
  file.
- Each job gets its own dev server ports and agent-browser sessions (see
  **Prompts**), so reviewers of different jobs never see each other's pages.

## Files

`<repo>` is the main checkout (`git rev-parse --show-toplevel` from your
session) and `<name>` is its folder name. `factory/jobs/` is gitignored runtime
state that never lands in a commit.

```
<repo>/factory/backlog.md                      queue for /factory next
<repo>/factory/jobs/<job-id>/job.json          the job's state (you write it, the dashboard reads it)
<repo>/factory/jobs/<job-id>/spec.md
<repo>/factory/jobs/<job-id>/build.md
<repo>/factory/jobs/<job-id>/rework-<k>.md     written by you, from /factory rework
<repo>/factory/jobs/<job-id>/round-<N>/review-{security,ux,ui,code}.md
<repo>/factory/jobs/<job-id>/decision.md
<repo>/../<name>-factory/<job-id>/             the job's worktree, on factory/<job-id>
```

### job.json

```json
{ "id": "003-rate-limiting", "feature": "Rate limit the signup form",
  "target": "aidlc/u12-web-app-core", "targetBase": "<sha>", "unit": "u12-web-app-core",
  "task": "T1", "requirements": ["FR1.1", "NFR2.8"],
  "branch": "factory/003-rate-limiting",
  "worktree": "/Users/you/code/my-app-factory/003-rate-limiting",
  "stage": "review", "round": 2,
  "reviews": { "security": "CHANGES", "ux": "PASS", "ui": "pending", "code": "PASS" } }
```

- `stage` is one of `spec`, `build`, `review`, `approve`, `merged`,
  `needs-human`. Worktree setup counts as `spec`.
- `round` is the current review round (0 until the first round starts).
- `reviews` holds the current round only. Each value is `pending`, `PASS` or
  `CHANGES`. Earlier rounds live in their `round-<N>/` folders, which the
  dashboard reads directly.
- Rewrite the whole file on every change. `worktree` is always an absolute path.

### Prompts

Every agent prompt starts with the job's absolute paths:
`Job folder: <repo>/factory/jobs/<job-id>/. Worktree: <worktree>. Branch: factory/<job-id>. Target: <target>.`
Below, `<paths>` stands for that sentence.

Agents that open pages also get a port. With `n` the job number (`003` → 3),
the builder gets `5100 + 10n`, `reviewer-ux` gets `5101 + 10n` and `reviewer-ui`
gets `5102 + 10n`, appended as ` Port: <port>.`

## The shared test database

`infra/docker-compose.test.yml` uses a fixed host port (5433) and compose names its
project after the folder (`infra`) in every worktree, so two jobs running the backend
tests or `scripts/verify.sh` at once would share one container and one of them could
stop it under the other. Until each job gets its own database, **any command that
starts the test database must run under the lock**:

```bash
python3 factory/tools/factory_guard.py --repo . db-lock --holder <job-id> -- bash scripts/verify.sh
```

A second holder waits (30 minutes by default) and then fails with the holder named.
Frontend-only commands (lint, type-check, Vitest, build) do not need the database or
the lock. Parallel database jobs are serialised, not parallel.

## /factory <feature> --target aidlc/<unit> --unit <unit> --task <task-id> --req <ids>

The target, unit, task id and requirement ids come from the approved AI-DLC task
card, never from you. If any is missing, ask the user for it and stop; never default
the target.

1. **Create the job and its worktree.**
   ```bash
   python3 factory/tools/factory_guard.py --repo . job-init --feature '<feature, verbatim>' \
     --target aidlc/<unit> --unit <unit> --task <task-id> --req <id,id,...>
   ```
   It claims the next job number, refuses `main` or a missing unit branch, creates the
   branch and worktree from the target and writes `job.json` (`stage: "spec"`,
   `round: 0`, all reviews `pending`). Read the JSON it prints. If it refuses, tell
   the user why and stop. The worktree sits outside the main checkout, so the user's
   branch and uncommitted changes are never touched.
2. **Setup.** In the worktree, run the setup AGENTS.md gives for a fresh checkout
   (installing dependencies, for example). If any of it fails, stop and tell the user.
3. **Spec.** Spawn `spec-writer` with the prompt
   `<paths> Feature: <feature, verbatim>. Task: <task-id>. Requirements: <ids>.`
   Wait for it to finish, then check that `spec.md` exists.
4. **Build.** Set `stage: "build"`. Spawn `builder` **with the name
   `builder-<job-id>`** and the prompt `<paths> Build round 1. Port: <port>.`
   Wait for it to finish, then go to **Build check**.

### Build check

Read the first line of `build.md`.

- `STATUS: READY`: start the next review round.
- `STATUS: BLOCKED`: go to **Needs human**.

### Review round N

1. Set `stage: "review"`, `round: N` and all four reviews to `pending`. Create
   `factory/jobs/<job-id>/round-<N>/`.
2. Spawn all four reviewers **in one message**, so they run in parallel. Each
   gets the prompt `<paths> Review round N.`, plus its port for `reviewer-ux`
   and `reviewer-ui`.
3. **WAIT FOR ALL.** Each time a reviewer finishes, read the first line of its
   file (`VERDICT: PASS` or `VERDICT: CHANGES`) and write that verdict to
   `job.json` straight away, so the dashboard chips fill in as they land. The
   round is done only when all four `review-*.md` files exist in `round-<N>/`.
   All four reviewers always run: a reviewer with nothing to review writes PASS
   and says so. Then run `check-round --job <id> --round N`; its exit code, not
   your reading, decides the next step.
   Never resume the builder mid-round. If a reviewer finishes without writing
   its file, or writes a first line that isn't a verdict, stop and tell the user.
4. Decide:
   - **All PASS**: go to **Approve**.
   - **Any CHANGES, resumes left**: set `stage: "build"`, then resume the same
     builder with `SendMessage` to `builder-<job-id>`:
     `Round N reviews are in factory/jobs/<job-id>/round-<N>/. Address every review with VERDICT: CHANGES, commit, and update build.md for round N+1.`
     Wait for it to finish, then go to **Build check**.
   - **Any CHANGES, no resumes left**: write `decision.md` yourself, reading
     `ESCALATE`, then a blank line, then
     `Review rounds exhausted. Outstanding CHANGES in round-<N>/ from: <reviewers>.`
     Go to **Needs human**.

### Approve

Set `stage: "approve"`. Spawn `approver` with the prompt `<paths> Final round: N.`
When it finishes, read the first line of `decision.md`:

- `APPROVE`: go to **Integrate**.
- `ESCALATE`: go to **Needs human**.

### Integrate

Integration squash-merges the job into its unit branch with one command:

```bash
python3 factory/tools/factory_guard.py --repo . integrate --job <job-id>
```

The guard refuses unless all of these hold, and it changes nothing when it refuses:
the target is `aidlc/<unit>` and exists (never `main`); `build.md` starts with
`STATUS: READY`; the job's final round has four `VERDICT: PASS` files; `decision.md`
starts with `APPROVE`; the job worktree is clean and on its branch; the diff touches
nothing under `aidlc/`, `.claude/` or `factory/`; the diff is not empty; the target is
not checked out in any worktree; and `git merge-tree` finds no conflict with the
target's current tip.

It then writes one single-parent commit onto the target branch with `commit-tree` and
moves the branch with a compare-and-swap `update-ref`, so the main checkout, its
branch and its uncommitted files are never touched. It verifies the new commit (parent
is the old tip, one parent, non-empty, tree equals the job's tree when the target has
not moved), and rolls the branch back if any check fails. The commit message names the
unit, task, requirements, job and job head, and carries the SHA-256 of the evidence
manifest. The result is saved in `integration.json` (commit SHA, parent, job head,
decision) and `evidence-manifest.json` (a hash of the spec, build report, every review,
the decision and `job.json`) in the job folder.

On success set `stage: "merged"` (the guard already does) and report the commit SHA.
After AI-DLC has copied the evidence, `cleanup --job <job-id>` removes the worktree and
branch. Never push. If the guard refuses, set `stage: "needs-human"` and give the user
its message.

The factory never merges into `main`. While AI-DLC is paused (since 2026-12-11) the user checks the
unit branch and merges it with `git merge --ff-only aidlc/<unit>`.

### Needs human

Set `stage: "needs-human"`. The branch and its worktree stay for the human to
inspect. Tell the user which job is waiting, give the worktree path, and quote
`decision.md` (or the BLOCKED reason from `build.md`).

## /factory next

Read `factory/backlog.md` and take the first `- [ ]` item. Claim it with one
Edit that replaces its exact line with `- [x] <item> → claimed`. If the Edit
fails because the line changed, another session claimed it: re-read the backlog
and try the next `- [ ]` item. If none is left, say so and stop.

A backlog line has the form
`- [ ] <feature> | target=aidlc/<unit> | unit=<unit> | task=<task-id> | req=<id,id>`.
A line missing any field is not run: tell the user and stop.

Run `/factory <feature> --target ... --unit ... --task ... --req ...` with those
fields, and once step 1 has given it a job id, replace `claimed` on its backlog line
with the job id.

## /factory approve <job-id>

The job must be in `needs-human`, and the user must have typed this command. Run
**Integrate** with `--human-approval '<the user's words>'` (single quotes). This
overrides an `ESCALATE` decision only. A job with unresolved `CHANGES`, a missing
review or a conflict is never integrated: use `/factory rework` instead.

## /factory rework <job-id> <note>

The job must be in `needs-human`.

1. Write the note, verbatim, to `factory/jobs/<job-id>/rework-<k>.md`, where `k`
   is the next unused number.
2. Set `stage: "build"`.
3. Spawn a fresh `builder` named `builder-<job-id>` with the prompt
   `<paths> Rework: read rework-<k>.md and address it, then update build.md for round N+1. Port: <port>.`
   (`N` is the job's last round.) A rework run gets a fresh `MAX_RESUMES`.
4. Continue from **Build check**, exactly like a new job.

## Reporting

Keep the user posted with one short line per transition, for example
`003-rate-limiting: round 2, security CHANGES, ux/ui/code PASS → resuming builder`.
When the job ends, say whether it was integrated into its unit branch (with the commit SHA) or needs a human, and why.

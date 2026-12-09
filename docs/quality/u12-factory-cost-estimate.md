# U12 Software Factory execution estimate

Status: estimate, not measurement. No factory job has run yet, so nothing below is calibrated. Task T1 is the calibration run: after it, replace the assumptions with its measured numbers.

## What is counted exactly (from the plan and the factory rules)

Per task: 1 spec-writer, 1 builder, 4 reviewers per review round, 1 approver, up to 2 builder resumes (3 rounds maximum).

| Case | Agent runs per task | Over T1 to T10 |
|---|---|---|
| Best (no rework) | 1 + 1 + 4 + 1 = 7 | 70 |
| Expected (half the tasks need one rework round) | about 10 | about 100 |
| Worst (every task uses all 3 rounds) | 1 + 3 + 12 + 1 = 17 | 170 |

Tasks T1, T9 and T10 have no screens, so UX and UI reviewers are short for those. T1, T3 and T9 escalate to a person by rule. Each goes through a full human decision.

## What is not known (assumptions to measure on T1)

| Quantity | Assumption | How to measure |
|---|---|---|
| Tokens per reviewer run | unknown; scales with the diff and files read | read the usage figures of T1's four reviewers |
| Tokens per builder run | largest item; scales with task size (T5 and T7 are the largest cards) | T1 build, then compare card sizes |
| Wall-clock per task | unknown; the builder and the database tests dominate | T1 job timestamps |
| Price per token | not stated here; depends on the model and plan in use | apply the current rate card to the measured tokens |

Estimated total = (measured tokens for T1) x (relative size of each card) x (rework factor above 1.0 to 1.7) x (current price per token). Run T1 first; the estimate is then replaced by a measured one, with a range, before T2 starts.

## Cost levers
- Reviews are 4 of 7 runs per task. Running only the code and security reviewers for tasks with no UI (T1, T9, T10) removes 2 runs per such task.
- The structure check and the card's own tests run before review, which reduces rework rounds.
- Smaller task cards cost less per rework round; T5 and T7 are candidates for splitting if T1 shows large rounds.

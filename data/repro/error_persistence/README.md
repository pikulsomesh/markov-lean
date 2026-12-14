# Label files for the error-persistence analysis

Read by `python -m markov_lean.error_persistence` (results in `results/error_persistence/`, draft text in
`paper/appendix_drafts/error_persistence.tex`). Each file is a copy of a label table pushed to a data branch, with
the columns `proof_id, step, judge, msc, confidence`; `SHA256SUMS` in this folder has their checksums. No API call
is needed to rebuild the analysis from them.

| file | labels | judges (column `judge`) | copied from |
|---|---|---|---|
| `claude_reruns_labels.parquet` | 21,270 on 300 pilot proofs | `claude-haiku-5-5#ordered`, `claude-sonnet-5-5#ordered` (a fresh run of each judge with the steps in proof order), `#shuffled` (the same steps in a shuffled order) | branch `mac-results` at `0e7660f`, `results/context_control/claude/labels.parquet` |
| `step_one_goal_labels.parquet` | 9,959 on 445 proofs | `nim/stepfun-ai/step-5-preview#batched` (whole proof per call) and `#one_goal` (one goal per call, with the theorem name and statement) | branch `one-goal-labels` at `165b6b5`, `results/one_goal/stepfun-ai_step-5-preview/labels.parquet` |
| `step_one_goal_bare_labels.parquet` | 32,154 on 1,000 proofs (16,188 `#batched`, 15,966 `#one_goal_bare`) | `#batched` and `#one_goal_bare` (one goal per call, theorem name and statement hidden) | branch `one-goal-bare-labels` at `f5c21a578582d270e2c7e2d6e4135c5cd4c1f351` (Dec 14, 06:58 UTC), `results/one_goal/stepfun-ai_step-5-preview_goal/labels.parquet` |

The names-hidden copy is the final one-goal run: 15,966 of the 15,969 one-goal requests answered OK (3 stopped at
the token limit). One whole-proof request was still being retried at that commit; it does not change the one-goal
labels. Earlier copy: `4eab663` (Dec 13, 18:47 UTC), 23,171 labels on 717 proofs, part of the run.

The production labels of Haiku and Sonnet come from `../pilot_judge_labels.parquet` and the expert pairs from
`results/calibration/expert/pairs.csv`.

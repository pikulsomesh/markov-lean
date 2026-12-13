# Label files for the error-persistence analysis

Read by `python -m markov_lean.error_persistence` (results in `results/error_persistence/`, draft text in
`paper/appendix_drafts/error_persistence.tex`). Each file is a copy of a label table pushed to a data branch, with
the columns `proof_id, step, judge, msc, confidence`; `SHA256SUMS` in this folder has their checksums. No API call
is needed to rebuild the analysis from them.

| file | labels | judges (column `judge`) | copied from |
|---|---|---|---|
| `claude_reruns_labels.parquet` | 21,270 on 300 pilot proofs | `claude-haiku-5-5#ordered`, `claude-sonnet-5-5#ordered` (a fresh run of each judge with the steps in proof order), `#shuffled` (the same steps in a shuffled order) | branch `mac-results` at `0e7660f`, `results/context_control/claude/labels.parquet` |
| `step_one_goal_labels.parquet` | 9,959 on 445 proofs | `nim/stepfun-ai/step-5-preview#batched` (whole proof per call) and `#one_goal` (one goal per call, with the theorem name and statement) | branch `one-goal-labels` at `165b6b5`, `results/one_goal/stepfun-ai_step-5-preview/labels.parquet` |
| `step_one_goal_bare_labels.parquet` | 23,171 on 717 proofs | `#batched` and `#one_goal_bare` (one goal per call, theorem name and statement hidden) | branch `one-goal-bare-labels` at `4eab663` (Dec 13, 18:47 UTC), `results/one_goal/stepfun-ai_step-5-preview_goal/labels.parquet` |

The names-hidden run (`step_one_goal_bare_labels.parquet`) was still running when this copy was made, so it holds
part of that run. To refresh it once the run is finished, copy the same path from the newest commit of
`one-goal-bare-labels`, update `SHA256SUMS` here and rerun the module; every other input is unchanged.

The production labels of Haiku and Sonnet come from `../pilot_judge_labels.parquet` and the expert pairs from
`results/calibration/expert/pairs.csv`.

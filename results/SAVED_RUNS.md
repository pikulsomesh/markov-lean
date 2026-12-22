# Saved runs

Model answers and search records that the analyses were run on, kept at the paths the code writes them to.
The rebuild from `data/repro/` does not need these. The search appendix does (`search_paths`, which also needs LeanDojo, and the Haiku search reports); the rest are raw records kept so that they are not only on a side branch.
The Haiku reports rebuild with `python -m markov_lean.search.haiku_search report results/haiku_search/full/<case>`, then `pool` over the six case folders.
Checksums: `sha256sum -c results/SAVED_RUNS.sha256` from the repository root.

| folder | files | MB | copied from branch (commit) |
|---|---|---|---|
| `data/search_windows/` | 1 | 0.1 | search-judge-run/k4-rerun (a91e432) |
| `results/ai_human/` | 5 | 0.8 | mac-results (0e7660f) |
| `results/ai_vs_human_nim/` | 45 | 3.5 | mac-results (0e7660f) |
| `results/cases/carleson/` | 12 | 1.6 | mac-results (0e7660f) |
| `results/cases/euler/` | 11 | 0.5 | mac-results (0e7660f) |
| `results/cases/navier_stokes/` | 11 | 1.2 | mac-results (0e7660f) |
| `results/cases/pnt/` | 12 | 1.4 | mac-results (0e7660f) |
| `results/cases/sphere_packing/` | 12 | 0.5 | mac-results (0e7660f) |
| `results/claude_contexts/` | 10 | 1.7 | claude-contexts-results (6489d15) |
| `results/claude_no_proof_label/` | 5 | 0.2 | claude-no-proof-label-results (d1ebf69) |
| `results/claude_one_goal/` | 24 | 3.8 | claude-one-goal-results (53cc99b) |
| `results/claude_one_goal_wide/` | 14 | 3.3 | claude-one-goal-wide-results (9a920ed) |
| `results/claude_proof_view/` | 6 | 0.8 | claude-proof-view-results (70ff9a7) |
| `results/claude_proof_view_wide/` | 7 | 0.9 | claude-proof-view-wide-results (2c522bf) |
| `results/context_control/` | 18 | 0.6 | mac-results (0e7660f) |
| `results/gold/` | 73 | 0.8 | mac-results (0e7660f) |
| `results/haiku_search/full/` | 48 | 86.7 | haiku-search-results (d1b89a3) |
| `results/haiku_search/pilot/` | 7 | 0.4 | haiku-search-results (d1b89a3) |
| `results/haiku_search/pilot-b/` | 7 | 0.8 | haiku-search-results (d1b89a3) |
| `results/judge_families/` | 90 | 0.6 | claude/judge-families-results (dc7b8cf) |
| `results/mac_overnight/` | 19 | 3.5 | mac-results (0e7660f) |
| `results/mac_overnight_b64/` | 9 | 4.6 | mac-results (0e7660f) |
| `results/one_goal/nvidia_nemotron-3.5-super-vl-120b-a12b_goal/` | 5 | 1.7 | one-goal-bare-labels (15d812d) |
| `results/one_goal/stepfun-ai_step-5-preview/` | 4 | 0.6 | one-goal-labels (165b6b5) |
| `results/one_goal/stepfun-ai_step-5-preview_goal/` | 4 | 2.1 | one-goal-bare-labels (15d812d) |
| `results/one_goal/stepfun-ai_step-5-preview_proof/` | 3 | 3.2 | proof-view-labels (bcde822) |
| `results/pfr/` | 20 | 1.2 | mac-results (0e7660f) |
| `results/pilot3/agreement/` | 2 | 0.0 | mac-results (0e7660f) |
| `results/pilot3/classifier_prior/` | 2 | 27.1 | mac-results (0e7660f) |
| `results/pilot3/judge/` | 28 | 4.4 | mac-results (0e7660f) |
| `results/pilot3/msm/` | 2 | 0.4 | mac-results (0e7660f) |
| `results/pilot3/significance/` | 1 | 0.0 | mac-results (0e7660f) |
| `results/pilot3/switches/` | 7 | 4.5 | mac-results (0e7660f) |
| `results/search_judge/` | 16 | 0.0 | search-judge-results (940f5a3) |
| `results/search_judge2/` | 12 | 0.0 | search-judge-results-2 (32b2fd3) |
| `results/three_judges/` | 1 | 0.1 | mac-results (0e7660f) |
| `results/venue/` | 2 | 0.0 | mac-results (0e7660f) |

## Changes made in copying

- `progress.jsonl`, `proposals.jsonl` and `goals.jsonl` are gzip-compressed (`gunzip -k` restores them).
- `search_judge/` and `search_judge2/` sit under `results/`; pass those paths to `search_paths --judge-labels`.
- `runs.jsonl` of the two overnight search runs: the machine's home directory is written as `/Users/user`.

## Not copied, because it can be rebuilt

Request prompts (`requests.jsonl`), Lean extraction dumps (`raw/*.jsonl`), step tables, per-project working folders (`work*/`),
CSV copies of `labels.parquet`, the `trace.jsonl` twin of each `trace.parquet`, `results/pilot3/bridges/`, the Markov
featurizer (`featurizer.pkl`, refit from LeanDojo), smoke runs, early pilots, logs and run state.

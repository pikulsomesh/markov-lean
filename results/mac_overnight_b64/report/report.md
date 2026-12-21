# Search report

> **Local runs: a quantized prover (deepseek-prover-v1.5-rl_q4_k_m.gguf) run by llama.cpp on one machine with a small budget (64 expansions, 1200 s per problem). Pass rates are not comparable with the vLLM runs on EC2 or with published numbers; only the paired comparisons between conditions within these runs are meaningful.**

## pass@k

Mean over problems of the unbiased pass@k; brackets are 95% percentile bootstrap CIs over problems (2000 resamples). Statement errors count as unsolved.

| benchmark | condition | problems | seeds | pass@1 (%) | stmt errors | mean exp. (solved) | median time (s) |
|---|---|---|---|---|---|---|---|
| minif2f | lm | 244 | 1 | 40.6 [34.4, 46.7] | 32 | 3.9 | 41.3 |
| minif2f | area_l0.3 | 244 | 1 | 41.4 [35.2, 47.5] | 32 | 4.7 | 40.2 |
| minif2f | classifier_l0.3 | 244 | 1 | 41.0 [34.8, 47.1] | 32 | 4.4 | 41.3 |
| minif2f | random_l0.3 | 244 | 1 | 41.0 [34.8, 47.1] | 32 | 4.1 | 40.8 |

## Paired comparisons

Each condition against `lm` on the problems both ran. Diff is the mean per-problem pass@1 difference in points with a paired bootstrap CI; McNemar is exact on solved-in-any-seed, Holm-adjusted within each benchmark.

| benchmark | condition | n | rate (%) | base (%) | diff (pts) | p boot | only cond/base | p McNemar | p Holm |
|---|---|---|---|---|---|---|---|---|---|
| minif2f | area_l0.3 | 244 | 41.4 | 40.6 | 0.8 [0.0, 2.0] | 0.274 | 2/0 | 0.500 | 1.000 |
| minif2f | classifier_l0.3 | 244 | 41.0 | 40.6 | 0.4 [0.0, 1.2] | 0.616 | 1/0 | 1.000 | 1.000 |
| minif2f | random_l0.3 | 244 | 41.0 | 40.6 | 0.4 [0.0, 1.2] | 0.649 | 1/0 | 1.000 | 1.000 |

## Detectable effect

The smallest gain in solve rate each comparison would find with 80% power (exact McNemar, two-sided, alpha 0.05, no Holm correction), at its number of problems and the share of problems the two conditions disagree on so far. A dash: too few problems disagree for any gain to reach 80%.

| benchmark | condition | n | disagree (%) | detectable gain (pts) |
|---|---|---|---|---|
| minif2f | area_l0.3 | 244 | 0.8 | -- |
| minif2f | classifier_l0.3 | 244 | 0.4 | -- |
| minif2f | random_l0.3 | 244 | 0.4 | -- |

## pass@1 by area (`root_area`)

| benchmark | area | condition | n | pass@1 (%) |
|---|---|---|---|---|
| minif2f | 0 | lm | 35 | 68.6 [51.4, 82.9] |
| minif2f | 0 | area_l0.3 | 35 | 71.4 [57.1, 85.7] |
| minif2f | 0 | classifier_l0.3 | 35 | 71.4 [57.1, 85.7] |
| minif2f | 0 | random_l0.3 | 35 | 68.6 [51.4, 82.9] |
| minif2f | 9 | lm | 177 | 42.4 [35.0, 49.7] |
| minif2f | 9 | area_l0.3 | 177 | 42.9 [35.6, 50.3] |
| minif2f | 9 | classifier_l0.3 | 177 | 42.4 [34.5, 49.7] |
| minif2f | 9 | random_l0.3 | 177 | 42.9 [36.2, 50.3] |
| minif2f | unknown | lm | 32 | 0.0 [0.0, 0.0] |
| minif2f | unknown | area_l0.3 | 32 | 0.0 [0.0, 0.0] |
| minif2f | unknown | classifier_l0.3 | 32 | 0.0 [0.0, 0.0] |
| minif2f | unknown | random_l0.3 | 32 | 0.0 [0.0, 0.0] |

## Gain over `lm` by area (`root_area`)

Mean per-problem pass@1 difference in points on the area's problems both ran, with a paired bootstrap CI. Small areas have wide intervals; no multiple-comparison correction.

| benchmark | area | condition | n | gain (pts) | only cond/base |
|---|---|---|---|---|---|
| minif2f | 0 | area_l0.3 | 35 | +2.9 [+0.0, +8.6] | 1/0 |
| minif2f | 0 | classifier_l0.3 | 35 | +2.9 [+0.0, +8.6] | 1/0 |
| minif2f | 0 | random_l0.3 | 35 | +0.0 [+0.0, +0.0] | 0/0 |
| minif2f | 9 | area_l0.3 | 177 | +0.6 [+0.0, +1.7] | 1/0 |
| minif2f | 9 | classifier_l0.3 | 177 | +0.0 [+0.0, +0.0] | 0/0 |
| minif2f | 9 | random_l0.3 | 177 | +0.6 [+0.0, +1.7] | 1/0 |
| minif2f | unknown | area_l0.3 | 32 | +0.0 [+0.0, +0.0] | 0/0 |
| minif2f | unknown | classifier_l0.3 | 32 | +0.0 [+0.0, +0.0] | 0/0 |
| minif2f | unknown | random_l0.3 | 32 | +0.0 [+0.0, +0.0] | 0/0 |

## Proof length and search effort

Over runs. Length is in tactics, over solved runs; stops are shares of all runs.

| benchmark | condition | runs | solved (%) | length median [IQR] | length mean | exp. to solve (median) | nodes/run | nodes/exp. | budget (%) | wall time (%) | exhausted (%) | stmt error (%) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| minif2f | lm | 244 | 40.6 | 3 [1, 4] | 2.86 | 3 | 21.0 | 1.37 | 13.1 | 1.2 | 32.0 | 13.1 |
| minif2f | area_l0.3 | 244 | 41.4 | 2 [1, 4] | 2.82 | 3 | 21.3 | 1.40 | 12.3 | 1.2 | 32.0 | 13.1 |
| minif2f | classifier_l0.3 | 244 | 41.0 | 2 [1, 4] | 2.79 | 3 | 21.4 | 1.40 | 12.7 | 1.2 | 32.0 | 13.1 |
| minif2f | random_l0.3 | 244 | 41.0 | 2 [1, 4] | 2.77 | 3 | 21.2 | 1.40 | 12.7 | 1.2 | 32.0 | 13.1 |

## Effort on runs both solved (against `lm`)

Pairs are (problem, seed) runs solved under both conditions. The expansion ratio is the geometric mean over problems of condition / baseline expansions (below 1: fewer prover calls); Wilcoxon is on the per-problem log ratios. Only problems both solve count, so this is about speed, not coverage.

| benchmark | condition | pairs | problems | median exp. cond/base | exp. ratio | length diff (tactics) | p Wilcoxon |
|---|---|---|---|---|---|---|---|
| minif2f | area_l0.3 | 99 | 99 | 3 / 3 | 1.01 [0.99, 1.03] | -0.09 [-0.17, -0.02] | 0.245 |
| minif2f | classifier_l0.3 | 99 | 99 | 3 / 3 | 1.01 [0.99, 1.02] | -0.09 [-0.17, -0.02] | 0.186 |
| minif2f | random_l0.3 | 99 | 99 | 3 / 3 | 1.00 [0.98, 1.02] | -0.12 [-0.20, -0.05] | 0.989 |

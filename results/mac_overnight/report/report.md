# Search report

> **Local runs: a quantized prover (deepseek-prover-v1.5-rl_q4_k_m.gguf) run by llama.cpp on one machine with a small budget (12 expansions, 180 s per problem). Pass rates are not comparable with the vLLM runs on EC2 or with published numbers; only the paired comparisons between conditions within these runs are meaningful.**

## pass@k

Mean over problems of the unbiased pass@k; brackets are 95% percentile bootstrap CIs over problems (2000 resamples). Statement errors count as unsolved.

| benchmark | condition | problems | seeds | pass@1 (%) | stmt errors | mean exp. (solved) | median time (s) |
|---|---|---|---|---|---|---|---|
| minif2f | lm | 244 | 1 | 39.8 [33.6, 45.9] | 32 | 3.4 | 41.3 |
| minif2f | area_l0.3 | 244 | 1 | 39.3 [33.2, 45.5] | 32 | 3.3 | 40.1 |
| minif2f | random_l0.3 | 244 | 1 | 39.3 [33.2, 45.5] | 32 | 3.3 | 40.3 |
| putnam | lm | 150 | 1 | 1.3 [0.0, 3.3] | 7 | 6.5 | 42.0 |
| putnam | area_l0.3 | 150 | 1 | 1.3 [0.0, 3.3] | 7 | 6.5 | 40.5 |
| putnam | random_l0.3 | 150 | 1 | 1.3 [0.0, 3.3] | 7 | 6.5 | 40.9 |

## Paired comparisons

Each condition against `lm` on the problems both ran. Diff is the mean per-problem pass@1 difference in points with a paired bootstrap CI; McNemar is exact on solved-in-any-seed, Holm-adjusted within each benchmark.

| benchmark | condition | n | rate (%) | base (%) | diff (pts) | p boot | only cond/base | p McNemar | p Holm |
|---|---|---|---|---|---|---|---|---|---|
| minif2f | area_l0.3 | 244 | 39.3 | 39.8 | -0.4 [-1.2, 0.0] | 0.640 | 0/1 | 1.000 | 1.000 |
| minif2f | random_l0.3 | 244 | 39.3 | 39.8 | -0.4 [-1.2, 0.0] | 0.623 | 0/1 | 1.000 | 1.000 |
| putnam | area_l0.3 | 150 | 1.3 | 1.3 | 0.0 [0.0, 0.0] | 1.000 | 0/0 | 1.000 | 1.000 |
| putnam | random_l0.3 | 150 | 1.3 | 1.3 | 0.0 [0.0, 0.0] | 1.000 | 0/0 | 1.000 | 1.000 |

## Detectable effect

The smallest gain in solve rate each comparison would find with 80% power (exact McNemar, two-sided, alpha 0.05, no Holm correction), at its number of problems and the share of problems the two conditions disagree on so far. A dash: too few problems disagree for any gain to reach 80%.

| benchmark | condition | n | disagree (%) | detectable gain (pts) |
|---|---|---|---|---|
| minif2f | area_l0.3 | 244 | 0.4 | -- |
| minif2f | random_l0.3 | 244 | 0.4 | -- |
| putnam | area_l0.3 | 150 | 0.0 | -- |
| putnam | random_l0.3 | 150 | 0.0 | -- |

## pass@1 by area (`root_area`)

| benchmark | area | condition | n | pass@1 (%) |
|---|---|---|---|---|
| minif2f | 0 | lm | 35 | 68.6 [51.4, 82.9] |
| minif2f | 0 | area_l0.3 | 35 | 68.6 [54.3, 82.9] |
| minif2f | 0 | random_l0.3 | 35 | 68.6 [51.4, 82.9] |
| minif2f | 9 | lm | 177 | 41.2 [33.9, 48.6] |
| minif2f | 9 | area_l0.3 | 177 | 40.7 [33.3, 47.5] |
| minif2f | 9 | random_l0.3 | 177 | 40.7 [33.3, 48.0] |
| minif2f | unknown | lm | 32 | 0.0 [0.0, 0.0] |
| minif2f | unknown | area_l0.3 | 32 | 0.0 [0.0, 0.0] |
| minif2f | unknown | random_l0.3 | 32 | 0.0 [0.0, 0.0] |
| putnam | 0 | lm | 4 | 25.0 [0.0, 75.0] |
| putnam | 0 | area_l0.3 | 4 | 25.0 [0.0, 75.0] |
| putnam | 0 | random_l0.3 | 4 | 25.0 [0.0, 75.0] |
| putnam | 9 | lm | 139 | 0.7 [0.0, 2.2] |
| putnam | 9 | area_l0.3 | 139 | 0.7 [0.0, 2.2] |
| putnam | 9 | random_l0.3 | 139 | 0.7 [0.0, 2.2] |
| putnam | unknown | lm | 7 | 0.0 [0.0, 0.0] |
| putnam | unknown | area_l0.3 | 7 | 0.0 [0.0, 0.0] |
| putnam | unknown | random_l0.3 | 7 | 0.0 [0.0, 0.0] |

## Gain over `lm` by area (`root_area`)

Mean per-problem pass@1 difference in points on the area's problems both ran, with a paired bootstrap CI. Small areas have wide intervals; no multiple-comparison correction.

| benchmark | area | condition | n | gain (pts) | only cond/base |
|---|---|---|---|---|---|
| minif2f | 0 | area_l0.3 | 35 | +0.0 [+0.0, +0.0] | 0/0 |
| minif2f | 0 | random_l0.3 | 35 | +0.0 [+0.0, +0.0] | 0/0 |
| minif2f | 9 | area_l0.3 | 177 | -0.6 [-1.7, +0.0] | 0/1 |
| minif2f | 9 | random_l0.3 | 177 | -0.6 [-1.7, +0.0] | 0/1 |
| minif2f | unknown | area_l0.3 | 32 | +0.0 [+0.0, +0.0] | 0/0 |
| minif2f | unknown | random_l0.3 | 32 | +0.0 [+0.0, +0.0] | 0/0 |
| putnam | 0 | area_l0.3 | 4 | +0.0 [+0.0, +0.0] | 0/0 |
| putnam | 0 | random_l0.3 | 4 | +0.0 [+0.0, +0.0] | 0/0 |
| putnam | 9 | area_l0.3 | 139 | +0.0 [+0.0, +0.0] | 0/0 |
| putnam | 9 | random_l0.3 | 139 | +0.0 [+0.0, +0.0] | 0/0 |
| putnam | unknown | area_l0.3 | 7 | +0.0 [+0.0, +0.0] | 0/0 |
| putnam | unknown | random_l0.3 | 7 | +0.0 [+0.0, +0.0] | 0/0 |

## Proof length and search effort

Over runs. Length is in tactics, over solved runs; stops are shares of all runs.

| benchmark | condition | runs | solved (%) | length median [IQR] | length mean | exp. to solve (median) | nodes/run | nodes/exp. | budget (%) | wall time (%) | exhausted (%) | stmt error (%) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| minif2f | lm | 244 | 39.8 | 3 [1, 4] | 2.75 | 3 | 9.9 | 1.77 | 26.2 | 3.3 | 17.6 | 13.1 |
| minif2f | area_l0.3 | 244 | 39.3 | 2 [1, 4] | 2.64 | 3 | 10.2 | 1.82 | 26.6 | 3.3 | 17.6 | 13.1 |
| minif2f | random_l0.3 | 244 | 39.3 | 2 [1, 4] | 2.61 | 3 | 10.1 | 1.81 | 25.8 | 4.1 | 17.6 | 13.1 |
| putnam | lm | 150 | 1.3 | 6 [5, 8] | 6.50 | 6 | 7.4 | 1.52 | 26.0 | 6.0 | 62.0 | 4.7 |
| putnam | area_l0.3 | 150 | 1.3 | 6 [5, 8] | 6.50 | 6 | 7.5 | 1.53 | 25.3 | 6.0 | 62.7 | 4.7 |
| putnam | random_l0.3 | 150 | 1.3 | 6 [5, 8] | 6.50 | 6 | 7.6 | 1.55 | 25.3 | 6.0 | 62.7 | 4.7 |

## Effort on runs both solved (against `lm`)

Pairs are (problem, seed) runs solved under both conditions. The expansion ratio is the geometric mean over problems of condition / baseline expansions (below 1: fewer prover calls); Wilcoxon is on the per-problem log ratios. Only problems both solve count, so this is about speed, not coverage.

| benchmark | condition | pairs | problems | median exp. cond/base | exp. ratio | length diff (tactics) | p Wilcoxon |
|---|---|---|---|---|---|---|---|
| minif2f | area_l0.3 | 96 | 96 | 3 / 3 | 1.00 [0.99, 1.02] | -0.07 [-0.16, -0.01] | 0.532 |
| minif2f | random_l0.3 | 96 | 96 | 3 / 3 | 1.00 [0.98, 1.03] | -0.11 [-0.20, -0.05] | 0.807 |
| putnam | area_l0.3 | 2 | 2 | 6 / 6 | 1.00 [1.00, 1.00] | +0.00 [+0.00, +0.00] | 1.000 |
| putnam | random_l0.3 | 2 | 2 | 6 / 6 | 1.00 [1.00, 1.00] | +0.00 [+0.00, +0.00] | 1.000 |

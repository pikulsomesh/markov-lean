# Search report

> **Local runs: a quantized prover (deepseek-prover-v1.5-rl_q4_k_m.gguf) run by llama.cpp on one machine with a small budget (12 expansions, 180 s per problem). Pass rates are not comparable with the vLLM runs on EC2 or with published numbers; only the paired comparisons between conditions within these runs are meaningful.**

## pass@k

Mean over problems of the unbiased pass@k; brackets are 95% percentile bootstrap CIs over problems (2000 resamples). Statement errors count as unsolved.

| benchmark | condition | problems | seeds | pass@1 (%) | stmt errors | mean exp. (solved) | median time (s) |
|---|---|---|---|---|---|---|---|
| minif2f | lm | 10 | 1 | 60.0 [30.0, 90.0] | 1 | 3.8 | 51.9 |

## Paired comparisons

No benchmark has the baseline condition `lm`.

## pass@1 by area (`root_area`)

| benchmark | area | condition | n | pass@1 (%) |
|---|---|---|---|---|
| minif2f | 0 | lm | 1 | 0.0 [0.0, 0.0] |
| minif2f | 9 | lm | 8 | 75.0 [37.5, 100.0] |
| minif2f | unknown | lm | 1 | 0.0 [0.0, 0.0] |

## Proof length and search effort

Over runs. Length is in tactics, over solved runs; stops are shares of all runs.

| benchmark | condition | runs | solved (%) | length median [IQR] | length mean | exp. to solve (median) | nodes/run | nodes/exp. | budget (%) | wall time (%) | exhausted (%) | stmt error (%) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| minif2f | lm | 10 | 60.0 | 2 [1, 4] | 2.50 | 2 | 8.5 | 1.67 | 10.0 | 10.0 | 10.0 | 10.0 |

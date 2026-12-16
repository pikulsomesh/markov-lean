# Judge stability of the area transition structure (paired, common proofs and steps)

Existing labels only, no API call. Command: `python -m markov_lean.judge_transition_stability --mathlib-labels results/pilot3/judge/labels.parquet --mathlib-steps results/pilot3/judge/sample_steps.parquet --mathlib-nim results/pilot3/judge/nim --cases-root data/case_labels/results --nim-root data/case_labels --out results/rebuild/judge_stability --figure paper/figures/judge_stability`. Run time 1037 s. 1000 paired bootstrap resamples of proofs (200 for the two-cluster partitions); 95% intervals: percentile for the Jaccard overlap, the top-destination agreement and the ARI, bias-corrected percentile (the 2.5% and 97.5% quantiles shifted by the bootstrap's mean bias, clipped to the metric's range) for the rest; split-half columns give the median and the 2.5% and 97.5% quantiles over 200 random half splits.

Every comparison uses one *common set* per judge pair: proofs of 8 or more tactics, the steps both judges labelled, and the proofs with 2 or more such steps (*steps*). For Haiku or Sonnet against the Claude consensus the step-matched set makes the two identical by construction (the consensus is the steps where Haiku and Sonnet agree), so those pairs are *proofs*-matched: same proofs, each judge on its own labelled steps. Terms: *area* = two-digit Mathematics Subject Classification (MSC 2020) code; *switch* = consecutive labelled steps in different areas; *potential* (phi) = Hodge potential, high for areas proofs move into; *shared core* = areas with 0.5% or more of the labelled steps under both judges; *ARI* = adjusted Rand index (1 = same partition, 0 = chance); *JSD* = Jensen-Shannon divergence in bits between the two judges' switch-matrix rows (rows with 20+ switches out under both, weighted by their switches); *split-half* = the same JSD between two random halves of the common proofs under one judge (half the data per side, so about twice the full-set sampling divergence); *prevalence* = share of proofs with at least one switch.

## 0. Summary over the computed pairs

Claude pairs = Haiku, Sonnet and the consensus among themselves; NVIDIA pairs = every pair with Nemotron, StepFun or GLM. 'Above 0' counts pairs whose whole interval lies above 0; 'JSD above split-half' counts pairs whose JSD interval lies above the larger of the two split-half medians.

| corpus | pairs | median Spearman phi (pairs with phi) | Spearman phi above 0 | median Spearman destinations | destinations above 0 | median ARI | ARI above 0 | median top-10 Jaccard | JSD above split-half |
|---|---|---|---|---|---|---|---|---|---|
| Mathlib | Claude: 3 | 0.90 (3) | 3 of 3 | 0.95 (3) | 3 of 3 | 0.65 (3) | 3 of 3 | 0.43 (3) | 2 of 3 |
| Mathlib | NVIDIA: 7 | n/a | 0 of 0 | 0.65 (7) | 7 of 7 | 0.09 (7) | 0 of 7 | 0.11 (7) | 0 of 3 |
| Human-written projects | Claude: 3 | 0.84 (3) | 3 of 3 | 0.94 (3) | 3 of 3 | 0.35 (3) | 3 of 3 | 0.67 (3) | 2 of 3 |
| Human-written projects | NVIDIA: 7 | 0.63 (7) | 6 of 7 | 0.79 (7) | 7 of 7 | 0.18 (7) | 2 of 7 | 0.33 (7) | 5 of 7 |
| AI-written projects | Claude: 3 | 0.67 (3) | 3 of 3 | 0.93 (3) | 3 of 3 | 0.03 (3) | 0 of 3 | 1.00 (3) | 1 of 3 |
| AI-written projects | NVIDIA: 12 | 0.76 (7) | 5 of 7 | 0.84 (12) | 12 of 12 | -0.03 (12) | 0 of 12 | 0.54 (12) | 6 of 12 |

## 1. Headline metrics per pair

| corpus | pair | set | proofs | shared core | Pearson phi | Spearman phi | Spearman destinations | top-10 Jaccard | same top destination | ARI, 2 clusters |
|---|---|---|---|---|---|---|---|---|---|---|
| Mathlib | Claude consensus vs Haiku | proofs | 7,578 | 22 (22 with phi) | 0.91 [0.74, 1.00] | 0.90 [0.77, 0.98] | 0.95 [0.93, 0.97] | 0.43 [0.33, 0.54] | 0.45 [0.41, 0.64] | 0.65 [0.65, 1.00] |
| Mathlib | Claude consensus vs Sonnet | proofs | 7,578 | 22 (22 with phi) | 0.89 [0.73, 0.99] | 0.90 [0.78, 0.97] | 0.97 [0.95, 0.99] | 0.67 [0.54, 0.82] | 0.73 [0.55, 0.82] | 1.00 [0.65, 1.00] |
| Mathlib | Claude consensus vs Nemotron | steps | 124 | 19 (0 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.64 [0.37, 0.85] | 0.18 [0.00, 0.25] | 0.00 [0.00, 1.00] | 0.09 [-0.05, 0.44] |
| Mathlib | Claude consensus vs StepFun | steps | 104 | 19 (0 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.59 [0.18, 0.91] | 0.11 [0.00, 0.43] | n/a [n/a, n/a] | -0.03 [-0.06, 0.44] |
| Mathlib | Haiku vs Sonnet | steps | 8,191 | 22 (22 with phi) | 0.70 [0.57, 0.81] | 0.64 [0.50, 0.76] | 0.94 [0.91, 0.96] | 0.43 [0.25, 0.43] | 0.41 [0.36, 0.55] | 0.65 [0.65, 1.00] |
| Mathlib | Haiku vs Nemotron | steps | 127 | 21 (0 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.79 [0.63, 0.91] | 0.11 [0.00, 0.33] | 0.50 [0.00, 0.75] | 0.24 [-0.05, 0.25] |
| Mathlib | Haiku vs StepFun | steps | 107 | 19 (0 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.66 [0.35, 0.91] | 0.05 [0.00, 0.18] | n/a [n/a, n/a] | 0.09 [-0.06, 0.44] |
| Mathlib | Sonnet vs Nemotron | steps | 127 | 20 (0 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.67 [0.48, 0.84] | 0.05 [0.00, 0.25] | 0.50 [0.00, 1.00] | 0.33 [-0.05, 0.62] |
| Mathlib | Sonnet vs StepFun | steps | 107 | 20 (0 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.65 [0.37, 0.88] | 0.18 [0.00, 0.33] | n/a [n/a, n/a] | -0.04 [-0.05, 0.33] |
| Mathlib | Nemotron vs StepFun | steps | 107 | 18 (0 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.45 [0.08, 0.76] | 0.05 [0.00, 0.18] | n/a [n/a, n/a] | -0.06 [-0.06, 0.28] |
| Human-written projects | Claude consensus vs Haiku | proofs | 2,096 | 16 (15 with phi) | 0.95 [0.87, 1.00] | 0.84 [0.70, 0.94] | 0.94 [0.89, 0.96] | 0.67 [0.54, 0.67] | 0.88 [0.62, 0.88] | 0.35 [0.20, 1.00] |
| Human-written projects | Claude consensus vs Sonnet | proofs | 2,096 | 16 (15 with phi) | 0.96 [0.90, 1.00] | 0.97 [0.90, 1.00] | 0.96 [0.93, 0.98] | 1.00 [0.67, 1.00] | 0.88 [0.69, 0.94] | 1.00 [0.35, 1.00] |
| Human-written projects | Claude consensus vs Nemotron | steps | 758 | 12 (8 with phi) | 0.59 [0.02, 0.97] | 0.93 [0.43, 1.00] | 0.81 [0.69, 0.90] | 0.25 [0.18, 0.33] | 0.55 [0.27, 0.64] | 0.04 [-0.08, 0.67] |
| Human-written projects | Claude consensus vs StepFun | steps | 527 | 11 (6 with phi) | 0.93 [0.56, 1.00] | 0.89 [0.48, 1.00] | 0.82 [0.67, 0.91] | 0.54 [0.25, 0.67] | 0.62 [0.25, 0.75] | 0.34 [-0.02, 1.00] |
| Human-written projects | Haiku vs Sonnet | steps | 2,167 | 16 (16 with phi) | 0.93 [0.62, 1.00] | 0.84 [0.59, 0.98] | 0.88 [0.83, 0.92] | 0.67 [0.54, 0.67] | 0.81 [0.56, 0.88] | 0.35 [0.20, 1.00] |
| Human-written projects | Haiku vs Nemotron | steps | 774 | 12 (11 with phi) | 0.78 [0.17, 1.00] | 0.63 [0.21, 0.92] | 0.87 [0.79, 0.94] | 0.33 [0.18, 0.43] | 0.50 [0.25, 0.67] | 0.04 [-0.08, 1.00] |
| Human-written projects | Haiku vs StepFun | steps | 539 | 11 (9 with phi) | 0.55 [0.06, 0.92] | 0.52 [0.00, 0.87] | 0.79 [0.68, 0.90] | 0.54 [0.25, 0.67] | 0.67 [0.33, 0.67] | 0.34 [0.13, 1.00] |
| Human-written projects | Sonnet vs Nemotron | steps | 774 | 12 (10 with phi) | 0.60 [-0.29, 1.00] | 0.78 [0.33, 1.00] | 0.65 [0.55, 0.75] | 0.25 [0.11, 0.33] | 0.33 [0.08, 0.58] | -0.07 [-0.10, 1.00] |
| Human-written projects | Sonnet vs StepFun | steps | 539 | 11 (9 with phi) | 0.77 [0.33, 1.00] | 0.57 [0.12, 0.86] | 0.65 [0.49, 0.82] | 0.54 [0.25, 0.67] | 0.78 [0.33, 0.78] | 0.64 [0.34, 1.00] |
| Human-written projects | Nemotron vs StepFun | steps | 539 | 12 (8 with phi) | 0.23 [-0.33, 0.80] | 0.14 [-0.42, 0.68] | 0.52 [0.36, 0.69] | 0.18 [0.05, 0.25] | 0.38 [0.00, 0.50] | 0.18 [-0.10, 0.67] |
| AI-written projects | Claude consensus vs Haiku | proofs | 734 | 12 (8 with phi) | 0.97 [0.47, 1.00] | 0.81 [0.36, 1.00] | 0.93 [0.82, 0.99] | 0.82 [0.67, 1.00] | 1.00 [1.00, 1.00] | 0.03 [-0.09, 0.68] |
| AI-written projects | Claude consensus vs Sonnet | proofs | 734 | 12 (8 with phi) | 0.56 [-0.17, 0.99] | 0.62 [0.03, 1.00] | 0.97 [0.86, 1.00] | 1.00 [0.67, 1.00] | 1.00 [1.00, 1.00] | 0.03 [-0.10, 1.00] |
| AI-written projects | Claude consensus vs Nemotron | steps | 734 | 9 (7 with phi) | 0.85 [0.12, 1.00] | 0.89 [0.19, 1.00] | 0.30 [0.01, 0.60] | 0.00 [0.00, 0.18] | 0.60 [0.20, 0.80] | -0.12 [-0.12, 0.56] |
| AI-written projects | Claude consensus vs StepFun | steps | 612 | 10 (5 with phi) | 0.33 [-0.57, 0.90] | 0.21 [-0.71, 0.79] | 0.95 [0.81, 1.00] | 0.82 [0.33, 0.82] | 1.00 [0.75, 1.00] | -0.11 [-0.13, 0.60] |
| AI-written projects | Claude consensus vs GLM | steps | 498 | 10 (2 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.91 [0.71, 1.00] | 0.82 [0.43, 1.00] | 1.00 [0.00, 1.00] | 0.07 [-0.13, 0.60] |
| AI-written projects | Haiku vs Sonnet | steps | 820 | 13 (11 with phi) | 0.45 [-0.11, 0.91] | 0.67 [0.18, 1.00] | 0.87 [0.75, 0.97] | 1.00 [0.54, 1.00] | 0.92 [0.75, 1.00] | 0.23 [-0.10, 0.70] |
| AI-written projects | Haiku vs Nemotron | steps | 820 | 12 (10 with phi) | 0.41 [-0.05, 0.77] | 0.67 [0.19, 1.00] | 0.38 [0.20, 0.55] | 0.00 [0.00, 0.18] | 0.55 [0.27, 0.73] | 0.40 [-0.10, 0.40] |
| AI-written projects | Haiku vs StepFun | steps | 684 | 11 (8 with phi) | 0.55 [-0.12, 1.00] | 0.50 [-0.12, 0.95] | 0.89 [0.76, 0.99] | 0.54 [0.25, 0.67] | 1.00 [0.71, 1.00] | 0.15 [-0.09, 0.62] |
| AI-written projects | Haiku vs GLM | steps | 555 | 11 (2 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.95 [0.74, 1.00] | 0.82 [0.33, 0.82] | 1.00 [0.50, 1.00] | -0.02 [-0.10, 0.35] |
| AI-written projects | Sonnet vs Nemotron | steps | 820 | 9 (8 with phi) | 0.87 [0.21, 1.00] | 0.76 [0.12, 1.00] | 0.35 [0.19, 0.54] | 0.00 [0.00, 0.11] | 0.38 [0.25, 0.75] | -0.11 [-0.12, 0.22] |
| AI-written projects | Sonnet vs StepFun | steps | 684 | 11 (8 with phi) | 0.86 [0.31, 1.00] | 0.88 [0.37, 1.00] | 0.84 [0.70, 0.94] | 0.54 [0.33, 0.82] | 1.00 [0.71, 1.00] | -0.03 [-0.09, 0.36] |
| AI-written projects | Sonnet vs GLM | steps | 555 | 11 (2 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.93 [0.70, 1.00] | 1.00 [0.33, 1.00] | 1.00 [0.50, 1.00] | -0.01 [-0.11, 0.62] |
| AI-written projects | Nemotron vs StepFun | steps | 684 | 11 (7 with phi) | 0.86 [0.26, 1.00] | 0.86 [0.25, 1.00] | 0.67 [0.56, 0.79] | 0.00 [0.00, 0.05] | 0.43 [0.14, 0.57] | 0.14 [-0.11, 0.36] |
| AI-written projects | Nemotron vs GLM | steps | 555 | 8 (2 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.50 [0.22, 0.77] | 0.00 [0.00, 0.11] | 0.00 [0.00, 0.50] | -0.06 [-0.17, 0.51] |
| AI-written projects | StepFun vs GLM | steps | 500 | 12 (2 with phi) | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.84 [0.61, 1.00] | 0.54 [0.18, 0.67] | 1.00 [0.50, 1.00] | -0.08 [-0.14, 0.67] |

## 2. Matrix similarity, coverage and prevalence

| corpus | pair | source rows | JSD between judges | split-half, judge 1 | split-half, judge 2 | coverage 1 | coverage 2 | prevalence 1 | prevalence 2 | difference (2 - 1) | switch share of moves 1 | 2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mathlib | Claude consensus vs Haiku | 26 | 0.062 [0.056, 0.068] | 0.048 [0.042, 0.056] | 0.031 [0.027, 0.035] | 99.8% | 93.9% | 0.363 [0.352, 0.374] | 0.616 [0.605, 0.627] | 0.253 [0.243, 0.262] | 0.111 [0.107, 0.115] | 0.212 [0.207, 0.217] |
| Mathlib | Claude consensus vs Sonnet | 26 | 0.031 [0.027, 0.035] | 0.048 [0.042, 0.056] | 0.033 [0.029, 0.037] | 99.8% | 93.9% | 0.363 [0.352, 0.374] | 0.559 [0.548, 0.571] | 0.196 [0.187, 0.205] | 0.111 [0.107, 0.115] | 0.187 [0.182, 0.192] |
| Mathlib | Claude consensus vs Nemotron | 1 | 0.452 [0.245, 0.771] | 0.301 [0.125, 0.608] | 0.454 [0.351, 1.000] | 1.6% | 73.4% | 0.403 [0.315, 0.492] | 0.290 [0.218, 0.371] | -0.113 [-0.210, -0.024] | 0.115 [0.083, 0.147] | 0.102 [0.066, 0.145] |
| Mathlib | Claude consensus vs StepFun | 0 | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | 1.3% | 73.6% | 0.337 [0.241, 0.433] | 0.163 [0.097, 0.232] | -0.173 [-0.259, -0.096] | 0.080 [0.054, 0.112] | 0.032 [0.018, 0.049] |
| Mathlib | Haiku vs Sonnet | 30 | 0.078 [0.072, 0.084] | 0.032 [0.028, 0.036] | 0.034 [0.030, 0.038] | 100.0% | 100.0% | 0.607 [0.596, 0.617] | 0.550 [0.538, 0.560] | -0.057 [-0.068, -0.046] | 0.207 [0.202, 0.212] | 0.182 [0.178, 0.187] |
| Mathlib | Haiku vs Nemotron | 4 | 0.355 [0.240, 0.493] | 0.481 [0.386, 0.611] | 0.419 [0.289, 0.685] | 1.6% | 100.0% | 0.583 [0.498, 0.671] | 0.354 [0.269, 0.434] | -0.228 [-0.332, -0.127] | 0.208 [0.169, 0.247] | 0.132 [0.091, 0.174] |
| Mathlib | Haiku vs StepFun | 0 | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | 1.3% | 100.0% | 0.542 [0.450, 0.627] | 0.224 [0.148, 0.307] | -0.318 [-0.414, -0.218] | 0.187 [0.144, 0.233] | 0.048 [0.028, 0.070] |
| Mathlib | Sonnet vs Nemotron | 2 | 0.387 [0.242, 0.567] | 0.466 [0.380, 0.647] | 0.374 [0.215, 0.689] | 1.6% | 100.0% | 0.614 [0.528, 0.693] | 0.354 [0.269, 0.434] | -0.260 [-0.346, -0.180] | 0.199 [0.164, 0.237] | 0.132 [0.091, 0.174] |
| Mathlib | Sonnet vs StepFun | 0 | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | 1.3% | 100.0% | 0.551 [0.458, 0.645] | 0.224 [0.148, 0.307] | -0.327 [-0.413, -0.236] | 0.173 [0.134, 0.215] | 0.048 [0.028, 0.070] |
| Mathlib | Nemotron vs StepFun | 0 | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | 77.3% | 100.0% | 0.355 [0.260, 0.447] | 0.224 [0.148, 0.307] | -0.131 [-0.225, -0.047] | 0.127 [0.086, 0.171] | 0.048 [0.028, 0.070] |
| Human-written projects | Claude consensus vs Haiku | 18 | 0.066 [0.059, 0.073] | 0.035 [0.027, 0.043] | 0.028 [0.024, 0.033] | 99.9% | 97.9% | 0.715 [0.695, 0.734] | 0.899 [0.886, 0.911] | 0.184 [0.168, 0.202] | 0.226 [0.218, 0.234] | 0.311 [0.303, 0.319] |
| Human-written projects | Claude consensus vs Sonnet | 18 | 0.023 [0.019, 0.028] | 0.035 [0.027, 0.043] | 0.027 [0.023, 0.032] | 99.9% | 97.9% | 0.715 [0.695, 0.734] | 0.870 [0.855, 0.884] | 0.155 [0.140, 0.171] | 0.226 [0.218, 0.234] | 0.296 [0.288, 0.304] |
| Human-written projects | Claude consensus vs Nemotron | 11 | 0.248 [0.219, 0.280] | 0.068 [0.053, 0.086] | 0.088 [0.072, 0.104] | 33.9% | 59.7% | 0.686 [0.650, 0.720] | 0.595 [0.562, 0.629] | -0.091 [-0.129, -0.054] | 0.205 [0.190, 0.220] | 0.253 [0.235, 0.272] |
| Human-written projects | Claude consensus vs StepFun | 8 | 0.166 [0.128, 0.216] | 0.101 [0.078, 0.128] | 0.174 [0.131, 0.231] | 21.3% | 66.4% | 0.596 [0.551, 0.637] | 0.383 [0.342, 0.426] | -0.213 [-0.253, -0.171] | 0.174 [0.157, 0.193] | 0.102 [0.087, 0.117] |
| Human-written projects | Haiku vs Sonnet | 19 | 0.076 [0.069, 0.084] | 0.029 [0.025, 0.034] | 0.027 [0.023, 0.033] | 100.0% | 100.0% | 0.893 [0.881, 0.906] | 0.860 [0.845, 0.876] | -0.033 [-0.048, -0.018] | 0.309 [0.300, 0.317] | 0.294 [0.286, 0.302] |
| Human-written projects | Haiku vs Nemotron | 13 | 0.176 [0.153, 0.199] | 0.054 [0.045, 0.065] | 0.066 [0.053, 0.083] | 33.0% | 88.6% | 0.879 [0.854, 0.902] | 0.638 [0.603, 0.674] | -0.240 [-0.277, -0.203] | 0.301 [0.286, 0.314] | 0.256 [0.239, 0.273] |
| Human-written projects | Haiku vs StepFun | 9 | 0.242 [0.203, 0.283] | 0.073 [0.058, 0.095] | 0.145 [0.113, 0.197] | 19.9% | 94.6% | 0.840 [0.809, 0.870] | 0.445 [0.403, 0.485] | -0.395 [-0.439, -0.352] | 0.278 [0.260, 0.296] | 0.097 [0.085, 0.109] |
| Human-written projects | Sonnet vs Nemotron | 12 | 0.273 [0.248, 0.300] | 0.051 [0.040, 0.061] | 0.072 [0.057, 0.088] | 33.0% | 88.6% | 0.829 [0.802, 0.855] | 0.638 [0.603, 0.674] | -0.191 [-0.229, -0.154] | 0.277 [0.263, 0.290] | 0.256 [0.239, 0.273] |
| Human-written projects | Sonnet vs StepFun | 9 | 0.170 [0.134, 0.208] | 0.070 [0.054, 0.089] | 0.145 [0.113, 0.197] | 19.9% | 94.6% | 0.772 [0.735, 0.809] | 0.445 [0.403, 0.485] | -0.327 [-0.371, -0.285] | 0.244 [0.226, 0.263] | 0.097 [0.085, 0.109] |
| Human-written projects | Nemotron vs StepFun | 8 | 0.410 [0.361, 0.460] | 0.102 [0.075, 0.133] | 0.141 [0.110, 0.187] | 56.5% | 100.0% | 0.575 [0.535, 0.613] | 0.449 [0.407, 0.488] | -0.126 [-0.179, -0.075] | 0.214 [0.194, 0.234] | 0.096 [0.083, 0.108] |
| AI-written projects | Claude consensus vs Haiku | 6 | 0.086 [0.071, 0.102] | 0.068 [0.052, 0.091] | 0.066 [0.054, 0.082] | 99.7% | 91.9% | 0.501 [0.466, 0.535] | 0.812 [0.783, 0.838] | 0.311 [0.277, 0.345] | 0.151 [0.137, 0.165] | 0.263 [0.248, 0.279] |
| AI-written projects | Claude consensus vs Sonnet | 6 | 0.037 [0.027, 0.048] | 0.068 [0.052, 0.091] | 0.047 [0.037, 0.059] | 99.7% | 91.9% | 0.501 [0.466, 0.535] | 0.764 [0.731, 0.794] | 0.263 [0.233, 0.294] | 0.151 [0.137, 0.165] | 0.247 [0.233, 0.263] |
| AI-written projects | Claude consensus vs Nemotron | 5 | 0.457 [0.402, 0.513] | 0.069 [0.052, 0.092] | 0.083 [0.057, 0.109] | 99.7% | 61.7% | 0.501 [0.466, 0.535] | 0.594 [0.557, 0.630] | 0.093 [0.053, 0.134] | 0.151 [0.137, 0.165] | 0.241 [0.222, 0.262] |
| AI-written projects | Claude consensus vs StepFun | 4 | 0.130 [0.093, 0.172] | 0.081 [0.058, 0.112] | 0.149 [0.107, 0.196] | 78.4% | 61.9% | 0.454 [0.414, 0.494] | 0.342 [0.305, 0.380] | -0.113 [-0.153, -0.072] | 0.132 [0.117, 0.148] | 0.090 [0.078, 0.104] |
| AI-written projects | Claude consensus vs GLM | 1 | 0.105 [0.026, 0.208] | 0.091 [0.059, 0.152] | 0.266 [0.171, 0.441] | 62.0% | 62.8% | 0.420 [0.380, 0.465] | 0.122 [0.096, 0.150] | -0.297 [-0.341, -0.259] | 0.122 [0.106, 0.139] | 0.032 [0.023, 0.041] |
| AI-written projects | Haiku vs Sonnet | 13 | 0.105 [0.089, 0.122] | 0.090 [0.076, 0.107] | 0.062 [0.052, 0.077] | 100.0% | 100.0% | 0.789 [0.760, 0.816] | 0.755 [0.724, 0.784] | -0.034 [-0.065, -0.001] | 0.256 [0.241, 0.271] | 0.246 [0.231, 0.260] |
| AI-written projects | Haiku vs Nemotron | 12 | 0.318 [0.287, 0.351] | 0.091 [0.078, 0.106] | 0.068 [0.053, 0.084] | 100.0% | 100.0% | 0.789 [0.760, 0.816] | 0.682 [0.649, 0.713] | -0.107 [-0.145, -0.073] | 0.256 [0.241, 0.271] | 0.257 [0.240, 0.275] |
| AI-written projects | Haiku vs StepFun | 7 | 0.183 [0.155, 0.213] | 0.088 [0.070, 0.103] | 0.116 [0.088, 0.150] | 78.4% | 100.0% | 0.760 [0.727, 0.792] | 0.444 [0.407, 0.481] | -0.316 [-0.362, -0.273] | 0.241 [0.225, 0.258] | 0.096 [0.084, 0.107] |
| AI-written projects | Haiku vs GLM | 2 | 0.168 [0.126, 0.222] | 0.075 [0.056, 0.103] | 0.216 [0.137, 0.342] | 61.2% | 100.0% | 0.739 [0.705, 0.773] | 0.155 [0.126, 0.184] | -0.584 [-0.625, -0.541] | 0.228 [0.209, 0.247] | 0.030 [0.024, 0.037] |
| AI-written projects | Sonnet vs Nemotron | 9 | 0.433 [0.396, 0.470] | 0.055 [0.043, 0.068] | 0.071 [0.054, 0.089] | 100.0% | 100.0% | 0.755 [0.724, 0.784] | 0.682 [0.649, 0.713] | -0.073 [-0.113, -0.037] | 0.246 [0.232, 0.260] | 0.257 [0.240, 0.275] |
| AI-written projects | Sonnet vs StepFun | 7 | 0.141 [0.112, 0.171] | 0.061 [0.048, 0.075] | 0.116 [0.088, 0.150] | 78.4% | 100.0% | 0.727 [0.693, 0.759] | 0.444 [0.407, 0.481] | -0.282 [-0.324, -0.241] | 0.232 [0.216, 0.249] | 0.096 [0.084, 0.107] |
| AI-written projects | Sonnet vs GLM | 2 | 0.110 [0.059, 0.181] | 0.057 [0.040, 0.079] | 0.216 [0.137, 0.342] | 61.2% | 100.0% | 0.694 [0.655, 0.732] | 0.155 [0.126, 0.184] | -0.539 [-0.583, -0.494] | 0.222 [0.203, 0.241] | 0.030 [0.024, 0.037] |
| AI-written projects | Nemotron vs StepFun | 7 | 0.499 [0.459, 0.542] | 0.082 [0.062, 0.106] | 0.116 [0.088, 0.150] | 78.4% | 100.0% | 0.659 [0.624, 0.696] | 0.444 [0.407, 0.481] | -0.215 [-0.263, -0.169] | 0.239 [0.221, 0.258] | 0.096 [0.084, 0.107] |
| AI-written projects | Nemotron vs GLM | 2 | 0.540 [0.459, 0.617] | 0.061 [0.035, 0.092] | 0.216 [0.137, 0.342] | 61.2% | 100.0% | 0.641 [0.602, 0.680] | 0.155 [0.126, 0.184] | -0.486 [-0.534, -0.437] | 0.238 [0.218, 0.258] | 0.030 [0.024, 0.037] |
| AI-written projects | StepFun vs GLM | 2 | 0.147 [0.085, 0.219] | 0.136 [0.071, 0.193] | 0.238 [0.153, 0.344] | 68.4% | 87.6% | 0.380 [0.341, 0.425] | 0.158 [0.128, 0.190] | -0.222 [-0.261, -0.181] | 0.079 [0.068, 0.092] | 0.030 [0.023, 0.037] |

Source rows = areas with 20 or more switches out under both judges (the rows the JSD averages over). Coverage = the judge's steps in the common set over all steps it labelled in that corpus's proofs of 8 or more tactics.

## 3. Structure under each judge on the common set (point estimates)

**Mathlib, Claude consensus vs Haiku** (7,578 proofs).
- Claude consensus: hubs (largest switch share) 26, 28, 54; highest potential 03, 06, 26; lowest 60, 17, 68; cluster with 28: 26, 28, 30, 40, 46, 54, 60
- Haiku: hubs (largest switch share) 03, 26, 28; highest potential 06, 11, 20; lowest 60, 68, 17; cluster with 28: 26, 28, 30, 40, 46, 51, 52, 54, 60

**Mathlib, Claude consensus vs Sonnet** (7,578 proofs).
- Claude consensus: hubs (largest switch share) 26, 28, 54; highest potential 03, 06, 26; lowest 60, 17, 68; cluster with 28: 26, 28, 30, 40, 46, 54, 60
- Sonnet: hubs (largest switch share) 26, 28, 54; highest potential 03, 06, 26; lowest 17, 68, 60; cluster with 28: 26, 28, 30, 40, 46, 54, 60

**Mathlib, Claude consensus vs Nemotron** (124 proofs).
- Claude consensus: hubs (largest switch share) 28, 54, 26; cluster with 28: 03, 05, 06, 18, 26, 28, 46, 54, 91
- Nemotron: hubs (largest switch share) 03, 28, 26; cluster with 28: 03, 06, 15, 20, 26, 28, 42, 46, 54

**Mathlib, Claude consensus vs StepFun** (104 proofs).
- Claude consensus: hubs (largest switch share) 28, 54, 26; cluster with 28: 03, 06, 18, 20, 26, 28, 30, 46, 54, 60
- StepFun: hubs (largest switch share) 28, 11, 26; cluster with 28: 03, 05, 15, 16, 18, 20, 26, 28, 42, 46, 54, 68

**Mathlib, Haiku vs Sonnet** (8,191 proofs).
- Haiku: hubs (largest switch share) 03, 26, 28; highest potential 06, 68, 11; lowest 17, 14, 60; cluster with 28: 26, 28, 30, 40, 46, 51, 52, 54, 60
- Sonnet: hubs (largest switch share) 26, 28, 54; highest potential 03, 26, 06; lowest 51, 14, 60; cluster with 28: 26, 28, 30, 40, 46, 54, 60

**Mathlib, Haiku vs Nemotron** (127 proofs).
- Haiku: hubs (largest switch share) 03, 54, 28; cluster with 28: 26, 28, 46, 51, 54
- Nemotron: hubs (largest switch share) 03, 28, 13; cluster with 28: 03, 06, 15, 26, 28, 42, 46, 54

**Mathlib, Haiku vs StepFun** (107 proofs).
- Haiku: hubs (largest switch share) 03, 54, 28; cluster with 28: 26, 28, 30, 40, 42, 46, 54, 60
- StepFun: hubs (largest switch share) 28, 06, 11; cluster with 28: 06, 11, 12, 13, 26, 28, 30, 40, 42, 60

**Mathlib, Sonnet vs Nemotron** (127 proofs).
- Sonnet: hubs (largest switch share) 54, 28, 26; cluster with 28: 03, 06, 26, 28, 30, 42, 46, 54, 58, 91
- Nemotron: hubs (largest switch share) 03, 28, 13; cluster with 28: 03, 06, 15, 26, 28, 42, 46, 54

**Mathlib, Sonnet vs StepFun** (107 proofs).
- Sonnet: hubs (largest switch share) 28, 54, 05; cluster with 28: 03, 06, 16, 22, 26, 28, 30, 42, 46, 54, 60
- StepFun: hubs (largest switch share) 28, 54, 06; cluster with 28: 06, 11, 12, 13, 26, 28, 30, 40, 42, 60

**Mathlib, Nemotron vs StepFun** (107 proofs).
- Nemotron: hubs (largest switch share) 03, 28, 13; cluster with 28: 03, 06, 11, 15, 18, 26, 28, 40, 42, 46, 54, 68
- StepFun: hubs (largest switch share) 28, 06, 11; cluster with 28: 06, 11, 12, 13, 26, 28, 30, 40, 42

**Human-written projects, Claude consensus vs Haiku** (2,096 proofs).
- Claude consensus: hubs (largest switch share) 26, 28, 30; highest potential 06, 03, 26; lowest 42, 46, 52; cluster with 28: 03, 05, 06, 15, 20, 28, 52, 60, 94
- Haiku: hubs (largest switch share) 26, 28, 03; highest potential 40, 06, 26; lowest 46, 42, 52; cluster with 28: 03, 06, 11, 26, 28, 30, 40, 42, 46, 54

**Human-written projects, Claude consensus vs Sonnet** (2,096 proofs).
- Claude consensus: hubs (largest switch share) 26, 28, 30; highest potential 06, 03, 26; lowest 42, 46, 52; cluster with 28: 03, 05, 06, 15, 20, 28, 52, 60, 94
- Sonnet: hubs (largest switch share) 26, 28, 30; highest potential 06, 26, 03; lowest 60, 42, 52; cluster with 28: 03, 05, 06, 15, 20, 28, 52, 60, 94

**Human-written projects, Claude consensus vs Nemotron** (758 proofs).
- Claude consensus: hubs (largest switch share) 26, 28, 30; highest potential 26, 40, 30; lowest 54, 42, 46; cluster with 28: 03, 06, 28, 42, 46
- Nemotron: hubs (largest switch share) 26, 28, 11; highest potential 26, 40, 30; lowest 46, 54, 42; cluster with 28: 05, 11, 26, 28, 30, 40, 42, 46, 54

**Human-written projects, Claude consensus vs StepFun** (527 proofs).
- Claude consensus: hubs (largest switch share) 26, 28, 30; highest potential 06, 26, 30; lowest 28, 42, 11; cluster with 28: 06, 28, 42, 46, 52
- StepFun: hubs (largest switch share) 28, 26, 06; highest potential 26, 06, 30; lowest 28, 11, 42; cluster with 28: 05, 06, 28, 42, 46, 52, 54

**Human-written projects, Haiku vs Sonnet** (2,167 proofs).
- Haiku: hubs (largest switch share) 26, 28, 03; highest potential 40, 06, 26; lowest 46, 42, 52; cluster with 28: 03, 06, 11, 26, 28, 30, 40, 42, 46, 54
- Sonnet: hubs (largest switch share) 26, 28, 30; highest potential 26, 06, 03; lowest 46, 42, 52; cluster with 28: 03, 05, 06, 15, 20, 28, 52, 60, 94

**Human-written projects, Haiku vs Nemotron** (774 proofs).
- Haiku: hubs (largest switch share) 26, 28, 03; highest potential 40, 26, 30; lowest 42, 05, 46; cluster with 28: 03, 06, 28, 42, 46
- Nemotron: hubs (largest switch share) 26, 28, 03; highest potential 26, 40, 06; lowest 30, 42, 46; cluster with 28: 05, 11, 26, 28, 30, 40, 42, 46, 54

**Human-written projects, Haiku vs StepFun** (539 proofs).
- Haiku: hubs (largest switch share) 26, 28, 11; highest potential 06, 40, 26; lowest 11, 42, 46; cluster with 28: 06, 28, 42, 46, 52
- StepFun: hubs (largest switch share) 28, 06, 26; highest potential 54, 26, 06; lowest 40, 11, 42; cluster with 28: 05, 06, 28, 42, 46, 52, 54

**Human-written projects, Sonnet vs Nemotron** (774 proofs).
- Sonnet: hubs (largest switch share) 26, 28, 30; highest potential 03, 26, 40; lowest 42, 46, 05; cluster with 28: 03, 05, 06, 28, 42, 46, 52, 54
- Nemotron: hubs (largest switch share) 26, 28, 03; highest potential 03, 26, 40; lowest 30, 42, 46; cluster with 28: 05, 11, 26, 28, 30, 40, 42, 46, 54

**Human-written projects, Sonnet vs StepFun** (539 proofs).
- Sonnet: hubs (largest switch share) 26, 28, 30; highest potential 06, 26, 54; lowest 28, 46, 42; cluster with 28: 05, 06, 28, 42, 46, 52
- StepFun: hubs (largest switch share) 28, 06, 26; highest potential 54, 06, 26; lowest 42, 40, 11; cluster with 28: 05, 06, 28, 42, 46, 52, 54

**Human-written projects, Nemotron vs StepFun** (539 proofs).
- Nemotron: hubs (largest switch share) 26, 28, 11; highest potential 54, 42, 26; lowest 28, 30, 46; cluster with 28: 05, 28, 42, 46, 52
- StepFun: hubs (largest switch share) 28, 06, 26; highest potential 54, 26, 30; lowest 11, 42, 40; cluster with 28: 05, 06, 15, 28, 42, 46, 52, 54

**AI-written projects, Claude consensus vs Haiku** (734 proofs).
- Claude consensus: hubs (largest switch share) 26, 35, 28; highest potential 15, 26, 46; lowest 34, 35, 11; cluster with 28: 15, 28, 30, 35, 42, 46, 76
- Haiku: hubs (largest switch share) 26, 35, 28; highest potential 28, 26, 15; lowest 54, 35, 11; cluster with 28: 11, 26, 28, 30, 35, 42, 76

**AI-written projects, Claude consensus vs Sonnet** (734 proofs).
- Claude consensus: hubs (largest switch share) 26, 35, 28; highest potential 15, 26, 46; lowest 34, 35, 11; cluster with 28: 15, 28, 30, 35, 42, 46, 76
- Sonnet: hubs (largest switch share) 26, 35, 46; highest potential 15, 26, 34; lowest 46, 54, 35; cluster with 28: 28, 34, 46, 47, 54

**AI-written projects, Claude consensus vs Nemotron** (734 proofs).
- Claude consensus: hubs (largest switch share) 26, 35, 28; highest potential 15, 26, 28; lowest 54, 35, 11; cluster with 28: 26, 28, 30, 35, 76
- Nemotron: hubs (largest switch share) 26, 11, 76; highest potential 15, 26, 28; lowest 35, 46, 11; cluster with 28: 15, 28, 35, 46

**AI-written projects, Claude consensus vs StepFun** (612 proofs).
- Claude consensus: hubs (largest switch share) 26, 35, 28; potential on 5 areas only, high to low 46, 26, 28, 34, 35; cluster with 28: 28, 30, 42
- StepFun: hubs (largest switch share) 26, 35, 28; potential on 5 areas only, high to low 28, 26, 34, 46, 35; cluster with 28: 26, 28, 30, 34, 54, 76

**AI-written projects, Claude consensus vs GLM** (498 proofs).
- Claude consensus: hubs (largest switch share) 26, 35, 54; potential on 2 areas only, high to low 26, 35; cluster with 28: 28, 30, 42
- GLM: hubs (largest switch share) 26, 35, 28; potential on 2 areas only, high to low 26, 35; cluster with 28: 15, 28, 30, 35, 42, 46

**AI-written projects, Haiku vs Sonnet** (820 proofs).
- Haiku: hubs (largest switch share) 26, 35, 28; highest potential 42, 28, 15; lowest 35, 76, 11; cluster with 28: 11, 26, 28, 30, 35, 42, 76
- Sonnet: hubs (largest switch share) 26, 35, 46; highest potential 42, 15, 28; lowest 35, 76, 58; cluster with 28: 28, 34, 46, 47, 54

**AI-written projects, Haiku vs Nemotron** (820 proofs).
- Haiku: hubs (largest switch share) 26, 35, 28; highest potential 15, 26, 00; lowest 11, 76, 03; cluster with 28: 00, 03, 26, 28, 30, 35, 46, 54, 76
- Nemotron: hubs (largest switch share) 26, 00, 03; highest potential 28, 15, 26; lowest 11, 35, 76; cluster with 28: 00, 26, 28, 30, 35, 46, 76

**AI-written projects, Haiku vs StepFun** (684 proofs).
- Haiku: hubs (largest switch share) 26, 35, 28; highest potential 15, 26, 28; lowest 54, 35, 76; cluster with 28: 26, 28, 30, 34, 35, 42, 46, 54, 76
- StepFun: hubs (largest switch share) 26, 35, 46; highest potential 34, 26, 46; lowest 76, 35, 54; cluster with 28: 26, 28, 30, 34, 46, 54

**AI-written projects, Haiku vs GLM** (555 proofs).
- Haiku: hubs (largest switch share) 26, 35, 28; potential on 2 areas only, high to low 26, 35; cluster with 28: 28, 35, 42, 76
- GLM: hubs (largest switch share) 26, 35, 46; potential on 2 areas only, high to low 26, 35; cluster with 28: 15, 26, 28, 34, 35, 42

**AI-written projects, Sonnet vs Nemotron** (820 proofs).
- Sonnet: hubs (largest switch share) 26, 35, 46; highest potential 15, 26, 28; lowest 54, 35, 76; cluster with 28: 11, 26, 28, 35, 46, 54
- Nemotron: hubs (largest switch share) 26, 76, 11; highest potential 28, 15, 26; lowest 35, 11, 76; cluster with 28: 15, 28, 30, 35, 46

**AI-written projects, Sonnet vs StepFun** (684 proofs).
- Sonnet: hubs (largest switch share) 26, 35, 46; highest potential 15, 26, 34; lowest 54, 35, 76; cluster with 28: 05, 15, 26, 28, 34, 35, 46, 54
- StepFun: hubs (largest switch share) 26, 35, 46; highest potential 15, 34, 26; lowest 76, 54, 35; cluster with 28: 05, 26, 28, 30, 34, 46, 54, 76

**AI-written projects, Sonnet vs GLM** (555 proofs).
- Sonnet: hubs (largest switch share) 26, 35, 46; potential on 2 areas only, high to low 26, 35; cluster with 28: 05, 15, 26, 28, 34, 35, 46, 54
- GLM: hubs (largest switch share) 26, 35, 46; potential on 2 areas only, high to low 26, 35; cluster with 28: 28, 30, 46, 54, 76

**AI-written projects, Nemotron vs StepFun** (684 proofs).
- Nemotron: hubs (largest switch share) 26, 76, 54; highest potential 28, 26, 15; lowest 46, 35, 76; cluster with 28: 15, 28, 30, 35, 46
- StepFun: hubs (largest switch share) 26, 35, 46; highest potential 26, 28, 46; lowest 54, 35, 76; cluster with 28: 05, 15, 26, 28, 30, 35, 46, 54

**AI-written projects, Nemotron vs GLM** (555 proofs).
- Nemotron: hubs (largest switch share) 26, 76, 54; potential on 2 areas only, high to low 26, 35; cluster with 28: 15, 26, 28, 30, 54, 76
- GLM: hubs (largest switch share) 26, 35, 46; potential on 2 areas only, high to low 26, 35; cluster with 28: 15, 26, 28, 35, 46

**AI-written projects, StepFun vs GLM** (500 proofs).
- StepFun: hubs (largest switch share) 26, 35, 46; potential on 2 areas only, high to low 26, 35; cluster with 28: 05, 26, 28, 30, 34, 46, 54
- GLM: hubs (largest switch share) 26, 35, 28; potential on 2 areas only, high to low 26, 35; cluster with 28: 05, 15, 26, 28, 30, 34, 35, 42, 76

## 4. Pairs not computed

Fewer than 100 common proofs of 8 or more tactics:

- Mathlib, Claude consensus vs GLM: 92 common proofs (Claude consensus: 7578, GLM: 95 proofs of 8+ tactics with 2+ labelled steps)
- Mathlib, Haiku vs GLM: 95 common proofs (Haiku: 8191, GLM: 95 proofs of 8+ tactics with 2+ labelled steps)
- Mathlib, Sonnet vs GLM: 95 common proofs (Sonnet: 8191, GLM: 95 proofs of 8+ tactics with 2+ labelled steps)
- Mathlib, Nemotron vs GLM: 95 common proofs (Nemotron: 127, GLM: 95 proofs of 8+ tactics with 2+ labelled steps)
- Mathlib, StepFun vs GLM: 87 common proofs (StepFun: 107, GLM: 95 proofs of 8+ tactics with 2+ labelled steps)
- Human-written projects, Claude consensus vs GLM: 36 common proofs (Claude consensus: 2096, GLM: 39 proofs of 8+ tactics with 2+ labelled steps)
- Human-written projects, Haiku vs GLM: 39 common proofs (Haiku: 2167, GLM: 39 proofs of 8+ tactics with 2+ labelled steps)
- Human-written projects, Sonnet vs GLM: 39 common proofs (Sonnet: 2167, GLM: 39 proofs of 8+ tactics with 2+ labelled steps)
- Human-written projects, Nemotron vs GLM: 39 common proofs (Nemotron: 774, GLM: 39 proofs of 8+ tactics with 2+ labelled steps)
- Human-written projects, StepFun vs GLM: 38 common proofs (StepFun: 539, GLM: 39 proofs of 8+ tactics with 2+ labelled steps)

Riemann hypothesis project: proofs with 2 or more labelled steps per judge: Claude (Haiku, Sonnet) 0, Nemotron 0, StepFun 1,636, GLM 0. With one judge only, no pair can be formed.

Missing data: NVIDIA-hosted labels of Mathlib exist only for the whole-proof pilot (Nemotron 1,982 steps, StepFun 1,534 steps, GLM 1,347 steps); labels of Mathlib in other reading contexts are not used. No NVIDIA-hosted judge labelled PFR. GLM labelled few steps of the human-written projects. The Riemann hypothesis project has no Claude labels and, among the NVIDIA-hosted judges, labels from StepFun only.

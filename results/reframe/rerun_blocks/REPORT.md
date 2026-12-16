# Two identical whole-proof Haiku calls: off-by-one labels, blocks, rho_wp

Call 1: production labels (haiku/A); call 2: fresh run of the same request (haiku/A-rerun). 300 proofs, 5,166 steps both calls labelled. 95% percentile intervals from 2000 bootstrap resamples over proofs (seed 0); permutation references from 200 draws per proof.

## 1. Off-by-one labels (call1 vs call2)

Disagreement 14.9 [12.9, 17.0]% of steps.

| offset k | share of disagreements matching the other call at i-k or i+k | conditional match rate r_k (matches / opportunities) |
|---|---|---|
| 1 | 37.3 [31.9, 42.9]% | 0.540 [0.477, 0.607] |
| 2 | 41.1 [35.5, 46.9]% | 0.521 [0.459, 0.588] |
| 3 | 38.4 [33.2, 44.1]% | 0.505 [0.445, 0.573] |
| 4 | 39.4 [33.7, 45.3]% | 0.519 [0.449, 0.594] |
| 5 | 37.6 [32.1, 43.1]% | 0.510 [0.438, 0.584] |

| reference for r_1 without shifts | r_1 reference | relative shift share (raw) | estimator slope | relative share, calibrated | per-call share |
|---|---|---|---|---|---|
| pooled rate at offsets 2 to 5 | 0.514 [0.453, 0.580] | 1.41 [-0.92, 3.56]% | 0.23 | 6.12 [-3.98, 15.43]% | 3.06 [-1.99, 7.71]% |
| line through offsets 2 to 5, at 1 | 0.518 [0.454, 0.589] | 1.18 [-1.55, 3.85]% | 0.16 | 7.34 [-9.62, 23.86]% | 3.67 [-4.81, 11.93]% |
| within-proof permutation of disagreement positions | 0.385 [0.332, 0.446] | 8.17 [5.92, 10.37]% | 0.26 | 31.15 [22.59, 39.58]% | 15.58 [11.29, 19.79]% |

## 1. Off-by-one labels (call2 vs call1)

Disagreement 14.9 [12.9, 17.0]% of steps.

| offset k | share of disagreements matching the other call at i-k or i+k | conditional match rate r_k (matches / opportunities) |
|---|---|---|
| 1 | 31.9 [27.1, 37.6]% | 0.524 [0.460, 0.596] |
| 2 | 34.5 [29.3, 40.5]% | 0.530 [0.464, 0.600] |
| 3 | 33.6 [28.9, 39.2]% | 0.484 [0.422, 0.555] |
| 4 | 32.6 [27.9, 38.3]% | 0.479 [0.414, 0.553] |
| 5 | 32.5 [27.6, 38.2]% | 0.485 [0.422, 0.558] |

| reference for r_1 without shifts | r_1 reference | relative shift share (raw) | estimator slope | relative share, calibrated | per-call share |
|---|---|---|---|---|---|
| pooled rate at offsets 2 to 5 | 0.495 [0.435, 0.561] | 1.39 [-0.56, 3.24]% | 0.27 | 5.12 [-2.07, 11.96]% | 2.56 [-1.04, 5.98]% |
| line through offsets 2 to 5, at 1 | 0.529 [0.456, 0.607] | -0.24 [-2.51, 1.96]% | 0.19 | -1.28 [-13.32, 10.40]% | -0.64 [-6.66, 5.20]% |
| within-proof permutation of disagreement positions | 0.362 [0.311, 0.418] | 7.58 [5.43, 9.67]% | 0.38 | 20.00 [14.32, 25.52]% | 10.00 [7.16, 12.76]% |

## 1b. Area boundaries of the other call (call1 vs call2)

Rate at which the first call gives the area of the other call's next run (steps k before the run's end) or previous run (steps k after its start).

| k | steps before end | next area | steps after start | previous area |
|---|---|---|---|---|
| 1 | 302 | 0.126 [0.089, 0.162] | 302 | 0.149 [0.113, 0.190] |
| 2 | 173 | 0.110 [0.065, 0.162] | 171 | 0.129 [0.085, 0.173] |
| 3 | 113 | 0.106 [0.046, 0.171] | 111 | 0.090 [0.037, 0.154] |
| 4 | 69 | 0.072 [0.016, 0.138] | 70 | 0.086 [0.028, 0.151] |
| 5 | 44 | 0.068 [0.000, 0.146] | 50 | 0.160 [0.067, 0.259] |

| reference at k = 1 | next-area excess | previous-area excess | relative moved share | estimator slope | calibrated |
|---|---|---|---|---|---|
| pooled rate at offsets 2 to 5 | 2.81 [-2.08, 7.56]% | 3.46 [-0.75, 7.92]% | 6.27 [-1.00, 13.50]% | 0.60 | 10.46 [-1.67, 22.54]% |
| line through offsets 2 to 5, at 1 | -0.30 [-6.34, 5.45]% | 5.53 [-1.65, 12.87]% | 5.23 [-4.04, 14.73]% | 0.49 | 10.73 [-8.29, 30.22]% |
| within-proof permutation of disagreement positions | 3.85 [0.66, 6.94]% | 6.07 [3.12, 9.37]% | 9.93 [5.67, 14.33]% | 0.28 | 35.37 [20.20, 51.06]% |

## 1b. Area boundaries of the other call (call2 vs call1)

Rate at which the first call gives the area of the other call's next run (steps k before the run's end) or previous run (steps k after its start).

| k | steps before end | next area | steps after start | previous area |
|---|---|---|---|---|
| 1 | 313 | 0.125 [0.091, 0.163] | 313 | 0.137 [0.097, 0.178] |
| 2 | 167 | 0.096 [0.056, 0.141] | 169 | 0.059 [0.029, 0.095] |
| 3 | 118 | 0.076 [0.035, 0.127] | 120 | 0.075 [0.023, 0.136] |
| 4 | 78 | 0.064 [0.014, 0.128] | 80 | 0.013 [0.000, 0.043] |
| 5 | 59 | 0.051 [0.000, 0.111] | 61 | 0.082 [0.019, 0.156] |

| reference at k = 1 | next-area excess | previous-area excess | relative moved share | estimator slope | calibrated |
|---|---|---|---|---|---|
| pooled rate at offsets 2 to 5 | 4.64 [1.22, 8.15]% | 7.92 [3.04, 12.50]% | 12.56 [5.97, 19.11]% | 0.64 | 19.64 [9.33, 29.87]% |
| line through offsets 2 to 5, at 1 | 1.61 [-3.77, 6.77]% | 8.17 [2.53, 13.90]% | 9.78 [1.25, 17.43]% | 0.58 | 16.76 [2.15, 29.87]% |
| within-proof permutation of disagreement positions | 5.82 [2.89, 9.08]% | 7.06 [3.45, 10.65]% | 12.88 [8.15, 17.90]% | 0.43 | 30.26 [19.16, 42.04]% |

Mean of the two directions (calibrated):

| reference | relative moved share | per-call share |
|---|---|---|
| pooled rate at offsets 2 to 5 | 15.05 [6.60, 23.31]% | 7.53 [3.30, 11.66]% |
| line through offsets 2 to 5, at 1 | 13.74 [1.35, 26.59]% | 6.87 [0.67, 13.29]% |
| within-proof permutation of disagreement positions | 32.82 [22.13, 44.39]% | 16.41 [11.06, 22.19]% |

Share of disagreement steps that relative share would make (relative share x area boundaries of the reference call, 1242 on average): pooled rate at offsets 2 to 5 24.3%; line through offsets 2 to 5, at 1 22.2%; within-proof permutation of disagreement positions 53.0%.

## 2. Blocks of disagreement

Adjacent concordance P(disagree at i+1 | disagree at i): 0.437 [0.371, 0.497]; within-proof permutation 0.287 [0.230, 0.349]; ratio 1.52 [1.36, 1.72].

Mean run length of disagreements: 1.69 [1.53, 1.87]; permutation 1.37 [1.28, 1.49]; ratio 1.23 [1.17, 1.30].

| run length | share of disagreement steps | permutation |
|---|---|---|
| 1 | 39.8 [34.0, 46.0]% | 56.7% |
| 2 | 23.7 [19.1, 28.5]% | 22.2% |
| 3+ | 36.5 [28.1, 44.5]% | 21.1% |

## 3. rho_wp of each call

| labels | proofs | steps | rho_wp [95% CI] |
|---|---|---|---|
| Haiku call 1 | 300 | 5,166 | 0.844 [0.787, 0.908] |
| Haiku call 2 | 300 | 5,166 | 0.840 [0.788, 0.893] |
| Haiku, both calls agree | 299 | 4,397 | 0.890 [0.823, 0.967] |
| Haiku call 2 - Haiku call 1 | 300 |  | -0.004 [-0.061, 0.051] |
| Haiku, both calls agree - Haiku call 1 | 300 |  | 0.046 [-0.015, 0.113] |
| Haiku, both calls agree - Haiku call 2 | 300 |  | 0.050 [-0.011, 0.115] |
| Consensus call 1 (production) | 257 | 2,763 | 0.943 [0.822, 1.056] |
| Consensus call 2 (fresh run) | 257 | 2,763 | 0.891 [0.764, 1.016] |
| Consensus, both calls agree | 257 | 2,749 | 0.948 [0.827, 1.067] |
| Consensus call 2 (fresh run) - Consensus call 1 (production) | 257 |  | -0.051 [-0.126, -0.004] |
| Consensus, both calls agree - Consensus call 1 (production) | 257 |  | 0.006 [-0.013, 0.030] |
| Consensus, both calls agree - Consensus call 2 (fresh run) | 257 |  | 0.057 [0.005, 0.135] |

Consensus steps in every run: 2,763; the two runs' consensus labels differ on 14 of them (10 proofs).

Run time 82 s.

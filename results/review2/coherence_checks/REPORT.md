# Robustness of area coherence

Inputs: `data/pilot3/judge_labels.parquet`, `data/pilot3/sample_steps.parquet`. 1000 within-proof shuffles per variant, 1000 bootstrap resamples over proofs, seed 0. Ratio = mean per-proof switch rate / mean exact shuffle expectation; 95% percentile bootstrap intervals over proofs; two-sided permutation p.

## 0. Reproduction of the headline

`switches.analyse_source` on `bridges.judge_areas` labels (consensus of claude-haiku-5-5 and claude-sonnet-5-5): 7781 proofs, 91050 steps (145 proofs with one agreed step dropped). switch_rate 0.1148, shuffle 0.1617 (exact expectation 0.1618), has_switch 0.3587, off_mode 0.1065 vs noise floor 0.1472 (epsilon 0.1475).
Largest absolute difference from `data/pilot3/switches_a.json`: 1.7208456881689926e-15.

## 1-3, 5. Variants

| group | variant | proofs | steps | switch rate [CI] | shuffle | ratio [CI] | has switch | p |
|---|---|---|---|---|---|---|---|---|
| Label source | Consensus (headline) | 7781 | 91050 | 0.115 [0.110, 0.119] | 0.162 | **0.710** [0.699, 0.720] | 0.359 | 0.0020 |
| Label source | Haiku alone | 8423 | 125469 | 0.197 [0.192, 0.202] | 0.273 | **0.722** [0.714, 0.729] | 0.603 | 0.0020 |
| Label source | Sonnet alone | 8423 | 125469 | 0.166 [0.162, 0.171] | 0.234 | **0.711** [0.703, 0.719] | 0.543 | 0.0020 |
| Label source | Tie-break (all steps) | 8423 | 125469 | 0.151 [0.147, 0.155] | 0.218 | **0.692** [0.683, 0.699] | 0.500 | 0.0020 |
| Confidence | Both conf >= 0.5 | 7404 | 83763 | 0.099 [0.095, 0.103] | 0.138 | **0.715** [0.702, 0.728] | 0.306 | 0.0020 |
| Confidence | Both conf >= 0.7 | 3437 | 27599 | 0.028 [0.024, 0.033] | 0.036 | **0.792** [0.753, 0.829] | 0.066 | 0.0020 |
| Confidence | Both conf >= 0.8 | 1873 | 12498 | 0.011 [0.007, 0.015] | 0.013 | **0.881** [0.806, 0.945] | 0.018 | 0.0020 |
| Granularity | Merge top-3 pairs | 8004 | 96431 | 0.111 [0.107, 0.115] | 0.158 | **0.706** [0.694, 0.717] | 0.354 | 0.0020 |
| Granularity | Merge top-10 pairs | 8143 | 103544 | 0.087 [0.084, 0.090] | 0.126 | **0.691** [0.679, 0.706] | 0.301 | 0.0020 |
| Granularity | Coarse 6 groups | 8185 | 105358 | 0.064 [0.061, 0.067] | 0.092 | **0.696** [0.682, 0.711] | 0.235 | 0.0020 |
| Granularity | Coarse 6, headline steps | 7781 | 91050 | 0.066 [0.062, 0.069] | 0.093 | **0.709** [0.693, 0.725] | 0.226 | 0.0020 |
| Granularity | Coarse 6, Sonnet alone | 8423 | 125469 | 0.093 [0.090, 0.097] | 0.132 | **0.710** [0.698, 0.721] | 0.356 | 0.0020 |
| Labelled length | 2-3 labelled | 344 | 879 | 0.160 [0.128, 0.195] | 0.172 | **0.932** [0.891, 0.978] | 0.218 | 0.0120 |
| Labelled length | 4-7 labelled | 1679 | 9879 | 0.166 [0.155, 0.178] | 0.215 | **0.773** [0.749, 0.796] | 0.426 | 0.0020 |
| Labelled length | 8-15 labelled | 4186 | 43570 | 0.091 [0.087, 0.096] | 0.129 | **0.709** [0.692, 0.725] | 0.302 | 0.0020 |
| Labelled length | 16-31 labelled | 1335 | 27649 | 0.112 [0.105, 0.121] | 0.188 | **0.598** [0.580, 0.617] | 0.458 | 0.0020 |
| Labelled length | 32+ labelled | 237 | 9073 | 0.118 [0.099, 0.139] | 0.211 | **0.561** [0.517, 0.602] | 0.519 | 0.0020 |
| Tactic length | >= 8 tactics | 7781 | 91050 | 0.115 [0.110, 0.119] | 0.162 | **0.710** [0.698, 0.721] | 0.359 | 0.0020 |
| Tactic length | >= 12 tactics | 4112 | 63679 | 0.129 [0.123, 0.134] | 0.192 | **0.670** [0.656, 0.683] | 0.443 | 0.0020 |
| Tactic length | >= 16 tactics | 2451 | 46348 | 0.140 [0.133, 0.147] | 0.217 | **0.644** [0.630, 0.660] | 0.510 | 0.0020 |
| Tactic length | >= 24 tactics | 1021 | 25492 | 0.152 [0.141, 0.162] | 0.252 | **0.602** [0.583, 0.622] | 0.584 | 0.0020 |
| Tactic length | >= 32 tactics | 510 | 15080 | 0.159 [0.144, 0.174] | 0.272 | **0.586** [0.559, 0.609] | 0.620 | 0.0020 |
| Tactic length | >= 49 (subsampled) | 167 | 5760 | 0.171 [0.144, 0.197] | 0.296 | **0.579** [0.540, 0.621] | 0.641 | 0.0020 |
| Goals | Single-goal steps only | 7779 | 90282 | 0.115 [0.111, 0.120] | 0.162 | **0.712** [0.700, 0.723] | 0.358 | 0.0020 |
| Goals | Proofs never >1 goal | 7069 | 79884 | 0.114 [0.109, 0.118] | 0.159 | **0.714** [0.702, 0.727] | 0.351 | 0.0020 |
| Inputs | Drop repeated targets | 7678 | 68237 | 0.128 [0.123, 0.133] | 0.167 | **0.767** [0.754, 0.779] | 0.342 | 0.0020 |
| Inputs | Thin to Jaccard < 0.5 | 7346 | 44056 | 0.163 [0.157, 0.170] | 0.185 | **0.882** [0.870, 0.894] | 0.331 | 0.0020 |

Top Haiku-vs-Sonnet disagreement pairs (unordered, step level): 03/05 (1527), 12/13 (1519), 03/68 (1378), 26/28 (1097), 03/06 (1002), 05/68 (922), 15/16 (921), 26/46 (899), 03/54 (861), 03/11 (824), 13/16 (766), 26/54 (756), 03/28 (740), 11/12 (695), 28/60 (567).
Merged groups, top 3: 03+05+68, 12+13; top 10: 03+05+06+11+54+68, 12+13, 15+16, 26+28+46.

## 4. Lag-k coherence: consensus

1344 proofs with at least 17 labelled steps. Shuffle P(same) = 0.806 [0.793, 0.819]. Half-excess length 1.96 [1.89, 2.08] lags; exponential fit xi = 0.91 [0.71, 1.45]; excess at k=16 / k=1 = -0.440. k counts labelled (agreed, subsampled) steps, not tactics. Note: per proof, sum_k (L - k) * excess(k) over k = 1..L-1 is exactly 0 (the shuffle P(same) is the mean over all pairs), so excess must turn negative at long lags when it is positive at short ones.

| k | observed [CI] | excess [CI] |
|---|---|---|
| 1 | 0.888 [0.879, 0.896] | 0.081 [0.075, 0.088] |
| 2 | 0.845 [0.834, 0.856] | 0.039 [0.034, 0.044] |
| 3 | 0.828 [0.816, 0.840] | 0.022 [0.018, 0.026] |
| 4 | 0.815 [0.801, 0.827] | 0.008 [0.005, 0.012] |
| 5 | 0.807 [0.793, 0.820] | 0.001 [-0.003, 0.004] |
| 6 | 0.800 [0.786, 0.813] | -0.006 [-0.009, -0.002] |
| 7 | 0.794 [0.779, 0.807] | -0.012 [-0.016, -0.008] |
| 8 | 0.791 [0.776, 0.805] | -0.015 [-0.019, -0.011] |
| 9 | 0.789 [0.775, 0.803] | -0.017 [-0.021, -0.012] |
| 10 | 0.787 [0.773, 0.802] | -0.019 [-0.024, -0.014] |
| 11 | 0.787 [0.773, 0.802] | -0.019 [-0.025, -0.014] |
| 12 | 0.783 [0.768, 0.799] | -0.023 [-0.029, -0.017] |
| 13 | 0.783 [0.768, 0.799] | -0.023 [-0.029, -0.017] |
| 14 | 0.781 [0.765, 0.798] | -0.025 [-0.032, -0.018] |
| 15 | 0.779 [0.762, 0.797] | -0.027 [-0.035, -0.019] |
| 16 | 0.770 [0.753, 0.788] | -0.036 [-0.046, -0.026] |

## 4. Lag-k coherence: sonnet_all_tactics

2083 proofs with at least 17 labelled steps. Shuffle P(same) = 0.703 [0.691, 0.713]. Half-excess length 1.92 [1.88, 1.96] lags; exponential fit xi = 1.19 [0.67, 1.32]; excess at k=16 / k=1 = -0.369. Sonnet alone on proofs where it labelled every tactic, so k counts tactics. Note: per proof, sum_k (L - k) * excess(k) over k = 1..L-1 is exactly 0 (the shuffle P(same) is the mean over all pairs), so excess must turn negative at long lags when it is positive at short ones.

| k | observed [CI] | excess [CI] |
|---|---|---|
| 1 | 0.808 [0.800, 0.815] | 0.105 [0.099, 0.110] |
| 2 | 0.751 [0.740, 0.760] | 0.048 [0.044, 0.052] |
| 3 | 0.726 [0.715, 0.736] | 0.023 [0.019, 0.027] |
| 4 | 0.711 [0.700, 0.722] | 0.008 [0.005, 0.011] |
| 5 | 0.701 [0.690, 0.713] | -0.001 [-0.005, 0.002] |
| 6 | 0.696 [0.684, 0.707] | -0.007 [-0.011, -0.004] |
| 7 | 0.691 [0.678, 0.702] | -0.012 [-0.016, -0.008] |
| 8 | 0.689 [0.677, 0.701] | -0.014 [-0.018, -0.010] |
| 9 | 0.682 [0.670, 0.694] | -0.021 [-0.025, -0.017] |
| 10 | 0.679 [0.667, 0.692] | -0.024 [-0.028, -0.020] |
| 11 | 0.676 [0.663, 0.689] | -0.027 [-0.031, -0.022] |
| 12 | 0.674 [0.661, 0.686] | -0.029 [-0.034, -0.024] |
| 13 | 0.670 [0.656, 0.683] | -0.033 [-0.039, -0.028] |
| 14 | 0.670 [0.657, 0.683] | -0.033 [-0.039, -0.027] |
| 15 | 0.670 [0.657, 0.684] | -0.032 [-0.040, -0.025] |
| 16 | 0.664 [0.649, 0.678] | -0.039 [-0.048, -0.030] |

## 5. Multi-goal states

Goals per state = lines starting with the turnstile. 128559 steps: share with more than one goal 0.0085; proofs with any multi-goal state 0.0894; labelled consensus steps with more than one goal 0.0084. Goal-count distribution: 1: 127471, 2: 764, 3: 171, 4: 93, 5: 60.

Moves pooled by whether either end has more than one goal:

| group | moves | switch share | shuffle | ratio [CI] |
|---|---|---|---|---|
| both single | 81890 | 0.109 | 0.167 | 0.657 [0.645, 0.669] |
| either end >1 goal | 1379 | 0.083 | 0.157 | 0.528 [0.436, 0.628] |

## 6. Gate anchor (step level)

| pair | steps | NMI [CI] | kappa [CI] | raw agreement |
|---|---|---|---|---|
| Haiku vs Sonnet (MSC) | 125469 | 0.621 [0.618, 0.631] | 0.709 [0.702, 0.716] | 0.727 |
| Haiku vs Sonnet (coarse 6) | 125469 | 0.593 [0.584, 0.603] | 0.774 [0.767, 0.781] | 0.840 |
| Folder vs consensus | 89753 | 0.551 [0.546, 0.563] | n/a  | n/a |
| Folder vs Haiku | 123571 | 0.445 [0.441, 0.457] | n/a  | n/a |
| Folder vs Sonnet | 123571 | 0.489 [0.484, 0.500] | n/a  | n/a |
| Sonnet proof label vs consensus | 91195 | 0.711 [0.706, 0.723] | 0.781 [0.773, 0.790] | 0.795 |

From the pilot's significance run (quoted): macrostate NMI 0.051 [0.041, 0.062], folder baseline 0.560, gate threshold 0.15.

## 7. Per folder (at least 100 proofs)

17 folders; ratio < 1 in 17; Holm-adjusted permutation p < 0.05 in 17 (z-based Holm < 0.05 in 17); CI excludes 1 in 17.

| folder | proofs | switch rate | shuffle | ratio [CI] | p | Holm p | z |
|---|---|---|---|---|---|---|---|
| Analysis | 1115 | 0.206 | 0.278 | 0.741 [0.718, 0.763] | 0.0020 | 0.0340 | -25.2 |
| MeasureTheory | 856 | 0.172 | 0.240 | 0.714 [0.686, 0.741] | 0.0020 | 0.0340 | -24.0 |
| Data | 727 | 0.054 | 0.080 | 0.672 [0.616, 0.728] | 0.0020 | 0.0340 | -12.3 |
| RingTheory | 681 | 0.078 | 0.114 | 0.686 [0.640, 0.733] | 0.0020 | 0.0340 | -14.7 |
| Algebra | 657 | 0.063 | 0.089 | 0.704 [0.646, 0.757] | 0.0020 | 0.0340 | -12.4 |
| Topology | 585 | 0.119 | 0.169 | 0.704 [0.665, 0.745] | 0.0020 | 0.0340 | -15.2 |
| NumberTheory | 536 | 0.163 | 0.224 | 0.726 [0.690, 0.762] | 0.0020 | 0.0340 | -15.6 |
| CategoryTheory | 428 | 0.016 | 0.023 | 0.692 [0.545, 0.834] | 0.0020 | 0.0340 | -4.6 |
| LinearAlgebra | 340 | 0.130 | 0.178 | 0.732 [0.680, 0.784] | 0.0020 | 0.0340 | -10.7 |
| GroupTheory | 263 | 0.086 | 0.115 | 0.750 [0.681, 0.820] | 0.0020 | 0.0340 | -7.2 |
| Combinatorics | 238 | 0.076 | 0.116 | 0.652 [0.590, 0.718] | 0.0020 | 0.0340 | -10.2 |
| Probability | 223 | 0.238 | 0.354 | 0.673 [0.634, 0.715] | 0.0020 | 0.0340 | -16.7 |
| Order | 171 | 0.051 | 0.082 | 0.619 [0.514, 0.749] | 0.0020 | 0.0340 | -6.9 |
| SetTheory | 159 | 0.038 | 0.056 | 0.674 [0.543, 0.822] | 0.0020 | 0.0340 | -4.8 |
| Geometry | 147 | 0.142 | 0.208 | 0.681 [0.591, 0.775] | 0.0020 | 0.0340 | -9.8 |
| FieldTheory | 139 | 0.089 | 0.125 | 0.713 [0.615, 0.812] | 0.0020 | 0.0340 | -6.2 |
| AlgebraicGeometry | 120 | 0.138 | 0.218 | 0.634 [0.561, 0.712] | 0.0020 | 0.0340 | -9.6 |

## 8. Near-duplicate consecutive goals

Moves of the consensus sequences, binned by token Jaccard of the two goal targets. Identical full states: 0.0014 of moves, switch share there 0.0339. All moves pooled: ratio 0.655 [0.643, 0.667].

| Jaccard bin | moves | switch share | shuffle | ratio [CI] |
|---|---|---|---|---|
| [0.00, 0.25) | 16811 | 0.215 | 0.201 | 1.070 [1.045, 1.097] |
| [0.25, 0.50) | 17544 | 0.111 | 0.163 | 0.679 [0.652, 0.706] |
| [0.50, 0.75) | 17187 | 0.067 | 0.154 | 0.438 [0.414, 0.462] |
| [0.75, 1.00) | 9017 | 0.044 | 0.137 | 0.317 [0.284, 0.349] |
| identical target | 22710 | 0.086 | 0.164 | 0.524 [0.503, 0.547] |

Total time 127 s.

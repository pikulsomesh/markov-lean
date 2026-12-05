# Area coherence at fixed goal similarity

Inputs: `/mnt/project-files/data/pilot3/judge_labels.parquet`, `/mnt/project-files/data/pilot3/sample_steps.parquet`, `/mnt/project-files/results/premise-switches/all_proofs/labels.parquet`, `/mnt/project-files/data/leandojo`. 128559 steps of 8423 pilot proofs; headline labels: consensus of claude-haiku-5-5 and claude-sonnet-5-5. Pairs of labelled steps of one proof up to 10 labelled positions apart; adjacent = lag 1, far = lag 3-10. 2000 bootstrap resamples over proofs, 2000 stratified permutations, seed 0.

## Verdict

Coherence survives at fixed goal similarity but is about half as large as the headline. Within-proof matched ratio 0.83 [0.80, 0.85] (headline cosine cells) and 0.90 [0.87, 0.92] (all three similarity measures); calibrated against a goal-only classifier on the same pairs 0.94 [0.90, 0.98]. The review's 1.07 for the least similar moves is a comparison artefact (matched within proof: 0.94 [0.92, 0.97]). Logit with proof fixed effects: 0.83 [0.81, 0.86]. Premise-folder labels show no effect (1.00 pilot, 1.01 LeanDojo): no judge-free replication.

## 1. The review's Jaccard bins, redone within proof

Naive = the review's comparison (adjacent switch share / the proof's shuffle expectation). Matched = adjacent pairs against far pairs (lag 3-10) of the same proof in the same Jaccard bin and the same 5 x 5 cosine cell.

| Jaccard bin | adjacent pairs | naive ratio [CI] | matched adjacent switch | matched far switch | within-proof ratio [CI] | MH z | perm. p |
|---|---|---|---|---|---|---|---|
| [0.00, 0.25) | 16811 | 1.070 [1.045, 1.096] | 0.225 | 0.239 | **0.940** [0.915, 0.967] | -5.0 | 0.0005 |
| [0.25, 0.50) | 17544 | 0.679 [0.654, 0.707] | 0.111 | 0.134 | **0.829** [0.788, 0.872] | -8.3 | 0.0005 |
| [0.50, 0.75) | 17187 | 0.438 [0.415, 0.462] | 0.062 | 0.077 | **0.799** [0.733, 0.869] | -5.4 | 0.0005 |
| [0.75, 1.00) | 9780 | 0.309 [0.278, 0.339] | 0.029 | 0.047 | **0.610** [0.498, 0.746] | -4.8 | 0.0005 |
| identical target | 21947 | 0.534 [0.511, 0.558] | 0.083 | 0.097 | **0.862** [0.787, 0.947] | -3.9 | 0.0010 |

## 2-3. Matched ratios and the stratified permutation null

Within-proof ratio = sum of adjacent switches / sum over strata (proof x cell) of adjacent pairs times the far switch share there. Pooled = cells matched across proofs (`context_free`; the paper's 0.78). MH z: exact stratified permutation test of the adjacent tag (negative = adjacent pairs switch less).

| set | proofs | adjacent pairs matched (coverage) | adjacent switch | matched far switch | within-proof ratio [95% CI] | pooled ratio [95% CI] | MH z |
|---|---|---|---|---|---|---|---|
| consensus | 6577 | 39458 (47%) | 0.122 | 0.147 | **0.826** [0.804, 0.849] | 0.783 [0.751, 0.815] | -15.9 |
| consensus@coarse | 6969 | 52169 (63%) | 0.116 | 0.141 | **0.820** [0.798, 0.841] | 0.771 [0.739, 0.802] | -18.8 |
| consensus@jaccard | 6897 | 46802 (56%) | 0.121 | 0.138 | **0.879** [0.857, 0.900] | 0.872 [0.835, 0.910] | -11.6 |
| consensus@all3 | 6578 | 37075 (45%) | 0.129 | 0.144 | **0.897** [0.874, 0.919] | 0.887 [0.851, 0.924] | -9.2 |
| real_moves:structural | 5385 | 16874 (41%) | 0.127 | 0.144 | **0.885** [0.852, 0.920] | 0.950 [0.903, 1.003] | -7.3 |
| real_moves:structural_core | 4104 | 9480 (38%) | 0.143 | 0.153 | **0.934** [0.888, 0.983] | 1.111 [1.038, 1.188] | -3.3 |
| real_moves:low_jaccard | 4397 | 11674 (69%) | 0.232 | 0.244 | **0.952** [0.925, 0.979] | 0.905 [0.870, 0.941] | -3.7 |
| real_moves:structural_low_jaccard | 2606 | 4571 (63%) | 0.235 | 0.259 | **0.909** [0.869, 0.950] | 0.914 [0.865, 0.968] | -4.5 |
| real_moves:goal_count_change | 368 | 644 (48%) | 0.104 | 0.127 | **0.820** [0.628, 1.038] | 0.714 [0.553, 0.873] | -2.0 |
| real_moves:not_structural | 5709 | 20201 (48%) | 0.130 | 0.144 | **0.906** [0.876, 0.936] | 0.828 [0.793, 0.865] | -6.2 |
| haiku | 8131 | 61276 (52%) | 0.224 | 0.278 | **0.805** [0.792, 0.819] | 0.751 [0.735, 0.768] | -30.7 |
| haiku@all3 | 8133 | 57031 (49%) | 0.228 | 0.269 | **0.846** [0.832, 0.860] | 0.796 [0.778, 0.815] | -23.3 |
| sonnet | 8131 | 61277 (52%) | 0.203 | 0.245 | **0.828** [0.813, 0.843] | 0.718 [0.701, 0.738] | -25.6 |
| sonnet@all3 | 8133 | 57031 (49%) | 0.209 | 0.242 | **0.865** [0.850, 0.881] | 0.780 [0.759, 0.798] | -18.8 |
| length 2-7 | 1042 | 1927 (22%) | 0.188 | 0.232 | **0.811** [0.742, 0.877] | 0.787 [0.720, 0.873] | -5.1 |
| length 8-15 | 3963 | 16544 (42%) | 0.107 | 0.127 | **0.849** [0.816, 0.884] | 0.817 [0.780, 0.857] | -8.7 |
| length 16-31 | 1335 | 14800 (56%) | 0.130 | 0.160 | **0.813** [0.779, 0.848] | 0.761 [0.715, 0.804] | -10.5 |
| length 32+ | 237 | 6187 (70%) | 0.120 | 0.148 | **0.813** [0.751, 0.881] | 0.733 [0.651, 0.831] | -6.5 |
| control:tactic | 6577 | 39458 (47%) | 0.806 | 0.820 | **0.983** [0.976, 0.990] | 1.019 [1.010, 1.026] | -4.3 |
| control:tactic@all3 | 6578 | 37075 (45%) | 0.813 | 0.821 | **0.990** [0.984, 0.997] | 1.028 [1.019, 1.035] | -0.3 |
| control:classifier | 6577 | 39458 (47%) | 0.077 | 0.078 | **0.979** [0.950, 1.010] | 1.095 [1.048, 1.150] | -2.0 |
| control:classifier@all3 | 6578 | 37075 (45%) | 0.078 | 0.081 | **0.957** [0.927, 0.989] | 1.090 [1.038, 1.147] | -2.8 |
| premise_pilot | 2657 | 9201 (30%) | 0.485 | 0.487 | **0.997** [0.974, 1.019] | 0.982 [0.948, 1.017] | -0.2 |
| premise_leandojo | 3043 | 9750 (21%) | 0.485 | 0.481 | **1.007** [0.988, 1.028] | 0.949 [0.918, 0.982] | +0.4 |
| premise_leandojo@all3 | 3129 | 9437 (20%) | 0.490 | 0.482 | **1.017** [0.996, 1.039] | 0.989 [0.956, 1.024] | +1.1 |

- Permutation null (consensus, 2000 permutations): null ratio mean 1.000 [0.977, 1.022], observed 0.826, p = 0.0005 (one-sided, (1 + #null <= obs) / (n + 1)).
- Permutation null (consensus@all3, 2000 permutations): null ratio mean 1.000 [0.977, 1.024], observed 0.897, p = 0.0005 (one-sided, (1 + #null <= obs) / (n + 1)).
- Permutation null (bin [0.00, 0.25), 2000 permutations): null ratio mean 1.000 [0.978, 1.024], observed 0.940, p = 0.0005 (one-sided, (1 + #null <= obs) / (n + 1)).
- Permutation null (bin [0.25, 0.50), 2000 permutations): null ratio mean 0.999 [0.959, 1.045], observed 0.829, p = 0.0005 (one-sided, (1 + #null <= obs) / (n + 1)).
- Permutation null (bin [0.50, 0.75), 2000 permutations): null ratio mean 1.001 [0.920, 1.089], observed 0.799, p = 0.0005 (one-sided, (1 + #null <= obs) / (n + 1)).
- Permutation null (bin [0.75, 1.00), 2000 permutations): null ratio mean 1.003 [0.829, 1.211], observed 0.610, p = 0.0005 (one-sided, (1 + #null <= obs) / (n + 1)).
- Permutation null (bin identical target, 2000 permutations): null ratio mean 1.002 [0.915, 1.100], observed 0.862, p = 0.0010 (one-sided, (1 + #null <= obs) / (n + 1)).

## 7. Calibrated against content-only labellers (same proofs, same pairs, paired bootstrap)

| comparison | ratio of within-proof ratios [95% CI] | bootstrap share >= 1 |
|---|---|---|
| judge/tactic@headline | **0.840** [0.818, 0.864] | 0.0005 |
| judge/tactic@all3 | **0.905** [0.882, 0.929] | 0.0005 |
| judge/classifier@headline | **0.843** [0.809, 0.878] | 0.0005 |
| judge/classifier@all3 | **0.937** [0.899, 0.976] | 0.0010 |

## 4. Logistic regression with proof fixed effects

logit(switch) ~ lag category + B-splines (5 knots) of target Jaccard, full and target cosine distance + identical target + goal-count change + head tactic class of the first step + proof fixed effects (L2 C=100); proofs whose pairs all agree or all switch dropped.

212328 pairs, 2763 proofs (5018 without variation dropped), 200 proof-clustered bootstrap fits.

| term (vs lag 1) | odds ratio [95% CI] |
|---|---|
| lag 2 | 1.232 [1.198, 1.262] |
| lag 3-4 | 1.276 [1.232, 1.328] |
| lag 5-10 | 1.393 [1.321, 1.459] |

Standardised over adjacent pairs: p(switch | lag 1) 0.277, same pairs at lag 3-4 0.318, at lag 5-10 0.333; ratio 1 vs 5-10 **0.830** [0.809, 0.856], 1 vs 3-4 0.871 [0.851, 0.889].

## 6. Per Mathlib folder and leave one folder out (within-proof ratio, headline cells)

| folder | proofs | ratio [CI] | MH z | Holm p | ratio without this folder [CI] |
|---|---|---|---|---|---|
| Analysis | 921 | 0.847 [0.807, 0.890] | -6.6 | 0.0000 | 0.818 [0.794, 0.843] |
| MeasureTheory | 770 | 0.824 [0.772, 0.880] | -7.6 | 0.0000 | 0.826 [0.803, 0.850] |
| RingTheory | 589 | 0.859 [0.768, 0.973] | -3.0 | 0.0124 | 0.824 [0.801, 0.847] |
| Data | 578 | 0.726 [0.631, 0.822] | -4.8 | 0.0000 | 0.829 [0.806, 0.854] |
| Algebra | 552 | 0.844 [0.722, 0.964] | -3.0 | 0.0124 | 0.825 [0.801, 0.848] |
| Topology | 465 | 0.847 [0.759, 0.940] | -3.8 | 0.0011 | 0.824 [0.802, 0.849] |
| NumberTheory | 463 | 0.826 [0.754, 0.904] | -4.8 | 0.0000 | 0.826 [0.801, 0.850] |
| CategoryTheory | 390 | 0.863 [0.708, 1.071] | -1.3 | 0.2418 | 0.825 [0.803, 0.849] |
| LinearAlgebra | 275 | 0.775 [0.679, 0.887] | -3.8 | 0.0008 | 0.828 [0.805, 0.850] |
| GroupTheory | 231 | 0.762 [0.640, 0.903] | -2.9 | 0.0124 | 0.827 [0.805, 0.852] |
| Combinatorics | 207 | 0.823 [0.696, 0.951] | -2.5 | 0.0381 | 0.826 [0.804, 0.849] |
| Probability | 179 | 0.827 [0.750, 0.901] | -4.0 | 0.0004 | 0.826 [0.802, 0.849] |
| Order | 147 | 0.581 [0.350, 0.796] | -3.1 | 0.0097 | 0.828 [0.805, 0.851] |
| SetTheory | 142 | 0.715 [0.465, 1.047] | -2.5 | 0.0381 | 0.826 [0.804, 0.850] |
| Geometry | 114 | 0.916 [0.793, 1.079] | -1.4 | 0.2418 | 0.824 [0.801, 0.847] |
| FieldTheory | 114 | 0.871 [0.711, 1.085] | -1.7 | 0.1757 | 0.825 [0.802, 0.848] |
| other | 112 | 1.105 [1.000, 1.207] | -0.4 | 0.3267 | 0.825 [0.803, 0.848] |
| AlgebraicGeometry | 96 | 0.735 [0.624, 0.897] | -3.7 | 0.0012 | 0.828 [0.805, 0.852] |

Total time 1120 s.

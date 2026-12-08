# Context-free controls for area coherence

Inputs: 128,559 steps of 8,423 proofs; judge labels: consensus of claude-haiku-5-5 and claude-sonnet-5-5. 5-fold GroupKFold by Mathlib file (2,191 files), LinearSVC C=0.1, seed 0, 2000 bootstrap resamples over proofs. Runtime 17.1 min.

## 1. Context-free classifier

Accuracy against the judges' consensus step labels (out of fold):

| classifier | view | n | accuracy | macro-F1 | kappa | majority |
|---|---|---|---|---|---|---|
| judge | full | 91,195 | 0.746 | 0.433 | 0.726 | 0.121 |
| judge | target | 91,195 | 0.519 | 0.326 | 0.479 | 0.121 |
| file | full | 91,195 | 0.631 | 0.324 | 0.603 | 0.121 |
| file | target | 91,195 | 0.428 | 0.209 | 0.381 | 0.121 |
| tactic | full | 128,559 | 0.244 | 0.095 | 0.079 | 0.234 |
| tactic | target | 128,559 | 0.240 | 0.081 | 0.063 | 0.234 |
| file_perm | full | 91,195 | 0.070 | 0.028 | 0.003 | 0.121 |
| file area (no classifier) | - | 89,060 | 0.678 | 0.393 | 0.655 | 0.124 |
| premise label (no classifier) | - | 28,639 | 0.596 | 0.371 | 0.563 | 0.138 |

Switch test (ratio = mean switch rate / mean exact within-proof shuffle expectation):

| source | steps | proofs | switch rate | shuffle | ratio [95% CI] | has_switch |
|---|---|---|---|---|---|---|
| Judges (consensus) | matched | 7,781 | 0.115 [0.111, 0.119] | 0.162 | 0.710 [0.699, 0.721] | 0.359 |
| Classifier: judge labels, full state | matched | 7,781 | 0.077 [0.074, 0.081] | 0.112 | 0.690 [0.676, 0.704] | 0.258 |
| Classifier: judge labels, target only | matched | 7,781 | 0.254 [0.249, 0.258] | 0.378 | 0.672 [0.665, 0.679] | 0.747 |
| Classifier: file area, full state | matched | 7,781 | 0.069 [0.065, 0.072] | 0.103 | 0.669 [0.655, 0.683] | 0.237 |
| Classifier: judge labels, full state | judged | 8,423 | 0.073 [0.070, 0.076] | 0.121 | 0.605 [0.594, 0.616] | 0.304 |
| Classifier: judge labels, target only | judged | 8,423 | 0.243 [0.239, 0.247] | 0.397 | 0.613 [0.607, 0.619] | 0.806 |
| Classifier: file area, full state | judged | 8,423 | 0.066 [0.063, 0.069] | 0.109 | 0.606 [0.594, 0.618] | 0.274 |
| Classifier: judge labels, full state | all | 8,423 | 0.073 [0.070, 0.076] | 0.121 | 0.604 [0.593, 0.615] | 0.304 |
| Classifier: judge labels, target only | all | 8,423 | 0.242 [0.239, 0.246] | 0.397 | 0.611 [0.605, 0.617] | 0.806 |
| Classifier: file area, full state | all | 8,423 | 0.066 [0.063, 0.069] | 0.109 | 0.605 [0.593, 0.617] | 0.274 |
| Classifier: file area, target only | matched | 7,781 | 0.252 [0.247, 0.257] | 0.378 | 0.667 [0.660, 0.673] | 0.743 |
| Classifier: permuted file area (neg.) | matched | 7,781 | 0.204 [0.199, 0.209] | 0.300 | 0.678 [0.670, 0.686] | 0.616 |
| Tactic, true (neg.) | matched | 7,781 | 0.811 [0.807, 0.816] | 0.826 | 0.982 [0.978, 0.985] | 0.990 |
| Tactic, classifier (neg.) | matched | 7,781 | 0.222 [0.217, 0.227] | 0.320 | 0.694 [0.685, 0.701] | 0.651 |
| Tactic, classifier, target only (neg.) | matched | 7,781 | 0.226 [0.222, 0.231] | 0.337 | 0.671 [0.664, 0.679] | 0.698 |
| Tactic, true (neg.) | all | 8,423 | 0.822 [0.819, 0.825] | 0.833 | 0.986 [0.983, 0.989] | 0.999 |
| Tactic, classifier (neg.) | all | 8,423 | 0.210 [0.206, 0.214] | 0.327 | 0.640 [0.634, 0.647] | 0.699 |
| Judges, premise-labelled steps | judge+premise | 5,664 | 0.146 [0.139, 0.153] | 0.163 | 0.896 [0.882, 0.909] | 0.273 |
| Premise labels | judge+premise | 5,664 | 0.404 [0.394, 0.413] | 0.413 | 0.977 [0.970, 0.985] | 0.611 |
| Premise labels, all their steps | all | 6,662 | 0.421 [0.412, 0.430] | 0.431 | 0.977 [0.970, 0.984] | 0.654 |

has_switch cannot differ from its within-proof shuffle (any sequence with two areas has a switch), so it is reported without a null.

Paired ratio differences (same proofs):

- classifier(judge,full) - judges, matched: 0.690 - 0.710 = -0.020 [-0.037, -0.003] (7,781 proofs)
- classifier(judge,target) - judges, matched: 0.672 - 0.710 = -0.038 [-0.051, -0.025] (7,781 proofs)
- classifier(file,full) - judges, matched: 0.669 - 0.710 = -0.041 [-0.058, -0.023] (7,781 proofs)
- tactic classifier - tactic truth, matched: 0.694 - 0.982 = -0.288 [-0.296, -0.280] (7,781 proofs)
- premise - judges, premise-labelled steps: 0.977 - 0.896 = +0.081 [+0.067, +0.095] (5,664 proofs)

## 2. Attenuation

Independent errors with the classifier's confusion matrix (full view, trained on judge labels), applied to sticky synthetic sequences with the judges' lengths and per-proof area mix:

| stay | true ratio | after classifier noise |
|---|---|---|
| 0.00 | 0.999 | 1.000 |
| 0.10 | 0.922 | 0.989 |
| 0.20 | 0.846 | 0.981 |
| 0.30 | 0.768 | 0.972 |
| 0.40 | 0.692 | 0.965 |
| 0.50 | 0.614 | 0.958 |
| 0.60 | 0.539 | 0.954 |
| 0.70 | 0.465 | 0.952 |
| 0.80 | 0.383 | 0.955 |
| 0.90 | 0.304 | 0.967 |
| 0.95 | 0.265 | 0.978 |

- Judges' own sequences through the classifier's noise: ratio 0.957 (the classifier would show this if the judges were right and its errors independent).
- Judges' sequences shuffled within proof (true ratio 1) through the noise: 1.000.
- Classifier's observed ratio 0.690; de-attenuated (independent errors): 0.465 [0.465, 0.465] (below the curve: more coherent than any truth on the grid (bound <= 0.465)).
- Error persistence (classifier vs judge): {"error_rate": 0.25367380560131797, "p_error_after_error": 0.7715789982128194, "p_error_after_correct": 0.08208931368474891, "same_wrong_label_given_two_errors_same_truth": 0.9308207466514676}
- The classifier's errors are far from independent (an error is followed by another error far more often than a correct step is), so the independent-error de-attenuation does not apply to it: the independent model predicts a ratio near 1 for any truth, the classifier shows 0.69. Read the classifier's ratio against the negative controls instead.

Tactic negative control (truth observed exactly):

- true tactic ratio 0.982; classifier's predicted-tactic ratio 0.694 [0.685, 0.701]; independent-noise prediction 1.000; accuracy 0.243.
- Excess coherence from correlated errors (independent prediction minus predicted): +0.306.
- Target-only tactic classifier: ratio 0.671 [0.664, 0.679].

Premise labels on the judged proofs (steps with both labels):

- judge ratio there 0.896, premise ratio 0.977 [0.970, 0.985]; premise-judge agreement 0.597.
- judge sequences through the premise-vs-judge confusion: 0.989; through flip noise with eps=0.237: 0.981.
- flip noise needed to take the judges' ratio to the premise ratio: eps ~ 0.19573535577878542.
- premise error persistence (vs judge): {"error_rate": 0.4033573665428592, "p_error_after_error": 0.6310203149965761, "p_error_after_correct": 0.2572875115065971, "same_wrong_label_given_two_errors_same_truth": 0.6084188911704312}

## 3. Do judge switches track the goals?

| subset | label | measure | pairs | switch mean | non-switch mean | AUROC pooled | AUROC within proof |
|---|---|---|---|---|---|---|---|
| all labelled pairs | switch | cos_full | 83,269 | 0.159 | 0.110 | 0.598 [0.591, 0.606] | 0.651 [0.641, 0.660] |
| all labelled pairs | switch | cos_target | 83,269 | 0.572 | 0.391 | 0.607 [0.599, 0.613] | 0.612 [0.603, 0.622] |
| all labelled pairs | switch | jaccard | 83,269 | 0.215 | 0.159 | 0.594 [0.587, 0.602] | 0.652 [0.642, 0.662] |
| all labelled pairs | switch | new_ns_tactic | 83,269 | 0.394 | 0.283 | 0.556 [0.549, 0.562] | 0.532 [0.524, 0.539] |
| all labelled pairs | switch | new_ns_state | 83,269 | 0.331 | 0.266 | 0.524 [0.519, 0.530] | 0.543 [0.537, 0.550] |
| all labelled pairs | switch | goals_change | 83,269 | 0.012 | 0.017 | 0.498 [0.496, 0.499] | 0.497 [0.495, 0.499] |
| adjacent steps | switch | cos_full | 72,128 | 0.138 | 0.104 | 0.570 [0.560, 0.579] | 0.638 [0.627, 0.649] |
| adjacent steps | switch | cos_target | 72,128 | 0.531 | 0.374 | 0.587 [0.576, 0.598] | 0.603 [0.590, 0.614] |
| adjacent steps | switch | jaccard | 72,128 | 0.187 | 0.150 | 0.561 [0.552, 0.570] | 0.636 [0.624, 0.648] |
| adjacent steps | switch | new_ns_tactic | 72,128 | 0.307 | 0.258 | 0.525 [0.518, 0.531] | 0.511 [0.503, 0.519] |
| adjacent steps | switch | new_ns_state | 72,128 | 0.269 | 0.253 | 0.507 [0.500, 0.513] | 0.535 [0.527, 0.543] |
| adjacent steps | switch | goals_change | 72,128 | 0.012 | 0.017 | 0.497 [0.496, 0.499] | 0.496 [0.493, 0.499] |
| adjacent steps | classifier_switch | cos_full | 72,128 | 0.258 | 0.098 | 0.755 [0.746, 0.763] | 0.766 [0.754, 0.778] |
| adjacent steps | classifier_switch | cos_target | 72,128 | 0.553 | 0.377 | 0.612 [0.600, 0.622] | 0.606 [0.593, 0.621] |
| adjacent steps | classifier_switch | jaccard | 72,128 | 0.314 | 0.144 | 0.746 [0.736, 0.755] | 0.758 [0.745, 0.769] |
| adjacent steps | classifier_switch | new_ns_tactic | 72,128 | 0.309 | 0.259 | 0.525 [0.517, 0.533] | 0.524 [0.515, 0.534] |
| adjacent steps | classifier_switch | new_ns_state | 72,128 | 0.391 | 0.246 | 0.555 [0.547, 0.563] | 0.575 [0.565, 0.584] |
| adjacent steps | classifier_switch | goals_change | 72,128 | 0.018 | 0.016 | 0.501 [0.498, 0.503] | 0.501 [0.498, 0.505] |

Judge switch probability by decile of full-state cosine distance (adjacent steps): [0.05, 0.058, 0.067, 0.079, 0.072, 0.081, 0.089, 0.09, 0.097, 0.112]

Text overlap: mean cosine similarity of consecutive judged states 0.893 vs random pairs in the same proof 0.769 vs random pairs from different proofs of the same file 0.336.

## 5. Order vs content

Pairs of consensus-labelled steps of one proof, up to 10 labelled positions apart (515,906 pairs). Agreement of adjacent pairs minus far pairs (lag >= 3), raw and with far pairs reweighted to the adjacent pairs' content distance (10 quantiles of full-state cosine distance x 5 of target cosine distance). A purely content-driven labeller keeps only the excess the cells fail to capture; the context-free classifiers measure that residual.

| cells | labeller | agree adj. | agree far | raw excess | matched excess [95% CI] | share left | ratio | ratio without the excess | content-matched ratio [95% CI] |
|---|---|---|---|---|---|---|---|---|---|
| coarse | judge | 0.891 | 0.820 | +0.071 | +0.032 [+0.027, +0.038] | 0.46 | 0.710 | 0.921 [0.884, 0.959] | 0.771 [0.741, 0.803] |
| coarse | clf_judge_full | 0.936 | 0.894 | +0.042 | -0.002 [-0.006, +0.001] | -0.05 | 0.690 | 0.667 [0.628, 0.702] | 1.035 [0.983, 1.098] |
| coarse | clf_judge_target | 0.756 | 0.575 | +0.182 | +0.028 [+0.022, +0.033] | 0.15 | 0.672 | 0.749 [0.733, 0.763] | 0.898 [0.880, 0.917] |
| coarse | clf_file_full | 0.939 | 0.896 | +0.043 | -0.001 [-0.004, +0.003] | -0.02 | 0.669 | 0.662 [0.630, 0.698] | 1.011 [0.960, 1.062] |
| coarse | clf_file_perm | 0.812 | 0.679 | +0.133 | +0.006 [+0.001, +0.011] | 0.05 | 0.678 | 0.700 [0.682, 0.719] | 0.969 [0.943, 0.995] |
| coarse | tactic_true | 0.190 | 0.167 | +0.023 | -0.008 [-0.014, -0.002] | -0.36 | 0.982 | 0.972 [0.965, 0.979] | 1.010 [1.003, 1.018] |
| coarse | tactic_pred | 0.792 | 0.654 | +0.138 | +0.025 [+0.020, +0.032] | 0.18 | 0.694 | 0.778 [0.760, 0.799] | 0.892 [0.868, 0.913] |
| fine | judge | 0.891 | 0.820 | +0.071 | +0.030 [+0.025, +0.036] | 0.43 | 0.710 | 0.907 [0.871, 0.945] | 0.783 [0.751, 0.815] |
| fine | clf_judge_full | 0.936 | 0.894 | +0.042 | -0.003 [-0.007, -0.000] | -0.08 | 0.690 | 0.653 [0.618, 0.686] | 1.056 [1.005, 1.116] |
| fine | clf_judge_target | 0.756 | 0.575 | +0.182 | +0.021 [+0.015, +0.026] | 0.11 | 0.672 | 0.729 [0.714, 0.745] | 0.921 [0.902, 0.941] |
| fine | clf_file_full | 0.939 | 0.896 | +0.043 | -0.002 [-0.005, +0.001] | -0.04 | 0.669 | 0.649 [0.618, 0.680] | 1.031 [0.985, 1.084] |
| fine | clf_file_perm | 0.812 | 0.679 | +0.133 | +0.002 [-0.003, +0.007] | 0.01 | 0.678 | 0.685 [0.668, 0.703] | 0.990 [0.965, 1.015] |
| fine | tactic_true | 0.190 | 0.167 | +0.023 | -0.015 [-0.021, -0.008] | -0.65 | 0.982 | 0.964 [0.956, 0.972] | 1.019 [1.010, 1.027] |
| fine | tactic_pred | 0.792 | 0.654 | +0.138 | +0.019 [+0.014, +0.026] | 0.14 | 0.694 | 0.758 [0.741, 0.779] | 0.915 [0.890, 0.937] |

Agreement by lag (judge, classifier, mean distance): 1: 0.891/0.936/0.116; 2: 0.855/0.915/0.174; 3: 0.842/0.904/0.209; 4: 0.832/0.898/0.231; 5: 0.825/0.894/0.246; 6: 0.819/0.892/0.256; 7: 0.810/0.889/0.264; 8: 0.803/0.888/0.268; 9: 0.797/0.885/0.272; 10: 0.793/0.882/0.276

## 4. Smoothing

Neighbourhood-majority smoothing of the classifier's matched sequences needed to reach the judges' ratio 0.710: {"3": {"s": 0.0, "note": "already at or below the target without smoothing"}, "5": {"s": 0.0, "note": "already at or below the target without smoothing"}, "7": {"s": 0.0, "note": "already at or below the target without smoothing"}}. The classifier starts at 0.690, already as coherent as the judges, so no smoothing is needed; given the negative controls this says that goal-text overlap alone reaches the judges' ratio, not that the judges do not smooth.

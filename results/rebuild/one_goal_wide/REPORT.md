# Whole-proof vs one-goal labels on every Mathlib proof

Free, no API call. Command: `python -m markov_lean.one_goal_wide_compare --out results/rebuild/one_goal_wide`. Run time 87 s; 1000 paired bootstrap resamples of proofs. Terms as in `src/markov_lean/context_structure.py`.

| reference | other | proof set | proofs | steps | switches (ref / other) | potential Pearson | potential Spearman | areas / pairs | arrival rank | effective destinations (ref / other, diff) | share of asymmetry explained (ref / other) | lag-1 mixing excess (ref / other) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Haiku, whole proof | Haiku, goal only | all | 8,184 | 119,334 | 23,060 / 18,809 | 0.76 [0.20, 1.00] | 0.51 [0.20, 0.74] | 21 / 90 | 0.88 [0.85, 0.92] | 10.91 / 8.19, -2.72 [-3.01, -2.42] | 0.51 / 0.30 | 0.083 / 0.019, diff -0.064 [-0.067, -0.060] |
| consensus (whole proof) | Haiku, goal only | all | 7,571 | 86,310 | 8,715 / 10,449 | 0.62 [0.34, 0.85] | 0.59 [0.27, 0.85] | 21 / 54 | 0.81 [0.77, 0.86] | 8.26 / 7.77, -0.50 [-0.85, -0.15] | 0.74 / 0.35 | 0.050 / 0.014, diff -0.036 [-0.039, -0.033] |
| Haiku, whole proof | Sonnet, whole proof | all | 8,184 | 119,334 | 23,060 / 20,275 | 0.71 [0.57, 0.82] | 0.69 [0.55, 0.79] | 22 / 107 | 0.94 [0.91, 0.96] | 10.91 / 9.93, -0.98 [-1.20, -0.73] | 0.51 / 0.58 | 0.083 / 0.070, diff -0.013 [-0.016, -0.009] |
| Haiku, whole proof | Haiku, goal only | first run | 2,065 | 30,030 | 5,636 / 3,982 | 0.24 [-0.18, 0.64] | 0.22 [-0.22, 0.65] | 14 / 30 | 0.71 [0.63, 0.79] | 7.45 / 6.12, -1.33 [-1.73, -0.91] | 0.57 / 0.69 | 0.077 / 0.019, diff -0.058 [-0.065, -0.050] |
| Haiku, whole proof | Haiku, goal only | new proofs | 6,119 | 89,304 | 17,424 / 14,827 | 0.68 [0.15, 0.96] | 0.56 [0.23, 0.82] | 22 / 83 | 0.79 [0.74, 0.84] | 11.22 / 8.17, -3.05 [-3.40, -2.71] | 0.51 / 0.20 | 0.080 / 0.018, diff -0.061 [-0.065, -0.057] |

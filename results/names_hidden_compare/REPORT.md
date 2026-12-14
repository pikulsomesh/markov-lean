# Names hidden, one goal per call, against batched labels (Step 5 preview)

**PARTIAL: labels saved so far (15,966 names-hidden and 15,208 batched step labels; 15966 of 16,969 requests answered so far).  Not a final result; rerun with --final once the run is complete.**

15,205 steps labelled in both conditions, 980 proofs with two or more such steps (1000 proofs sampled).  95% proof bootstrap intervals.

## Headline (same draws as calibration.py one-goal)

| | all three cell measures | cosine cells |
|---|---|---|
| rho_wp batched | 0.865 [0.805, 0.928] | 0.745 [0.688, 0.804] |
| rho_wp names hidden | 1.019 [0.964, 1.076] | 0.914 [0.866, 0.965] |
| batched / names hidden | 0.849 [0.790, 0.912] | 0.814 [0.749, 0.883] |

Step agreement 0.866 [0.853, 0.879], kappa 0.831 [0.816, 0.847] (15,205 steps).

## By mathlib folder

| group | proofs | steps | rho_wp batched | rho_wp names hidden | batched / names hidden | agreement | kappa |
|---|---|---|---|---|---|---|---|
| MeasureTheory | 333 | 5,489 | 0.871 [0.792, 0.953] | 1.066 [0.984, 1.156] | 0.817 [0.744, 0.892] | 0.889 [0.869, 0.907] | 0.582 [0.517, 0.646] |
| NumberTheory | 170 | 2,645 | 0.746 [0.619, 0.887] | 0.896 [0.778, 1.050] | 0.832 [0.681, 1.014] | 0.843 [0.812, 0.872] | 0.583 [0.492, 0.652] |
| RingTheory | 146 | 2,310 | 1.150 [0.683, 1.848] | 1.028 [0.812, 1.236] | 1.119 [0.683, 1.717] | 0.896 [0.859, 0.929] | 0.539 [0.382, 0.669] |
| Data | 90 | 1,215 | 0.876 [0.623, 1.163] | 1.115 [0.941, 1.343] | 0.786 [0.519, 1.093] | 0.872 [0.829, 0.912] | 0.719 [0.625, 0.798] |
| Algebra | 64 | 895 | 1.189 [0.625, 2.000] | 0.868 [0.654, 1.124] | 1.370 [0.772, 2.444] | 0.880 [0.828, 0.925] | 0.822 [0.728, 0.885] |
| Analysis | 54 | 863 | 0.970 [0.805, 1.172] | 1.112 [0.966, 1.298] | 0.872 [0.708, 1.064] | 0.764 [0.713, 0.814] | 0.676 [0.604, 0.738] |
| CategoryTheory | 36 | 462 | 0.652 [0.652, 0.652] | 0.000 [0.000, 0.000] | n/a [n/a] | 0.972 [0.921, 1.000] | 0.183 [0.172, 0.199] |
| other | 87 | 1,326 | 0.845 [0.664, 1.153] | 0.978 [0.831, 1.142] | 0.864 [0.666, 1.166] | 0.781 [0.725, 0.836] | 0.762 [0.701, 0.818] |

## By home area (claude consensus, msc 2020)

| group | proofs | steps | rho_wp batched | rho_wp names hidden | batched / names hidden | agreement | kappa |
|---|---|---|---|---|---|---|---|
| 28 | 318 | 5,262 | 0.896 [0.807, 0.997] | 1.118 [1.021, 1.225] | 0.802 [0.720, 0.883] | 0.910 [0.893, 0.925] | 0.514 [0.451, 0.574] |
| 11 | 224 | 3,421 | 0.815 [0.676, 0.992] | 0.944 [0.825, 1.079] | 0.864 [0.696, 1.072] | 0.868 [0.842, 0.895] | 0.391 [0.314, 0.467] |
| 13 | 174 | 2,602 | 0.873 [0.688, 1.085] | 0.934 [0.717, 1.242] | 0.934 [0.709, 1.208] | 0.940 [0.916, 0.960] | 0.503 [0.275, 0.672] |
| 26 | 54 | 969 | 0.794 [0.653, 0.923] | 0.991 [0.887, 1.109] | 0.801 [0.682, 0.915] | 0.720 [0.670, 0.773] | 0.589 [0.498, 0.669] |
| 18 | 62 | 790 | 1.004 [0.684, 1.667] | 0.990 [0.535, 1.655] | 1.014 [0.527, 2.276] | 0.923 [0.870, 0.965] | 0.336 [0.113, 0.512] |
| other | 120 | 1,803 | 0.884 [0.755, 1.035] | 0.986 [0.868, 1.107] | 0.896 [0.765, 1.053] | 0.704 [0.659, 0.746] | 0.685 [0.635, 0.728] |
| none | 28 | 358 | 1.000 [1.000, 1.000] | 1.266 [0.780, 2.080] | 0.790 [0.477, 1.223] | 0.757 [0.634, 0.860] | 0.699 [0.535, 0.821] |

## By position of the earlier step (thirds of the proof)

| group | proofs | steps | rho_wp batched | rho_wp names hidden | batched / names hidden | agreement | kappa |
|---|---|---|---|---|---|---|---|
| first third | 980 | 5,106 | 0.863 [0.724, 1.023] | 0.916 [0.814, 1.039] | 0.943 [0.796, 1.106] | 0.897 [0.883, 0.911] | 0.867 [0.850, 0.884] |
| middle third | 980 | 4,718 | 0.820 [0.729, 0.917] | 1.043 [0.956, 1.139] | 0.786 [0.690, 0.888] | 0.859 [0.843, 0.876] | 0.823 [0.804, 0.843] |
| last third | 980 | 5,381 | 0.941 [0.838, 1.048] | 1.028 [0.911, 1.143] | 0.916 [0.790, 1.052] | 0.843 [0.825, 0.858] | 0.806 [0.786, 0.824] |

Agreement at the ends of the proof:

- first step: 0.909 [0.890, 0.927] (980 steps)
- last step: 0.823 [0.799, 0.847] (978 steps)
- inner steps: 0.866 [0.853, 0.879] (13,247 steps)

## Switch overlap at adjacent labelled steps

14,225 adjacent pairs.

| quantity | share | n |
|---|---|---|
| switch rate, batched | 0.063 [0.055, 0.072] | 14,225 |
| switch rate, names hidden | 0.146 [0.134, 0.158] | 14,225 |
| names hidden also switches, given a batched switch | 0.609 [0.564, 0.651] | 898 |
| batched also switches, given a names-hidden switch | 0.264 [0.230, 0.297] | 2,072 |
| same two codes, given a batched switch | 0.389 [0.347, 0.430] | 898 |
| same two codes, given a names-hidden switch | 0.168 [0.145, 0.192] | 2,072 |
| both switch, given either switches | 0.226 [0.198, 0.254] | 2,423 |

Proof level (980 proofs with two or more common steps):

| quantity | share | n |
|---|---|---|
| proof changes area, batched | 0.284 [0.255, 0.310] | 980 |
| proof changes area, names hidden | 0.498 [0.466, 0.529] | 980 |
| names hidden changes area, given batched does | 0.903 [0.865, 0.936] | 278 |
| batched changes area, given names hidden does | 0.514 [0.470, 0.558] | 488 |
| same set of areas visited | 0.584 [0.553, 0.614] | 980 |
| same set of areas, given batched changes area | 0.396 [0.341, 0.454] | 278 |

## Agreement with the expert's step labels

Items labelled in both conditions of this run (all): 37.

| labelling | items | agreement |
|---|---|---|
| batched | 37 | 0.919 [0.784, 1.000] |
| names hidden | 37 | 0.892 [0.800, 0.973] |
| Claude consensus | 37 | 0.865 [0.763, 0.947] |
| batched minus names hidden | | 0.027 [-0.056, 0.111] |

Items labelled in both conditions of this run (sure): 33.

| labelling | items | agreement |
|---|---|---|
| batched | 33 | 0.970 [0.903, 1.000] |
| names hidden | 33 | 0.970 [0.906, 1.000] |
| Claude consensus | 33 | 0.939 [0.853, 1.000] |
| batched minus names hidden | | 0.000 [-0.097, 0.088] |

Other labellings of the expert items (their own items, not paired with the above):

| labelling | items (all) | agreement (all) | items (sure) | agreement (sure) |
|---|---|---|---|---|
| one goal names shown | 301 | 0.831 [0.779, 0.878] | 254 | 0.870 [0.819, 0.916] |
| batched whole proof | 142 | 0.873 [0.796, 0.944] | 134 | 0.888 [0.809, 0.956] |

## Names shown against names hidden (one goal per call both)

4,840 steps of 306 proofs labelled by batched, names hidden and names shown.

| pair | agreement | kappa |
|---|---|---|
| batched vs one_goal_bare | 0.849 [0.825, 0.873] | 0.781 [0.748, 0.812] |
| batched vs one_goal_shown | 0.879 [0.857, 0.900] | 0.823 [0.791, 0.851] |
| one_goal_bare vs one_goal_shown | 0.885 [0.865, 0.904] | 0.833 [0.806, 0.858] |

| labelling | adjacent switch rate |
|---|---|
| batched | 0.088 [0.069, 0.108] |
| one_goal_bare | 0.167 [0.145, 0.190] |
| one_goal_shown | 0.162 [0.139, 0.187] |

Files: summary.json, splits.csv, switches.csv, expert.csv, numbers.tex.

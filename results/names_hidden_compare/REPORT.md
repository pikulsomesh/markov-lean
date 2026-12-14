# Names hidden, one goal per call, against batched labels (Step 5 preview)

15,258 steps labelled in both conditions, 982 proofs with two or more such steps (1000 proofs sampled).  95% proof bootstrap intervals.

## Headline (same draws as calibration.py one-goal)

| | all three cell measures | cosine cells |
|---|---|---|
| rho_wp batched | 0.867 [0.809, 0.928] | 0.745 [0.688, 0.806] |
| rho_wp names hidden | 1.017 [0.964, 1.069] | 0.910 [0.865, 0.958] |
| batched / names hidden | 0.853 [0.793, 0.915] | 0.819 [0.753, 0.887] |

Step agreement 0.866 [0.852, 0.879], kappa 0.831 [0.815, 0.846] (15,258 steps).

## By mathlib folder

| group | proofs | steps | rho_wp batched | rho_wp names hidden | batched / names hidden | agreement | kappa |
|---|---|---|---|---|---|---|---|
| MeasureTheory | 334 | 5,509 | 0.873 [0.798, 0.954] | 1.069 [0.988, 1.159] | 0.817 [0.743, 0.893] | 0.888 [0.869, 0.906] | 0.582 [0.512, 0.640] |
| NumberTheory | 170 | 2,645 | 0.741 [0.612, 0.873] | 0.894 [0.771, 1.036] | 0.829 [0.671, 1.017] | 0.843 [0.810, 0.872] | 0.583 [0.495, 0.653] |
| RingTheory | 146 | 2,310 | 1.150 [0.680, 1.816] | 1.033 [0.830, 1.237] | 1.113 [0.676, 1.713] | 0.896 [0.858, 0.930] | 0.539 [0.378, 0.672] |
| Data | 90 | 1,215 | 0.860 [0.626, 1.162] | 1.094 [0.919, 1.310] | 0.786 [0.537, 1.109] | 0.872 [0.830, 0.910] | 0.719 [0.624, 0.794] |
| Analysis | 55 | 895 | 0.981 [0.825, 1.180] | 1.089 [0.949, 1.261] | 0.901 [0.743, 1.086] | 0.768 [0.715, 0.817] | 0.683 [0.608, 0.746] |
| Algebra | 64 | 895 | 1.189 [0.625, 2.000] | 0.873 [0.659, 1.141] | 1.362 [0.771, 2.326] | 0.880 [0.826, 0.927] | 0.822 [0.729, 0.888] |
| CategoryTheory | 36 | 462 | 0.714 [0.714, 0.714] | 0.000 [0.000, 0.000] | n/a [n/a] | 0.972 [0.926, 1.000] | 0.183 [0.172, 0.199] |
| other | 87 | 1,327 | 0.846 [0.668, 1.153] | 0.975 [0.841, 1.153] | 0.867 [0.674, 1.172] | 0.781 [0.724, 0.837] | 0.763 [0.700, 0.819] |

## By home area (claude consensus, msc 2020)

| group | proofs | steps | rho_wp batched | rho_wp names hidden | batched / names hidden | agreement | kappa |
|---|---|---|---|---|---|---|---|
| 28 | 320 | 5,314 | 0.904 [0.815, 1.010] | 1.114 [1.022, 1.220] | 0.812 [0.732, 0.897] | 0.908 [0.892, 0.924] | 0.525 [0.461, 0.585] |
| 11 | 224 | 3,421 | 0.811 [0.670, 0.969] | 0.945 [0.828, 1.080] | 0.858 [0.695, 1.063] | 0.868 [0.839, 0.894] | 0.391 [0.309, 0.462] |
| 13 | 174 | 2,602 | 0.865 [0.686, 1.065] | 0.939 [0.722, 1.238] | 0.921 [0.690, 1.206] | 0.940 [0.917, 0.960] | 0.503 [0.289, 0.672] |
| 26 | 54 | 970 | 0.792 [0.639, 0.921] | 0.986 [0.884, 1.085] | 0.803 [0.678, 0.919] | 0.721 [0.670, 0.774] | 0.589 [0.499, 0.666] |
| 18 | 62 | 790 | 1.004 [0.725, 1.667] | 0.974 [0.548, 1.572] | 1.031 [0.559, 2.147] | 0.923 [0.870, 0.966] | 0.336 [0.131, 0.516] |
| other | 120 | 1,803 | 0.880 [0.755, 1.042] | 0.983 [0.874, 1.105] | 0.896 [0.754, 1.054] | 0.704 [0.653, 0.748] | 0.685 [0.629, 0.730] |
| none | 28 | 358 | 1.000 [1.000, 1.000] | 1.208 [0.737, 1.968] | 0.828 [0.503, 1.272] | 0.757 [0.637, 0.866] | 0.699 [0.535, 0.826] |

## By position of the earlier step (thirds of the proof)

| group | proofs | steps | rho_wp batched | rho_wp names hidden | batched / names hidden | agreement | kappa |
|---|---|---|---|---|---|---|---|
| first third | 982 | 5,124 | 0.875 [0.740, 1.023] | 0.921 [0.816, 1.039] | 0.951 [0.806, 1.115] | 0.897 [0.882, 0.910] | 0.866 [0.849, 0.883] |
| middle third | 982 | 4,734 | 0.832 [0.738, 0.925] | 1.044 [0.957, 1.137] | 0.797 [0.705, 0.894] | 0.858 [0.841, 0.874] | 0.822 [0.802, 0.841] |
| last third | 982 | 5,400 | 0.942 [0.842, 1.049] | 1.024 [0.910, 1.137] | 0.919 [0.800, 1.058] | 0.843 [0.825, 0.859] | 0.806 [0.785, 0.825] |

Agreement at the ends of the proof:

- first step: 0.908 [0.889, 0.925] (982 steps)
- last step: 0.822 [0.798, 0.846] (980 steps)
- inner steps: 0.866 [0.852, 0.879] (13,296 steps)

## Switch overlap at adjacent labelled steps

14,276 adjacent pairs.

| quantity | share | n |
|---|---|---|
| switch rate, batched | 0.064 [0.056, 0.072] | 14,276 |
| switch rate, names hidden | 0.147 [0.135, 0.159] | 14,276 |
| names hidden also switches, given a batched switch | 0.613 [0.566, 0.658] | 913 |
| batched also switches, given a names-hidden switch | 0.268 [0.234, 0.299] | 2,093 |
| same two codes, given a batched switch | 0.390 [0.347, 0.432] | 913 |
| same two codes, given a names-hidden switch | 0.170 [0.146, 0.193] | 2,093 |
| both switch, given either switches | 0.229 [0.201, 0.256] | 2,446 |

Proof level (982 proofs with two or more common steps):

| quantity | share | n |
|---|---|---|
| proof changes area, batched | 0.285 [0.258, 0.314] | 982 |
| proof changes area, names hidden | 0.499 [0.467, 0.530] | 982 |
| names hidden changes area, given batched does | 0.904 [0.866, 0.937] | 280 |
| batched changes area, given names hidden does | 0.516 [0.471, 0.560] | 490 |
| same set of areas visited | 0.582 [0.550, 0.613] | 982 |
| same set of areas, given batched changes area | 0.393 [0.336, 0.449] | 280 |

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

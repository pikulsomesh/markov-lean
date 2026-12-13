# Names hidden, one goal per call, against batched labels (Step 5 preview)

**PARTIAL: labels saved so far (11,695 names-hidden and 10,790 batched step labels; 11694 of 16,969 requests answered so far).  Not a final result; rerun with --final once the run is complete.**

10,740 steps labelled in both conditions, 686 proofs with two or more such steps (1000 proofs sampled).  95% proof bootstrap intervals.

## Headline (same draws as calibration.py one-goal)

| | all three cell measures | cosine cells |
|---|---|---|
| rho_wp batched | 0.848 [0.779, 0.911] | 0.748 [0.681, 0.818] |
| rho_wp names hidden | 1.033 [0.970, 1.096] | 0.909 [0.855, 0.966] |
| batched / names hidden | 0.821 [0.751, 0.894] | 0.822 [0.743, 0.901] |

Step agreement 0.869 [0.854, 0.884], kappa 0.826 [0.807, 0.845] (10,740 steps).

## By mathlib folder

| group | proofs | steps | rho_wp batched | rho_wp names hidden | batched / names hidden | agreement | kappa |
|---|---|---|---|---|---|---|---|
| MeasureTheory | 274 | 4,636 | 0.861 [0.780, 0.942] | 1.077 [0.993, 1.170] | 0.800 [0.718, 0.885] | 0.892 [0.874, 0.913] | 0.592 [0.515, 0.659] |
| NumberTheory | 127 | 1,890 | 0.770 [0.612, 0.938] | 0.868 [0.747, 1.010] | 0.887 [0.685, 1.145] | 0.839 [0.801, 0.873] | 0.520 [0.419, 0.608] |
| RingTheory | 87 | 1,360 | 1.030 [0.639, 1.861] | 1.097 [0.807, 1.387] | 0.939 [0.559, 1.562] | 0.898 [0.848, 0.943] | 0.563 [0.359, 0.726] |
| Data | 60 | 816 | 0.830 [0.561, 1.282] | 1.133 [0.957, 1.369] | 0.732 [0.472, 1.119] | 0.866 [0.809, 0.917] | 0.647 [0.526, 0.749] |
| Algebra | 41 | 617 | 1.077 [1.000, 1.168] | 0.844 [0.631, 1.083] | 1.277 [0.946, 1.700] | 0.903 [0.855, 0.943] | 0.839 [0.733, 0.900] |
| Analysis | 38 | 555 | 0.860 [0.639, 1.138] | 1.192 [0.981, 1.518] | 0.721 [0.532, 0.947] | 0.775 [0.698, 0.838] | 0.697 [0.598, 0.769] |
| other | 59 | 866 | 0.859 [0.518, 1.336] | 0.969 [0.758, 1.206] | 0.887 [0.548, 1.342] | 0.799 [0.718, 0.873] | 0.780 [0.692, 0.857] |

## By home area (claude consensus, msc 2020)

| group | proofs | steps | rho_wp batched | rho_wp names hidden | batched / names hidden | agreement | kappa |
|---|---|---|---|---|---|---|---|
| 28 | 257 | 4,386 | 0.836 [0.748, 0.933] | 1.128 [1.030, 1.236] | 0.741 [0.656, 0.829] | 0.914 [0.897, 0.931] | 0.515 [0.437, 0.585] |
| 11 | 168 | 2,538 | 0.814 [0.631, 1.029] | 0.914 [0.798, 1.046] | 0.891 [0.673, 1.163] | 0.861 [0.826, 0.895] | 0.395 [0.303, 0.484] |
| 13 | 108 | 1,536 | 0.800 [0.500, 1.000] | 0.920 [0.656, 1.429] | 0.869 [0.538, 1.399] | 0.949 [0.921, 0.974] | 0.540 [0.162, 0.772] |
| 26 | 38 | 622 | 0.835 [0.689, 0.970] | 1.043 [0.922, 1.219] | 0.801 [0.663, 0.927] | 0.752 [0.678, 0.821] | 0.645 [0.524, 0.741] |
| other | 115 | 1,658 | 0.902 [0.745, 1.054] | 1.001 [0.864, 1.142] | 0.901 [0.747, 1.061] | 0.729 [0.679, 0.775] | 0.708 [0.653, 0.755] |

## By position of the earlier step (thirds of the proof)

| group | proofs | steps | rho_wp batched | rho_wp names hidden | batched / names hidden | agreement | kappa |
|---|---|---|---|---|---|---|---|
| first third | 686 | 3,619 | 0.822 [0.671, 0.974] | 0.912 [0.789, 1.033] | 0.902 [0.734, 1.092] | 0.901 [0.885, 0.918] | 0.865 [0.843, 0.886] |
| middle third | 686 | 3,330 | 0.816 [0.712, 0.917] | 1.017 [0.915, 1.119] | 0.802 [0.698, 0.910] | 0.863 [0.843, 0.881] | 0.819 [0.794, 0.842] |
| last third | 685 | 3,791 | 0.924 [0.819, 1.054] | 0.985 [0.848, 1.131] | 0.938 [0.790, 1.124] | 0.842 [0.823, 0.861] | 0.797 [0.773, 0.821] |

Agreement at the ends of the proof:

- first step: 0.918 [0.897, 0.937] (686 steps)
- last step: 0.814 [0.786, 0.842] (682 steps)
- inner steps: 0.869 [0.853, 0.885] (9,372 steps)

## Switch overlap at adjacent labelled steps

10,054 adjacent pairs.

| quantity | share | n |
|---|---|---|
| switch rate, batched | 0.062 [0.053, 0.072] | 10,054 |
| switch rate, names hidden | 0.144 [0.129, 0.158] | 10,054 |
| names hidden also switches, given a batched switch | 0.618 [0.569, 0.664] | 625 |
| batched also switches, given a names-hidden switch | 0.267 [0.229, 0.309] | 1,446 |
| same two codes, given a batched switch | 0.405 [0.357, 0.455] | 625 |
| same two codes, given a names-hidden switch | 0.175 [0.147, 0.206] | 1,446 |
| both switch, given either switches | 0.229 [0.198, 0.262] | 1,685 |

Proof level (686 proofs with two or more common steps):

| quantity | share | n |
|---|---|---|
| proof changes area, batched | 0.299 [0.265, 0.334] | 686 |
| proof changes area, names hidden | 0.513 [0.477, 0.550] | 686 |
| names hidden changes area, given batched does | 0.907 [0.866, 0.944] | 205 |
| batched changes area, given names hidden does | 0.528 [0.477, 0.582] | 352 |
| same set of areas visited | 0.582 [0.544, 0.617] | 686 |
| same set of areas, given batched changes area | 0.420 [0.351, 0.488] | 205 |

## Agreement with the expert's step labels

Items labelled in both conditions of this run (all): 27.

| labelling | items | agreement |
|---|---|---|
| batched | 27 | 0.889 [0.704, 1.000] |
| names hidden | 27 | 0.852 [0.731, 0.962] |
| Claude consensus | 27 | 0.852 [0.731, 0.962] |
| batched minus names hidden | | 0.037 [-0.077, 0.148] |

Items labelled in both conditions of this run (sure): 23.

| labelling | items | agreement |
|---|---|---|
| batched | 23 | 0.957 [0.857, 1.000] |
| names hidden | 23 | 0.957 [0.870, 1.000] |
| Claude consensus | 23 | 0.957 [0.870, 1.000] |
| batched minus names hidden | | 0.000 [-0.143, 0.125] |

Other labellings of the expert items (their own items, not paired with the above):

| labelling | items (all) | agreement (all) | items (sure) | agreement (sure) |
|---|---|---|---|---|
| one goal names shown | 301 | 0.831 [0.779, 0.878] | 254 | 0.870 [0.819, 0.916] |
| batched whole proof | 142 | 0.873 [0.796, 0.944] | 134 | 0.888 [0.809, 0.956] |

## Names shown against names hidden (one goal per call both)

4,627 steps of 294 proofs labelled by batched, names hidden and names shown.

| pair | agreement | kappa |
|---|---|---|
| batched vs one_goal_bare | 0.857 [0.833, 0.879] | 0.788 [0.754, 0.820] |
| batched vs one_goal_shown | 0.885 [0.863, 0.904] | 0.828 [0.796, 0.856] |
| one_goal_bare vs one_goal_shown | 0.889 [0.870, 0.907] | 0.837 [0.811, 0.861] |

| labelling | adjacent switch rate |
|---|---|
| batched | 0.076 [0.059, 0.094] |
| one_goal_bare | 0.158 [0.137, 0.180] |
| one_goal_shown | 0.152 [0.130, 0.176] |

Files: summary.json, splits.csv, switches.csv, expert.csv, numbers.tex.

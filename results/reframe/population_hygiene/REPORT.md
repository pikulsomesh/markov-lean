# Population checks on existing labels

Command: `PYTHONPATH=src python -m markov_lean.population_hygiene --out results/reframe/population_hygiene --n-boot 1000 --seed 0`. No API call. 1000 bootstrap resamples over proofs, seed 0; 168 s.

## 1. The one-goal sample without the expert's two-step proofs

2114 proofs in the Haiku one-goal run, 2000 in the contexts run; the 114 others hold at most 2 one-goal labels each. All three label sets are read on the steps that have one-goal labels.

| population | A whole (%) | B one goal (%) | C no statement (%) | A minus B (points) | A minus C (points) |
|---|---|---|---|---|---|
| 2114 proofs | 58.3 [56.2, 60.5] | 43.3 [41.3, 45.5] | 39.6 [37.7, 41.7] | 15.0 [12.6, 17.4] | 18.7 [16.2, 21.0] |
| 2000 proofs | 59.8 [57.7, 62.0] | 44.2 [42.0, 46.4] | 40.7 [38.5, 42.9] | 15.5 [13.2, 17.9] | 19.1 [16.6, 21.6] |

## 2. Stratification of the 2,000 proofs and a reweighted estimate

Rebuilt order matches the run's proofs: True. 8423 pilot proofs with two or more shown steps in 41 proof-label groups; 2000 sampled from 41 groups. Weights N_h / n_h from 1.59 to 362.00 (coefficient of variation 4.96; effective sample size 78).

| Haiku context | prevalence (%) | reweighted (%) | rho_wp | reweighted rho_wp |
|---|---|---|---|---|
| A | 59.8 [57.7, 62.0] | 63.8 [52.8, 73.0] | 0.853 [0.825, 0.882] | 0.749 [0.660, 0.880] |
| B | 44.2 [42.0, 46.4] | 53.5 [42.0, 63.3] | 0.992 [0.951, 1.030] | 1.072 [0.889, 1.399] |
| C | 40.7 [38.5, 42.9] | 42.2 [31.7, 53.3] | 1.024 [0.981, 1.067] | 1.006 [0.891, 1.185] |
| A / B | | | 0.860 [0.821, 0.904] | 0.699 [0.547, 0.836] |
| A / C | | | 0.833 [0.791, 0.874] | 0.745 [0.682, 0.826] |

| proof-label group | pilot proofs | sampled |
|---|---|---|
| 28 | 889 | 558 |
| 11 | 871 | 499 |
| 13 | 749 | 369 |
| 18 | 648 | 260 |
| 54 | 510 | 147 |
| 05 | 452 | 62 |
| 26 | 403 | 66 |
| 03 | 389 | 6 |
| 68 | 362 | 1 |
| 20 | 362 | 1 |
| 12 | 355 | 1 |
| 46 | 355 | 1 |
| 15 | 266 | 1 |
| 16 | 252 | 1 |
| 60 | 240 | 1 |
| 51 | 194 | 1 |
| 06 | 187 | 1 |
| 30 | 171 | 1 |
| 14 | 147 | 1 |
| 17 | 121 | 1 |
| 52 | 91 | 1 |
| 33 | 87 | 1 |
| 40 | 65 | 1 |
| 42 | 40 | 1 |
| 08 | 32 | 1 |
| 43 | 25 | 1 |
| 53 | 24 | 1 |
| 22 | 23 | 1 |
| 47 | 18 | 1 |
| 44 | 15 | 1 |
| 58 | 15 | 1 |
| 41 | 14 | 1 |
| 37 | 11 | 1 |
| 55 | 10 | 1 |
| 57 | 8 | 1 |
| 34 | 8 | 1 |
| 65 | 4 | 1 |
| 49 | 3 | 1 |
| 39 | 3 | 1 |
| 91 | 2 | 1 |
| 00 | 2 | 1 |

## 3. Without the 170 long proofs (more than 48 tactics)

| population | proofs | prevalence (%) | trace rho_wp | tree edges | tree edges, adjusted | siblings | trace, not edge |
|---|---|---|---|---|---|---|---|
| all | 7781 | 35.9 [34.9, 37.0] | 0.897 [0.874, 0.919] | 0.680 [0.653, 0.709] | 0.745 [0.700, 0.794] | 0.909 [0.873, 0.945] | 0.984 [0.963, 1.006] |
| without_long | 7614 | 35.3 [34.2, 36.4] | 0.896 [0.871, 0.920] | 0.685 [0.653, 0.715] | 0.743 [0.692, 0.793] | 0.907 [0.866, 0.950] | 0.990 [0.968, 1.012] |

Notes:

- Part 3 refits the goal-similarity cells on each population (as tree_edges does on the full one); the classifier labels are the full population's cross-fitted labels.
- Part 2's weights are the inverse of the sampled share of each proof-label group; the order allocates shown steps, not proofs, in proportion, so groups of long proofs carry fewer proofs per step.

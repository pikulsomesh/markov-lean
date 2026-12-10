# Goal-only second pass of expert labels

Steps: 95 labelled of 96 (1 can't tell, 22 unsure), the steps of the sampled pairs in strata A1, F1 (where the judges' consensus switches area), shown with only the tactic and the goal.
Median time per step: 1 s here, against 3 s for the same steps in the first pass; 5 minutes from the first answer to the last.

## Step agreement

| comparison | steps | agreement | kappa |
|---|---:|---:|---:|
| goal-only vs first pass | 93 | 74% | 0.71 |
| goal-only vs judges | 95 | 43% | 0.38 |
| first pass vs judges | 94 | 52% | 0.48 |
| same, sure in both passes | 52 | 98% | 0.98 |
| goal-only vs judges, sure in both passes | 54 | 54% | 0.49 |
| goal-only vs one-goal judge | 95 | 73% | 0.69 |
| first pass vs one-goal judge | 94 | 77% | 0.74 |
| one-goal judge vs judges | 96 | 56% | 0.53 |
| goal-only vs one-goal judge, sure in both passes | 54 | 83% | 0.81 |

## The judges' switches the expert confirms

| stratum | pass | usable pairs | expert switch share | sure pairs | sure switches |
|---|---|---:|---:|---:|---:|
| A1 | first pass | 23 | 26% | 14 | 1 |
| A1 | goal only | 23 | 9% | 19 | 1 |
| A1 | one-goal judge | 24 | 46% | | |
| F1 | first pass | 23 | 39% | 7 | 1 |
| F1 | goal only | 24 | 8% | 15 | 0 |
| F1 | one-goal judge | 24 | 58% | | |

## Calibrated estimates

First pass everywhere, against goal-only labels on the switch pairs (first pass on the rest). 95% intervals resample proofs and the sampled pairs.

| quantity | judges | first pass | goal-only on switch pairs | same, without unsure |
|---|---|---|---|---|
| switch rate per move | 0.109 [0.105, 0.113] | 0.046 [0.014, 0.089] | 0.027 [0.000, 0.069] | 0.006 [-0.003, 0.019] |
| rho_wp, all three measures | 0.897 [0.874, 0.919] | not estimable | not estimable | not estimable |
| rho_wp, cosine cells | 0.826 [0.804, 0.849] | 0.330 [-0.039, 0.960] | not estimable | not estimable |

Share of the judges' adjacent switches the expert confirms: first pass 0.26 [0.09, 0.43], goal-only 0.09 [0.00, 0.22].

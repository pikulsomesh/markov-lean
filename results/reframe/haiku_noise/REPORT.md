# Label noise and Haiku's whole-proof vs one-goal gap

Inputs: `data/repro/pilot_steps.parquet`, `data/repro/pilot_judge_labels.parquet` (Haiku whole-proof labels, haiku/A) and `data/repro/claude_one_goal/labels.parquet` (Haiku one goal per request: haiku/B goal + statement, haiku/C goal only, and their repeat calls -r2).  Pairs of labelled steps of one proof up to 10 labelled positions apart; cells: confound's all-three-measures cells on the run's 2,114 proofs; seed 0.

Method: `noise_lag` Part 1 (see its REPORT.md) on Haiku's own labels.  Independent noise is added to the whole-proof labels: each label replaced with probability q by the label of a random step (all steps; same proof; or the one-goal label of a random step of the same proof).  q is set in closed form so that the expected far-pair (lag 3 to 10) switch rate, adjacent switch rate, or disagreement with the clean labels equals the one-goal labels' value.  rho_wp over 1000 seeded noise replicates (mean, 2.5-97.5% range); 95% percentile intervals from 2000 proof bootstrap resamples.  Share of gap = (rho noised - rho whole) / (rho one goal - rho whole); 'all noise' is the share at q = 1 (rho_wp = 1 in expectation).  The last three rows of each table set the disagreement with the clean labels to the disagreement of the two calls of the same one-goal request (repeat call): noise as large as the call-to-call instability of Haiku's one-goal labels.

## Whole proof vs one goal, goal + statement (haiku/A vs haiku/B; 30,763 steps, 2,114 proofs)

rho_wp whole proof 0.855 [0.826, 0.882]; one goal 0.989 [0.951, 1.028]; gap 0.135 [0.088, 0.180] (13,753 matched adjacent pairs, 48.0% of adjacent pairs).  Whole proof: adjacent switch 20.0%, far switch 31.2%; one goal: adjacent 15.3%, far 18.0%; step disagreement 26.1%.

| target | noise from | q | adjacent / far switch, disagreement after noise | rho_wp mean [2.5-97.5% of replicates] | rho_wp [95% CI] | share of gap [95% CI] | gap left [95% CI] |
|---|---|---|---|---|---|---|---|
| far-pair switch rate = 18.0% | all steps | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.135 [0.088, 0.180] |
| far-pair switch rate = 18.0% | same proof | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.135 [0.088, 0.180] |
| far-pair switch rate = 18.0% | same proof, one-goal labels | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.135 [0.088, 0.180] |
| adjacent switch rate = 15.3% | all steps | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.135 [0.088, 0.180] |
| adjacent switch rate = 15.3% | same proof | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.135 [0.088, 0.180] |
| adjacent switch rate = 15.3% | same proof, one-goal labels | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.135 [0.088, 0.180] |
| disagreement with clean labels = 26.1% | all steps | 0.300 | 54.2% / 59.6%, 26.1% | 0.967 [0.951, 0.982] | 0.967 [0.960, 0.974] | 84% [64, 119] | 0.022 [-0.017, 0.062] |
| disagreement with clean labels = 26.1% | same proof | 0.953 | 27.6% / 29.4%, 26.1% | 1.000 [0.973, 1.030] | 1.000 [0.999, 1.001] | 108% [83, 153] | -0.011 [-0.049, 0.029] |
| disagreement with clean labels = 26.1% | same proof, one-goal labels | 0.854 | 20.1% / 21.1%, 26.1% | 0.994 [0.958, 1.031] | 0.994 [0.988, 1.000] | 103% [79, 149] | -0.005 [-0.044, 0.036] |
| disagreement with clean labels = repeat-call disagreement = 4.5% | all steps | 0.051 | 26.7% / 36.8%, 4.5% | 0.894 [0.879, 0.907] | 0.893 [0.873, 0.914] | 29% [22, 42] | 0.096 [0.051, 0.139] |
| disagreement with clean labels = repeat-call disagreement = 4.5% | same proof | 0.163 | 22.3% / 30.6%, 4.5% | 0.902 [0.882, 0.924] | 0.902 [0.881, 0.923] | 35% [27, 51] | 0.087 [0.044, 0.130] |
| disagreement with clean labels = repeat-call disagreement = 4.5% | same proof, one-goal labels | 0.147 | 22.6% / 31.1%, 4.5% | 0.897 [0.879, 0.915] | 0.897 [0.876, 0.919] | 32% [24, 46] | 0.092 [0.049, 0.135] |

All noise (q = 1): share 108% [83, 152].

### Reverse direction: the repeat call (haiku/B-r2)

Steps with both calls: 30,763 (2,114 proofs).  The two calls of the same request disagree on 4.5% [4.1, 4.8] of steps.  Moment correction rho = (a - d) / (f - d): one-goal rho_wp 0.989 [0.951, 1.028] becomes 0.985 [0.932, 1.040]; gap to the whole-proof labels 0.135 [0.088, 0.180] before, 0.131 [0.071, 0.189] after.

Matched adjacent pairs whose two steps got the same area from both calls: 12,359 (1,877 proofs); whole proof 0.860 [0.829, 0.891], one goal 0.986 [0.939, 1.034], whole over one goal 0.872 [0.823, 0.925].

## Whole proof vs one goal, goal only (haiku/A vs haiku/C; 30,763 steps, 2,114 proofs)

rho_wp whole proof 0.855 [0.826, 0.882]; one goal 1.019 [0.978, 1.064]; gap 0.165 [0.117, 0.215] (13,753 matched adjacent pairs, 48.0% of adjacent pairs).  Whole proof: adjacent switch 20.0%, far switch 31.2%; one goal: adjacent 14.2%, far 17.1%; step disagreement 27.5%.

| target | noise from | q | adjacent / far switch, disagreement after noise | rho_wp mean [2.5-97.5% of replicates] | rho_wp [95% CI] | share of gap [95% CI] | gap left [95% CI] |
|---|---|---|---|---|---|---|---|
| far-pair switch rate = 17.1% | all steps | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.165 [0.117, 0.215] |
| far-pair switch rate = 17.1% | same proof | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.165 [0.117, 0.215] |
| far-pair switch rate = 17.1% | same proof, one-goal labels | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.165 [0.117, 0.215] |
| adjacent switch rate = 14.2% | all steps | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.165 [0.117, 0.215] |
| adjacent switch rate = 14.2% | same proof | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.165 [0.117, 0.215] |
| adjacent switch rate = 14.2% | same proof, one-goal labels | 0.000 | 20.0% / 31.2%, 0.0% | 0.855 [0.855, 0.855] | 0.855 [0.826, 0.882] | 0% [0, 0] | 0.165 [0.117, 0.215] |
| disagreement with clean labels = 27.5% | all steps | 0.316 | 55.7% / 60.9%, 27.5% | 0.970 [0.955, 0.986] | 0.970 [0.964, 0.977] | 70% [55, 93] | 0.049 [0.009, 0.094] |
| disagreement with clean labels = 27.5% | same proof | not reached: q = 1 gives 27.6% / 29.4%, 27.4% | | | | |
| disagreement with clean labels = 27.5% | same proof, one-goal labels | 0.878 | 19.0% / 19.9%, 27.5% | 0.995 [0.961, 1.031] | 0.994 [0.989, 1.000] | 85% [66, 112] | 0.025 [-0.015, 0.069] |
| disagreement with clean labels = repeat-call disagreement = 4.1% | all steps | 0.047 | 26.2% / 36.3%, 4.1% | 0.891 [0.877, 0.905] | 0.891 [0.870, 0.912] | 22% [17, 29] | 0.129 [0.084, 0.175] |
| disagreement with clean labels = repeat-call disagreement = 4.1% | same proof | 0.150 | 22.1% / 30.7%, 4.1% | 0.899 [0.880, 0.918] | 0.899 [0.877, 0.920] | 27% [21, 36] | 0.121 [0.076, 0.168] |
| disagreement with clean labels = repeat-call disagreement = 4.1% | same proof, one-goal labels | 0.131 | 22.5% / 31.3%, 4.1% | 0.893 [0.876, 0.910] | 0.893 [0.871, 0.916] | 24% [18, 31] | 0.126 [0.081, 0.172] |

All noise (q = 1): share 88% [69, 116].

### Reverse direction: the repeat call (haiku/C-r2)

Steps with both calls: 30,763 (2,114 proofs).  The two calls of the same request disagree on 4.1% [3.7, 4.5] of steps.  Moment correction rho = (a - d) / (f - d): one-goal rho_wp 1.019 [0.978, 1.064] becomes 1.027 [0.971, 1.090]; gap to the whole-proof labels 0.165 [0.117, 0.215] before, 0.172 [0.111, 0.238] after.

Matched adjacent pairs whose two steps got the same area from both calls: 12,545 (1,887 proofs); whole proof 0.856 [0.827, 0.888], one goal 1.015 [0.967, 1.068], whole over one goal 0.844 [0.797, 0.892].

Run time 89 s.

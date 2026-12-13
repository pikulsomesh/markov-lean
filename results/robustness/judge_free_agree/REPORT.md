# The headline on the switches a judge-free labeller also sees

Inputs: `data/pilot3/judge_labels.parquet`, `data/pilot3/sample_steps.parquet` (128559 steps, 8423 proofs) and the goal-constants labels `results/goal-constants/pilot_labels.parquet` (`const_main`). Consensus of claude-haiku-5-5 and claude-sonnet-5-5; 7781 proofs with 2+ consensus steps. 2000 proof bootstrap resamples, seed 0 (the headline's). No API call.

Terms. A *move* joins two consecutive consensus steps of one proof; a *switch* is a move between two consensus areas. A switch is *checkable* when the goal-constants labeller (no language model) labels both steps, *confirmed* when it is checkable and the constants labels differ too, *confirmed with the same codes* when the constants labels equal the consensus at both steps, *unconfirmed* when it is checkable and the constants labels are equal, and *uncheckable* otherwise. The *triangulated* label keeps a step's area only where the consensus and the constants label agree.

## 1. Headline numbers

| labels or switches counted | proofs | prevalence: proofs with a switch [95% CI] | switches per move [95% CI] | switch rate / within-proof shuffle [95% CI] | within-proof matched ratio [95% CI] |
|---|---|---|---|---|---|
| consensus, every switch (paper) | 7781 | 35.9% [34.9, 37.0] | 0.115 [0.111, 0.119] | 0.710 [0.699, 0.721] | 0.897 [0.874, 0.919] |
| confirmed switches on consensus moves (any codes) | 7781 | 7.0% [6.5, 7.6] | 0.013 [0.011, 0.014] | – – | 0.879 [0.812, 0.949] |
| confirmed switches on consensus moves (same codes) | 7781 | 2.0% [1.6, 2.3] | 0.003 [0.002, 0.004] | – – | 0.811 [0.676, 0.973] |
| confirmed by the target-only constants labeller (any codes) | 7781 | 10.4% [9.8, 11.1] | 0.017 [0.016, 0.019] | – – | 0.882 [0.830, 0.944] |
| confirmed by the target-only constants labeller (same codes) | 7781 | 3.8% [3.3, 4.2] | 0.005 [0.004, 0.006] | – – | 0.908 [0.793, 1.035] |
| triangulated label (consensus = constants) | 5567 | 5.3% [4.8, 5.9] | 0.019 [0.017, 0.022] | 0.719 [0.684, 0.753] | 1.018 [0.937, 1.107] |
| random-drop reference (same steps per proof kept at random; mean, 95% range) | 5567 | 32.4% [32.2, 32.8] | 0.139 [0.135, 0.141] | 0.840 [0.826, 0.849] | 0.944 [0.916, 0.962] |
| constants labels alone, on consensus steps | 7312 | 22.1% [21.2, 23.1] | 0.054 [0.051, 0.057] | 0.608 [0.591, 0.624] | 0.975 [0.940, 1.013] |

Triangulated label: 60.4% of consensus steps keep an area; 5567 of 7781 proofs keep 2+ steps. Counting proofs with fewer as no switch, the triangulated prevalence is 3.8% [3.4, 4.3] of the 7781 proofs. Random-drop reference: 20 replicates; its row shows the mean and the 2.5-97.5% range across replicates in place of an interval.

## 2. Confirmation at moves: constants labels as they are

83269 moves, 9069 switches; 8742 switches (96.4%) and 69157 stays are checkable.

| quantity | value [95% CI] |
|---|---|
| constants labeller switches at a judge switch (confirmed, any codes) | 10.6% [9.8, 11.6] |
| ... with the same pair of codes | 2.4% [2.0, 2.8] |
| constants labeller switches at a judge stay | 3.9% [3.7, 4.2] |
| constants labels equal the consensus at both steps of a stay | 66.6% [65.4, 67.7] |
| lift: switch rate at judge switches / at judge stays | 2.71 [2.47, 2.97] |
| difference: switch rate at judge switches minus at judge stays | +6.7 points [+5.9, +7.6] |
| chance: constants switch rate on the proof's checkable moves, weighted by its judge switches | 7.8% [7.2, 8.4] |
| lift: confirmed (any codes) / chance | 1.37 [1.31, 1.43] |

## 3. The matched ratio split by kind of switch: constants labels as they are

Adjacent switches `A` and their matched far expectation `F` add up over the kinds, so the paper's ratio is the `F`-weighted mean of the kinds' ratios and the order deficit `F - A` splits over them.

| kind of switch | ratio A/F [95% CI] | 1 - ratio [95% CI] | share of adjacent switches [95% CI] | share of the deficit F - A [95% CI] |
|---|---|---|---|---|
| all consensus switches (paper) | 0.897 [0.874, 0.919] | 0.103 [0.081, 0.126] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| confirmed, any codes | 0.879 [0.812, 0.949] | 0.121 [0.051, 0.188] | 12.4% [11.2, 13.7] | 14.8% [6.2, 24.0] |
| confirmed, same codes | 0.811 [0.676, 0.973] | 0.189 [0.027, 0.324] | 2.5% [2.0, 3.1] | 5.1% [0.7, 10.0] |
| confirmed, other codes | 0.898 [0.821, 0.977] | 0.102 [0.023, 0.179] | 9.8% [8.8, 11.0] | 9.7% [2.0, 17.7] |
| unconfirmed (constants stay) | 0.897 [0.871, 0.923] | 0.103 [0.077, 0.129] | 84.0% [82.5, 85.4] | 83.7% [73.8, 92.5] |
| uncheckable (a constants label missing) | 0.955 [0.867, 1.052] | 0.045 [-0.052, 0.133] | 3.7% [2.9, 4.5] | 1.5% [-1.6, 4.8] |

On checkable pairs only (adjacent and far pairs both labelled by the constants labeller):

| switches counted | ratio [95% CI] | adjacent coverage |
|---|---|---|
| all consensus switches | 0.896 [0.873, 0.920] | 44.4% |
| confirmed, any codes | 0.882 [0.815, 0.951] | 44.4% |
| confirmed, same codes | 0.821 [0.681, 0.984] | 44.4% |

Confirmed over all, same resamples: 0.984 [0.911, 1.062].

## 2. Confirmation at moves: constants read from the target only (`const_target`)

83269 moves, 9069 switches; 4741 switches (52.3%) and 43541 stays are checkable.

| quantity | value [95% CI] |
|---|---|
| constants labeller switches at a judge switch (confirmed, any codes) | 28.1% [26.5, 29.7] |
| ... with the same pair of codes | 8.3% [7.4, 9.3] |
| constants labeller switches at a judge stay | 9.0% [8.6, 9.4] |
| constants labels equal the consensus at both steps of a stay | 62.3% [61.0, 63.6] |
| lift: switch rate at judge switches / at judge stays | 3.13 [2.93, 3.34] |
| difference: switch rate at judge switches minus at judge stays | +19.1 points [+17.6, +20.7] |
| chance: constants switch rate on the proof's checkable moves, weighted by its judge switches | 19.2% [18.3, 20.1] |
| lift: confirmed (any codes) / chance | 1.47 [1.42, 1.52] |

## 3. The matched ratio split by kind of switch: constants read from the target only (`const_target`)

Adjacent switches `A` and their matched far expectation `F` add up over the kinds, so the paper's ratio is the `F`-weighted mean of the kinds' ratios and the order deficit `F - A` splits over them.

| kind of switch | ratio A/F [95% CI] | 1 - ratio [95% CI] | share of adjacent switches [95% CI] | share of the deficit F - A [95% CI] |
|---|---|---|---|---|
| all consensus switches (paper) | 0.897 [0.874, 0.919] | 0.103 [0.081, 0.126] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| confirmed, any codes | 0.882 [0.830, 0.944] | 0.118 [0.056, 0.170] | 17.2% [15.8, 18.5] | 19.9% [10.0, 29.6] |
| confirmed, same codes | 0.908 [0.793, 1.035] | 0.092 [-0.035, 0.207] | 5.1% [4.4, 5.9] | 4.5% [-1.6, 10.9] |
| confirmed, other codes | 0.872 [0.806, 0.946] | 0.128 [0.054, 0.194] | 12.1% [10.9, 13.3] | 15.4% [6.3, 23.9] |
| unconfirmed (constants stay) | 0.864 [0.814, 0.917] | 0.136 [0.083, 0.186] | 27.6% [25.9, 29.3] | 37.8% [24.2, 50.8] |
| uncheckable (a constants label missing) | 0.919 [0.888, 0.951] | 0.081 [0.049, 0.112] | 55.2% [53.1, 57.4] | 42.3% [28.6, 55.7] |

On checkable pairs only (adjacent and far pairs both labelled by the constants labeller):

| switches counted | ratio [95% CI] | adjacent coverage |
|---|---|---|
| all consensus switches | 0.869 [0.833, 0.907] | 38.8% |
| confirmed, any codes | 0.887 [0.834, 0.944] | 38.8% |
| confirmed, same codes | 0.913 [0.793, 1.044] | 38.8% |

Confirmed over all, same resamples: 1.020 [0.967, 1.078].

## 2. Confirmation at moves: constants labels with a clear vote (top share >= 0.75)

83269 moves, 9069 switches; 1608 switches (17.7%) and 31142 stays are checkable.

| quantity | value [95% CI] |
|---|---|
| constants labeller switches at a judge switch (confirmed, any codes) | 1.2% [0.5, 2.1] |
| ... with the same pair of codes | 0.7% [0.1, 1.4] |
| constants labeller switches at a judge stay | 0.1% [0.1, 0.2] |
| constants labels equal the consensus at both steps of a stay | 83.2% [81.8, 84.5] |
| lift: switch rate at judge switches / at judge stays | 9.68 [4.29, 17.94] |
| difference: switch rate at judge switches minus at judge stays | +1.1 points [+0.4, +1.9] |
| chance: constants switch rate on the proof's checkable moves, weighted by its judge switches | 0.7% [0.3, 1.1] |
| lift: confirmed (any codes) / chance | 1.84 [1.30, 2.43] |

## 3. The matched ratio split by kind of switch: constants labels with a clear vote (top share >= 0.75)

Adjacent switches `A` and their matched far expectation `F` add up over the kinds, so the paper's ratio is the `F`-weighted mean of the kinds' ratios and the order deficit `F - A` splits over them.

| kind of switch | ratio A/F [95% CI] | 1 - ratio [95% CI] | share of adjacent switches [95% CI] | share of the deficit F - A [95% CI] |
|---|---|---|---|---|
| all consensus switches (paper) | 0.897 [0.874, 0.919] | 0.103 [0.081, 0.126] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| confirmed, any codes | 1.152 [0.619, 1.933] | -0.152 [-0.933, 0.381] | 0.3% [0.1, 0.6] | -0.4% [-1.8, 0.9] |
| confirmed, same codes | 0.864 [0.176, 1.298] | 0.136 [-0.298, 0.824] | 0.2% [0.0, 0.4] | 0.2% [-0.5, 1.0] |
| confirmed, other codes | 1.728 [0.559, 5.001] | -0.728 [-4.001, 0.441] | 0.2% [0.1, 0.3] | -0.6% [-1.9, 0.5] |
| unconfirmed (constants stay) | 0.931 [0.868, 1.000] | 0.069 [-0.000, 0.132] | 17.0% [15.2, 19.0] | 11.0% [-0.0, 21.7] |
| uncheckable (a constants label missing) | 0.889 [0.864, 0.916] | 0.111 [0.084, 0.136] | 82.6% [80.7, 84.5] | 89.4% [78.8, 100.7] |

On checkable pairs only (adjacent and far pairs both labelled by the constants labeller):

| switches counted | ratio [95% CI] | adjacent coverage |
|---|---|---|
| all consensus switches | 0.908 [0.852, 0.972] | 42.6% |
| confirmed, any codes | 0.863 [0.451, 1.463] | 42.6% |
| confirmed, same codes | 0.717 [0.130, 1.326] | 42.6% |

Confirmed over all, same resamples: 0.950 [0.503, 1.625].

## 4. Confirmation by area pair (15 most frequent checkable switch pairs, Wilson intervals)

| pair (MSC 2020) | checkable switches | confirmed, any codes | confirmed, same codes |
|---|---|---|---|
| 26-28 | 887 | 13.8% [11.6, 16.2] | 4.4% [3.2, 6.0] |
| 28-54 | 621 | 8.4% [6.4, 10.8] | 5.2% [3.7, 7.2] |
| 26-54 | 548 | 9.7% [7.5, 12.4] | 1.8% [1.0, 3.3] |
| 26-46 | 323 | 4.0% [2.4, 6.8] | 0.0% [0.0, 1.2] |
| 28-60 | 313 | 4.8% [2.9, 7.8] | 2.6% [1.3, 5.0] |
| 11-12 | 302 | 14.6% [11.0, 19.0] | 4.3% [2.5, 7.2] |
| 46-54 | 238 | 9.7% [6.5, 14.1] | 3.8% [2.0, 7.0] |
| 26-30 | 215 | 19.5% [14.8, 25.3] | 4.7% [2.5, 8.3] |
| 11-26 | 207 | 11.6% [7.9, 16.7] | 2.4% [1.0, 5.5] |
| 11-20 | 197 | 12.7% [8.7, 18.1] | 3.6% [1.7, 7.2] |
| 26-40 | 174 | 13.8% [9.4, 19.7] | 0.0% [0.0, 2.2] |
| 03-28 | 160 | 2.5% [1.0, 6.3] | 1.2% [0.3, 4.4] |
| 11-13 | 155 | 11.0% [7.0, 16.9] | 1.3% [0.4, 4.6] |
| 03-54 | 144 | 5.6% [2.8, 10.6] | 0.7% [0.1, 3.8] |
| 05-26 | 117 | 0.0% [0.0, 3.2] | 0.0% [0.0, 3.2] |

Run time 39 s.

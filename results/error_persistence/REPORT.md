# How long do judge errors last?

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`, `data/repro/error_persistence`, `results/calibration/expert/pairs.csv`. Part 1: 2000 proof bootstrap resamples. Part 2: 91050 consensus-labelled steps of 7781 pilot proofs; 40 replicates per cell (one for the deterministic labellers without errors), gammas [0.0, 0.025, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5], error shares [0.0, 0.02, 0.04, 0.08, 0.0965], pi [0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.45, 0.6]. Seed 0.

## Headline

- consensus vs expert (design-weighted pairs): carry-over at lag 1 0.497, at lags 3-10 of the same proof and cell 0.697, adjacent excess -0.200 [-0.685, 0.161].
- Haiku vs Sonnet (pilot): carry-over at lag 1 0.527, at lags 3-10 of the same proof and cell 0.494, adjacent excess 0.047 [0.038, 0.055].
- Step whole proof vs Step one goal per call: carry-over at lag 1 0.363, at lags 3-10 of the same proof and cell 0.286, adjacent excess 0.018 [-0.068, 0.108].
- Step whole proof vs Step one goal, names hidden: carry-over at lag 1 0.491, at lags 3-10 of the same proof and cell 0.443, adjacent excess 0.018 [-0.021, 0.057].
- Haiku production vs fresh in-order run: carry-over at lag 1 0.379, at lags 3-10 of the same proof and cell 0.337, adjacent excess 0.063 [-0.014, 0.130].
- Sonnet production vs fresh in-order run: carry-over at lag 1 0.335, at lags 3-10 of the same proof and cell 0.316, adjacent excess 0.022 [-0.046, 0.096].
- Haiku in order vs Haiku with steps shuffled: carry-over at lag 1 0.370, at lags 3-10 of the same proof and cell 0.328, adjacent excess 0.067 [0.020, 0.114].
- Sonnet in order vs Sonnet with steps shuffled: carry-over at lag 1 0.300, at lags 3-10 of the same proof and cell 0.230, adjacent excess 0.023 [-0.032, 0.077].
- Precision-weighted average excess 0.045 [0.037, 0.053]; range of 95% bounds 0.000 to 0.161. On the run-continuation scale: pi 0.039, range 0.000 to 0.144 (C.2's runs of 1 to 4 steps carry over like pi = 0.6, excess 0.433).
- soft full-state: far-matched error share 0.000; tau at the judges' 0.897 is 0.907 at the pooled excess, 0.907 to 0.907 over its range; with the judges' interval, 0.884 to 0.929.
- full-state: far-matched error share 0.041; tau at the judges' 0.897 is 0.945 at the pooled excess, 0.928 to 0.988 over its range; with the judges' interval, 0.908 to 0.999.
- target only: far-matched error share 0.000; tau at the judges' 0.897 is 0.902 at the pooled excess, 0.902 to 0.902 over its range; with the judges' interval, 0.880 to 0.924.

## Part 1: persistence measured

Departure: the label differs from the reference label of the same step. Carry-over: P(departure at j with the same area as at i | departure at i). Excess: carry-over at lag 1 minus carry-over at lags 3-10 of the same proof in the same goal-similarity cell (all three measures), the part that lowers rho_wp. 95% intervals: proof bootstrap (expert: pairs resampled within strata).

| comparison | proofs | steps | departure share | carry-over lag 1 | far, same proof and cell | excess (matched) | far, unmatched | excess (unmatched) | relative risk lag 1 | mean run |
|---|---|---|---|---|---|---|---|---|---|---|
| consensus vs expert (design-weighted pairs) |  | 75 | 0.117 [0.065, 0.185] | 0.497 [0.000, 0.725] | 0.697 [0.416, 0.854] | **-0.200** [-0.685, 0.161] | 0.470 [0.095, 0.749] | 0.027 [-0.467, 0.473] | 11.82 [5.43, 28.18] | n/a |
| Haiku vs Sonnet (pilot) | 8423 | 125469 | 0.273 [0.266, 0.280] | 0.527 [0.516, 0.538] | 0.494 [0.477, 0.512] | **0.047** [0.038, 0.055] | 0.368 [0.353, 0.384] | 0.159 [0.151, 0.167] | 4.81 [4.66, 4.96] | 1.97 |
| Step whole proof vs Step one goal per call | 269 | 4237 | 0.101 [0.082, 0.121] | 0.363 [0.285, 0.444] | 0.286 [0.186, 0.389] | **0.018** [-0.068, 0.108] | 0.283 [0.184, 0.396] | 0.080 [0.021, 0.135] | 5.49 [4.25, 7.14] | 1.48 |
| Step whole proof vs Step one goal, names hidden | 982 | 15258 | 0.134 [0.122, 0.147] | 0.491 [0.457, 0.524] | 0.443 [0.394, 0.492] | **0.018** [-0.021, 0.057] | 0.331 [0.293, 0.370] | 0.159 [0.134, 0.186] | 6.59 [5.88, 7.40] | 1.81 |
| Haiku production vs fresh in-order run | 300 | 5166 | 0.149 [0.129, 0.170] | 0.379 [0.321, 0.434] | 0.337 [0.249, 0.422] | **0.063** [-0.014, 0.130] | 0.190 [0.132, 0.246] | 0.189 [0.152, 0.227] | 4.20 [3.46, 5.08] | 1.55 |
| Sonnet production vs fresh in-order run | 300 | 5166 | 0.097 [0.080, 0.115] | 0.335 [0.249, 0.428] | 0.316 [0.153, 0.473] | **0.022** [-0.046, 0.096] | 0.183 [0.096, 0.300] | 0.153 [0.096, 0.213] | 6.12 [4.57, 7.97] | 1.47 |
| Haiku in order vs Haiku with steps shuffled | 280 | 4573 | 0.223 [0.197, 0.250] | 0.370 [0.316, 0.426] | 0.328 [0.235, 0.423] | **0.067** [0.020, 0.114] | 0.228 [0.173, 0.285] | 0.142 [0.108, 0.175] | 3.14 [2.67, 3.67] | 1.53 |
| Sonnet in order vs Sonnet with steps shuffled | 300 | 5165 | 0.124 [0.108, 0.140] | 0.300 [0.246, 0.352] | 0.230 [0.150, 0.315] | **0.023** [-0.032, 0.077] | 0.139 [0.096, 0.186] | 0.161 [0.124, 0.201] | 4.33 [3.60, 5.19] | 1.40 |

For the expert row the steps column holds adjacent pairs, the carry-over at lag 1 is computed on adjacent pairs with a consensus error at the first step (14 pairs) and the far columns on far pairs (20 with an error at the first step); 'same proof and cell' there means far pairs weighted by their share in rho_wp's denominator.

Carry-over by lag:

| comparison | lag 1 | lag 2 | lag 3 | lag 4 | lag 5 | lag 6 | lag 7 | lag 8 | lag 9 | lag 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Haiku vs Sonnet (pilot) | 0.527 | 0.441 | 0.406 | 0.389 | 0.370 | 0.360 | 0.355 | 0.350 | 0.334 | 0.330 |
| Step whole proof vs Step one goal per call | 0.363 | 0.328 | 0.317 | 0.271 | 0.279 | 0.276 | 0.293 | 0.278 | 0.232 | 0.293 |
| Step whole proof vs Step one goal, names hidden | 0.491 | 0.407 | 0.389 | 0.359 | 0.335 | 0.313 | 0.310 | 0.297 | 0.283 | 0.293 |
| Haiku production vs fresh in-order run | 0.379 | 0.276 | 0.237 | 0.204 | 0.200 | 0.180 | 0.152 | 0.169 | 0.187 | 0.154 |
| Sonnet production vs fresh in-order run | 0.335 | 0.236 | 0.208 | 0.195 | 0.198 | 0.182 | 0.188 | 0.154 | 0.151 | 0.152 |
| Haiku in order vs Haiku with steps shuffled | 0.370 | 0.292 | 0.259 | 0.235 | 0.237 | 0.227 | 0.222 | 0.216 | 0.204 | 0.193 |
| Sonnet in order vs Sonnet with steps shuffled | 0.300 | 0.210 | 0.185 | 0.162 | 0.164 | 0.116 | 0.124 | 0.125 | 0.090 | 0.091 |

Pooled persistence used for the simulation: precision-weighted average excess 0.045 [0.037, 0.053] over 8 comparisons; the simulation reads tau over excess from 0.000 to 0.161 (lowest lower and highest upper 95% bound). On the run-continuation scale (through the simulated excess): pi 0.039, range 0.000 to 0.144. Simulated excess by pi: 0.00: 0.000, 0.05: 0.058, 0.10: 0.113, 0.15: 0.167, 0.20: 0.220, 0.30: 0.309, 0.45: 0.405, 0.60: 0.433.

## Part 2: the order simulation at the measured persistence

rho_wp (all three) with no order effect and the tau at which the simulated rho_wp equals the judges' 0.897 [0.874, 0.919]; error share matched to the judges' far switch rate 0.180. tau = 1 means the no-order labels already reach the judges' value.

| labeller | pi | error share (far matched) | simulated excess | rho_wp, no order | tau at judges' 0.897 | tau at 0.874 | tau at 0.919 |
|---|---|---|---|---|---|---|---|
| soft full-state | 0.00 | 0.000 | -0.001 | 0.992 | 0.907 | 0.884 | 0.929 |
| soft full-state | 0.10 | 0.000 | 0.114 | 0.992 | 0.907 | 0.884 | 0.929 |
| soft full-state | 0.20 | 0.000 | 0.219 | 0.992 | 0.907 | 0.884 | 0.929 |
| soft full-state | 0.30 | 0.000 | 0.310 | 0.992 | 0.907 | 0.884 | 0.929 |
| soft full-state | 0.60 | 0.000 | 0.434 | 0.992 | 0.907 | 0.884 | 0.929 |
| full-state | 0.00 | 0.041 | -0.001 | 0.979 | 0.928 | 0.908 | 0.948 |
| full-state | 0.10 | 0.040 | 0.114 | 0.930 | 0.970 | 0.949 | 0.990 |
| full-state | 0.20 | 0.041 | 0.223 | 0.886 | 1.000 | 0.988 | 1.000 |
| full-state | 0.30 | 0.041 | 0.311 | 0.840 | 1.000 | 1.000 | 1.000 |
| full-state | 0.60 | 0.043 | 0.436 | 0.719 | 1.000 | 1.000 | 1.000 |
| target only | 0.00 | 0.000 | -0.001 | 1.003 | 0.902 | 0.880 | 0.924 |
| target only | 0.10 | 0.000 | 0.112 | 1.003 | 0.902 | 0.880 | 0.924 |
| target only | 0.20 | 0.000 | 0.217 | 1.003 | 0.902 | 0.880 | 0.924 |
| target only | 0.30 | 0.000 | 0.307 | 1.003 | 0.902 | 0.880 | 0.924 |
| target only | 0.60 | 0.000 | 0.427 | 1.003 | 0.902 | 0.880 | 0.924 |

Fixed error shares (tau at the judges' 0.897; 'above' = tau 1):

| labeller | error share | pi 0.00 | pi 0.05 | pi 0.10 | pi 0.15 | pi 0.20 | pi 0.30 | pi 0.45 | pi 0.60 |
|---|---|---|---|---|---|---|---|---|---|
| full-state | 0.000 | 0.953 | 0.953 | 0.953 | 0.953 | 0.953 | 0.953 | 0.953 | 0.953 |
| full-state | 0.020 | 0.934 | 0.947 | 0.962 | 0.976 | 0.991 | 1 (above) | 1 (above) | 1 (above) |
| full-state | 0.040 | 0.928 | 0.950 | 0.970 | 0.990 | 1 (above) | 1 (above) | 1 (above) | 1 (above) |
| full-state | 0.080 | 0.924 | 0.949 | 0.976 | 1 (above) | 1 (above) | 1 (above) | 1 (above) | 1 (above) |
| full-state | 0.097 | 0.921 | 0.948 | 0.973 | 1 (above) | 1 (above) | 1 (above) | 1 (above) | 1 (above) |
| soft full-state | 0.000 | 0.907 | 0.907 | 0.907 | 0.907 | 0.907 | 0.907 | 0.907 | 0.907 |
| soft full-state | 0.020 | 0.904 | 0.915 | 0.922 | 0.932 | 0.940 | 0.955 | 0.977 | 0.995 |
| soft full-state | 0.040 | 0.905 | 0.917 | 0.932 | 0.946 | 0.962 | 0.990 | 1 (above) | 1 (above) |
| soft full-state | 0.080 | 0.903 | 0.922 | 0.946 | 0.968 | 0.990 | 1 (above) | 1 (above) | 1 (above) |
| soft full-state | 0.097 | 0.903 | 0.927 | 0.949 | 0.974 | 0.998 | 1 (above) | 1 (above) | 1 (above) |
| target only | 0.000 | 0.902 | 0.902 | 0.902 | 0.902 | 0.902 | 0.902 | 0.902 | 0.902 |
| target only | 0.020 | 0.904 | 0.907 | 0.911 | 0.914 | 0.920 | 0.927 | 0.937 | 0.943 |
| target only | 0.040 | 0.903 | 0.911 | 0.918 | 0.925 | 0.933 | 0.947 | 0.966 | 0.982 |
| target only | 0.080 | 0.903 | 0.916 | 0.929 | 0.941 | 0.952 | 0.979 | 1 (above) | 1 (above) |
| target only | 0.097 | 0.904 | 0.918 | 0.931 | 0.947 | 0.961 | 0.992 | 1 (above) | 1 (above) |

## Notes

- A departure is measured against another labeller, not the truth, except in the expert row; it holds errors of either labeller. The one-goal and expert references see one goal at a time, so departures from them are what reading the whole proof changes.
- The excess subtracts carry-over at lags 3-10 of the same proof and similarity cell, as rho_wp does; errors that hold across a whole proof (a wrong home area) carry over at every lag and leave rho_wp unchanged.
- The one-goal names-hidden labels are the final labels of that run, which is complete: 15,967 one-goal requests answered and 2 ended at the token limit (see the README of data/repro/error_persistence).
- In the simulation the error runs are laid over the order chain, and tau is the ratio of matched adjacent switches with and without the order effect under the same errors (common random numbers), so it measures the order effect alone.
- Error shares above the far-matched one make far pairs switch more than the judges' do; they are sensitivities, not fits. 'beyond grid': the largest gamma simulated (0.5) still leaves rho_wp above the target.
- The precision-weighted average of the excess treats the comparisons as independent; they share labels (Haiku's production run is in four of them), so its interval is too narrow, and the simulation reads tau over the range of the comparisons' own 95% bounds instead.

## Part 3: a no-order null with measured label errors (sensitivity analysis)

Proofs simulated with no order effect (tau = 1): goal-only content on the consensus-labelled steps of the real pilot proofs, then error runs (share eps, continuation pi) and off-by-one shifts (a label taking the next or previous labelled step's label), all at measured rates. This is not a test: it asks how far calibrated errors alone can move rho_wp below 1. 1000 replicates per labeller and setting (one for the deterministic labellers without errors), seed 0. Step sample: 941 pilot proofs of the names-hidden comparison.

Calibration (measured ranges):

- Claude consensus: error share 0.0965 (gold, 1 minus the mean of Haiku's and Sonnet's accuracy; interval 0.066 to 0.129), consensus against expert 0.117 [0.065, 0.185]; range used 0.065 to 0.185.
- Step judge: error share 0.0712 (1 minus its gold accuracy on 520 problems); range 0.052 to 0.097. The one-goal names-hidden labels have no gold accuracy of their own; the same range is used.
- Persistence pi: 0.039 (precision-weighted average excess 0.045), range 0 to 0.144 (excess up to 0.161), Part 1.
- Off-by-one shifts (label_alignment, consensus): point estimate 0.046 early and 0.000 late; open up to 0.202 early or 0.103 late. Used for the Step judge's whole-proof labels too (not measured for it); none for one-goal labels.

Settings: weakest = lowest error share, pi 0, no shift; central = point estimates; strongest = highest error share, highest pi, largest open early shift; drawn = eps and pi uniform over their ranges, a shift direction with probability 1/2 and its share uniform up to the open bound, drawn anew for each replicate. The central setting is also split into its errors alone (no shift) and its shift alone (no errors). In the placement table a gap share above 1 means the setting puts rho_wp below the observed value.

| null for | labeller | setting | eps | pi | shift early / late | rho_wp mean | 2.5% | 97.5% | far switch |
|---|---|---|---|---|---|---|---|---|---|
| no errors, all pilot proofs | soft full-state | no errors | 0.000 | 0.000 | 0.000 / 0.000 | 0.992 | 0.973 | 1.010 | 0.180 |
| no errors, all pilot proofs | full-state | no errors | 0.000 | 0.000 | 0.000 / 0.000 | 0.957 | 0.957 | 0.957 | 0.108 |
| no errors, all pilot proofs | target only | no errors | 0.000 | 0.000 | 0.000 / 0.000 | 1.003 | 1.003 | 1.003 | 0.429 |
| no errors, Step sample | soft full-state | no errors | 0.000 | 0.000 | 0.000 / 0.000 | 0.982 | 0.933 | 1.037 | 0.164 |
| no errors, Step sample | full-state | no errors | 0.000 | 0.000 | 0.000 / 0.000 | 0.911 | 0.911 | 0.911 | 0.105 |
| no errors, Step sample | target only | no errors | 0.000 | 0.000 | 0.000 / 0.000 | 1.009 | 1.009 | 1.009 | 0.406 |
| Claude consensus, whole proofs | soft full-state | weakest | 0.065 | 0.000 | 0.000 / 0.000 | 0.996 | 0.980 | 1.011 | 0.283 |
| Claude consensus, whole proofs | soft full-state | central | 0.097 | 0.039 | 0.046 / 0.000 | 0.935 | 0.920 | 0.950 | 0.329 |
| Claude consensus, whole proofs | soft full-state | strongest | 0.185 | 0.144 | 0.202 / 0.000 | 0.772 | 0.760 | 0.784 | 0.450 |
| Claude consensus, whole proofs | soft full-state | drawn | 0.124 | 0.072 | 0.050 / 0.028 | 0.894 | 0.803 | 0.975 | 0.367 |
| Claude consensus, whole proofs | soft full-state | central, no shift | 0.097 | 0.039 | 0.000 / 0.000 | 0.977 | 0.963 | 0.990 | 0.329 |
| Claude consensus, whole proofs | soft full-state | central shift only | 0.000 | 0.000 | 0.046 / 0.000 | 0.949 | 0.931 | 0.968 | 0.180 |
| Claude consensus, whole proofs | full-state | weakest | 0.065 | 0.000 | 0.000 / 0.000 | 0.985 | 0.967 | 1.002 | 0.220 |
| Claude consensus, whole proofs | full-state | central | 0.097 | 0.039 | 0.046 / 0.000 | 0.923 | 0.906 | 0.938 | 0.271 |
| Claude consensus, whole proofs | full-state | strongest | 0.185 | 0.144 | 0.202 / 0.000 | 0.757 | 0.745 | 0.770 | 0.403 |
| Claude consensus, whole proofs | full-state | drawn | 0.124 | 0.068 | 0.053 / 0.025 | 0.882 | 0.786 | 0.968 | 0.312 |
| Claude consensus, whole proofs | full-state | central, no shift | 0.097 | 0.039 | 0.000 / 0.000 | 0.963 | 0.947 | 0.979 | 0.271 |
| Claude consensus, whole proofs | full-state | central shift only | 0.000 | 0.000 | 0.046 / 0.000 | 0.919 | 0.909 | 0.929 | 0.107 |
| Claude consensus, whole proofs | target only | weakest | 0.065 | 0.000 | 0.000 / 0.000 | 1.002 | 0.994 | 1.010 | 0.497 |
| Claude consensus, whole proofs | target only | central | 0.097 | 0.039 | 0.046 / 0.000 | 0.946 | 0.937 | 0.955 | 0.527 |
| Claude consensus, whole proofs | target only | strongest | 0.185 | 0.144 | 0.202 / 0.000 | 0.786 | 0.777 | 0.796 | 0.607 |
| Claude consensus, whole proofs | target only | drawn | 0.125 | 0.071 | 0.051 / 0.024 | 0.910 | 0.816 | 0.981 | 0.553 |
| Claude consensus, whole proofs | target only | central, no shift | 0.097 | 0.039 | 0.000 / 0.000 | 0.989 | 0.980 | 0.998 | 0.528 |
| Claude consensus, whole proofs | target only | central shift only | 0.000 | 0.000 | 0.046 / 0.000 | 0.959 | 0.954 | 0.965 | 0.429 |
| Step judge, whole proofs | soft full-state | weakest | 0.052 | 0.000 | 0.000 / 0.000 | 0.989 | 0.941 | 1.041 | 0.248 |
| Step judge, whole proofs | soft full-state | central | 0.071 | 0.039 | 0.046 / 0.000 | 0.931 | 0.887 | 0.976 | 0.277 |
| Step judge, whole proofs | soft full-state | strongest | 0.097 | 0.144 | 0.202 / 0.000 | 0.778 | 0.739 | 0.819 | 0.316 |
| Step judge, whole proofs | soft full-state | drawn | 0.075 | 0.073 | 0.053 / 0.025 | 0.894 | 0.796 | 0.982 | 0.282 |
| Step judge, whole proofs | soft full-state | central, no shift | 0.071 | 0.039 | 0.000 / 0.000 | 0.973 | 0.927 | 1.018 | 0.278 |
| Step judge, whole proofs | soft full-state | central shift only | 0.000 | 0.000 | 0.046 / 0.000 | 0.938 | 0.885 | 0.990 | 0.163 |
| Step judge, whole proofs | full-state | weakest | 0.052 | 0.000 | 0.000 / 0.000 | 0.964 | 0.911 | 1.017 | 0.196 |
| Step judge, whole proofs | full-state | central | 0.071 | 0.039 | 0.046 / 0.000 | 0.909 | 0.861 | 0.960 | 0.228 |
| Step judge, whole proofs | full-state | strongest | 0.097 | 0.144 | 0.202 / 0.000 | 0.753 | 0.708 | 0.801 | 0.268 |
| Step judge, whole proofs | full-state | drawn | 0.075 | 0.070 | 0.050 / 0.025 | 0.871 | 0.774 | 0.966 | 0.233 |
| Step judge, whole proofs | full-state | central, no shift | 0.071 | 0.039 | 0.000 / 0.000 | 0.947 | 0.895 | 0.997 | 0.228 |
| Step judge, whole proofs | full-state | central shift only | 0.000 | 0.000 | 0.046 / 0.000 | 0.876 | 0.846 | 0.901 | 0.105 |
| Step judge, whole proofs | target only | weakest | 0.052 | 0.000 | 0.000 / 0.000 | 1.006 | 0.982 | 1.031 | 0.463 |
| Step judge, whole proofs | target only | central | 0.071 | 0.039 | 0.046 / 0.000 | 0.951 | 0.923 | 0.980 | 0.483 |
| Step judge, whole proofs | target only | strongest | 0.097 | 0.144 | 0.202 / 0.000 | 0.798 | 0.771 | 0.827 | 0.509 |
| Step judge, whole proofs | target only | drawn | 0.074 | 0.071 | 0.049 / 0.027 | 0.918 | 0.819 | 0.995 | 0.486 |
| Step judge, whole proofs | target only | central, no shift | 0.071 | 0.039 | 0.000 / 0.000 | 0.996 | 0.970 | 1.021 | 0.483 |
| Step judge, whole proofs | target only | central shift only | 0.000 | 0.000 | 0.046 / 0.000 | 0.963 | 0.947 | 0.980 | 0.406 |
| Step judge, one goal per request, names hidden | soft full-state | weakest | 0.052 | 0.000 | 0.000 / 0.000 | 0.989 | 0.942 | 1.036 | 0.248 |
| Step judge, one goal per request, names hidden | soft full-state | central | 0.071 | 0.039 | 0.000 / 0.000 | 0.972 | 0.923 | 1.018 | 0.278 |
| Step judge, one goal per request, names hidden | soft full-state | strongest | 0.097 | 0.144 | 0.000 / 0.000 | 0.918 | 0.877 | 0.961 | 0.316 |
| Step judge, one goal per request, names hidden | soft full-state | drawn | 0.074 | 0.071 | 0.000 / 0.000 | 0.959 | 0.900 | 1.016 | 0.282 |
| Step judge, one goal per request, names hidden | full-state | weakest | 0.052 | 0.000 | 0.000 / 0.000 | 0.965 | 0.915 | 1.015 | 0.196 |
| Step judge, one goal per request, names hidden | full-state | central | 0.071 | 0.039 | 0.000 / 0.000 | 0.947 | 0.898 | 0.997 | 0.228 |
| Step judge, one goal per request, names hidden | full-state | strongest | 0.097 | 0.144 | 0.000 / 0.000 | 0.881 | 0.836 | 0.929 | 0.269 |
| Step judge, one goal per request, names hidden | full-state | drawn | 0.075 | 0.073 | 0.000 / 0.000 | 0.925 | 0.858 | 0.994 | 0.233 |
| Step judge, one goal per request, names hidden | target only | weakest | 0.052 | 0.000 | 0.000 / 0.000 | 1.007 | 0.982 | 1.032 | 0.463 |
| Step judge, one goal per request, names hidden | target only | central | 0.071 | 0.039 | 0.000 / 0.000 | 0.995 | 0.970 | 1.020 | 0.483 |
| Step judge, one goal per request, names hidden | target only | strongest | 0.097 | 0.144 | 0.000 / 0.000 | 0.956 | 0.928 | 0.985 | 0.509 |
| Step judge, one goal per request, names hidden | target only | drawn | 0.074 | 0.073 | 0.000 / 0.000 | 0.985 | 0.949 | 1.021 | 0.486 |

Means are means of replicates (drawn: of the drawn parameters too). The no-errors row's 'far switch' can be compared with the judges' 0.180: errors on top of the goal-only content raise far switching above the judges' rate, so measured error shares partly count again what the goal-only labellers already get wrong.

Where the observed values fall (position = share of null replicates at or below the observed value; gap share = (1 - null mean) / (1 - observed), the share of the gap below 1 that no-order labels reach; errors' part = (no-error null mean - null mean) / (1 - observed), the part of it due to the errors beyond the error-free goal-only content; intervals from the observed value's 95% interval; bounds row: weakest setting at the observed lower end to strongest at the upper end; n/a where the observed value or that end is not below 1):

| observed | labeller | setting | null mean | null 2.5% to 97.5% | position | gap share | errors' part |
|---|---|---|---|---|---|---|---|
| Claude consensus, whole proofs 0.897 | soft full-state | weakest | 0.996 | 0.980 to 1.011 | 0.000 | 0.04 [0.04, 0.06] | -0.03 [-0.03, -0.04] |
| Claude consensus, whole proofs 0.897 | soft full-state | central | 0.935 | 0.920 to 0.950 | 0.000 | 0.63 [0.52, 0.80] | 0.55 [0.45, 0.71] |
| Claude consensus, whole proofs 0.897 | soft full-state | strongest | 0.772 | 0.760 to 0.784 | 1.000 | 2.21 [1.81, 2.83] | 2.13 [1.75, 2.73] |
| Claude consensus, whole proofs 0.897 | soft full-state | drawn | 0.894 | 0.803 to 0.975 | 0.486 | 1.02 [0.84, 1.31] | 0.94 [0.77, 1.21] |
| Claude consensus, whole proofs 0.897 | soft full-state | errors_only | 0.977 | 0.963 to 0.990 | 0.000 | 0.22 [0.18, 0.28] | 0.14 [0.12, 0.19] |
| Claude consensus, whole proofs 0.897 | soft full-state | shift_only | 0.949 | 0.931 to 0.968 | 0.000 | 0.49 [0.40, 0.63] | 0.41 [0.34, 0.53] |
| Claude consensus, whole proofs 0.897 | soft full-state | bounds | n/a | 0.760 to 1.011 | n/a | 0.63 [0.04, 2.83] | 0.55 [-0.03, 2.73] |
| Claude consensus, whole proofs 0.897 | full-state | weakest | 0.985 | 0.967 to 1.002 | 0.000 | 0.15 [0.12, 0.19] | -0.27 [-0.22, -0.35] |
| Claude consensus, whole proofs 0.897 | full-state | central | 0.923 | 0.906 to 0.938 | 0.000 | 0.75 [0.61, 0.96] | 0.33 [0.27, 0.42] |
| Claude consensus, whole proofs 0.897 | full-state | strongest | 0.757 | 0.745 to 0.770 | 1.000 | 2.35 [1.93, 3.01] | 1.93 [1.58, 2.47] |
| Claude consensus, whole proofs 0.897 | full-state | drawn | 0.882 | 0.786 to 0.968 | 0.609 | 1.15 [0.94, 1.47] | 0.73 [0.60, 0.93] |
| Claude consensus, whole proofs 0.897 | full-state | errors_only | 0.963 | 0.947 to 0.979 | 0.000 | 0.36 [0.29, 0.46] | -0.06 [-0.05, -0.08] |
| Claude consensus, whole proofs 0.897 | full-state | shift_only | 0.919 | 0.909 to 0.929 | 0.000 | 0.78 [0.64, 1.00] | 0.36 [0.29, 0.46] |
| Claude consensus, whole proofs 0.897 | full-state | bounds | n/a | 0.745 to 1.002 | n/a | 0.75 [0.12, 3.01] | 0.33 [-0.22, 2.47] |
| Claude consensus, whole proofs 0.897 | target only | weakest | 1.002 | 0.994 to 1.010 | 0.000 | -0.02 [-0.02, -0.03] | 0.01 [0.01, 0.01] |
| Claude consensus, whole proofs 0.897 | target only | central | 0.946 | 0.937 to 0.955 | 0.000 | 0.52 [0.43, 0.67] | 0.55 [0.45, 0.71] |
| Claude consensus, whole proofs 0.897 | target only | strongest | 0.786 | 0.777 to 0.796 | 1.000 | 2.07 [1.70, 2.65] | 2.10 [1.72, 2.69] |
| Claude consensus, whole proofs 0.897 | target only | drawn | 0.910 | 0.816 to 0.981 | 0.363 | 0.87 [0.72, 1.12] | 0.90 [0.74, 1.16] |
| Claude consensus, whole proofs 0.897 | target only | errors_only | 0.989 | 0.980 to 0.998 | 0.000 | 0.11 [0.09, 0.14] | 0.14 [0.11, 0.18] |
| Claude consensus, whole proofs 0.897 | target only | shift_only | 0.959 | 0.954 to 0.965 | 0.000 | 0.39 [0.32, 0.51] | 0.43 [0.35, 0.54] |
| Claude consensus, whole proofs 0.897 | target only | bounds | n/a | 0.777 to 1.010 | n/a | 0.52 [-0.02, 2.65] | 0.55 [0.01, 2.69] |
| Step judge, whole proofs 0.867 | soft full-state | weakest | 0.989 | 0.941 to 1.041 | 0.000 | 0.08 [0.06, 0.16] | -0.05 [-0.04, -0.09] |
| Step judge, whole proofs 0.867 | soft full-state | central | 0.931 | 0.887 to 0.976 | 0.000 | 0.52 [0.36, 0.96] | 0.38 [0.27, 0.71] |
| Step judge, whole proofs 0.867 | soft full-state | strongest | 0.778 | 0.739 to 0.819 | 1.000 | 1.67 [1.16, 3.09] | 1.54 [1.07, 2.84] |
| Step judge, whole proofs 0.867 | soft full-state | drawn | 0.894 | 0.796 to 0.982 | 0.292 | 0.80 [0.55, 1.47] | 0.66 [0.46, 1.22] |
| Step judge, whole proofs 0.867 | soft full-state | errors_only | 0.973 | 0.927 to 1.018 | 0.000 | 0.20 [0.14, 0.37] | 0.06 [0.04, 0.12] |
| Step judge, whole proofs 0.867 | soft full-state | shift_only | 0.938 | 0.885 to 0.990 | 0.001 | 0.47 [0.33, 0.86] | 0.33 [0.23, 0.61] |
| Step judge, whole proofs 0.867 | soft full-state | bounds | n/a | 0.739 to 1.041 | n/a | 0.52 [0.06, 3.09] | 0.38 [-0.04, 2.84] |
| Step judge, whole proofs 0.867 | full-state | weakest | 0.964 | 0.911 to 1.017 | 0.000 | 0.27 [0.19, 0.51] | -0.40 [-0.28, -0.73] |
| Step judge, whole proofs 0.867 | full-state | central | 0.909 | 0.861 to 0.960 | 0.046 | 0.68 [0.48, 1.27] | 0.02 [0.01, 0.03] |
| Step judge, whole proofs 0.867 | full-state | strongest | 0.753 | 0.708 to 0.801 | 1.000 | 1.86 [1.29, 3.43] | 1.19 [0.83, 2.20] |
| Step judge, whole proofs 0.867 | full-state | drawn | 0.871 | 0.774 to 0.966 | 0.467 | 0.97 [0.68, 1.80] | 0.30 [0.21, 0.56] |
| Step judge, whole proofs 0.867 | full-state | errors_only | 0.947 | 0.895 to 0.997 | 0.000 | 0.40 [0.28, 0.74] | -0.27 [-0.19, -0.50] |
| Step judge, whole proofs 0.867 | full-state | shift_only | 0.876 | 0.846 to 0.901 | 0.255 | 0.93 [0.65, 1.72] | 0.26 [0.18, 0.49] |
| Step judge, whole proofs 0.867 | full-state | bounds | n/a | 0.708 to 1.017 | n/a | 0.68 [0.19, 3.43] | 0.02 [-0.28, 2.20] |
| Step judge, whole proofs 0.867 | target only | weakest | 1.006 | 0.982 to 1.031 | 0.000 | -0.05 [-0.03, -0.09] | 0.02 [0.02, 0.04] |
| Step judge, whole proofs 0.867 | target only | central | 0.951 | 0.923 to 0.980 | 0.000 | 0.37 [0.26, 0.68] | 0.44 [0.30, 0.81] |
| Step judge, whole proofs 0.867 | target only | strongest | 0.798 | 0.771 to 0.827 | 1.000 | 1.52 [1.06, 2.80] | 1.59 [1.10, 2.93] |
| Step judge, whole proofs 0.867 | target only | drawn | 0.918 | 0.819 to 0.995 | 0.166 | 0.61 [0.43, 1.14] | 0.68 [0.48, 1.26] |
| Step judge, whole proofs 0.867 | target only | errors_only | 0.996 | 0.970 to 1.021 | 0.000 | 0.03 [0.02, 0.06] | 0.10 [0.07, 0.19] |
| Step judge, whole proofs 0.867 | target only | shift_only | 0.963 | 0.947 to 0.980 | 0.000 | 0.28 [0.19, 0.51] | 0.35 [0.24, 0.64] |
| Step judge, whole proofs 0.867 | target only | bounds | n/a | 0.771 to 1.031 | n/a | 0.37 [-0.03, 2.80] | 0.44 [0.02, 2.93] |
| Step judge, one goal per request, names hidden 1.017 | soft full-state | weakest | 0.989 | 0.942 to 1.036 | 0.887 | n/a [0.32, n/a] | n/a [-0.19, n/a] |
| Step judge, one goal per request, names hidden 1.017 | soft full-state | central | 0.972 | 0.923 to 1.018 | 0.971 | n/a [0.79, n/a] | n/a [0.28, n/a] |
| Step judge, one goal per request, names hidden 1.017 | soft full-state | strongest | 0.918 | 0.877 to 0.961 | 1.000 | n/a [2.28, n/a] | n/a [1.78, n/a] |
| Step judge, one goal per request, names hidden 1.017 | soft full-state | drawn | 0.959 | 0.900 to 1.016 | 0.979 | n/a [1.15, n/a] | n/a [0.65, n/a] |
| Step judge, one goal per request, names hidden 1.017 | soft full-state | bounds | n/a | 0.877 to 1.036 | n/a | n/a [0.32, n/a] | n/a [-0.19, n/a] |
| Step judge, one goal per request, names hidden 1.017 | full-state | weakest | 0.965 | 0.915 to 1.015 | 0.985 | n/a [0.99, n/a] | n/a [-1.49, n/a] |
| Step judge, one goal per request, names hidden 1.017 | full-state | central | 0.947 | 0.898 to 0.997 | 0.999 | n/a [1.46, n/a] | n/a [-1.01, n/a] |
| Step judge, one goal per request, names hidden 1.017 | full-state | strongest | 0.881 | 0.836 to 0.929 | 1.000 | n/a [3.30, n/a] | n/a [0.83, n/a] |
| Step judge, one goal per request, names hidden 1.017 | full-state | drawn | 0.925 | 0.858 to 0.994 | 0.999 | n/a [2.07, n/a] | n/a [-0.40, n/a] |
| Step judge, one goal per request, names hidden 1.017 | full-state | bounds | n/a | 0.836 to 1.015 | n/a | n/a [0.99, n/a] | n/a [-1.49, n/a] |
| Step judge, one goal per request, names hidden 1.017 | target only | weakest | 1.007 | 0.982 to 1.032 | 0.793 | n/a [-0.19, n/a] | n/a [0.07, n/a] |
| Step judge, one goal per request, names hidden 1.017 | target only | central | 0.995 | 0.970 to 1.020 | 0.951 | n/a [0.15, n/a] | n/a [0.41, n/a] |
| Step judge, one goal per request, names hidden 1.017 | target only | strongest | 0.956 | 0.928 to 0.985 | 1.000 | n/a [1.22, n/a] | n/a [1.47, n/a] |
| Step judge, one goal per request, names hidden 1.017 | target only | drawn | 0.985 | 0.949 to 1.021 | 0.963 | n/a [0.42, n/a] | n/a [0.68, n/a] |
| Step judge, one goal per request, names hidden 1.017 | target only | bounds | n/a | 0.928 to 1.032 | n/a | n/a [-0.19, n/a] | n/a [0.07, n/a] |

Summary:

- Claude consensus, whole proofs, observed 0.897 [0.874, 0.919]: with no order effect, goal-only content and calibrated errors give rho_wp between 0.745 and 1.011 (lowest 2.5% to highest 97.5% quantile over labellers and settings; means 0.757 to 1.002); at the drawn setting 0.363 to 0.609 of replicates lie at or below the observed value; content and errors with no order effect account for 0.52 to 0.75 of the gap below 1 at the central setting, and -0.02 to 3.01 over the calibration bounds and the observed 95% interval; the errors' own part (beyond the error-free content) is 0.33 to 0.55 at the central setting and -0.22 to 2.73 over the bounds.
- Step judge, whole proofs, observed 0.867 [0.809, 0.928]: with no order effect, goal-only content and calibrated errors give rho_wp between 0.708 and 1.041 (lowest 2.5% to highest 97.5% quantile over labellers and settings; means 0.753 to 1.006); at the drawn setting 0.166 to 0.467 of replicates lie at or below the observed value; content and errors with no order effect account for 0.37 to 0.68 of the gap below 1 at the central setting, and -0.03 to 3.43 over the calibration bounds and the observed 95% interval; the errors' own part (beyond the error-free content) is 0.02 to 0.44 at the central setting and -0.28 to 2.93 over the bounds.
- Step judge, one goal per request, names hidden, observed 1.017 [0.964, 1.069]: with no order effect, goal-only content and calibrated errors give rho_wp between 0.836 and 1.036 (lowest 2.5% to highest 97.5% quantile over labellers and settings; means 0.881 to 1.007); at the drawn setting 0.963 to 0.999 of replicates lie at or below the observed value; the observed value is not below 1, so there is no gap to account for.

Notes:

- A sensitivity analysis: the weakest and strongest settings bound what errors at the measured rates can do to rho_wp with no order effect; the share of replicates at or below an observed value places it in that distribution and is not used as a verdict.
- The Step judge's values are measured on its own labelled steps of the names-hidden sample; the null for them is computed on the consensus-labelled steps of the same pilot proofs, so the spread is close to, but not exactly, that of the observed sample.
- Off-by-one shifts are applied between neighbouring consensus-labelled steps, while label_alignment measured them between neighbouring shown steps; where a step without a consensus label lies between, a shift here copies from two shown steps away.
- The goal-only labellers' content already differs from the judges' labels (the far-switch column); errors on top add to it, so the measured error shares may count some disagreement twice. This makes the null's errors, if anything, larger than the judges'.
- The one-goal labels are made without the neighbouring goals, so error runs (pi above 0) are generous for them; the weakest setting (pi 0, no shift) is the closest to how they are made.
- Drawn settings use start probabilities interpolated on a grid of error shares 0.04 to 0.20 and pi 0 to 0.20; the realised share of labels in error is in no_order_null_reps.csv.gz.

# How long do judge errors last?

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`, `data/repro/error_persistence`, `results/calibration/expert/pairs.csv`. Part 1: 2000 proof bootstrap resamples. Part 2: 91050 consensus-labelled steps of 7781 pilot proofs; 40 replicates per cell (one for the deterministic labellers without errors), gammas [0.0, 0.025, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5], error shares [0.0, 0.02, 0.04, 0.08, 0.1185], pi [0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.45, 0.6]. Seed 0.

## Headline

- consensus vs expert (design-weighted pairs): carry-over at lag 1 0.497, at lags 3-10 of the same proof and cell 0.697, adjacent excess -0.200 [-0.685, 0.161].
- Haiku vs Sonnet (pilot): carry-over at lag 1 0.527, at lags 3-10 of the same proof and cell 0.494, adjacent excess 0.047 [0.038, 0.055].
- Step whole proof vs Step one goal per call: carry-over at lag 1 0.363, at lags 3-10 of the same proof and cell 0.286, adjacent excess 0.018 [-0.068, 0.108].
- Step whole proof vs Step one goal, names hidden: carry-over at lag 1 0.493, at lags 3-10 of the same proof and cell 0.454, adjacent excess 0.003 [-0.044, 0.047].
- Haiku production vs fresh in-order run: carry-over at lag 1 0.379, at lags 3-10 of the same proof and cell 0.337, adjacent excess 0.063 [-0.014, 0.130].
- Sonnet production vs fresh in-order run: carry-over at lag 1 0.335, at lags 3-10 of the same proof and cell 0.316, adjacent excess 0.022 [-0.046, 0.096].
- Haiku in order vs Haiku with steps shuffled: carry-over at lag 1 0.370, at lags 3-10 of the same proof and cell 0.328, adjacent excess 0.067 [0.020, 0.114].
- Sonnet in order vs Sonnet with steps shuffled: carry-over at lag 1 0.300, at lags 3-10 of the same proof and cell 0.230, adjacent excess 0.023 [-0.032, 0.077].
- Precision-weighted average excess 0.045 [0.036, 0.053]; range of 95% bounds 0.000 to 0.161. On the run-continuation scale: pi 0.039, range 0.000 to 0.145 (C.2's runs of 1 to 4 steps carry over like pi = 0.6, excess 0.433).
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
| Step whole proof vs Step one goal, names hidden | 686 | 10740 | 0.131 [0.116, 0.147] | 0.493 [0.451, 0.535] | 0.454 [0.389, 0.510] | **0.003** [-0.044, 0.047] | 0.336 [0.288, 0.385] | 0.157 [0.125, 0.191] | 6.75 [5.91, 7.75] | 1.81 |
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
| Step whole proof vs Step one goal, names hidden | 0.493 | 0.409 | 0.393 | 0.369 | 0.339 | 0.318 | 0.311 | 0.299 | 0.289 | 0.304 |
| Haiku production vs fresh in-order run | 0.379 | 0.276 | 0.237 | 0.204 | 0.200 | 0.180 | 0.152 | 0.169 | 0.187 | 0.154 |
| Sonnet production vs fresh in-order run | 0.335 | 0.236 | 0.208 | 0.195 | 0.198 | 0.182 | 0.188 | 0.154 | 0.151 | 0.152 |
| Haiku in order vs Haiku with steps shuffled | 0.370 | 0.292 | 0.259 | 0.235 | 0.237 | 0.227 | 0.222 | 0.216 | 0.204 | 0.193 |
| Sonnet in order vs Sonnet with steps shuffled | 0.300 | 0.210 | 0.185 | 0.162 | 0.164 | 0.116 | 0.124 | 0.125 | 0.090 | 0.091 |

Pooled persistence used for the simulation: precision-weighted average excess 0.045 [0.036, 0.053] over 8 comparisons; the simulation reads tau over excess from 0.000 to 0.161 (lowest lower and highest upper 95% bound). On the run-continuation scale (through the simulated excess): pi 0.039, range 0.000 to 0.145. Simulated excess by pi: 0.00: 0.000, 0.05: 0.058, 0.10: 0.112, 0.15: 0.167, 0.20: 0.219, 0.30: 0.308, 0.45: 0.405, 0.60: 0.433.

## Part 2: the order simulation at the measured persistence

rho_wp (all three) with no order effect and the tau at which the simulated rho_wp equals the judges' 0.897 [0.874, 0.919]; error share matched to the judges' far switch rate 0.180. tau = 1 means the no-order labels already reach the judges' value.

| labeller | pi | error share (far matched) | simulated excess | rho_wp, no order | tau at judges' 0.897 | tau at 0.874 | tau at 0.919 |
|---|---|---|---|---|---|---|---|
| soft full-state | 0.00 | 0.000 | -0.001 | 0.992 | 0.907 | 0.884 | 0.929 |
| soft full-state | 0.10 | 0.000 | 0.113 | 0.992 | 0.907 | 0.884 | 0.929 |
| soft full-state | 0.20 | 0.000 | 0.219 | 0.992 | 0.907 | 0.884 | 0.929 |
| soft full-state | 0.30 | 0.000 | 0.309 | 0.992 | 0.907 | 0.884 | 0.929 |
| soft full-state | 0.60 | 0.000 | 0.435 | 0.992 | 0.907 | 0.884 | 0.929 |
| full-state | 0.00 | 0.041 | -0.001 | 0.979 | 0.928 | 0.908 | 0.948 |
| full-state | 0.10 | 0.040 | 0.113 | 0.930 | 0.970 | 0.949 | 0.990 |
| full-state | 0.20 | 0.041 | 0.222 | 0.886 | 1.000 | 0.988 | 1.000 |
| full-state | 0.30 | 0.041 | 0.310 | 0.840 | 1.000 | 1.000 | 1.000 |
| full-state | 0.60 | 0.043 | 0.436 | 0.719 | 1.000 | 1.000 | 1.000 |
| target only | 0.00 | 0.000 | -0.001 | 1.003 | 0.902 | 0.880 | 0.924 |
| target only | 0.10 | 0.000 | 0.111 | 1.003 | 0.902 | 0.880 | 0.924 |
| target only | 0.20 | 0.000 | 0.217 | 1.003 | 0.902 | 0.880 | 0.924 |
| target only | 0.30 | 0.000 | 0.306 | 1.003 | 0.902 | 0.880 | 0.924 |
| target only | 0.60 | 0.000 | 0.428 | 1.003 | 0.902 | 0.880 | 0.924 |

Fixed error shares (tau at the judges' 0.897; 'above' = tau 1):

| labeller | error share | pi 0.00 | pi 0.05 | pi 0.10 | pi 0.15 | pi 0.20 | pi 0.30 | pi 0.45 | pi 0.60 |
|---|---|---|---|---|---|---|---|---|---|
| full-state | 0.000 | 0.953 | 0.953 | 0.953 | 0.953 | 0.953 | 0.953 | 0.953 | 0.953 |
| full-state | 0.020 | 0.934 | 0.947 | 0.962 | 0.976 | 0.991 | 1 (above) | 1 (above) | 1 (above) |
| full-state | 0.040 | 0.928 | 0.950 | 0.970 | 0.990 | 1 (above) | 1 (above) | 1 (above) | 1 (above) |
| full-state | 0.080 | 0.924 | 0.949 | 0.976 | 1 (above) | 1 (above) | 1 (above) | 1 (above) | 1 (above) |
| full-state | 0.118 | 0.918 | 0.947 | 0.979 | 1 (above) | 1 (above) | 1 (above) | 1 (above) | 1 (above) |
| soft full-state | 0.000 | 0.907 | 0.907 | 0.907 | 0.907 | 0.907 | 0.907 | 0.907 | 0.907 |
| soft full-state | 0.020 | 0.904 | 0.915 | 0.922 | 0.932 | 0.940 | 0.955 | 0.977 | 0.995 |
| soft full-state | 0.040 | 0.905 | 0.917 | 0.932 | 0.946 | 0.962 | 0.990 | 1 (above) | 1 (above) |
| soft full-state | 0.080 | 0.903 | 0.922 | 0.946 | 0.968 | 0.990 | 1 (above) | 1 (above) | 1 (above) |
| soft full-state | 0.118 | 0.901 | 0.927 | 0.951 | 0.979 | 1 (above) | 1 (above) | 1 (above) | 1 (above) |
| target only | 0.000 | 0.902 | 0.902 | 0.902 | 0.902 | 0.902 | 0.902 | 0.902 | 0.902 |
| target only | 0.020 | 0.904 | 0.907 | 0.911 | 0.914 | 0.920 | 0.927 | 0.937 | 0.943 |
| target only | 0.040 | 0.903 | 0.911 | 0.918 | 0.925 | 0.933 | 0.947 | 0.966 | 0.982 |
| target only | 0.080 | 0.903 | 0.916 | 0.929 | 0.941 | 0.952 | 0.979 | 1 (above) | 1 (above) |
| target only | 0.118 | 0.904 | 0.919 | 0.936 | 0.953 | 0.971 | 1 (above) | 1 (above) | 1 (above) |

## Notes

- A departure is measured against another labeller, not the truth, except in the expert row; it holds errors of either labeller. The one-goal and expert references see one goal at a time, so departures from them are what reading the whole proof changes.
- The excess subtracts carry-over at lags 3-10 of the same proof and similarity cell, as rho_wp does; errors that hold across a whole proof (a wrong home area) carry over at every lag and leave rho_wp unchanged.
- The one-goal names-hidden run was still running when these numbers were made (partial labels, see the README of data/repro/error_persistence).
- In the simulation the error runs are laid over the order chain, and tau is the ratio of matched adjacent switches with and without the order effect under the same errors (common random numbers), so it measures the order effect alone.
- Error shares above the far-matched one make far pairs switch more than the judges' do; they are sensitivities, not fits. 'beyond grid': the largest gamma simulated (0.5) still leaves rho_wp above the target.
- The precision-weighted average of the excess treats the comparisons as independent; they share labels (Haiku's production run is in four of them), so its interval is too narrow, and the simulation reads tau over the range of the comparisons' own 95% bounds instead.

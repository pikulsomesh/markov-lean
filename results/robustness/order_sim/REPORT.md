# Persistent judge errors without order, and a calibrated test of the order effect

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`. 91050 consensus-labelled steps of 7781 pilot proofs, 515906 pairs (lag 1-10). Part A: 100 replicates per cell, no permutations. Part B: 100 replicates per null model, 200 stratified permutations each. Judges' intervals: 2000 bootstrap resamples over proofs. Seed 0.

## Headline

- Error rate 0.0965, run length 1: rho_wp (all three measures) 0.989 to 1.002 over the three goal-only labellers (calibrated 1.034 to 1.048); cosine cells 0.959 to 0.998.
- Error rate 0.0965, run length 1-4: rho_wp (all three measures) 0.584 to 0.801 over the three goal-only labellers (calibrated 0.610 to 0.837); cosine cells 0.584 to 0.757.
- Error rate 0.0965, run length 4: rho_wp (all three measures) 0.483 to 0.753 over the three goal-only labellers (calibrated 0.505 to 0.788); cosine cells 0.482 to 0.709.
- Error rate in runs of 1 to 4 at which rho_wp reaches the judges' value: full-state argmax 0.006, soft full-state 0.018, target argmax 0.041; far pairs reach the judges' far switch rate at full-state argmax 0.040, soft full-state 0.000, target argmax n/a (n/a: already above it without errors).
- Lowest rho_wp in the grid: 0.358 (full-state argmax, error rate 0.35, runs of 4), against the judges' 0.897.
- Permutation test under the null (full-state argmax, independent errors 0.02): rejects in 66% [0.56, 0.75] of replicates.
- Permutation test under the null (soft full-state, independent errors 0.02): rejects in 6% [0.02, 0.13] of replicates.
- Permutation test under the null (target argmax, independent errors 0.02): rejects in 0% [0.00, 0.04] of replicates.
- Calibrated test against the null of full-state argmax with independent errors 0.02: p = 0.0099 (judges 0.897 against null mean 0.973, sd 0.0086, z = -8.9); calibrated effect 0.922 [0.894, 0.950].
- Calibrated test against the null of soft full-state with independent errors 0.02: p = 0.0099 (judges 0.897 against null mean 0.994, sd 0.0082, z = -11.9); calibrated effect 0.902 [0.876, 0.929].
- Calibrated test against the null of target argmax with independent errors 0.02: p = 0.0099 (judges 0.897 against null mean 1.003, sd 0.0029, z = -36.2); calibrated effect 0.894 [0.870, 0.917].
- Null with error runs of 1 to 4 at the rate that matches the judges' far switching (full-state argmax, error rate 0.0396): null rho_wp 0.692 (sd 0.0095) against the judges' 0.897; calibrated p = 1.0000; permutation test rejects in 100% of null replicates.
- Null with error runs of 1 to 4 at the rate that matches the judges' far switching (soft full-state, error rate 0.0001): null rho_wp 0.991 (sd 0.0086) against the judges' 0.897; calibrated p = 0.0099; permutation test rejects in 16% of null replicates.

## Reference values (real pairs)

- Judges' consensus: rho_wp 0.897 (all three measures), 0.826 (cosine cells); proof bootstrap [0.874, 0.919] and [0.804, 0.849].
- Goal-only classifier on the same pairs: 0.957 and 0.979; judges' calibrated ratio 0.937 and 0.843.
- Error rates: gold-implied 0.0965, gold interval ends 0.066 and 0.129, expert step disagreement 0.229, stress value 0.35.

## Part A: no order effect, errors in runs

Means over replicates (standard deviation in brackets). Calibrated = rho_wp over the goal-only classifier's rho_wp on the real pairs. Run length 1 = independent errors.

| labeller | error rate | run length | reps | realised error share | rho_wp all three (sd) | calibrated | rho_wp cosine (sd) | calibrated | adjacent switch | far switch |
|---|---|---|---|---|---|---|---|---|---|---|
| full-state argmax | 0 | 1 | 100 | 0.000 | 0.957 (0.000) | 1.000 | 0.979 (0.000) | 1.000 | 0.066 | 0.108 |
| full-state argmax | 0 | 1-4 | 100 | 0.000 | 0.957 (0.000) | 1.000 | 0.979 (0.000) | 1.000 | 0.066 | 0.108 |
| full-state argmax | 0 | 2 | 100 | 0.000 | 0.957 (0.000) | 1.000 | 0.979 (0.000) | 1.000 | 0.066 | 0.108 |
| full-state argmax | 0 | 3 | 100 | 0.000 | 0.957 (0.000) | 1.000 | 0.979 (0.000) | 1.000 | 0.066 | 0.108 |
| full-state argmax | 0 | 4 | 100 | 0.000 | 0.957 (0.000) | 1.000 | 0.979 (0.000) | 1.000 | 0.066 | 0.108 |
| full-state argmax | 0.01 | 1 | 100 | 0.010 | 0.967 (0.007) | 1.011 | 0.984 (0.007) | 1.005 | 0.085 | 0.126 |
| full-state argmax | 0.01 | 1-4 | 100 | 0.010 | 0.854 (0.009) | 0.893 | 0.869 (0.009) | 0.887 | 0.073 | 0.126 |
| full-state argmax | 0.01 | 2 | 100 | 0.010 | 0.866 (0.007) | 0.906 | 0.882 (0.007) | 0.900 | 0.075 | 0.126 |
| full-state argmax | 0.01 | 3 | 100 | 0.010 | 0.833 (0.009) | 0.871 | 0.846 (0.009) | 0.864 | 0.072 | 0.126 |
| full-state argmax | 0.01 | 4 | 100 | 0.010 | 0.832 (0.010) | 0.869 | 0.846 (0.011) | 0.864 | 0.070 | 0.125 |
| full-state argmax | 0.02 | 1 | 100 | 0.020 | 0.970 (0.008) | 1.014 | 0.986 (0.010) | 1.007 | 0.103 | 0.144 |
| full-state argmax | 0.02 | 1-4 | 100 | 0.021 | 0.780 (0.008) | 0.815 | 0.790 (0.009) | 0.806 | 0.081 | 0.144 |
| full-state argmax | 0.02 | 2 | 100 | 0.021 | 0.806 (0.009) | 0.843 | 0.816 (0.009) | 0.833 | 0.084 | 0.144 |
| full-state argmax | 0.02 | 3 | 100 | 0.020 | 0.748 (0.010) | 0.782 | 0.757 (0.010) | 0.773 | 0.078 | 0.145 |
| full-state argmax | 0.02 | 4 | 100 | 0.020 | 0.744 (0.012) | 0.778 | 0.752 (0.012) | 0.768 | 0.074 | 0.142 |
| full-state argmax | 0.04 | 1 | 100 | 0.041 | 0.980 (0.010) | 1.024 | 0.991 (0.010) | 1.012 | 0.140 | 0.178 |
| full-state argmax | 0.04 | 1-4 | 100 | 0.042 | 0.689 (0.008) | 0.721 | 0.694 (0.008) | 0.708 | 0.095 | 0.181 |
| full-state argmax | 0.04 | 2 | 100 | 0.041 | 0.730 (0.007) | 0.764 | 0.736 (0.007) | 0.752 | 0.102 | 0.179 |
| full-state argmax | 0.04 | 3 | 100 | 0.041 | 0.641 (0.008) | 0.670 | 0.644 (0.007) | 0.658 | 0.089 | 0.181 |
| full-state argmax | 0.04 | 4 | 100 | 0.041 | 0.630 (0.008) | 0.658 | 0.632 (0.008) | 0.645 | 0.083 | 0.178 |
| full-state argmax | 0.066 | 1 | 100 | 0.067 | 0.984 (0.007) | 1.029 | 0.993 (0.008) | 1.014 | 0.185 | 0.221 |
| full-state argmax | 0.066 | 1-4 | 100 | 0.068 | 0.627 (0.007) | 0.655 | 0.629 (0.008) | 0.643 | 0.114 | 0.224 |
| full-state argmax | 0.066 | 2 | 100 | 0.067 | 0.674 (0.007) | 0.704 | 0.678 (0.006) | 0.692 | 0.125 | 0.224 |
| full-state argmax | 0.066 | 3 | 100 | 0.067 | 0.567 (0.007) | 0.592 | 0.569 (0.007) | 0.581 | 0.103 | 0.225 |
| full-state argmax | 0.066 | 4 | 100 | 0.068 | 0.541 (0.006) | 0.566 | 0.542 (0.006) | 0.554 | 0.093 | 0.222 |
| full-state argmax | 0.0965 | 1 | 100 | 0.097 | 0.989 (0.008) | 1.034 | 0.994 (0.008) | 1.015 | 0.237 | 0.270 |
| full-state argmax | 0.0965 | 1-4 | 100 | 0.097 | 0.584 (0.008) | 0.610 | 0.584 (0.008) | 0.597 | 0.134 | 0.273 |
| full-state argmax | 0.0965 | 2 | 100 | 0.098 | 0.639 (0.006) | 0.668 | 0.640 (0.005) | 0.653 | 0.151 | 0.274 |
| full-state argmax | 0.0965 | 3 | 100 | 0.097 | 0.514 (0.006) | 0.538 | 0.514 (0.006) | 0.525 | 0.120 | 0.276 |
| full-state argmax | 0.0965 | 4 | 100 | 0.098 | 0.483 (0.005) | 0.505 | 0.482 (0.006) | 0.492 | 0.106 | 0.271 |
| full-state argmax | 0.129 | 1 | 100 | 0.129 | 0.992 (0.009) | 1.037 | 0.995 (0.008) | 1.016 | 0.290 | 0.321 |
| full-state argmax | 0.129 | 1-4 | 100 | 0.131 | 0.554 (0.006) | 0.579 | 0.554 (0.006) | 0.565 | 0.157 | 0.325 |
| full-state argmax | 0.129 | 2 | 100 | 0.129 | 0.616 (0.005) | 0.644 | 0.618 (0.005) | 0.631 | 0.177 | 0.323 |
| full-state argmax | 0.129 | 3 | 100 | 0.130 | 0.480 (0.005) | 0.502 | 0.481 (0.005) | 0.491 | 0.138 | 0.328 |
| full-state argmax | 0.129 | 4 | 100 | 0.130 | 0.444 (0.005) | 0.464 | 0.442 (0.004) | 0.451 | 0.118 | 0.320 |
| full-state argmax | 0.229 | 1 | 100 | 0.228 | 0.995 (0.006) | 1.040 | 0.998 (0.006) | 1.019 | 0.437 | 0.461 |
| full-state argmax | 0.229 | 1-4 | 100 | 0.230 | 0.513 (0.005) | 0.536 | 0.512 (0.005) | 0.523 | 0.220 | 0.467 |
| full-state argmax | 0.229 | 2 | 100 | 0.230 | 0.585 (0.005) | 0.612 | 0.585 (0.005) | 0.598 | 0.256 | 0.468 |
| full-state argmax | 0.229 | 3 | 100 | 0.229 | 0.432 (0.004) | 0.451 | 0.431 (0.004) | 0.440 | 0.189 | 0.473 |
| full-state argmax | 0.229 | 4 | 100 | 0.230 | 0.385 (0.004) | 0.402 | 0.382 (0.004) | 0.390 | 0.156 | 0.463 |
| full-state argmax | 0.35 | 1 | 100 | 0.350 | 0.998 (0.004) | 1.043 | 1.000 (0.005) | 1.021 | 0.594 | 0.610 |
| full-state argmax | 0.35 | 1-4 | 100 | 0.350 | 0.498 (0.004) | 0.521 | 0.497 (0.004) | 0.507 | 0.289 | 0.613 |
| full-state argmax | 0.35 | 2 | 100 | 0.349 | 0.576 (0.004) | 0.602 | 0.576 (0.004) | 0.588 | 0.339 | 0.613 |
| full-state argmax | 0.35 | 3 | 100 | 0.351 | 0.412 (0.003) | 0.431 | 0.412 (0.003) | 0.420 | 0.246 | 0.625 |
| full-state argmax | 0.35 | 4 | 100 | 0.351 | 0.358 (0.003) | 0.374 | 0.356 (0.002) | 0.363 | 0.198 | 0.608 |
| soft full-state | 0 | 1 | 100 | 0.000 | 0.993 (0.009) | 1.038 | 0.996 (0.009) | 1.017 | 0.163 | 0.180 |
| soft full-state | 0 | 1-4 | 100 | 0.000 | 0.992 (0.010) | 1.037 | 0.994 (0.009) | 1.015 | 0.163 | 0.180 |
| soft full-state | 0 | 2 | 100 | 0.000 | 0.991 (0.009) | 1.036 | 0.994 (0.010) | 1.015 | 0.163 | 0.180 |
| soft full-state | 0 | 3 | 100 | 0.000 | 0.992 (0.009) | 1.037 | 0.996 (0.010) | 1.017 | 0.163 | 0.180 |
| soft full-state | 0 | 4 | 100 | 0.000 | 0.990 (0.010) | 1.035 | 0.994 (0.009) | 1.015 | 0.163 | 0.180 |
| soft full-state | 0.01 | 1 | 100 | 0.010 | 0.993 (0.010) | 1.038 | 0.996 (0.009) | 1.017 | 0.180 | 0.196 |
| soft full-state | 0.01 | 1-4 | 100 | 0.010 | 0.933 (0.009) | 0.975 | 0.936 (0.009) | 0.956 | 0.169 | 0.196 |
| soft full-state | 0.01 | 2 | 100 | 0.010 | 0.942 (0.009) | 0.985 | 0.944 (0.010) | 0.964 | 0.170 | 0.196 |
| soft full-state | 0.01 | 3 | 100 | 0.010 | 0.924 (0.010) | 0.966 | 0.928 (0.009) | 0.947 | 0.168 | 0.197 |
| soft full-state | 0.01 | 4 | 100 | 0.010 | 0.924 (0.010) | 0.966 | 0.927 (0.009) | 0.946 | 0.166 | 0.196 |
| soft full-state | 0.02 | 1 | 100 | 0.020 | 0.993 (0.009) | 1.038 | 0.996 (0.009) | 1.017 | 0.196 | 0.212 |
| soft full-state | 0.02 | 1-4 | 100 | 0.021 | 0.887 (0.010) | 0.927 | 0.889 (0.009) | 0.908 | 0.175 | 0.213 |
| soft full-state | 0.02 | 2 | 100 | 0.021 | 0.899 (0.010) | 0.940 | 0.902 (0.009) | 0.921 | 0.178 | 0.213 |
| soft full-state | 0.02 | 3 | 100 | 0.020 | 0.867 (0.009) | 0.906 | 0.870 (0.008) | 0.889 | 0.172 | 0.214 |
| soft full-state | 0.02 | 4 | 100 | 0.020 | 0.871 (0.012) | 0.910 | 0.873 (0.011) | 0.891 | 0.169 | 0.211 |
| soft full-state | 0.04 | 1 | 100 | 0.041 | 0.994 (0.009) | 1.040 | 0.997 (0.008) | 1.019 | 0.229 | 0.244 |
| soft full-state | 0.04 | 1-4 | 100 | 0.041 | 0.814 (0.009) | 0.851 | 0.816 (0.008) | 0.833 | 0.187 | 0.246 |
| soft full-state | 0.04 | 2 | 100 | 0.041 | 0.838 (0.007) | 0.876 | 0.840 (0.008) | 0.858 | 0.193 | 0.245 |
| soft full-state | 0.04 | 3 | 100 | 0.041 | 0.779 (0.009) | 0.814 | 0.783 (0.009) | 0.799 | 0.181 | 0.247 |
| soft full-state | 0.04 | 4 | 100 | 0.040 | 0.778 (0.009) | 0.813 | 0.780 (0.010) | 0.796 | 0.174 | 0.243 |
| soft full-state | 0.066 | 1 | 100 | 0.067 | 0.994 (0.008) | 1.039 | 0.996 (0.008) | 1.017 | 0.269 | 0.284 |
| soft full-state | 0.066 | 1-4 | 100 | 0.068 | 0.747 (0.008) | 0.781 | 0.748 (0.008) | 0.764 | 0.201 | 0.286 |
| soft full-state | 0.066 | 2 | 100 | 0.067 | 0.781 (0.007) | 0.816 | 0.782 (0.007) | 0.798 | 0.212 | 0.286 |
| soft full-state | 0.066 | 3 | 100 | 0.066 | 0.706 (0.008) | 0.739 | 0.707 (0.007) | 0.722 | 0.191 | 0.287 |
| soft full-state | 0.066 | 4 | 100 | 0.067 | 0.692 (0.007) | 0.724 | 0.692 (0.008) | 0.707 | 0.182 | 0.284 |
| soft full-state | 0.0965 | 1 | 100 | 0.097 | 0.996 (0.007) | 1.042 | 0.998 (0.007) | 1.019 | 0.315 | 0.329 |
| soft full-state | 0.0965 | 1-4 | 100 | 0.097 | 0.695 (0.007) | 0.727 | 0.696 (0.007) | 0.711 | 0.217 | 0.330 |
| soft full-state | 0.0965 | 2 | 100 | 0.097 | 0.735 (0.007) | 0.768 | 0.737 (0.007) | 0.753 | 0.233 | 0.331 |
| soft full-state | 0.0965 | 3 | 100 | 0.097 | 0.641 (0.007) | 0.670 | 0.641 (0.007) | 0.655 | 0.204 | 0.334 |
| soft full-state | 0.0965 | 4 | 100 | 0.097 | 0.622 (0.006) | 0.650 | 0.622 (0.006) | 0.635 | 0.190 | 0.328 |
| soft full-state | 0.129 | 1 | 100 | 0.129 | 0.996 (0.007) | 1.041 | 0.997 (0.006) | 1.018 | 0.362 | 0.374 |
| soft full-state | 0.129 | 1-4 | 100 | 0.131 | 0.652 (0.007) | 0.682 | 0.653 (0.007) | 0.667 | 0.235 | 0.378 |
| soft full-state | 0.129 | 2 | 100 | 0.130 | 0.701 (0.005) | 0.733 | 0.702 (0.006) | 0.716 | 0.255 | 0.377 |
| soft full-state | 0.129 | 3 | 100 | 0.129 | 0.594 (0.006) | 0.621 | 0.595 (0.006) | 0.608 | 0.217 | 0.381 |
| soft full-state | 0.129 | 4 | 100 | 0.130 | 0.571 (0.007) | 0.596 | 0.570 (0.006) | 0.582 | 0.199 | 0.374 |
| soft full-state | 0.229 | 1 | 100 | 0.227 | 0.998 (0.005) | 1.043 | 0.999 (0.006) | 1.020 | 0.493 | 0.503 |
| soft full-state | 0.229 | 1-4 | 100 | 0.229 | 0.582 (0.005) | 0.609 | 0.582 (0.005) | 0.594 | 0.285 | 0.508 |
| soft full-state | 0.229 | 2 | 100 | 0.229 | 0.643 (0.005) | 0.672 | 0.643 (0.004) | 0.657 | 0.319 | 0.509 |
| soft full-state | 0.229 | 3 | 100 | 0.228 | 0.510 (0.004) | 0.533 | 0.511 (0.005) | 0.521 | 0.256 | 0.514 |
| soft full-state | 0.229 | 4 | 100 | 0.229 | 0.474 (0.005) | 0.495 | 0.473 (0.004) | 0.483 | 0.224 | 0.503 |
| soft full-state | 0.35 | 1 | 100 | 0.350 | 0.999 (0.004) | 1.044 | 0.999 (0.004) | 1.020 | 0.632 | 0.639 |
| soft full-state | 0.35 | 1-4 | 100 | 0.349 | 0.543 (0.004) | 0.568 | 0.543 (0.004) | 0.554 | 0.339 | 0.642 |
| soft full-state | 0.35 | 2 | 100 | 0.348 | 0.613 (0.004) | 0.640 | 0.613 (0.004) | 0.626 | 0.386 | 0.641 |
| soft full-state | 0.35 | 3 | 100 | 0.350 | 0.463 (0.003) | 0.484 | 0.464 (0.004) | 0.473 | 0.298 | 0.652 |
| soft full-state | 0.35 | 4 | 100 | 0.349 | 0.418 (0.004) | 0.437 | 0.417 (0.003) | 0.426 | 0.251 | 0.635 |
| target argmax | 0 | 1 | 100 | 0.000 | 1.003 (0.000) | 1.049 | 0.930 (0.000) | 0.949 | 0.244 | 0.429 |
| target argmax | 0 | 1-4 | 100 | 0.000 | 1.003 (0.000) | 1.049 | 0.930 (0.000) | 0.949 | 0.244 | 0.429 |
| target argmax | 0 | 2 | 100 | 0.000 | 1.003 (0.000) | 1.049 | 0.930 (0.000) | 0.949 | 0.244 | 0.429 |
| target argmax | 0 | 3 | 100 | 0.000 | 1.003 (0.000) | 1.049 | 0.930 (0.000) | 0.949 | 0.244 | 0.429 |
| target argmax | 0 | 4 | 100 | 0.000 | 1.003 (0.000) | 1.049 | 0.930 (0.000) | 0.949 | 0.244 | 0.429 |
| target argmax | 0.01 | 1 | 100 | 0.010 | 1.003 (0.002) | 1.048 | 0.934 (0.002) | 0.953 | 0.259 | 0.440 |
| target argmax | 0.01 | 1-4 | 100 | 0.010 | 0.974 (0.003) | 1.018 | 0.905 (0.002) | 0.924 | 0.249 | 0.439 |
| target argmax | 0.01 | 2 | 100 | 0.010 | 0.977 (0.003) | 1.022 | 0.908 (0.002) | 0.928 | 0.250 | 0.440 |
| target argmax | 0.01 | 3 | 100 | 0.010 | 0.968 (0.003) | 1.012 | 0.900 (0.003) | 0.919 | 0.247 | 0.440 |
| target argmax | 0.01 | 4 | 100 | 0.010 | 0.969 (0.003) | 1.013 | 0.899 (0.003) | 0.918 | 0.246 | 0.439 |
| target argmax | 0.02 | 1 | 100 | 0.021 | 1.003 (0.003) | 1.048 | 0.938 (0.003) | 0.957 | 0.274 | 0.450 |
| target argmax | 0.02 | 1-4 | 100 | 0.021 | 0.946 (0.004) | 0.989 | 0.880 (0.004) | 0.899 | 0.253 | 0.451 |
| target argmax | 0.02 | 2 | 100 | 0.020 | 0.953 (0.003) | 0.996 | 0.888 (0.003) | 0.907 | 0.256 | 0.451 |
| target argmax | 0.02 | 3 | 100 | 0.020 | 0.936 (0.004) | 0.978 | 0.871 (0.003) | 0.890 | 0.250 | 0.451 |
| target argmax | 0.02 | 4 | 100 | 0.019 | 0.938 (0.005) | 0.980 | 0.872 (0.004) | 0.891 | 0.247 | 0.449 |
| target argmax | 0.04 | 1 | 100 | 0.041 | 1.002 (0.004) | 1.047 | 0.944 (0.004) | 0.964 | 0.303 | 0.471 |
| target argmax | 0.04 | 1-4 | 100 | 0.041 | 0.898 (0.005) | 0.939 | 0.841 (0.004) | 0.859 | 0.262 | 0.472 |
| target argmax | 0.04 | 2 | 100 | 0.041 | 0.912 (0.004) | 0.953 | 0.854 (0.003) | 0.872 | 0.268 | 0.472 |
| target argmax | 0.04 | 3 | 100 | 0.041 | 0.878 (0.005) | 0.918 | 0.821 (0.004) | 0.838 | 0.257 | 0.473 |
| target argmax | 0.04 | 4 | 100 | 0.040 | 0.878 (0.005) | 0.917 | 0.819 (0.004) | 0.836 | 0.251 | 0.470 |
| target argmax | 0.066 | 1 | 100 | 0.067 | 1.003 (0.005) | 1.048 | 0.952 (0.004) | 0.972 | 0.339 | 0.497 |
| target argmax | 0.066 | 1-4 | 100 | 0.067 | 0.847 (0.006) | 0.886 | 0.797 (0.005) | 0.814 | 0.273 | 0.499 |
| target argmax | 0.066 | 2 | 100 | 0.067 | 0.868 (0.004) | 0.908 | 0.819 (0.004) | 0.836 | 0.284 | 0.499 |
| target argmax | 0.066 | 3 | 100 | 0.066 | 0.820 (0.005) | 0.857 | 0.771 (0.005) | 0.787 | 0.264 | 0.500 |
| target argmax | 0.066 | 4 | 100 | 0.067 | 0.814 (0.005) | 0.851 | 0.763 (0.005) | 0.779 | 0.255 | 0.497 |
| target argmax | 0.0965 | 1 | 100 | 0.097 | 1.002 (0.005) | 1.048 | 0.959 (0.005) | 0.979 | 0.379 | 0.527 |
| target argmax | 0.0965 | 1-4 | 100 | 0.096 | 0.801 (0.005) | 0.837 | 0.757 (0.005) | 0.773 | 0.286 | 0.528 |
| target argmax | 0.0965 | 2 | 100 | 0.097 | 0.826 (0.004) | 0.864 | 0.784 (0.004) | 0.800 | 0.301 | 0.529 |
| target argmax | 0.0965 | 3 | 100 | 0.097 | 0.762 (0.004) | 0.796 | 0.720 (0.004) | 0.735 | 0.273 | 0.531 |
| target argmax | 0.0965 | 4 | 100 | 0.097 | 0.753 (0.005) | 0.788 | 0.709 (0.005) | 0.724 | 0.260 | 0.526 |
| target argmax | 0.129 | 1 | 100 | 0.129 | 1.002 (0.005) | 1.047 | 0.965 (0.004) | 0.986 | 0.421 | 0.558 |
| target argmax | 0.129 | 1-4 | 100 | 0.130 | 0.757 (0.006) | 0.791 | 0.720 (0.005) | 0.735 | 0.300 | 0.559 |
| target argmax | 0.129 | 2 | 100 | 0.128 | 0.792 (0.005) | 0.828 | 0.755 (0.004) | 0.771 | 0.318 | 0.559 |
| target argmax | 0.129 | 3 | 100 | 0.128 | 0.714 (0.005) | 0.746 | 0.678 (0.005) | 0.692 | 0.283 | 0.562 |
| target argmax | 0.129 | 4 | 100 | 0.128 | 0.702 (0.005) | 0.734 | 0.663 (0.005) | 0.677 | 0.265 | 0.555 |
| target argmax | 0.229 | 1 | 100 | 0.227 | 1.001 (0.005) | 1.046 | 0.978 (0.004) | 0.998 | 0.538 | 0.643 |
| target argmax | 0.229 | 1-4 | 100 | 0.227 | 0.671 (0.005) | 0.701 | 0.646 (0.004) | 0.660 | 0.337 | 0.645 |
| target argmax | 0.229 | 2 | 100 | 0.228 | 0.718 (0.004) | 0.751 | 0.694 (0.004) | 0.709 | 0.370 | 0.647 |
| target argmax | 0.229 | 3 | 100 | 0.226 | 0.611 (0.004) | 0.639 | 0.588 (0.003) | 0.600 | 0.309 | 0.650 |
| target argmax | 0.229 | 4 | 100 | 0.227 | 0.588 (0.004) | 0.615 | 0.561 (0.004) | 0.573 | 0.279 | 0.639 |
| target argmax | 0.35 | 1 | 100 | 0.350 | 1.000 (0.004) | 1.046 | 0.988 (0.004) | 1.009 | 0.662 | 0.734 |
| target argmax | 0.35 | 1-4 | 100 | 0.346 | 0.608 (0.004) | 0.635 | 0.592 (0.004) | 0.605 | 0.377 | 0.732 |
| target argmax | 0.35 | 2 | 100 | 0.347 | 0.667 (0.003) | 0.697 | 0.652 (0.003) | 0.666 | 0.424 | 0.735 |
| target argmax | 0.35 | 3 | 100 | 0.347 | 0.537 (0.003) | 0.561 | 0.522 (0.003) | 0.533 | 0.338 | 0.743 |
| target argmax | 0.35 | 4 | 100 | 0.346 | 0.504 (0.003) | 0.527 | 0.487 (0.003) | 0.497 | 0.293 | 0.724 |

## Error rate in runs that matches the judges

Error rate at which the mean rho_wp (all three) equals the judges' 0.897, and the error rate at which far pairs switch as often as the judges' far pairs (0.180), with rho_wp at that rate (linear interpolation over the error-rate grid; n/a: not reached in the grid).

| labeller | run length | rho_wp without errors | error rate for judges' rho_wp | far switch without errors | error rate for judges' far switch | rho_wp there |
|---|---|---|---|---|---|---|
| full-state argmax | 1 | 0.957 | n/a | 0.108 | 0.041 | 0.980 |
| full-state argmax | 1-4 | 0.957 | 0.006 | 0.108 | 0.040 | 0.691 |
| full-state argmax | 2 | 0.957 | 0.007 | 0.108 | 0.040 | 0.730 |
| full-state argmax | 3 | 0.957 | 0.005 | 0.108 | 0.039 | 0.645 |
| full-state argmax | 4 | 0.957 | 0.005 | 0.108 | 0.041 | 0.625 |
| soft full-state | 1 | 0.993 | n/a | 0.180 | n/a | n/a |
| soft full-state | 1-4 | 0.992 | 0.018 | 0.180 | 0.000 | 0.992 |
| soft full-state | 2 | 0.991 | 0.021 | 0.180 | n/a | n/a |
| soft full-state | 3 | 0.992 | 0.015 | 0.180 | 0.000 | 0.991 |
| soft full-state | 4 | 0.990 | 0.015 | 0.180 | 0.000 | 0.990 |
| target argmax | 1 | 1.003 | n/a | 0.429 | n/a | n/a |
| target argmax | 1-4 | 1.003 | 0.041 | 0.429 | n/a | n/a |
| target argmax | 2 | 1.003 | 0.049 | 0.429 | n/a | n/a |
| target argmax | 3 | 1.003 | 0.034 | 0.429 | n/a | n/a |
| target argmax | 4 | 1.003 | 0.034 | 0.429 | n/a | n/a |

## Part B: the permutation test under the null, and a calibrated test

Rejection = share of null replicates with one-sided p < 0.05 (Clopper-Pearson 95% interval). Calibrated p = (1 + #null rho_wp <= judges') / (R + 1); z = (judges' - null mean) / null sd.

Judges' far switch rate: 0.180; adjacent: 0.109.

| null model | reps | null far / adjacent switch | permutation test rejects [CI] | MH test rejects [CI] | null rho_wp all three mean (sd) | null 5% quantile | calibrated p | z vs null | calibrated effect [CI] | same, cosine cells [CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| full-state argmax, error rate 0.02, runs 1 | 100 | 0.144 / 0.104 | 0.66 [0.56, 0.75] | 0.69 [0.59, 0.78] | 0.973 (0.009) | 0.959 | 0.0099 | -8.9 | 0.922 [0.894, 0.950] | 0.837 [0.809, 0.864] |
| full-state argmax, error rate 0.0396, runs 1-4 (far switching matched) | 100 | 0.180 / 0.095 | 1.00 [0.96, 1.00] | 1.00 [0.96, 1.00] | 0.692 (0.010) | 0.676 | 1.0000 | 21.5 | 1.296 [1.249, 1.346] | 1.185 [1.140, 1.232] |
| full-state argmax, error rate 0.0965, runs 1-4 | 100 | 0.272 / 0.134 | 1.00 [0.96, 1.00] | 1.00 [0.96, 1.00] | 0.583 (0.007) | 0.572 | 1.0000 | 43.2 | 1.537 [1.480, 1.592] | 1.415 [1.363, 1.467] |
| soft full-state, error rate 0.0001, runs 1-4 (far switching matched) | 100 | 0.180 / 0.163 | 0.16 [0.09, 0.25] | 0.13 [0.07, 0.21] | 0.991 (0.009) | 0.975 | 0.0099 | -11.0 | 0.904 [0.877, 0.933] | 0.831 [0.803, 0.858] |
| soft full-state, error rate 0.02, runs 1 | 100 | 0.213 / 0.197 | 0.06 [0.02, 0.13] | 0.14 [0.08, 0.22] | 0.994 (0.008) | 0.980 | 0.0099 | -11.9 | 0.902 [0.876, 0.929] | 0.828 [0.802, 0.854] |
| soft full-state, error rate 0.0965, runs 1-4 | 100 | 0.330 / 0.217 | 1.00 [0.96, 1.00] | 1.00 [0.96, 1.00] | 0.695 (0.007) | 0.685 | 1.0000 | 30.2 | 1.291 [1.250, 1.331] | 1.186 [1.147, 1.228] |
| target argmax, error rate 0.02, runs 1 | 100 | 0.450 / 0.274 | 0.00 [0.00, 0.04] | 0.00 [0.00, 0.04] | 1.003 (0.003) | 0.999 | 0.0099 | -36.2 | 0.894 [0.870, 0.917] | 0.880 [0.856, 0.905] |
| target argmax, error rate 0.0965, runs 1-4 | 100 | 0.528 / 0.286 | 1.00 [0.96, 1.00] | 1.00 [0.96, 1.00] | 0.801 (0.006) | 0.793 | 1.0000 | 17.1 | 1.119 [1.088, 1.153] | 1.091 [1.057, 1.124] |

## Notes

- The content of every synthetic label is a function of its own goal (or a draw from a distribution that is), so no synthetic labeller has an order effect in its content; any rho_wp below the content-only value comes from the error runs (or, for the deterministic labellers, from what the similarity cells fail to match).
- The error rate is the share of labelled steps inside an error run; a run's wrong area is held for the whole run. Real judge errors may be partly independent and partly persistent; these runs put the whole error budget into runs, an upper end for how much persistence can do at a given rate.
- The gold accuracy is measured on whole problems (statements), not on proof steps, so the implied step error rate is a rough guide; the expert's 0.771 step agreement with the consensus gives the 0.229 sensitivity.
- The calibrated test's p-value is bounded below by 1 / (R + 1) with R replicates; the z against the null distribution gives a scale beyond that.
- The calibrated effect's interval combines the proof bootstrap of the judges' ratio with a random null replicate per bootstrap draw.

# Persistent judge errors without order, and a calibrated test of the order effect

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`. 91050 consensus-labelled steps of 7781 pilot proofs, 515906 pairs (lag 1-10). Part A: 100 replicates per cell, no permutations. Part B: 100 replicates per null model, 200 stratified permutations each. Judges' intervals: 2000 bootstrap resamples over proofs. Seed 0.

## Headline

- Error rate 0.1185, run length 1: rho_wp (all three measures) 0.990 to 1.002 over the three goal-only labellers (calibrated 1.035 to 1.048); cosine cells 0.964 to 0.998.
- Error rate 0.1185, run length 1-4: rho_wp (all three measures) 0.562 to 0.772 over the three goal-only labellers (calibrated 0.588 to 0.807); cosine cells 0.563 to 0.732.
- Error rate 0.1185, run length 4: rho_wp (all three measures) 0.455 to 0.719 over the three goal-only labellers (calibrated 0.475 to 0.751); cosine cells 0.453 to 0.678.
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
- Error rates: gold-implied 0.1185, gold interval ends 0.086 and 0.154, expert step disagreement 0.229, stress value 0.35.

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
| full-state argmax | 0.086 | 1 | 100 | 0.087 | 0.988 (0.007) | 1.033 | 0.994 (0.007) | 1.015 | 0.220 | 0.255 |
| full-state argmax | 0.086 | 1-4 | 100 | 0.086 | 0.596 (0.007) | 0.623 | 0.597 (0.007) | 0.610 | 0.127 | 0.255 |
| full-state argmax | 0.086 | 2 | 100 | 0.087 | 0.650 (0.006) | 0.679 | 0.653 (0.007) | 0.666 | 0.141 | 0.256 |
| full-state argmax | 0.086 | 3 | 100 | 0.087 | 0.528 (0.006) | 0.552 | 0.529 (0.006) | 0.540 | 0.115 | 0.260 |
| full-state argmax | 0.086 | 4 | 100 | 0.087 | 0.500 (0.006) | 0.522 | 0.499 (0.007) | 0.510 | 0.101 | 0.255 |
| full-state argmax | 0.1185 | 1 | 100 | 0.119 | 0.990 (0.008) | 1.035 | 0.995 (0.008) | 1.016 | 0.273 | 0.304 |
| full-state argmax | 0.1185 | 1-4 | 100 | 0.120 | 0.562 (0.006) | 0.588 | 0.563 (0.006) | 0.575 | 0.149 | 0.308 |
| full-state argmax | 0.1185 | 2 | 100 | 0.119 | 0.622 (0.006) | 0.651 | 0.623 (0.006) | 0.636 | 0.168 | 0.307 |
| full-state argmax | 0.1185 | 3 | 100 | 0.119 | 0.490 (0.005) | 0.512 | 0.491 (0.005) | 0.501 | 0.132 | 0.311 |
| full-state argmax | 0.1185 | 4 | 100 | 0.120 | 0.455 (0.005) | 0.475 | 0.453 (0.005) | 0.463 | 0.114 | 0.305 |
| full-state argmax | 0.154 | 1 | 100 | 0.155 | 0.993 (0.007) | 1.038 | 0.996 (0.007) | 1.017 | 0.329 | 0.358 |
| full-state argmax | 0.154 | 1-4 | 100 | 0.156 | 0.539 (0.006) | 0.563 | 0.538 (0.006) | 0.549 | 0.173 | 0.363 |
| full-state argmax | 0.154 | 2 | 100 | 0.155 | 0.604 (0.005) | 0.631 | 0.605 (0.005) | 0.618 | 0.197 | 0.362 |
| full-state argmax | 0.154 | 3 | 100 | 0.155 | 0.462 (0.005) | 0.483 | 0.462 (0.004) | 0.472 | 0.151 | 0.367 |
| full-state argmax | 0.154 | 4 | 100 | 0.156 | 0.422 (0.005) | 0.441 | 0.420 (0.004) | 0.429 | 0.128 | 0.360 |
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
| soft full-state | 0.086 | 1 | 100 | 0.087 | 0.997 (0.008) | 1.042 | 0.998 (0.007) | 1.019 | 0.300 | 0.314 |
| soft full-state | 0.086 | 1-4 | 100 | 0.087 | 0.712 (0.007) | 0.744 | 0.714 (0.008) | 0.729 | 0.212 | 0.315 |
| soft full-state | 0.086 | 2 | 100 | 0.086 | 0.750 (0.007) | 0.784 | 0.751 (0.007) | 0.767 | 0.225 | 0.315 |
| soft full-state | 0.086 | 3 | 100 | 0.087 | 0.660 (0.007) | 0.690 | 0.661 (0.007) | 0.675 | 0.200 | 0.318 |
| soft full-state | 0.086 | 4 | 100 | 0.087 | 0.644 (0.008) | 0.674 | 0.644 (0.007) | 0.658 | 0.187 | 0.313 |
| soft full-state | 0.1185 | 1 | 100 | 0.119 | 0.996 (0.007) | 1.042 | 0.998 (0.007) | 1.019 | 0.347 | 0.360 |
| soft full-state | 0.1185 | 1-4 | 100 | 0.120 | 0.664 (0.007) | 0.694 | 0.665 (0.006) | 0.679 | 0.230 | 0.363 |
| soft full-state | 0.1185 | 2 | 100 | 0.119 | 0.711 (0.006) | 0.743 | 0.712 (0.006) | 0.727 | 0.248 | 0.363 |
| soft full-state | 0.1185 | 3 | 100 | 0.119 | 0.607 (0.006) | 0.635 | 0.609 (0.006) | 0.621 | 0.213 | 0.366 |
| soft full-state | 0.1185 | 4 | 100 | 0.119 | 0.585 (0.007) | 0.612 | 0.585 (0.007) | 0.598 | 0.196 | 0.360 |
| soft full-state | 0.154 | 1 | 100 | 0.154 | 0.997 (0.007) | 1.043 | 0.998 (0.006) | 1.019 | 0.397 | 0.408 |
| soft full-state | 0.154 | 1-4 | 100 | 0.156 | 0.629 (0.006) | 0.658 | 0.629 (0.006) | 0.643 | 0.248 | 0.413 |
| soft full-state | 0.154 | 2 | 100 | 0.155 | 0.681 (0.005) | 0.712 | 0.682 (0.005) | 0.696 | 0.272 | 0.412 |
| soft full-state | 0.154 | 3 | 100 | 0.154 | 0.566 (0.006) | 0.592 | 0.566 (0.005) | 0.578 | 0.228 | 0.417 |
| soft full-state | 0.154 | 4 | 100 | 0.156 | 0.536 (0.006) | 0.561 | 0.536 (0.006) | 0.548 | 0.206 | 0.410 |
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
| target argmax | 0.086 | 1 | 100 | 0.087 | 1.003 (0.005) | 1.048 | 0.957 (0.004) | 0.977 | 0.366 | 0.517 |
| target argmax | 0.086 | 1-4 | 100 | 0.086 | 0.816 (0.005) | 0.854 | 0.771 (0.005) | 0.787 | 0.281 | 0.517 |
| target argmax | 0.086 | 2 | 100 | 0.086 | 0.840 (0.004) | 0.879 | 0.795 (0.003) | 0.812 | 0.295 | 0.518 |
| target argmax | 0.086 | 3 | 100 | 0.086 | 0.780 (0.005) | 0.816 | 0.735 (0.005) | 0.751 | 0.270 | 0.520 |
| target argmax | 0.086 | 4 | 100 | 0.086 | 0.774 (0.006) | 0.809 | 0.727 (0.005) | 0.743 | 0.258 | 0.515 |
| target argmax | 0.1185 | 1 | 100 | 0.119 | 1.002 (0.004) | 1.048 | 0.964 (0.004) | 0.985 | 0.408 | 0.548 |
| target argmax | 0.1185 | 1-4 | 100 | 0.119 | 0.772 (0.005) | 0.807 | 0.732 (0.004) | 0.748 | 0.295 | 0.549 |
| target argmax | 0.1185 | 2 | 100 | 0.119 | 0.801 (0.004) | 0.837 | 0.763 (0.004) | 0.779 | 0.313 | 0.550 |
| target argmax | 0.1185 | 3 | 100 | 0.117 | 0.729 (0.005) | 0.763 | 0.691 (0.005) | 0.706 | 0.279 | 0.551 |
| target argmax | 0.1185 | 4 | 100 | 0.118 | 0.719 (0.005) | 0.751 | 0.678 (0.005) | 0.692 | 0.263 | 0.545 |
| target argmax | 0.154 | 1 | 100 | 0.154 | 1.002 (0.005) | 1.047 | 0.968 (0.005) | 0.989 | 0.453 | 0.580 |
| target argmax | 0.154 | 1-4 | 100 | 0.155 | 0.731 (0.005) | 0.764 | 0.698 (0.005) | 0.713 | 0.310 | 0.582 |
| target argmax | 0.154 | 2 | 100 | 0.154 | 0.769 (0.004) | 0.803 | 0.736 (0.004) | 0.751 | 0.332 | 0.583 |
| target argmax | 0.154 | 3 | 100 | 0.153 | 0.683 (0.005) | 0.714 | 0.650 (0.004) | 0.664 | 0.290 | 0.585 |
| target argmax | 0.154 | 4 | 100 | 0.154 | 0.666 (0.005) | 0.697 | 0.632 (0.004) | 0.645 | 0.268 | 0.578 |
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
| full-state argmax | 4 | 0.957 | 0.005 | 0.108 | 0.041 | 0.626 |
| soft full-state | 1 | 0.993 | n/a | 0.180 | n/a | n/a |
| soft full-state | 1-4 | 0.992 | 0.018 | 0.180 | 0.000 | 0.992 |
| soft full-state | 2 | 0.991 | 0.021 | 0.180 | n/a | n/a |
| soft full-state | 3 | 0.992 | 0.015 | 0.180 | 0.000 | 0.991 |
| soft full-state | 4 | 0.990 | 0.015 | 0.180 | 0.000 | 0.990 |
| target argmax | 1 | 1.003 | n/a | 0.429 | n/a | n/a |
| target argmax | 1-4 | 1.003 | 0.041 | 0.429 | n/a | n/a |
| target argmax | 2 | 1.003 | 0.050 | 0.429 | n/a | n/a |
| target argmax | 3 | 1.003 | 0.034 | 0.429 | n/a | n/a |
| target argmax | 4 | 1.003 | 0.034 | 0.429 | n/a | n/a |

## Part B: the permutation test under the null, and a calibrated test

Rejection = share of null replicates with one-sided p < 0.05 (Clopper-Pearson 95% interval). Calibrated p = (1 + #null rho_wp <= judges') / (R + 1); z = (judges' - null mean) / null sd.

Judges' far switch rate: 0.180; adjacent: 0.109.

| null model | reps | null far / adjacent switch | permutation test rejects [CI] | MH test rejects [CI] | null rho_wp all three mean (sd) | null 5% quantile | calibrated p | z vs null | calibrated effect [CI] | same, cosine cells [CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| full-state argmax, error rate 0.02, runs 1 | 100 | 0.144 / 0.104 | 0.66 [0.56, 0.75] | 0.69 [0.59, 0.78] | 0.973 (0.009) | 0.959 | 0.0099 | -8.9 | 0.922 [0.894, 0.950] | 0.837 [0.809, 0.864] |
| full-state argmax, error rate 0.0396, runs 1-4 (far switching matched) | 100 | 0.180 / 0.095 | 1.00 [0.96, 1.00] | 1.00 [0.96, 1.00] | 0.692 (0.010) | 0.676 | 1.0000 | 21.5 | 1.296 [1.249, 1.346] | 1.185 [1.140, 1.232] |
| full-state argmax, error rate 0.1185, runs 1-4 | 100 | 0.308 / 0.149 | 1.00 [0.96, 1.00] | 1.00 [0.96, 1.00] | 0.562 (0.006) | 0.553 | 1.0000 | 59.4 | 1.596 [1.546, 1.648] | 1.469 [1.421, 1.519] |
| soft full-state, error rate 0.0001, runs 1-4 (far switching matched) | 100 | 0.180 / 0.163 | 0.16 [0.09, 0.25] | 0.13 [0.07, 0.21] | 0.991 (0.009) | 0.975 | 0.0099 | -11.0 | 0.904 [0.877, 0.933] | 0.831 [0.803, 0.858] |
| soft full-state, error rate 0.02, runs 1 | 100 | 0.213 / 0.197 | 0.06 [0.02, 0.13] | 0.14 [0.08, 0.22] | 0.994 (0.008) | 0.980 | 0.0099 | -11.9 | 0.902 [0.876, 0.929] | 0.828 [0.802, 0.854] |
| soft full-state, error rate 0.1185, runs 1-4 | 100 | 0.363 / 0.230 | 1.00 [0.96, 1.00] | 1.00 [0.96, 1.00] | 0.665 (0.006) | 0.654 | 1.0000 | 36.1 | 1.348 [1.304, 1.391] | 1.241 [1.204, 1.281] |
| target argmax, error rate 0.02, runs 1 | 100 | 0.450 / 0.274 | 0.00 [0.00, 0.04] | 0.00 [0.00, 0.04] | 1.003 (0.003) | 0.999 | 0.0099 | -36.2 | 0.894 [0.870, 0.917] | 0.880 [0.856, 0.905] |
| target argmax, error rate 0.1185, runs 1-4 | 100 | 0.549 / 0.295 | 1.00 [0.96, 1.00] | 1.00 [0.96, 1.00] | 0.771 (0.005) | 0.761 | 1.0000 | 24.7 | 1.164 [1.130, 1.197] | 1.129 [1.095, 1.163] |

## Notes

- The content of every synthetic label is a function of its own goal (or a draw from a distribution that is), so no synthetic labeller has an order effect in its content; any rho_wp below the content-only value comes from the error runs (or, for the deterministic labellers, from what the similarity cells fail to match).
- The error rate is the share of labelled steps inside an error run; a run's wrong area is held for the whole run. Real judge errors may be partly independent and partly persistent; these runs put the whole error budget into runs, an upper end for how much persistence can do at a given rate.
- The gold accuracy is measured on whole problems (statements), not on proof steps, so the implied step error rate is a rough guide; the expert's 0.771 step agreement with the consensus gives the 0.229 sensitivity.
- The calibrated test's p-value is bounded below by 1 / (R + 1) with R replicates; the z against the null distribution gives a scale beyond that.
- The calibrated effect's interval combines the proof bootstrap of the judges' ratio with a random null replicate per bootstrap draw.

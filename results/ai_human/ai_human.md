# AI-written against human-written projects

Primary label source for the verdict: **judge**. Intervals: 95% bootstrap (2000 resamples); ratio = mean switch rate / mean shuffle (below 1 = ordered).

## judge areas

| project | group | proofs | median length | switches/move | shuffle | ratio [95% CI] | excess [95% CI] | has switch |
|---|---|---|---|---|---|---|---|---|
| Euler | AI-written | 585 | 4 | 0.178 | 0.216 | 0.826 [0.782, 0.867] | -0.038 [-0.047, -0.028] | 0.36 |
| Navier–Stokes | AI-written | 1505 | 4 | 0.151 | 0.188 | 0.801 [0.772, 0.829] | -0.037 [-0.043, -0.032] | 0.33 |
| Carleson | Human-written | 1562 | 6 | 0.166 | 0.249 | 0.668 [0.645, 0.691] | -0.082 [-0.089, -0.075] | 0.50 |
| PFR | Human-written | 636 | 7 | 0.242 | 0.352 | 0.689 [0.661, 0.715] | -0.110 [-0.121, -0.098] | 0.62 |
| PNT+ | Human-written | 1311 | 7 | 0.173 | 0.252 | 0.687 [0.663, 0.713] | -0.079 [-0.086, -0.071] | 0.51 |
| Sphere packing (human) | Human-written | 495 | 5 | 0.177 | 0.240 | 0.739 [0.699, 0.776] | -0.063 [-0.074, -0.052] | 0.46 |

- **AI − human, plain**: ratio 0.814 vs 0.695, difference 0.120 [0.077, 0.161] (90%: [0.083, 0.154]); excess difference 0.046 [0.029, 0.064]. Equivalent within ±0.05: no.
- **AI − human, length adjusted**: ratio 0.751 vs 0.720, difference 0.031 [-0.001, 0.065] (90%: [0.004, 0.060]); excess difference 0.019 [0.006, 0.034]. Equivalent within ±0.05: no.
- **Project-label permutation** (length adjusted): p = 0.067 over 15 relabellings (exact); smallest attainable p = 0.067.
- Proof-level permutation within length bins (secondary): excess difference 0.046, p = 0.000 (6094 proofs).


## premise areas (exact steps)

| project | group | proofs | median length | switches/move | shuffle | ratio [95% CI] | excess [95% CI] | has switch |
|---|---|---|---|---|---|---|---|---|
| Euler | AI-written | 4105 | 3 | 0.456 | 0.500 | 0.912 [0.904, 0.920] | -0.044 [-0.048, -0.040] | 0.69 |
| Navier–Stokes | AI-written | 8417 | 3 | 0.378 | 0.424 | 0.891 [0.885, 0.898] | -0.046 [-0.049, -0.043] | 0.59 |
| Carleson | Human-written | 1228 | 5 | 0.465 | 0.522 | 0.891 [0.876, 0.906] | -0.057 [-0.065, -0.049] | 0.75 |
| PFR | Human-written | 475 | 5 | 0.452 | 0.500 | 0.905 [0.879, 0.931] | -0.048 [-0.060, -0.035] | 0.76 |
| PNT+ | Human-written | 1112 | 5 | 0.479 | 0.547 | 0.875 [0.859, 0.890] | -0.069 [-0.077, -0.060] | 0.78 |
| Sphere packing (human) | Human-written | 361 | 4 | 0.539 | 0.579 | 0.931 [0.905, 0.956] | -0.040 [-0.055, -0.025] | 0.77 |
| Riemann hypothesis | Mixed (RH) | 10168 | 5 | 0.456 | 0.527 | 0.865 [0.860, 0.870] | -0.071 [-0.074, -0.068] | 0.77 |

- **AI − human, plain**: ratio 0.902 vs 0.901, difference 0.001 [-0.027, 0.029] (90%: [-0.022, 0.025]); excess difference 0.008 [-0.004, 0.020]. Equivalent within ±0.05: yes.
- **AI − human, length adjusted**: ratio 0.871 vs 0.915, difference -0.043 [-0.068, -0.018] (90%: [-0.064, -0.022]); excess difference -0.016 [-0.025, -0.007]. Equivalent within ±0.05: no.
- **Project-label permutation** (length adjusted): p = 0.067 over 15 relabellings (exact); smallest attainable p = 0.067.
- Proof-level permutation within length bins (secondary): excess difference 0.012, p = 1.000 (15698 proofs).


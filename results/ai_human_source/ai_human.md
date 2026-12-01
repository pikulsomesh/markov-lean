# AI-written against human-written projects

Primary label source for the verdict: **premise_proxy**. Intervals: 95% bootstrap (2000 resamples); ratio = mean switch rate / mean shuffle (below 1 = ordered).

## premise areas (source proxy)

| project | group | proofs | median length | switches/move | shuffle | ratio [95% CI] | excess [95% CI] | has switch |
|---|---|---|---|---|---|---|---|---|
| Euler | AI-written | 2219 | 3 | 0.493 | 0.506 | 0.974 [0.964, 0.983] | -0.013 [-0.018, -0.009] | 0.62 |
| Navier–Stokes | AI-written | 5133 | 3 | 0.470 | 0.490 | 0.959 [0.953, 0.966] | -0.020 [-0.023, -0.017] | 0.62 |
| Sphere packing (Math Inc) | AI-written | 506 | 5 | 0.574 | 0.605 | 0.948 [0.930, 0.966] | -0.032 [-0.043, -0.021] | 0.83 |
| LeanAPAP | Human-written | 77 | 3 | 0.607 | 0.602 | 1.007 [0.958, 1.057] | 0.004 [-0.025, 0.034] | 0.71 |
| Carleson | Human-written | 954 | 4 | 0.492 | 0.527 | 0.934 [0.918, 0.950] | -0.035 [-0.043, -0.026] | 0.72 |
| FLT regular | Human-written | 98 | 4 | 0.543 | 0.560 | 0.969 [0.920, 1.017] | -0.017 [-0.045, 0.009] | 0.79 |
| PFR | Human-written | 356 | 4 | 0.473 | 0.486 | 0.974 [0.943, 1.003] | -0.013 [-0.028, 0.001] | 0.72 |
| PNT+ | Human-written | 959 | 4 | 0.534 | 0.555 | 0.963 [0.947, 0.978] | -0.021 [-0.029, -0.012] | 0.77 |
| Sphere eversion | Human-written | 195 | 3 | 0.429 | 0.453 | 0.946 [0.914, 0.980] | -0.024 [-0.039, -0.009] | 0.61 |
| Sphere packing (human) | Human-written | 259 | 3 | 0.607 | 0.629 | 0.965 [0.941, 0.988] | -0.022 [-0.037, -0.007] | 0.79 |
| Riemann hypothesis | Mixed (RH) | 6861 | 3 | 0.589 | 0.611 | 0.964 [0.959, 0.969] | -0.022 [-0.025, -0.019] | 0.77 |

- **AI − human, plain**: ratio 0.959 vs 0.967, difference -0.007 [-0.031, 0.018] (90%: [-0.028, 0.014]); excess difference -0.003 [-0.018, 0.010]. Equivalent within ±0.05: yes.
- **AI − human, length adjusted**: ratio 0.958 vs 0.968, difference -0.010 [-0.034, 0.012] (90%: [-0.030, 0.008]); excess difference -0.005 [-0.017, 0.005]. Equivalent within ±0.05: yes.
- **Project-label permutation** (length adjusted): p = 0.458 over 120 relabellings (exact); smallest attainable p = 0.008.
- Proof-level permutation within length bins (secondary): excess difference 0.005, p = 0.997 (10756 proofs).

- **Matched pair Sphere packing (human) vs Sphere packing (Math Inc)**: ratio 0.965 vs 0.948; excess difference -0.009 [-0.028, 0.009], p = 0.347; 57 theorems with the same name, paired excess difference 0.006 [-0.028, 0.042], sign-flip p = 0.733.

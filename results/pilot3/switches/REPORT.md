# Within-proof area switching

Run `results/pilot3`. 1000 draws per null, 2000 bootstrap resamples over proofs, seed 0. Two-sided permutation p-values; intervals are 95% percentile bootstraps.

## Judge MSC

7781 proofs, 91050 area-labelled steps, 39 areas (145 proofs with under two labelled steps dropped). Source: consensus of claude-haiku-5-5 and claude-sonnet-5-5.
Noise floor epsilon = 0.147 (1 - sqrt(step agreement 0.727) of claude-haiku-5-5 vs claude-sonnet-5-5).

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) | Folder pool mean (p) | Noise floor mean (p) |
|---|---|---|---|---|---|
| Proofs with a switch | 0.359 [0.348, 0.370] | fixed by the null | 0.493 (0.0020) | 0.881 (0.0020) | 0.769 (0.0020) |
| Switches per move | 0.115 [0.111, 0.119] | 0.162 (0.0020) | 0.112 (0.0819) | 0.545 (0.0020) | 0.272 (0.0020) |
| Mean dwell (steps) | 8.328 [8.181, 8.479] | 8.014 (0.0020) | 7.138 (0.0020) | 2.764 (0.0020) | 3.982 (0.0020) |
| Share off main area | 0.107 [0.103, 0.110] | fixed by the null | 0.165 (0.0020) | 0.368 (0.0020) | 0.147 (0.0020) |

Switch rate by folder (shuffle null, Holm across folders):

| folder | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| Algebra | 657 | 0.063 [0.053, 0.075] | 0.090 | -0.027 [-0.033, -0.020] | 0.0420 |
| AlgebraicGeometry | 120 | 0.138 [0.110, 0.170] | 0.218 | -0.079 [-0.103, -0.056] | 0.0420 |
| AlgebraicTopology | 40 | 0.061 [0.026, 0.104] | 0.111 | -0.050 [-0.086, -0.017] | 0.0420 |
| Analysis | 1115 | 0.206 [0.193, 0.220] | 0.278 | -0.072 [-0.079, -0.065] | 0.0420 |
| CategoryTheory | 428 | 0.016 [0.009, 0.024] | 0.023 | -0.007 [-0.012, -0.003] | 0.0420 |
| Combinatorics | 238 | 0.076 [0.058, 0.095] | 0.116 | -0.040 [-0.053, -0.029] | 0.0420 |
| Computability | 97 | 0.017 [0.007, 0.028] | 0.035 | -0.019 [-0.035, -0.005] | 0.0420 |
| Data | 727 | 0.054 [0.044, 0.064] | 0.080 | -0.026 [-0.033, -0.020] | 0.0420 |
| FieldTheory | 139 | 0.089 [0.063, 0.119] | 0.126 | -0.036 [-0.052, -0.021] | 0.0420 |
| Geometry | 147 | 0.142 [0.108, 0.177] | 0.208 | -0.066 [-0.089, -0.043] | 0.0420 |
| GroupTheory | 263 | 0.086 [0.067, 0.107] | 0.115 | -0.029 [-0.039, -0.018] | 0.0420 |
| LinearAlgebra | 340 | 0.130 [0.109, 0.155] | 0.178 | -0.048 [-0.059, -0.036] | 0.0420 |
| MeasureTheory | 856 | 0.172 [0.158, 0.185] | 0.240 | -0.069 [-0.077, -0.060] | 0.0420 |
| ModelTheory | 51 | 0.013 [0.000, 0.034] | 0.011 | 0.002 [0.000, 0.006] | 0.8492 |
| NumberTheory | 536 | 0.163 [0.145, 0.181] | 0.224 | -0.061 [-0.072, -0.051] | 0.0420 |
| Order | 171 | 0.051 [0.033, 0.071] | 0.082 | -0.031 [-0.046, -0.017] | 0.0420 |
| Probability | 223 | 0.238 [0.211, 0.265] | 0.354 | -0.116 [-0.133, -0.097] | 0.0420 |
| RingTheory | 681 | 0.078 [0.067, 0.090] | 0.114 | -0.036 [-0.044, -0.028] | 0.0420 |
| SetTheory | 159 | 0.038 [0.021, 0.057] | 0.056 | -0.018 [-0.030, -0.008] | 0.0420 |
| Topology | 585 | 0.119 [0.105, 0.134] | 0.169 | -0.050 [-0.060, -0.042] | 0.0420 |
| other | 208 | 0.061 [0.039, 0.084] | 0.081 | -0.021 [-0.031, -0.011] | 0.0420 |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 344 | 0.160 [0.128, 0.195] | 0.171 | -0.011 [-0.019, -0.003] | 0.0240 |
| 4-7 | 1679 | 0.166 [0.155, 0.177] | 0.215 | -0.049 [-0.054, -0.043] | 0.0100 |
| 8-15 | 4186 | 0.091 [0.086, 0.096] | 0.129 | -0.037 [-0.040, -0.034] | 0.0100 |
| 16-31 | 1335 | 0.112 [0.104, 0.121] | 0.188 | -0.075 [-0.081, -0.069] | 0.0100 |
| 32+ | 237 | 0.118 [0.100, 0.139] | 0.211 | -0.093 [-0.109, -0.077] | 0.0100 |

## Macrostate

8423 proofs, 128559 area-labelled steps, 10 areas (0 proofs with under two labelled steps dropped). Source: macrostate.
No noise rate for this source, so the noise-floor null was skipped.

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) | Folder pool mean (p) |
|---|---|---|---|---|
| Proofs with a switch | 0.005 [0.004, 0.007] | fixed by the null | 0.009 (0.0020) | 0.275 (0.0020) |
| Switches per move | 0.001 [0.001, 0.001] | 0.002 (0.0020) | 0.001 (0.0140) | 0.064 (0.0020) |
| Mean dwell (steps) | 15.206 [14.968, 15.437] | 15.196 (0.0020) | 15.145 (0.0020) | 11.498 (0.0020) |
| Share off main area | 0.001 [0.001, 0.001] | fixed by the null | 0.002 (0.0020) | 0.035 (0.0020) |

Switch rate by folder (shuffle null, Holm across folders):

| folder | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| Algebra | 762 | 0.001 [0.000, 0.001] | 0.002 | -0.001 [-0.003, 0.000] | 0.0420 |
| AlgebraicGeometry | 121 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| AlgebraicTopology | 46 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| Analysis | 1180 | 0.002 [0.001, 0.003] | 0.004 | -0.002 [-0.003, -0.001] | 0.0420 |
| CategoryTheory | 430 | 0.002 [0.000, 0.005] | 0.003 | -0.001 [-0.002, 0.000] | 0.7033 |
| Combinatorics | 249 | 0.004 [0.001, 0.009] | 0.009 | -0.005 [-0.009, -0.001] | 0.0420 |
| Computability | 123 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| Data | 864 | 0.000 [0.000, 0.001] | 0.000 | -0.000 [-0.000, 0.000] | 1.0000 |
| FieldTheory | 143 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| Geometry | 170 | 0.001 [0.000, 0.003] | 0.002 | -0.001 [-0.002, 0.000] | 1.0000 |
| GroupTheory | 268 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| LinearAlgebra | 425 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| MeasureTheory | 867 | 0.001 [0.000, 0.002] | 0.002 | -0.001 [-0.002, -0.000] | 0.0420 |
| ModelTheory | 51 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| NumberTheory | 560 | 0.001 [0.000, 0.002] | 0.002 | -0.001 [-0.002, -0.000] | 0.0420 |
| Order | 190 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| Probability | 225 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| RingTheory | 728 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| SetTheory | 175 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| Topology | 613 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |
| other | 233 | 0.000 [0.000, 0.000] | 0.000 | 0.000 [0.000, 0.000] | 1.0000 |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 8-15 | 5865 | 0.001 [0.001, 0.001] | 0.002 | -0.001 [-0.001, -0.000] | 0.0060 |
| 16-31 | 2036 | 0.001 [0.000, 0.001] | 0.001 | -0.001 [-0.001, -0.000] | 0.0060 |
| 32+ | 522 | 0.001 [0.000, 0.001] | 0.002 | -0.001 [-0.003, -0.000] | 0.0060 |

## What each null tests

- **Shuffle**: each proof's own areas in random order. Keeps composition, so share off main area is fixed; a switch rate below it means areas come in runs (segments), not flicker.
- **Markov**: first-order chain per Mathlib folder, started at the observed first area. A share of proofs with a switch below it means switching is concentrated in a minority of proofs.
- **Folder pool**: steps dealt out at random across proofs of one Mathlib folder. Switching far below it means proofs keep to an area beyond what their folder explains.
- **Noise floor**: a proof that never moves, seen through a labeller that errs with probability epsilon. Share off main area above it means movement beyond label noise.

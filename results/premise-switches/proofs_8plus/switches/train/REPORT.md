# Within-proof area switching

Run `premise labels, train`. 1000 draws per null, 2000 bootstrap resamples over proofs, seed 0. Two-sided permutation p-values; intervals are 95% percentile bootstraps.

## Premise MSC

6662 proofs, 37560 area-labelled steps, 29 areas (940 proofs with under two labelled steps dropped). Source: majority MSC area of the step's premises (all resolver tiers, glue folders ignored); steps without one dropped.
Noise floor epsilon = 0.250 (mean share of a step's premises outside its majority area (steps with 2+ premises)).

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) | Folder pool mean (p) | Noise floor mean (p) |
|---|---|---|---|---|---|
| Proofs with a switch | 0.654 [0.643, 0.665] | fixed by the null | 0.738 (0.0020) | 0.886 (0.0020) | 0.711 (0.0020) |
| Switches per move | 0.421 [0.412, 0.430] | 0.431 (0.0020) | 0.437 (0.0020) | 0.704 (0.0020) | 0.433 (0.0080) |
| Mean dwell (steps) | 2.407 [2.360, 2.457] | 2.376 (0.0020) | 2.131 (0.0020) | 1.483 (0.0020) | 2.246 (0.0020) |
| Share off main area | 0.267 [0.261, 0.272] | fixed by the null | 0.332 (0.0020) | 0.447 (0.0020) | 0.241 (0.0020) |

Switch rate by folder (shuffle null, Holm across folders):

| folder | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| Algebra | 595 | 0.387 [0.357, 0.416] | 0.395 | -0.009 [-0.019, 0.002] | 1.0000 |
| AlgebraicGeometry | 98 | 0.499 [0.426, 0.573] | 0.512 | -0.013 [-0.040, 0.013] | 1.0000 |
| AlgebraicTopology | 30 | 0.366 [0.256, 0.485] | 0.388 | -0.023 [-0.072, 0.031] | 1.0000 |
| Analysis | 1023 | 0.594 [0.572, 0.615] | 0.600 | -0.006 [-0.015, 0.002] | 1.0000 |
| CategoryTheory | 248 | 0.117 [0.084, 0.152] | 0.121 | -0.004 [-0.014, 0.006] | 1.0000 |
| Combinatorics | 186 | 0.339 [0.292, 0.390] | 0.362 | -0.023 [-0.041, -0.005] | 0.2398 |
| Computability | 96 | 0.322 [0.263, 0.384] | 0.353 | -0.031 [-0.060, -0.004] | 0.2398 |
| Data | 548 | 0.240 [0.213, 0.269] | 0.251 | -0.011 [-0.020, -0.002] | 0.4076 |
| FieldTheory | 135 | 0.494 [0.440, 0.546] | 0.513 | -0.019 [-0.042, 0.003] | 1.0000 |
| Geometry | 131 | 0.510 [0.444, 0.573] | 0.536 | -0.026 [-0.050, -0.002] | 0.4476 |
| GroupTheory | 218 | 0.391 [0.341, 0.441] | 0.384 | 0.007 [-0.010, 0.024] | 1.0000 |
| LinearAlgebra | 379 | 0.403 [0.369, 0.440] | 0.416 | -0.013 [-0.024, -0.001] | 0.5395 |
| MeasureTheory | 786 | 0.402 [0.376, 0.427] | 0.406 | -0.004 [-0.013, 0.005] | 1.0000 |
| ModelTheory | 35 | 0.362 [0.227, 0.508] | 0.378 | -0.016 [-0.067, 0.035] | 1.0000 |
| NumberTheory | 513 | 0.489 [0.459, 0.519] | 0.495 | -0.006 [-0.018, 0.006] | 1.0000 |
| Order | 102 | 0.369 [0.298, 0.439] | 0.391 | -0.022 [-0.043, -0.002] | 1.0000 |
| Probability | 193 | 0.531 [0.481, 0.586] | 0.542 | -0.010 [-0.032, 0.013] | 1.0000 |
| RingTheory | 669 | 0.495 [0.469, 0.521] | 0.509 | -0.013 [-0.023, -0.003] | 0.2877 |
| SetTheory | 148 | 0.301 [0.245, 0.356] | 0.314 | -0.013 [-0.032, 0.005] | 1.0000 |
| Topology | 418 | 0.381 [0.344, 0.416] | 0.399 | -0.019 [-0.030, -0.008] | 0.0839 |
| other | 111 | 0.235 [0.168, 0.303] | 0.230 | 0.006 [-0.010, 0.021] | 1.0000 |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 2357 | 0.367 [0.350, 0.384] | 0.371 | -0.004 [-0.008, 0.000] | 0.0819 |
| 4-7 | 2924 | 0.429 [0.417, 0.442] | 0.437 | -0.008 [-0.013, -0.003] | 0.0120 |
| 8-15 | 1158 | 0.496 [0.480, 0.511] | 0.515 | -0.019 [-0.026, -0.013] | 0.0100 |
| 16-31 | 206 | 0.496 [0.463, 0.525] | 0.544 | -0.049 [-0.062, -0.035] | 0.0100 |
| 32+ | 17 | 0.481 [0.370, 0.589] | 0.521 | -0.040 [-0.077, -0.004] | 0.0120 |

## Premise (carried)

7535 proofs, 102239 area-labelled steps, 29 areas (67 proofs with under two labelled steps dropped). Source: as premise, with unlabelled steps carrying the previous step's area.
Noise floor epsilon = 0.250 (mean share of a step's premises outside its majority area (steps with 2+ premises)).

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) | Folder pool mean (p) | Noise floor mean (p) |
|---|---|---|---|---|---|
| Proofs with a switch | 0.578 [0.567, 0.589] | fixed by the null | 0.679 (0.0020) | 0.971 (0.0020) | 0.919 (0.0020) |
| Switches per move | 0.140 [0.137, 0.144] | 0.290 (0.0020) | 0.145 (0.0060) | 0.705 (0.0020) | 0.433 (0.0020) |
| Mean dwell (steps) | 6.648 [6.525, 6.769] | 5.481 (0.0020) | 5.868 (0.0020) | 1.612 (0.0020) | 2.556 (0.0020) |
| Share off main area | 0.204 [0.200, 0.210] | fixed by the null | 0.258 (0.0020) | 0.501 (0.0020) | 0.249 (0.0020) |

Switch rate by folder (shuffle null, Holm across folders):

| folder | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| Algebra | 688 | 0.136 [0.124, 0.149] | 0.260 | -0.124 [-0.136, -0.113] | 0.0420 |
| AlgebraicGeometry | 114 | 0.139 [0.112, 0.168] | 0.333 | -0.193 [-0.228, -0.159] | 0.0420 |
| AlgebraicTopology | 36 | 0.098 [0.061, 0.141] | 0.234 | -0.135 [-0.193, -0.082] | 0.0420 |
| Analysis | 1124 | 0.193 [0.184, 0.203] | 0.411 | -0.218 [-0.229, -0.208] | 0.0420 |
| CategoryTheory | 332 | 0.023 [0.016, 0.031] | 0.066 | -0.043 [-0.056, -0.031] | 0.0420 |
| Combinatorics | 220 | 0.098 [0.081, 0.116] | 0.226 | -0.128 [-0.151, -0.106] | 0.0420 |
| Computability | 108 | 0.084 [0.064, 0.103] | 0.228 | -0.145 [-0.179, -0.112] | 0.0420 |
| Data | 664 | 0.077 [0.067, 0.088] | 0.154 | -0.076 [-0.087, -0.066] | 0.0420 |
| FieldTheory | 140 | 0.236 [0.206, 0.269] | 0.413 | -0.177 [-0.203, -0.152] | 0.0420 |
| Geometry | 154 | 0.114 [0.093, 0.138] | 0.318 | -0.204 [-0.236, -0.171] | 0.0420 |
| GroupTheory | 246 | 0.138 [0.118, 0.159] | 0.250 | -0.111 [-0.130, -0.093] | 0.0420 |
| LinearAlgebra | 411 | 0.145 [0.131, 0.161] | 0.287 | -0.141 [-0.157, -0.126] | 0.0420 |
| MeasureTheory | 843 | 0.128 [0.118, 0.138] | 0.285 | -0.157 [-0.169, -0.146] | 0.0420 |
| ModelTheory | 45 | 0.075 [0.040, 0.116] | 0.205 | -0.130 [-0.191, -0.073] | 0.0420 |
| NumberTheory | 544 | 0.198 [0.185, 0.214] | 0.378 | -0.180 [-0.195, -0.166] | 0.0420 |
| Order | 143 | 0.074 [0.057, 0.091] | 0.181 | -0.107 [-0.131, -0.084] | 0.0420 |
| Probability | 213 | 0.160 [0.140, 0.181] | 0.362 | -0.203 [-0.227, -0.178] | 0.0420 |
| RingTheory | 708 | 0.216 [0.202, 0.229] | 0.396 | -0.181 [-0.193, -0.168] | 0.0420 |
| SetTheory | 161 | 0.093 [0.074, 0.115] | 0.202 | -0.110 [-0.135, -0.083] | 0.0420 |
| Topology | 513 | 0.098 [0.086, 0.111] | 0.233 | -0.135 [-0.151, -0.119] | 0.0420 |
| other | 128 | 0.096 [0.067, 0.130] | 0.167 | -0.071 [-0.094, -0.048] | 0.0420 |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 205 | 0.088 [0.056, 0.124] | 0.099 | -0.011 [-0.019, -0.005] | 0.0260 |
| 4-7 | 1507 | 0.114 [0.105, 0.123] | 0.186 | -0.072 [-0.078, -0.065] | 0.0100 |
| 8-15 | 3932 | 0.145 [0.140, 0.150] | 0.283 | -0.138 [-0.143, -0.133] | 0.0100 |
| 16-31 | 1465 | 0.160 [0.153, 0.167] | 0.389 | -0.229 [-0.238, -0.220] | 0.0100 |
| 32+ | 426 | 0.150 [0.141, 0.160] | 0.473 | -0.322 [-0.341, -0.306] | 0.0100 |

## Premise (strict)

4777 proofs, 19350 area-labelled steps, 29 areas (1626 proofs with under two labelled steps dropped). Source: as premise, premises resolved by exact or own-namespace name only.
Noise floor epsilon = 0.182 (mean share of a step's premises outside its majority area (steps with 2+ premises)).

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) | Folder pool mean (p) | Noise floor mean (p) |
|---|---|---|---|---|---|
| Proofs with a switch | 0.435 [0.421, 0.449] | fixed by the null | 0.501 (0.0020) | 0.731 (0.0020) | 0.509 (0.0020) |
| Switches per move | 0.292 [0.281, 0.302] | 0.295 (0.0360) | 0.300 (0.0480) | 0.579 (0.0020) | 0.328 (0.0020) |
| Mean dwell (steps) | 2.630 [2.568, 2.693] | 2.621 (0.0080) | 2.432 (0.0020) | 1.757 (0.0020) | 2.399 (0.0020) |
| Share off main area | 0.169 [0.163, 0.176] | fixed by the null | 0.206 (0.0020) | 0.339 (0.0020) | 0.175 (0.0779) |

Switch rate by folder (shuffle null, Holm across folders):

| folder | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| Algebra | 446 | 0.233 [0.200, 0.267] | 0.237 | -0.003 [-0.012, 0.006] | 1.0000 |
| AlgebraicGeometry | 76 | 0.355 [0.260, 0.451] | 0.355 | 0.000 [-0.021, 0.019] | 1.0000 |
| Analysis | 760 | 0.451 [0.423, 0.480] | 0.451 | -0.001 [-0.010, 0.009] | 1.0000 |
| CategoryTheory | 174 | 0.023 [0.006, 0.045] | 0.025 | -0.002 [-0.006, 0.002] | 1.0000 |
| Combinatorics | 119 | 0.165 [0.111, 0.227] | 0.171 | -0.005 [-0.019, 0.009] | 1.0000 |
| Computability | 67 | 0.229 [0.149, 0.310] | 0.257 | -0.028 [-0.057, 0.002] | 0.5435 |
| Data | 351 | 0.129 [0.101, 0.160] | 0.125 | 0.004 [-0.004, 0.014] | 1.0000 |
| FieldTheory | 106 | 0.419 [0.346, 0.496] | 0.416 | 0.003 [-0.019, 0.028] | 1.0000 |
| Geometry | 96 | 0.436 [0.350, 0.524] | 0.443 | -0.007 [-0.032, 0.018] | 1.0000 |
| GroupTheory | 156 | 0.182 [0.132, 0.235] | 0.181 | 0.001 [-0.013, 0.015] | 1.0000 |
| LinearAlgebra | 257 | 0.228 [0.184, 0.272] | 0.233 | -0.005 [-0.018, 0.008] | 1.0000 |
| MeasureTheory | 639 | 0.227 [0.200, 0.253] | 0.227 | -0.001 [-0.008, 0.006] | 1.0000 |
| NumberTheory | 410 | 0.415 [0.379, 0.453] | 0.413 | 0.003 [-0.010, 0.015] | 1.0000 |
| Order | 44 | 0.189 [0.089, 0.301] | 0.186 | 0.004 [-0.018, 0.026] | 1.0000 |
| Probability | 146 | 0.389 [0.326, 0.453] | 0.413 | -0.024 [-0.043, -0.004] | 0.5395 |
| RingTheory | 505 | 0.405 [0.370, 0.438] | 0.415 | -0.010 [-0.021, 0.001] | 1.0000 |
| SetTheory | 117 | 0.103 [0.059, 0.149] | 0.098 | 0.004 [-0.011, 0.021] | 1.0000 |
| Topology | 245 | 0.185 [0.145, 0.227] | 0.199 | -0.014 [-0.025, -0.003] | 0.3037 |
| other | 63 | 0.301 [0.206, 0.399] | 0.311 | -0.010 [-0.040, 0.020] | 1.0000 |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 2645 | 0.261 [0.245, 0.277] | 0.263 | -0.002 [-0.005, 0.001] | 0.7313 |
| 4-7 | 1719 | 0.326 [0.310, 0.343] | 0.329 | -0.003 [-0.009, 0.003] | 0.7313 |
| 8-15 | 383 | 0.345 [0.315, 0.374] | 0.353 | -0.009 [-0.018, 0.001] | 0.3676 |
| 16-31 | 27 | 0.312 [0.214, 0.412] | 0.369 | -0.057 [-0.099, -0.013] | 0.0100 |
| 32+ | 3 | 0.071 [0.000, 0.212] | 0.074 | -0.003 [-0.010, 0.000] | 0.9211 |

## Premise (with glue)

7180 proofs, 44297 area-labelled steps, 29 areas (731 proofs with under two labelled steps dropped). Source: as premise, with glue folders (logic, sets, basic order and intervals, Fin, Fintype, List, ordered-ring inequalities, basic group and ring identities) kept.
Noise floor epsilon = 0.290 (mean share of a step's premises outside its majority area (steps with 2+ premises)).

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) | Folder pool mean (p) | Noise floor mean (p) |
|---|---|---|---|---|---|
| Proofs with a switch | 0.744 [0.734, 0.754] | fixed by the null | 0.819 (0.0020) | 0.931 (0.0020) | 0.783 (0.0020) |
| Switches per move | 0.489 [0.481, 0.497] | 0.502 (0.0020) | 0.507 (0.0020) | 0.763 (0.0020) | 0.488 (0.8292) |
| Mean dwell (steps) | 2.156 [2.115, 2.200] | 2.122 (0.0020) | 1.917 (0.0020) | 1.352 (0.0020) | 2.078 (0.0020) |
| Share off main area | 0.319 [0.314, 0.324] | fixed by the null | 0.394 (0.0020) | 0.502 (0.0020) | 0.279 (0.0020) |

Switch rate by folder (shuffle null, Holm across folders):

| folder | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| Algebra | 648 | 0.444 [0.417, 0.472] | 0.454 | -0.010 [-0.021, 0.000] | 0.6953 |
| AlgebraicGeometry | 102 | 0.574 [0.505, 0.641] | 0.596 | -0.022 [-0.050, 0.006] | 1.0000 |
| AlgebraicTopology | 37 | 0.328 [0.234, 0.431] | 0.355 | -0.027 [-0.064, 0.015] | 1.0000 |
| Analysis | 1074 | 0.645 [0.626, 0.664] | 0.659 | -0.014 [-0.022, -0.006] | 0.0719 |
| CategoryTheory | 258 | 0.158 [0.122, 0.196] | 0.163 | -0.004 [-0.015, 0.006] | 1.0000 |
| Combinatorics | 209 | 0.474 [0.428, 0.522] | 0.484 | -0.010 [-0.029, 0.010] | 1.0000 |
| Computability | 105 | 0.406 [0.349, 0.462] | 0.441 | -0.035 [-0.063, -0.006] | 0.1019 |
| Data | 652 | 0.334 [0.306, 0.362] | 0.337 | -0.004 [-0.013, 0.006] | 1.0000 |
| FieldTheory | 138 | 0.539 [0.491, 0.589] | 0.568 | -0.029 [-0.053, -0.005] | 0.3357 |
| Geometry | 141 | 0.567 [0.511, 0.625] | 0.605 | -0.038 [-0.061, -0.013] | 0.0420 |
| GroupTheory | 245 | 0.459 [0.418, 0.501] | 0.465 | -0.006 [-0.024, 0.010] | 1.0000 |
| LinearAlgebra | 387 | 0.464 [0.426, 0.500] | 0.483 | -0.018 [-0.032, -0.006] | 0.1279 |
| MeasureTheory | 811 | 0.479 [0.456, 0.503] | 0.488 | -0.009 [-0.018, 0.001] | 0.6234 |
| ModelTheory | 42 | 0.412 [0.300, 0.520] | 0.469 | -0.057 [-0.096, -0.018] | 0.1279 |
| NumberTheory | 535 | 0.589 [0.562, 0.613] | 0.593 | -0.004 [-0.016, 0.009] | 1.0000 |
| Order | 138 | 0.486 [0.418, 0.553] | 0.481 | 0.006 [-0.015, 0.026] | 1.0000 |
| Probability | 211 | 0.606 [0.561, 0.650] | 0.615 | -0.010 [-0.031, 0.011] | 1.0000 |
| RingTheory | 684 | 0.551 [0.526, 0.576] | 0.568 | -0.018 [-0.028, -0.007] | 0.0420 |
| SetTheory | 159 | 0.328 [0.276, 0.382] | 0.336 | -0.008 [-0.026, 0.011] | 1.0000 |
| Topology | 474 | 0.469 [0.437, 0.502] | 0.494 | -0.025 [-0.037, -0.013] | 0.0420 |
| other | 130 | 0.359 [0.294, 0.425] | 0.363 | -0.004 [-0.026, 0.018] | 1.0000 |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 2129 | 0.423 [0.404, 0.442] | 0.429 | -0.005 [-0.010, -0.000] | 0.0519 |
| 4-7 | 3284 | 0.493 [0.481, 0.504] | 0.504 | -0.011 [-0.017, -0.006] | 0.0100 |
| 8-15 | 1446 | 0.559 [0.546, 0.573] | 0.579 | -0.020 [-0.027, -0.014] | 0.0100 |
| 16-31 | 291 | 0.575 [0.549, 0.598] | 0.619 | -0.044 [-0.056, -0.033] | 0.0100 |
| 32+ | 30 | 0.548 [0.469, 0.615] | 0.617 | -0.069 [-0.100, -0.037] | 0.0100 |

## Premise folder

6539 proofs, 35584 area-labelled steps, 23 areas (1024 proofs with under two labelled steps dropped). Source: majority top-level Mathlib folder of the premises, no MSC table.
Noise floor epsilon = 0.243 (mean share of a step's premises outside its majority area (steps with 2+ premises)).

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) | Folder pool mean (p) | Noise floor mean (p) |
|---|---|---|---|---|---|
| Proofs with a switch | 0.663 [0.651, 0.674] | fixed by the null | 0.728 (0.0020) | 0.837 (0.0020) | 0.691 (0.0020) |
| Switches per move | 0.425 [0.416, 0.435] | 0.435 (0.0020) | 0.438 (0.0040) | 0.627 (0.0020) | 0.419 (0.1459) |
| Mean dwell (steps) | 2.338 [2.290, 2.389] | 2.315 (0.0020) | 2.115 (0.0020) | 1.648 (0.0020) | 2.278 (0.0020) |
| Share off main area | 0.267 [0.261, 0.272] | fixed by the null | 0.317 (0.0020) | 0.388 (0.0020) | 0.233 (0.0020) |

Switch rate by folder (shuffle null, Holm across folders):

| folder | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| Algebra | 585 | 0.344 [0.316, 0.372] | 0.354 | -0.010 [-0.020, -0.000] | 0.6114 |
| AlgebraicGeometry | 99 | 0.496 [0.420, 0.574] | 0.501 | -0.004 [-0.026, 0.018] | 1.0000 |
| AlgebraicTopology | 30 | 0.382 [0.267, 0.512] | 0.393 | -0.010 [-0.054, 0.043] | 1.0000 |
| Analysis | 1021 | 0.524 [0.502, 0.547] | 0.529 | -0.004 [-0.013, 0.004] | 1.0000 |
| CategoryTheory | 235 | 0.148 [0.111, 0.188] | 0.158 | -0.011 [-0.021, -0.000] | 0.6114 |
| Combinatorics | 177 | 0.459 [0.411, 0.507] | 0.483 | -0.025 [-0.045, -0.004] | 0.3197 |
| Computability | 89 | 0.267 [0.207, 0.335] | 0.300 | -0.032 [-0.065, -0.000] | 0.3796 |
| Data | 531 | 0.180 [0.153, 0.207] | 0.187 | -0.007 [-0.014, 0.000] | 0.8951 |
| FieldTheory | 135 | 0.583 [0.530, 0.635] | 0.590 | -0.007 [-0.034, 0.020] | 1.0000 |
| Geometry | 132 | 0.515 [0.449, 0.584] | 0.532 | -0.017 [-0.042, 0.008] | 1.0000 |
| GroupTheory | 213 | 0.436 [0.385, 0.489] | 0.425 | 0.011 [-0.007, 0.030] | 1.0000 |
| LinearAlgebra | 351 | 0.479 [0.440, 0.516] | 0.493 | -0.014 [-0.027, -0.001] | 0.7193 |
| MeasureTheory | 778 | 0.436 [0.411, 0.463] | 0.449 | -0.013 [-0.022, -0.003] | 0.1259 |
| ModelTheory | 35 | 0.402 [0.272, 0.542] | 0.432 | -0.030 [-0.078, 0.016] | 1.0000 |
| NumberTheory | 511 | 0.580 [0.552, 0.607] | 0.587 | -0.008 [-0.021, 0.005] | 1.0000 |
| Order | 95 | 0.387 [0.315, 0.463] | 0.409 | -0.022 [-0.045, 0.001] | 1.0000 |
| Probability | 188 | 0.552 [0.502, 0.602] | 0.561 | -0.009 [-0.032, 0.013] | 1.0000 |
| RingTheory | 662 | 0.470 [0.444, 0.497] | 0.475 | -0.005 [-0.016, 0.005] | 1.0000 |
| SetTheory | 148 | 0.313 [0.258, 0.371] | 0.324 | -0.010 [-0.028, 0.008] | 1.0000 |
| Topology | 411 | 0.413 [0.377, 0.452] | 0.429 | -0.016 [-0.029, -0.005] | 0.3796 |
| other | 113 | 0.213 [0.150, 0.281] | 0.217 | -0.004 [-0.023, 0.014] | 1.0000 |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 2418 | 0.378 [0.360, 0.396] | 0.381 | -0.004 [-0.008, 0.001] | 0.2238 |
| 4-7 | 2848 | 0.433 [0.421, 0.445] | 0.443 | -0.010 [-0.016, -0.005] | 0.0120 |
| 8-15 | 1089 | 0.500 [0.483, 0.515] | 0.514 | -0.014 [-0.022, -0.006] | 0.0100 |
| 16-31 | 172 | 0.505 [0.472, 0.538] | 0.551 | -0.047 [-0.062, -0.031] | 0.0100 |
| 32+ | 12 | 0.465 [0.315, 0.599] | 0.463 | 0.002 [-0.044, 0.042] | 0.9331 |

## What each null tests

- **Shuffle**: each proof's own areas in random order. Keeps composition, so share off main area is fixed; a switch rate below it means areas come in runs (segments), not flicker.
- **Markov**: first-order chain per Mathlib folder, started at the observed first area. A share of proofs with a switch below it means switching is concentrated in a minority of proofs.
- **Folder pool**: steps dealt out at random across proofs of one Mathlib folder. Switching far below it means proofs keep to an area beyond what their folder explains.
- **Noise floor**: a proof that never moves, seen through a labeller that errs with probability epsilon. Share off main area above it means movement beyond label noise.

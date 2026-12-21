# Area paths of saved proof-search attempts

Runs: /home/claude/data/search/results/mac_overnight_b64, /home/claude/data/search/results/mac_overnight. 1,913 attempts {'minif2f': 1484, 'putnam': 429}, solved share {'minif2f': 0.464, 'putnam': 0.014}, 31,446 search-tree nodes. Free labels only. Intervals: 95% bootstrap over theorems (2000 resamples). Confident = classifier top probability >= 0.5. Generated 2026-12-10 22:16 UTC.

## 1. Label check

| distinct states | classifier p quartiles | confident share | constants share |
|---|---|---|---|
| search: minif2f (5,797) | 0.21, 0.31, 0.52 | 0.259 | 0.128 |
| search: putnam (1,300) | 0.32, 0.45, 0.58 | 0.392 | 0.484 |
| human (Mathlib) (4,486) | 0.47, 0.63, 0.76 | 0.713 | 0.749 |

Raw classifier switch rate per edge:

| group | edges | share keeping the target | switch, target kept | switch, target changed | changed minus kept |
|---|---|---|---|---|---|
| search: minif2f | 26,580 | 0.763 | 0.199 [0.162, 0.240] | 0.136 [0.101, 0.173] | -0.063 [-0.113, -0.015] |
| search: putnam | 2,953 | 0.514 | 0.081 [0.045, 0.126] | 0.097 [0.054, 0.144] | +0.016 [-0.042, 0.074] |
| human (Mathlib) | 3,514 | 0.264 | 0.037 [0.023, 0.053] | 0.066 [0.049, 0.084] | +0.029 [0.011, 0.047] |

## 2. Movement (confident labels)

| group | n | share spanning 2+ areas, or switch rate |
|---|---|---|
| search: minif2f failed | 326 attempts | 0.000 [0.000, 0.000] |
| search: minif2f solved | 81 attempts | 0.000 [0.000, 0.000] |
| search: putnam failed | 203 attempts | 0.025 [0.000, 0.060] |
| search: putnam solved | 3 attempts | 0.000 [0.000, 0.000] |
| search: minif2f edges | 6,792 edges | 0.000 [0.000, 0.000] |
| search: putnam edges | 1,034 edges | 0.003 [0.000, 0.010] |
| human (Mathlib) proofs | 742 proofs | 0.020 [0.011, 0.031] |
| human (Mathlib) proofs, 1 to 6 tactics | 599 proofs | 0.010 [0.003, 0.018] |
| human (Mathlib) edges | 2,406 edges | 0.005 [0.002, 0.009] |

### 3. Stall or wander, first 4 expansions (confident labels)

833 miniF2F attempts still open (638 end unsolved, 195 solved later), 123 theorems.

| measure | failed | solved | failed minus solved |
|---|---|---|---|
| share off the root area | 0.000 | 0.000 | +0.000 [0.000, 0.000] |
| distinct areas | 1.000 | 1.000 | +0.000 [0.000, 0.000] |
| share in modal area | 1.000 | 1.000 | +0.000 [0.000, 0.000] |
| edge switch rate | 0.000 | 0.000 | +0.000 [0.000, 0.000] |
| longest single-area run (share) | 1.000 | 1.000 | +0.000 [0.000, 0.000] |

### 3. Stall or wander, first 8 expansions (confident labels)

614 miniF2F attempts still open (580 end unsolved, 34 solved later), 90 theorems.

| measure | failed | solved | failed minus solved |
|---|---|---|---|
| share off the root area | 0.000 | 0.000 | +0.000 [0.000, 0.000] |
| distinct areas | 1.000 | 1.000 | +0.000 [0.000, 0.000] |
| share in modal area | 1.000 | 1.000 | +0.000 [0.000, 0.000] |
| edge switch rate | 0.000 | 0.000 | +0.000 [0.000, 0.000] |
| longest single-area run (share) | 1.000 | 1.000 | +0.000 [0.000, 0.000] |

## 2. Movement (constants labels)

| group | n | share spanning 2+ areas, or switch rate |
|---|---|---|
| search: minif2f failed | 211 attempts | 0.095 [0.019, 0.194] |
| search: minif2f solved | 41 attempts | 0.000 [0.000, 0.000] |
| search: putnam failed | 243 attempts | 0.037 [0.000, 0.086] |
| search: putnam solved | 0 attempts | n/a |
| search: minif2f edges | 3,397 edges | 0.014 [0.002, 0.034] |
| search: putnam edges | 1,366 edges | 0.027 [0.003, 0.058] |
| human (Mathlib) proofs | 681 proofs | 0.057 [0.040, 0.075] |
| human (Mathlib) proofs, 1 to 6 tactics | 546 proofs | 0.029 [0.016, 0.044] |
| human (Mathlib) edges | 2,682 edges | 0.027 [0.017, 0.038] |

### 3. Stall or wander, first 4 expansions (constants labels)

833 miniF2F attempts still open (638 end unsolved, 195 solved later), 123 theorems.

| measure | failed | solved | failed minus solved |
|---|---|---|---|
| share off the root area | 0.052 | 0.000 | +0.052 [0.000, 0.175] |
| distinct areas | 1.047 | 1.000 | +0.047 [0.000, 0.153] |
| share in modal area | 0.988 | 1.000 | -0.012 [-0.038, 0.000] |
| edge switch rate | 0.032 | 0.000 | +0.032 [0.000, 0.102] |
| longest single-area run (share) | 0.988 | 1.000 | -0.012 [-0.038, 0.000] |

### 3. Stall or wander, first 8 expansions (constants labels)

614 miniF2F attempts still open (580 end unsolved, 34 solved later), 90 theorems.

| measure | failed | solved | failed minus solved |
|---|---|---|---|
| share off the root area | 0.074 | 0.000 | +0.074 [0.000, 0.227] |
| distinct areas | 1.080 | 1.000 | +0.080 [0.000, 0.230] |
| share in modal area | 0.990 | 1.000 | -0.010 [-0.029, 0.000] |
| edge switch rate | 0.030 | 0.000 | +0.030 [0.000, 0.092] |
| longest single-area run (share) | 0.990 | 1.000 | -0.010 [-0.029, 0.000] |

## 4. How much the area priors changed the search

| run / benchmark / condition (vs language model alone) | theorems | identical expansion sequence | theorems with 4+ expansions | identical, 4+ | median first difference |
|---|---|---|---|---|---|
| mac_overnight/minif2f/area_l0.3 | 212 | 0.660 [0.594, 0.726] | 130 | 0.446 [0.362, 0.538] | 5.0 |
| mac_overnight/minif2f/random_l0.3 | 212 | 0.571 [0.505, 0.637] | 130 | 0.315 [0.238, 0.392] | 4.0 |
| mac_overnight/putnam/area_l0.3 | 143 | 0.720 [0.650, 0.790] | 61 | 0.393 [0.279, 0.508] | 5.5 |
| mac_overnight/putnam/random_l0.3 | 143 | 0.713 [0.636, 0.783] | 61 | 0.377 [0.262, 0.508] | 4.0 |
| mac_overnight_b64/minif2f/area_l0.3 | 212 | 0.599 [0.528, 0.665] | 131 | 0.351 [0.267, 0.435] | 5.0 |
| mac_overnight_b64/minif2f/classifier_l0.3 | 212 | 0.599 [0.533, 0.665] | 131 | 0.351 [0.267, 0.435] | 6.0 |
| mac_overnight_b64/minif2f/random_l0.3 | 212 | 0.528 [0.462, 0.594] | 131 | 0.252 [0.176, 0.328] | 4.0 |

## 5. Early signal of failure after 4 expansions (confident labels; AUROC for ending unsolved)

833 miniF2F attempts still open, 638 end unsolved.

| predictor | AUROC |
|---|---|
| depth reached | 0.511 [0.412, 0.616] |
| share of tactics Lean rejected | 0.683 [0.572, 0.788] |
| mean LM log-probability | 0.468 [0.364, 0.584] |
| tactics tried | 0.486 [0.365, 0.594] |
| search model | 0.624 [0.506, 0.744] |
| area features | constant over these attempts (no area change); not modelled |

## 5. Early signal of failure after 8 expansions (confident labels; AUROC for ending unsolved)

614 miniF2F attempts still open, 580 end unsolved.

| predictor | AUROC |
|---|---|
| depth reached | 0.397 [0.235, 0.630] |
| share of tactics Lean rejected | 0.578 [0.410, 0.801] |
| mean LM log-probability | 0.503 [0.334, 0.693] |
| tactics tried | 0.466 [0.293, 0.648] |
| search model | 0.483 [0.341, 0.663] |
| area features | constant over these attempts (no area change); not modelled |

## 5. Early signal of failure after 4 expansions (constants labels; AUROC for ending unsolved)

833 miniF2F attempts still open, 638 end unsolved.

| predictor | AUROC |
|---|---|
| depth reached | 0.511 [0.412, 0.616] |
| share of tactics Lean rejected | 0.683 [0.572, 0.788] |
| mean LM log-probability | 0.468 [0.364, 0.584] |
| tactics tried | 0.486 [0.365, 0.594] |
| share off the root area | 0.526 [0.500, 0.585] |
| distinct areas | 0.524 [0.500, 0.578] |
| share in modal area | 0.476 [0.422, 0.500] |
| edge switch rate | 0.524 [0.500, 0.578] |
| longest single-area run (share) | 0.476 [0.422, 0.500] |
| search model | 0.624 [0.506, 0.744] |
| search + area model | 0.624 [0.506, 0.746] |
| gain from area features | 0.001 [-0.003, 0.004] |

## 5. Early signal of failure after 8 expansions (constants labels; AUROC for ending unsolved)

614 miniF2F attempts still open, 580 end unsolved.

| predictor | AUROC |
|---|---|
| depth reached | 0.397 [0.235, 0.630] |
| share of tactics Lean rejected | 0.578 [0.410, 0.801] |
| mean LM log-probability | 0.503 [0.334, 0.693] |
| tactics tried | 0.466 [0.293, 0.648] |
| share off the root area | 0.545 [0.500, 0.625] |
| distinct areas | 0.540 [0.500, 0.613] |
| share in modal area | 0.460 [0.387, 0.500] |
| edge switch rate | 0.540 [0.500, 0.613] |
| longest single-area run (share) | 0.460 [0.387, 0.500] |
| search model | 0.483 [0.341, 0.663] |
| search + area model | 0.488 [0.348, 0.671] |
| gain from area features | 0.005 [-0.006, 0.019] |

## 6. Judge labels on the four-expansion windows

Free NVIDIA judges, one request per distinct window (attempts with identical windows share one). Majority = area a strict majority of judges gave.

| judge | windows (distinct) | judged share of nodes | switch, target kept | switch, target changed | 2+ areas, ends unsolved | 2+ areas, solved later |
|---|---|---|---|---|---|---|
| nemotron | 833 (162) | 1.000 | 0.026 [0.007, 0.050] (1802) | 0.050 [0.012, 0.106] (697) | 0.080 [0.029, 0.138] | 0.062 [0.000, 0.154] |
| step | 833 (162) | 0.998 | 0.018 [0.003, 0.038] (1796) | 0.000 [0.000, 0.000] (697) | 0.035 [0.008, 0.073] | 0.000 [0.000, 0.000] |
| majority | 833 (162) | 0.612 | 0.000 [0.000, 0.000] (1039) | 0.000 [0.000, 0.000] (466) | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |

Judge agreement on the windows both answered (majority is defined only where they agree):

| judges | windows | same window area | same step area |
|---|---|---|---|
| nemotron vs step | 161 | 0.640 [0.545, 0.726] | 0.616 [0.523, 0.702] |

Each judge against its own rerun (same prompt, temperature 0), windows answered in both:

| judge | windows | same window area | same step area |
|---|---|---|---|
| step | 130 | 0.969 | 0.960 |

Rough reference, same judges on human proofs (research-project case labels, first 4 steps; the judge saw the whole proof):

| judge | proofs | projects | 2+ areas | switch per edge |
|---|---|---|---|---|
| nemotron | 532 | carleson, pnt, sphere_packing | 0.265 [0.229, 0.303] | 0.134 [0.113, 0.156] |
| step | 462 | carleson, pnt, sphere_packing | 0.147 [0.117, 0.180] | 0.056 [0.043, 0.069] |

### nemotron: stall or wander and early signal (first 4 expansions)

| measure | ends unsolved | solved later | difference | AUROC for ending unsolved |
|---|---|---|---|---|
| share off the root area | 0.031 | 0.021 | +0.011 [-0.026, 0.045] | 0.510 [0.456, 0.554] |
| distinct areas | 1.080 | 1.062 | +0.018 [-0.090, 0.109] | 0.509 [0.455, 0.554] |
| share in modal area | 0.976 | 0.985 | -0.008 [-0.034, 0.020] | 0.490 [0.446, 0.544] |
| edge switch rate | 0.034 | 0.029 | +0.005 [-0.046, 0.047] | 0.509 [0.454, 0.554] |
| longest single-area run (share) | 0.969 | 0.978 | -0.009 [-0.044, 0.031] | 0.490 [0.445, 0.544] |
| search model |  |  |  | 0.624 [0.506, 0.744] |
| search + area model |  |  |  | 0.591 [0.470, 0.710] |
| gain from area features |  |  |  | -0.033 [-0.119, 0.025] |

### step: stall or wander and early signal (first 4 expansions)

| measure | ends unsolved | solved later | difference | AUROC for ending unsolved |
|---|---|---|---|---|
| share off the root area | 0.018 | 0.000 | +0.018 [0.002, 0.039] | 0.517 [0.504, 0.536] |
| distinct areas | 1.035 | 1.000 | +0.035 [0.007, 0.071] | 0.517 [0.504, 0.536] |
| share in modal area | 0.987 | 1.000 | -0.013 [-0.029, -0.002] | 0.483 [0.464, 0.496] |
| edge switch rate | 0.017 | 0.000 | +0.017 [0.003, 0.036] | 0.517 [0.504, 0.536] |
| longest single-area run (share) | 0.983 | 1.000 | -0.017 [-0.036, -0.004] | 0.483 [0.464, 0.496] |
| search model |  |  |  | 0.624 [0.506, 0.744] |
| search + area model |  |  |  | 0.633 [0.516, 0.751] |
| gain from area features |  |  |  | 0.010 [-0.002, 0.025] |

### majority: stall or wander and early signal (first 4 expansions)

| measure | ends unsolved | solved later | difference | AUROC for ending unsolved |
|---|---|---|---|---|
| share off the root area | 0.000 | 0.000 | +0.000 [0.000, 0.000] | n/a |
| distinct areas | 1.000 | 1.000 | +0.000 [0.000, 0.000] | n/a |
| share in modal area | 1.000 | 1.000 | +0.000 [0.000, 0.000] | n/a |
| edge switch rate | 0.000 | 0.000 | +0.000 [0.000, 0.000] | n/a |
| longest single-area run (share) | 1.000 | 1.000 | +0.000 [0.000, 0.000] | n/a |
| search model |  |  |  | 0.624 [0.506, 0.744] |
| area features |  |  |  | constant over these attempts (no area change); not modelled |

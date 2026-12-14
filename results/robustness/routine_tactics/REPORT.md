# Headline ratio and proof-level prevalence without routine tactics or the 03 / 06 / 68 areas

Inputs: `data/repro/pilot_steps.parquet`, `data/repro/pilot_judge_labels.parquet`; NVIDIA-hosted Step label sets: Step batched, sample A, Step one goal, sample A, Step batched, sample B, Step one goal names hidden, sample B. 128,559 steps of 8,423 pilot proofs. Pairs up to 10 labelled positions apart; adjacent = lag 1, far = lag 3-10. 2000 proof bootstrap resamples, seed 0. Step label branches: one-goal-labels 165b6b50ca8c6fe45b9a3604f95e486f0e835f55, one-goal-bare-labels dd68b38866ed4e6ef9820f4394ca0609620ad9e2 (complete names-hidden run).

## Rules

- Routine tactics (main list, head tactic): abel, abel_nf, absurd, aesop, aesop_cat, apply?, apply_mod_cast, assumption, assumption_mod_cast, bound, cc, compute_degree, constructorm, continuity, contradiction, decide, decide!, dsimp, exact?, exact_mod_cast, exact_rfl, exacts, exfalso, field_simp, fun_prop, group, inferInstance, infer_instance, interval_cases, itauto, lift, linarith, linear_combination, measurability, native_decide, nlinarith, noncomm_ring, norm_cast, norm_fin, norm_num, norm_num1, omega, polyrith, positivity, push_cast, push_neg, qify, rfl, ring, ring1, ring_nf, rw_mod_cast, simp, simp?, simp_all, simp_arith, simp_rw, simpa, solve_by_elim, split_ands, tauto, trivial, zify.
- Arithmetic closers (narrow list): abel, abel_nf, bound, compute_degree, decide, field_simp, group, interval_cases, linarith, linear_combination, nlinarith, noncomm_ring, norm_num, norm_num1, omega, polyrith, positivity, push_neg, qify, ring, ring1, ring_nf, zify.
- Closing steps (from the data): the tactic leaves fewer goals than it found (count of the turnstile in the printed state, `no goals` = 0).
- Non-areas: 03 (mathematical logic and foundations), 06 (order, lattices, ordered algebraic structures), 68 (computer science); a step with such a label is treated as unlabelled.
- `steps` form: excluded steps leave the labelled sequence, so their neighbours become adjacent; pairs, cells and ratios are recomputed. `pairs` form: steps stay in place; adjacent and far pairs with a routine step at either end are dropped.

rho_wp: within-proof matched ratio, all three similarity measures (Pairs.cells('all3')); 95% proof bootstrap. Ratio to all steps: paired bootstrap over the same resampled proofs. Proof-level: share of proofs (2+ labelled steps) with at least one switch between adjacent labelled steps; adjacent switch rate; share of a proof's steps off its most common area.

## Claude consensus

| variant | labelled steps (removed) | proofs 2+ (removed) | adjacent matched (coverage) | rho_wp [95% CI] | / all steps [95% CI] | proofs with a switch [95% CI] | adjacent switch rate [95% CI] |
|---|---|---|---|---|---|---|---|
| all steps | 91,050 | 7,781 | 37,075 (45%) | **0.897** [0.874, 0.919] | n/a n/a | 0.359 [0.349, 0.370] | 0.109 [0.105, 0.113] |
| no routine | 74,977 (-16,009, 17.6%) | 7,672 (-109) | 26,432 (39%) | **0.900** [0.872, 0.929] | 1.003 [0.981, 1.026] | 0.331 [0.321, 0.342] | 0.110 [0.105, 0.115] |
| no arithmetic closers | 88,943 (-2,102, 2.3%) | 7,769 (-12) | 35,506 (44%) | **0.890** [0.864, 0.915] | 0.992 [0.982, 1.003] | 0.352 [0.341, 0.362] | 0.106 [0.102, 0.111] |
| no closing steps | 63,560 (-27,375, 30.1%) | 7,523 (-258) | 18,765 (33%) | **0.891** [0.857, 0.926] | 0.994 [0.961, 1.028] | 0.292 [0.282, 0.303] | 0.103 [0.098, 0.107] |
| no 03/06/68 | 79,979 (-11,063, 12.2%) | 6,939 (-842) | 32,028 (44%) | **0.904** [0.879, 0.932] | 1.008 [0.994, 1.021] | 0.330 [0.319, 0.341] | 0.105 [0.100, 0.109] |
| no routine, no 03/06/68 | 66,049 (-24,939, 27.4%) | 6,836 (-945) | 22,961 (39%) | **0.903** [0.872, 0.935] | 1.007 [0.980, 1.034] | 0.307 [0.297, 0.318] | 0.106 [0.101, 0.111] |
| pairs: no routine end | 91,050 (16,009 routine kept in place) | 7,781 | 22,770 (39%) | **0.882** [0.851, 0.914] | 0.984 [0.962, 1.005] | 0.307 [0.297, 0.317] | 0.104 [0.099, 0.108] |

## Haiku

| variant | labelled steps (removed) | proofs 2+ (removed) | adjacent matched (coverage) | rho_wp [95% CI] | / all steps [95% CI] | proofs with a switch [95% CI] | adjacent switch rate [95% CI] |
|---|---|---|---|---|---|---|---|
| all steps | 125,469 | 8,423 | 57,031 (49%) | **0.846** [0.832, 0.860] | n/a n/a | 0.603 [0.592, 0.612] | 0.205 [0.200, 0.210] |
| no routine | 102,419 (-23,043, 18.4%) | 8,415 (-8) | 40,879 (43%) | **0.851** [0.835, 0.867] | 1.005 [0.991, 1.019] | 0.569 [0.558, 0.580] | 0.208 [0.203, 0.213] |
| no arithmetic closers | 122,190 (-3,279, 2.6%) | 8,423 | 54,697 (48%) | **0.841** [0.826, 0.855] | 0.993 [0.987, 1.000] | 0.594 [0.583, 0.604] | 0.201 [0.197, 0.206] |
| no closing steps | 87,790 (-37,671, 30.0%) | 8,404 (-19) | 30,367 (38%) | **0.836** [0.817, 0.855] | 0.988 [0.969, 1.008] | 0.537 [0.527, 0.548] | 0.206 [0.200, 0.211] |
| no 03/06/68 | 104,191 (-21,225, 16.9%) | 7,549 (-874) | 45,778 (47%) | **0.848** [0.831, 0.866] | 1.002 [0.989, 1.016] | 0.455 [0.444, 0.466] | 0.162 [0.157, 0.167] |
| no routine, no 03/06/68 | 85,279 (-40,125, 32.0%) | 7,520 (-903) | 32,653 (42%) | **0.846** [0.826, 0.867] | 1.000 [0.980, 1.020] | 0.429 [0.418, 0.439] | 0.164 [0.158, 0.170] |
| pairs: no routine end | 125,469 (23,043 routine kept in place) | 8,423 | 34,122 (42%) | **0.836** [0.818, 0.854] | 0.988 [0.974, 1.001] | 0.537 [0.526, 0.547] | 0.199 [0.194, 0.204] |

## Sonnet

| variant | labelled steps (removed) | proofs 2+ (removed) | adjacent matched (coverage) | rho_wp [95% CI] | / all steps [95% CI] | proofs with a switch [95% CI] | adjacent switch rate [95% CI] |
|---|---|---|---|---|---|---|---|
| all steps | 125,470 | 8,423 | 57,031 (49%) | **0.865** [0.850, 0.881] | n/a n/a | 0.543 [0.533, 0.554] | 0.180 [0.175, 0.185] |
| no routine | 102,420 (-23,043, 18.4%) | 8,415 (-8) | 40,875 (43%) | **0.875** [0.856, 0.894] | 1.011 [0.996, 1.026] | 0.500 [0.490, 0.511] | 0.177 [0.173, 0.182] |
| no arithmetic closers | 122,191 (-3,279, 2.6%) | 8,423 | 54,701 (48%) | **0.863** [0.848, 0.880] | 0.998 [0.991, 1.005] | 0.532 [0.521, 0.543] | 0.175 [0.171, 0.180] |
| no closing steps | 87,791 (-37,671, 30.0%) | 8,404 (-19) | 30,368 (38%) | **0.849** [0.827, 0.871] | 0.982 [0.960, 1.002] | 0.448 [0.438, 0.459] | 0.168 [0.163, 0.173] |
| no 03/06/68 | 109,171 (-16,254, 13.0%) | 7,651 (-772) | 48,422 (48%) | **0.867** [0.850, 0.884] | 1.002 [0.992, 1.012] | 0.486 [0.474, 0.497] | 0.167 [0.162, 0.173] |
| no routine, no 03/06/68 | 89,162 (-36,232, 28.9%) | 7,600 (-823) | 34,600 (42%) | **0.871** [0.851, 0.891] | 1.007 [0.989, 1.026] | 0.448 [0.437, 0.458] | 0.164 [0.159, 0.169] |
| pairs: no routine end | 125,470 (23,043 routine kept in place) | 8,423 | 34,122 (42%) | **0.854** [0.832, 0.876] | 0.987 [0.971, 1.002] | 0.470 [0.460, 0.481] | 0.167 [0.162, 0.173] |

## Step batched, sample A

| variant | labelled steps (removed) | proofs 2+ (removed) | adjacent matched (coverage) | rho_wp [95% CI] | / all steps [95% CI] | proofs with a switch [95% CI] | adjacent switch rate [95% CI] |
|---|---|---|---|---|---|---|---|
| all steps | 4,240 | 269 | 1,912 (48%) | **0.911** [0.810, 1.021] | n/a n/a | 0.346 [0.290, 0.401] | 0.071 [0.056, 0.087] |
| no routine | 3,491 (-749, 17.7%) | 269 | 1,392 (43%) | **0.884** [0.765, 1.022] | 0.971 [0.892, 1.062] | 0.309 [0.257, 0.361] | 0.070 [0.054, 0.086] |
| no arithmetic closers | 4,141 (-99, 2.3%) | 269 | 1,842 (48%) | **0.917** [0.811, 1.039] | 1.007 [0.966, 1.050] | 0.327 [0.275, 0.383] | 0.069 [0.054, 0.085] |
| no closing steps | 2,994 (-1,246, 29.4%) | 268 (-1) | 1,031 (38%) | **0.835** [0.663, 1.025] | 0.917 [0.755, 1.082] | 0.250 [0.201, 0.302] | 0.058 [0.043, 0.075] |
| no 03/06/68 | 4,074 (-166, 3.9%) | 261 (-8) | 1,816 (48%) | **0.899** [0.779, 1.050] | 0.988 [0.917, 1.071] | 0.291 [0.238, 0.345] | 0.057 [0.044, 0.072] |
| no routine, no 03/06/68 | 3,359 (-881, 20.8%) | 261 (-8) | 1,331 (43%) | **0.881** [0.745, 1.057] | 0.968 [0.858, 1.108] | 0.261 [0.207, 0.314] | 0.056 [0.042, 0.073] |
| pairs: no routine end | 4,240 (749 routine kept in place) | 269 | 1,185 (42%) | **1.060** [0.903, 1.249] | 1.164 [1.065, 1.291] | 0.271 [0.219, 0.323] | 0.066 [0.051, 0.083] |

## Step one goal, sample A

| variant | labelled steps (removed) | proofs 2+ (removed) | adjacent matched (coverage) | rho_wp [95% CI] | / all steps [95% CI] | proofs with a switch [95% CI] | adjacent switch rate [95% CI] |
|---|---|---|---|---|---|---|---|
| all steps | 5,160 | 300 | 2,387 (49%) | **0.977** [0.900, 1.064] | n/a n/a | 0.560 [0.503, 0.617] | 0.177 [0.153, 0.203] |
| no routine | 4,239 (-921, 17.8%) | 300 | 1,749 (44%) | **0.926** [0.845, 1.020] | 0.948 [0.876, 1.021] | 0.510 [0.457, 0.570] | 0.165 [0.140, 0.192] |
| no arithmetic closers | 5,037 (-123, 2.4%) | 300 | 2,305 (49%) | **0.962** [0.886, 1.050] | 0.985 [0.943, 1.019] | 0.550 [0.497, 0.607] | 0.173 [0.149, 0.199] |
| no closing steps | 3,666 (-1,494, 29.0%) | 299 (-1) | 1,335 (40%) | **0.956** [0.856, 1.075] | 0.979 [0.875, 1.097] | 0.428 [0.375, 0.485] | 0.147 [0.122, 0.173] |
| no 03/06/68 | 4,908 (-252, 4.9%) | 293 (-7) | 2,223 (48%) | **0.946** [0.845, 1.057] | 0.968 [0.910, 1.026] | 0.457 [0.403, 0.512] | 0.140 [0.116, 0.163] |
| no routine, no 03/06/68 | 4,047 (-1,112, 21.6%) | 292 (-8) | 1,644 (44%) | **0.886** [0.798, 0.984] | 0.907 [0.816, 0.995] | 0.418 [0.363, 0.473] | 0.130 [0.108, 0.156] |
| pairs: no routine end | 5,160 (921 routine kept in place) | 300 | 1,458 (43%) | **0.961** [0.860, 1.091] | 0.984 [0.915, 1.068] | 0.463 [0.410, 0.523] | 0.156 [0.131, 0.184] |

## Step batched, sample B

| variant | labelled steps (removed) | proofs 2+ (removed) | adjacent matched (coverage) | rho_wp [95% CI] | / all steps [95% CI] | proofs with a switch [95% CI] | adjacent switch rate [95% CI] |
|---|---|---|---|---|---|---|---|
| all steps | 15,260 | 982 | 6,999 (49%) | **0.871** [0.818, 0.926] | n/a n/a | 0.285 [0.257, 0.314] | 0.064 [0.056, 0.072] |
| no routine | 12,587 (-2,673, 17.5%) | 982 | 5,043 (43%) | **0.869** [0.804, 0.941] | 0.997 [0.934, 1.057] | 0.259 [0.231, 0.286] | 0.063 [0.054, 0.071] |
| no arithmetic closers | 14,877 (-383, 2.5%) | 982 | 6,711 (48%) | **0.875** [0.817, 0.934] | 1.005 [0.980, 1.030] | 0.275 [0.246, 0.303] | 0.063 [0.054, 0.071] |
| no closing steps | 10,787 (-4,473, 29.3%) | 981 (-1) | 3,742 (38%) | **0.831** [0.755, 0.920] | 0.954 [0.871, 1.049] | 0.216 [0.191, 0.242] | 0.055 [0.047, 0.063] |
| no 03/06/68 | 14,666 (-592, 3.9%) | 957 (-25) | 6,684 (49%) | **0.861** [0.797, 0.933] | 0.989 [0.947, 1.033] | 0.236 [0.209, 0.263] | 0.050 [0.043, 0.058] |
| no routine, no 03/06/68 | 12,131 (-3,128, 20.5%) | 957 (-25) | 4,830 (43%) | **0.856** [0.778, 0.939] | 0.983 [0.904, 1.062] | 0.217 [0.190, 0.243] | 0.049 [0.042, 0.057] |
| pairs: no routine end | 15,260 (2,673 routine kept in place) | 982 | 4,239 (42%) | **0.858** [0.782, 0.933] | 0.985 [0.920, 1.044] | 0.232 [0.206, 0.259] | 0.056 [0.048, 0.065] |

## Step one goal names hidden, sample B

| variant | labelled steps (removed) | proofs 2+ (removed) | adjacent matched (coverage) | rho_wp [95% CI] | / all steps [95% CI] | proofs with a switch [95% CI] | adjacent switch rate [95% CI] |
|---|---|---|---|---|---|---|---|
| all steps | 15,967 | 1,000 | 7,390 (49%) | **0.997** [0.949, 1.047] | n/a n/a | 0.508 [0.478, 0.540] | 0.158 [0.145, 0.171] |
| no routine | 13,178 (-2,789, 17.5%) | 1,000 | 5,366 (44%) | **0.961** [0.905, 1.017] | 0.963 [0.924, 1.004] | 0.457 [0.427, 0.490] | 0.146 [0.133, 0.160] |
| no arithmetic closers | 15,567 (-400, 2.5%) | 1,000 | 7,107 (49%) | **0.994** [0.945, 1.047] | 0.997 [0.977, 1.018] | 0.487 [0.457, 0.519] | 0.150 [0.138, 0.164] |
| no closing steps | 11,300 (-4,667, 29.2%) | 999 (-1) | 3,987 (39%) | **0.933** [0.869, 1.000] | 0.936 [0.880, 0.997] | 0.370 [0.341, 0.401] | 0.129 [0.116, 0.143] |
| no 03/06/68 | 15,283 (-680, 4.3%) | 983 (-17) | 7,004 (49%) | **0.977** [0.922, 1.039] | 0.979 [0.946, 1.013] | 0.417 [0.386, 0.448] | 0.125 [0.113, 0.137] |
| no routine, no 03/06/68 | 12,673 (-3,291, 20.6%) | 981 (-19) | 5,119 (44%) | **0.935** [0.874, 1.002] | 0.938 [0.886, 0.990] | 0.382 [0.353, 0.412] | 0.116 [0.104, 0.128] |
| pairs: no routine end | 15,967 (2,789 routine kept in place) | 1,000 | 4,498 (43%) | **0.958** [0.891, 1.031] | 0.960 [0.914, 1.005] | 0.428 [0.398, 0.460] | 0.138 [0.125, 0.152] |

## Consensus against a one-goal labeller on the same steps

Steps labelled by both; a step leaves when either label is 03/06/68; same pairs and cells for both; paired proof bootstrap. The ratio is the order effect beyond what a labeller reading one goal at a time shows on the same pairs.

| labeller | variant | steps | proofs | consensus rho_wp | other rho_wp | consensus / other [95% CI] |
|---|---|---|---|---|---|---|
| Step one goal, sample A | all steps | 3,926 | 294 | 0.859 [0.776, 0.951] | 0.971 [0.865, 1.079] | **0.884** [0.775, 1.006] |
| Step one goal, sample A | no routine | 3,246 | 288 | 0.866 [0.767, 0.977] | 0.929 [0.803, 1.054] | **0.932** [0.807, 1.079] |
| Step one goal, sample A | no arithmetic closers | 3,836 | 293 | 0.862 [0.777, 0.954] | 0.957 [0.850, 1.062] | **0.901** [0.795, 1.027] |
| Step one goal, sample A | no closing steps | 2,761 | 285 | 0.929 [0.828, 1.051] | 0.982 [0.825, 1.152] | **0.946** [0.794, 1.147] |
| Step one goal, sample A | no 03/06/68 | 3,693 | 285 | 0.831 [0.732, 0.947] | 0.924 [0.796, 1.060] | **0.899** [0.757, 1.066] |
| Step one goal, sample A | no routine, no 03/06/68 | 3,077 | 281 | 0.876 [0.754, 1.015] | 0.878 [0.730, 1.037] | **0.998** [0.845, 1.195] |
| Step one goal names hidden, sample B | all steps | 12,127 | 959 | 0.862 [0.805, 0.923] | 1.018 [0.956, 1.081] | **0.847** [0.787, 0.912] |
| Step one goal names hidden, sample B | no routine | 10,102 | 947 | 0.877 [0.807, 0.950] | 0.986 [0.905, 1.064] | **0.890** [0.819, 0.972] |
| Step one goal names hidden, sample B | no arithmetic closers | 11,845 | 957 | 0.860 [0.797, 0.925] | 1.009 [0.945, 1.081] | **0.852** [0.784, 0.924] |
| Step one goal names hidden, sample B | no closing steps | 8,576 | 932 | 0.910 [0.846, 0.984] | 0.946 [0.862, 1.037] | **0.963** [0.872, 1.065] |
| Step one goal names hidden, sample B | no 03/06/68 | 11,574 | 936 | 0.881 [0.815, 0.949] | 1.019 [0.935, 1.109] | **0.864** [0.789, 0.943] |
| Step one goal names hidden, sample B | no routine, no 03/06/68 | 9,694 | 927 | 0.865 [0.790, 0.948] | 0.945 [0.860, 1.033] | **0.916** [0.832, 1.006] |

## Most common head tactics (all pilot steps)

| tactic | list | steps | share of steps | closing share | consensus-labelled | of which 03/06/68 |
|---|---|---|---|---|---|---|
| `rw` | - | 20,456 | 15.9% | 19% | 15,085 | 0.098 |
| `exact` | - | 14,182 | 11.0% | 100% | 10,365 | 0.168 |
| `have` | - | 12,394 | 9.6% | 0% | 8,920 | 0.075 |
| `simp` | simp | 11,647 | 9.1% | 56% | 8,068 | 0.170 |
| `refine` | - | 8,563 | 6.7% | 2% | 6,310 | 0.113 |
| `apply` | - | 5,941 | 4.6% | 20% | 4,289 | 0.133 |
| `intro` | - | 5,749 | 4.5% | 1% | 3,894 | 0.105 |
| `obtain` | - | 3,925 | 3.1% | 0% | 2,875 | 0.091 |
| `rintro` | - | 2,893 | 2.3% | 3% | 1,945 | 0.138 |
| `rcases` | - | 2,878 | 2.2% | 1% | 2,057 | 0.158 |
| `simpa` | simp | 2,466 | 1.9% | 100% | 1,741 | 0.123 |
| `let` | - | 2,450 | 1.9% | 0% | 1,764 | 0.055 |
| `simp_rw` | simp | 1,860 | 1.4% | 17% | 1,315 | 0.037 |
| `by_cases` | - | 1,601 | 1.2% | 2% | 1,119 | 0.106 |
| `rwa` | - | 1,465 | 1.1% | 94% | 1,092 | 0.117 |
| `constructor` | - | 1,454 | 1.1% | 2% | 982 | 0.110 |
| `ext` | - | 1,451 | 1.1% | 1% | 1,034 | 0.078 |
| `dsimp` | simp | 1,236 | 1.0% | 1% | 922 | 0.091 |
| `convert` | - | 1,227 | 1.0% | 13% | 884 | 0.068 |
| `suffices` | - | 1,126 | 0.9% | 0% | 844 | 0.103 |
| `cases'` | - | 1,060 | 0.8% | 3% | 658 | 0.371 |
| `rfl` | auto | 1,050 | 0.8% | 100% | 684 | 0.249 |
| `congr` | - | 964 | 0.7% | 9% | 640 | 0.067 |
| `cases` | - | 940 | 0.7% | 39% | 554 | 0.451 |
| `use` | - | 861 | 0.7% | 5% | 634 | 0.098 |
| `replace` | - | 710 | 0.6% | 0% | 472 | 0.061 |
| `calc` | - | 703 | 0.5% | 88% | 524 | 0.046 |
| `filter_upwards` | - | 688 | 0.5% | 13% | 524 | 0.000 |
| `induction'` | - | 669 | 0.5% | 0% | 459 | 0.275 |
| `ring` | arith | 646 | 0.5% | 100% | 354 | 0.000 |
| `haveI` | - | 614 | 0.5% | 0% | 451 | 0.118 |
| `erw` | - | 566 | 0.4% | 12% | 452 | 0.058 |
| `change` | - | 554 | 0.4% | 0% | 391 | 0.049 |
| `set` | - | 548 | 0.4% | 0% | 372 | 0.038 |
| `gcongr` | - | 522 | 0.4% | 27% | 342 | 0.015 |
| `positivity` | arith | 506 | 0.4% | 100% | 391 | 0.003 |
| `linarith` | arith | 463 | 0.4% | 100% | 386 | 0.000 |
| `norm_num` | arith | 439 | 0.3% | 85% | 261 | 0.004 |
| `split_ifs` | - | 421 | 0.3% | 15% | 253 | 0.182 |
| `omega` | arith | 386 | 0.3% | 100% | 180 | 0.022 |

## Area mix of consensus-labelled steps, routine vs other (column shares)

| area | routine | other |
|---|---|---|
| 26 | 0.142 | 0.082 |
| 11 | 0.104 | 0.082 |
| 18 | 0.104 | 0.080 |
| 28 | 0.096 | 0.126 |
| 13 | 0.066 | 0.106 |
| 05 | 0.061 | 0.049 |
| 68 | 0.057 | 0.032 |
| 03 | 0.056 | 0.053 |
| 20 | 0.045 | 0.042 |
| 54 | 0.043 | 0.091 |
| 15 | 0.037 | 0.033 |
| 12 | 0.035 | 0.046 |

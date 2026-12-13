# Headline ratio and proof-level prevalence without routine tactics or the 03 / 06 / 68 areas

Inputs: `data/repro/pilot_steps.parquet`, `data/repro/pilot_judge_labels.parquet`; NVIDIA-hosted Step label sets: Step batched, sample A, Step one goal, sample A, Step batched, sample B, Step one goal names hidden, sample B (partial). 128,559 steps of 8,423 pilot proofs. Pairs up to 10 labelled positions apart; adjacent = lag 1, far = lag 3-10. 2000 proof bootstrap resamples, seed 0. Step label branches: one-goal-labels 165b6b50ca8c6fe45b9a3604f95e486f0e835f55, one-goal-bare-labels 4eab6635f0179b64b7269dc26085651c7e3699f9 (names-hidden run still in progress).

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
| all steps | 4,237 | 269 | 1,904 (48%) | **0.967** [0.882, 1.060] | n/a n/a | 0.513 [0.454, 0.572] | 0.147 [0.124, 0.170] |
| no routine | 3,488 (-749, 17.7%) | 269 | 1,389 (43%) | **0.969** [0.866, 1.090] | 1.002 [0.921, 1.089] | 0.461 [0.401, 0.520] | 0.134 [0.112, 0.158] |
| no arithmetic closers | 4,138 (-99, 2.3%) | 269 | 1,841 (48%) | **0.985** [0.894, 1.085] | 1.018 [0.979, 1.054] | 0.502 [0.446, 0.558] | 0.142 [0.120, 0.165] |
| no closing steps | 2,992 (-1,245, 29.4%) | 268 (-1) | 1,028 (38%) | **0.998** [0.851, 1.155] | 1.032 [0.880, 1.187] | 0.377 [0.321, 0.437] | 0.115 [0.094, 0.139] |
| no 03/06/68 | 4,030 (-207, 4.9%) | 262 (-7) | 1,770 (47%) | **0.959** [0.864, 1.065] | 0.992 [0.919, 1.066] | 0.405 [0.344, 0.466] | 0.113 [0.092, 0.137] |
| no routine, no 03/06/68 | 3,327 (-909, 21.5%) | 261 (-8) | 1,295 (42%) | **0.927** [0.821, 1.054] | 0.959 [0.856, 1.075] | 0.364 [0.307, 0.421] | 0.101 [0.081, 0.124] |
| pairs: no routine end | 4,237 (749 routine kept in place) | 269 | 1,180 (42%) | **0.975** [0.853, 1.117] | 1.009 [0.923, 1.104] | 0.413 [0.353, 0.468] | 0.128 [0.105, 0.152] |

## Step batched, sample B

| variant | labelled steps (removed) | proofs 2+ (removed) | adjacent matched (coverage) | rho_wp [95% CI] | / all steps [95% CI] | proofs with a switch [95% CI] | adjacent switch rate [95% CI] |
|---|---|---|---|---|---|---|---|
| all steps | 10,790 | 686 | 4,967 (49%) | **0.876** [0.808, 0.942] | n/a n/a | 0.299 [0.265, 0.332] | 0.063 [0.054, 0.073] |
| no routine | 8,969 (-1,821, 16.9%) | 686 | 3,636 (44%) | **0.817** [0.748, 0.891] | 0.933 [0.865, 1.002] | 0.274 [0.241, 0.308] | 0.062 [0.052, 0.072] |
| no arithmetic closers | 10,549 (-241, 2.2%) | 686 | 4,776 (48%) | **0.885** [0.812, 0.956] | 1.010 [0.977, 1.045] | 0.290 [0.257, 0.325] | 0.062 [0.053, 0.071] |
| no closing steps | 7,618 (-3,172, 29.4%) | 685 (-1) | 2,634 (38%) | **0.802** [0.718, 0.892] | 0.916 [0.828, 1.007] | 0.228 [0.199, 0.257] | 0.054 [0.045, 0.064] |
| no 03/06/68 | 10,418 (-370, 3.4%) | 666 (-20) | 4,741 (49%) | **0.857** [0.775, 0.952] | 0.979 [0.932, 1.024] | 0.260 [0.227, 0.293] | 0.052 [0.044, 0.061] |
| no routine, no 03/06/68 | 8,677 (-2,112, 19.6%) | 666 (-20) | 3,502 (44%) | **0.805** [0.728, 0.892] | 0.919 [0.843, 0.998] | 0.243 [0.212, 0.276] | 0.052 [0.043, 0.061] |
| pairs: no routine end | 10,790 (1,821 routine kept in place) | 686 | 3,092 (43%) | **0.872** [0.781, 0.966] | 0.996 [0.923, 1.061] | 0.242 [0.210, 0.276] | 0.056 [0.047, 0.067] |

## Step one goal names hidden, sample B (partial)

| variant | labelled steps (removed) | proofs 2+ (removed) | adjacent matched (coverage) | rho_wp [95% CI] | / all steps [95% CI] | proofs with a switch [95% CI] | adjacent switch rate [95% CI] |
|---|---|---|---|---|---|---|---|
| all steps | 10,740 | 686 | 4,917 (49%) | **1.020** [0.957, 1.083] | n/a n/a | 0.513 [0.477, 0.550] | 0.144 [0.129, 0.158] |
| no routine | 8,929 (-1,811, 16.9%) | 686 | 3,614 (44%) | **0.944** [0.873, 1.017] | 0.925 [0.876, 0.978] | 0.459 [0.424, 0.496] | 0.133 [0.119, 0.147] |
| no arithmetic closers | 10,502 (-238, 2.2%) | 686 | 4,735 (48%) | **1.034** [0.963, 1.104] | 1.013 [0.989, 1.039] | 0.494 [0.458, 0.531] | 0.138 [0.123, 0.152] |
| no closing steps | 7,590 (-3,150, 29.3%) | 685 (-1) | 2,607 (38%) | **0.955** [0.868, 1.049] | 0.936 [0.859, 1.020] | 0.366 [0.333, 0.403] | 0.115 [0.101, 0.129] |
| no 03/06/68 | 10,305 (-434, 4.0%) | 674 (-12) | 4,637 (48%) | **0.982** [0.910, 1.061] | 0.963 [0.920, 1.005] | 0.421 [0.386, 0.463] | 0.112 [0.100, 0.127] |
| no routine, no 03/06/68 | 8,598 (-2,140, 19.9%) | 672 (-14) | 3,434 (43%) | **0.898** [0.820, 0.981] | 0.880 [0.816, 0.952] | 0.381 [0.344, 0.415] | 0.103 [0.090, 0.116] |
| pairs: no routine end | 10,740 (1,811 routine kept in place) | 686 | 3,070 (43%) | **0.979** [0.897, 1.071] | 0.960 [0.905, 1.017] | 0.429 [0.393, 0.468] | 0.128 [0.113, 0.142] |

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

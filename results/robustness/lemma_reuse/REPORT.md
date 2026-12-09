# Lemma reuse and Mathlib history

Inputs: `data/repro/premise_labels.parquet`, `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`, `data/repro/mathlib_files.csv.gz` (Mathlib 29dcec074d, the commit LeanDojo traced). 61542 traced lemmas, 81322 exactly placed citations; 2000 bootstrap draws, seed 0.

Every interval is a 95% percentile bootstrap interval (files for lemma comparisons, proofs for step and proof comparisons). Effect sizes, no tests.

## 1. Are lemmas whose proofs switch area reused more?

Reuse = other traced proofs citing the lemma. Within file = strata of file x proof-length bin, standardised to the crossing lemmas.

| exposure | lemmas | crossing share | outcome | raw ratio [CI] | within-file ratio [CI] | within-file difference [CI] |
|---|---|---|---|---|---|---|
| judges: any switch (vs none) | 7781 | 35.9% | reuse | 0.99 [0.87, 1.11] | 0.95 [0.82, 1.13] | -0.052 [-0.207, 0.128] |
| judges: any switch (vs none) | 7781 | 35.9% | reuse_other_file | 0.87 [0.64, 1.16] | 0.93 [0.67, 1.34] | -0.027 [-0.139, 0.104] |
| judges: any switch (vs none) | 7781 | 35.9% | reuse_other_area | 0.89 [0.53, 1.47] | 1.04 [0.56, 2.09] | +0.005 [-0.066, 0.106] |
| judges: any switch (vs none) | 7781 | 35.9% | cited_any | 1.09 [1.04, 1.15] | 0.94 [0.87, 1.01] | -0.038 [-0.082, 0.003] |
| judges: any switch (vs none) | 7781 | 35.9% | citing_areas | 1.10 [1.04, 1.16] | 0.94 [0.87, 1.03] | -0.036 [-0.087, 0.018] |
| judges: a detour (vs no switch) | 6991 | 28.6% | reuse | 0.96 [0.84, 1.08] | 0.87 [0.74, 1.03] | -0.146 [-0.322, 0.034] |
| judges: a detour (vs no switch) | 6991 | 28.6% | reuse_other_file | 0.77 [0.56, 1.04] | 0.75 [0.51, 1.08] | -0.099 [-0.232, 0.026] |
| judges: a detour (vs no switch) | 6991 | 28.6% | reuse_other_area | 0.65 [0.42, 0.98] | 0.61 [0.37, 1.06] | -0.049 [-0.106, 0.005] |
| judges: a detour (vs no switch) | 6991 | 28.6% | cited_any | 1.11 [1.05, 1.17] | 0.93 [0.85, 1.01] | -0.046 [-0.096, 0.005] |
| judges: a detour (vs no switch) | 6991 | 28.6% | citing_areas | 1.10 [1.04, 1.17] | 0.91 [0.83, 1.00] | -0.061 [-0.121, -0.003] |
| judges: ends in another area (vs no switch) | 6679 | 25.3% | reuse | 0.99 [0.87, 1.13] | 0.97 [0.79, 1.24] | -0.028 [-0.241, 0.234] |
| judges: ends in another area (vs no switch) | 6679 | 25.3% | reuse_other_file | 0.84 [0.61, 1.17] | 0.88 [0.56, 1.45] | -0.045 [-0.203, 0.143] |
| judges: ends in another area (vs no switch) | 6679 | 25.3% | reuse_other_area | 0.95 [0.52, 1.73] | 1.11 [0.46, 2.69] | +0.014 [-0.093, 0.173] |
| judges: ends in another area (vs no switch) | 6679 | 25.3% | cited_any | 1.10 [1.04, 1.17] | 0.94 [0.86, 1.03] | -0.033 [-0.083, 0.017] |
| judges: ends in another area (vs no switch) | 6679 | 25.3% | citing_areas | 1.12 [1.05, 1.19] | 0.96 [0.87, 1.07] | -0.025 [-0.086, 0.042] |
| cited-lemma areas: any switch (vs none) | 10199 | 34.7% | reuse | 0.96 [0.85, 1.07] | 0.96 [0.80, 1.14] | -0.042 [-0.269, 0.142] |
| cited-lemma areas: any switch (vs none) | 10199 | 34.7% | reuse_other_file | 0.81 [0.62, 1.03] | 0.85 [0.56, 1.24] | -0.067 [-0.281, 0.084] |
| cited-lemma areas: any switch (vs none) | 10199 | 34.7% | reuse_other_area | 0.77 [0.48, 1.19] | 0.80 [0.42, 1.51] | -0.037 [-0.175, 0.056] |
| cited-lemma areas: any switch (vs none) | 10199 | 34.7% | cited_any | 1.10 [1.06, 1.15] | 1.05 [1.00, 1.11] | +0.031 [-0.000, 0.062] |
| cited-lemma areas: any switch (vs none) | 10199 | 34.7% | citing_areas | 1.07 [1.02, 1.13] | 1.03 [0.96, 1.10] | +0.017 [-0.027, 0.060] |

## 2. Are lemmas cited at switches more reused?

Switch share of all pilot labelled moves: 10.9% [10.5%, 11.3%]; of moves citing no resolved lemma: 10.3% [9.9%, 10.8%].

| lemma kind | other citing proofs | citations | share at a switch [CI] |
|---|---|---|---|
| other | 0 | 2958 | 13.4% [12.0%, 14.9%] |
| other | 1 | 2097 | 12.7% [11.0%, 14.3%] |
| other | 2-4 | 2819 | 11.5% [10.1%, 13.0%] |
| other | 5-19 | 2916 | 11.2% [9.8%, 12.7%] |
| other | 20-99 | 1101 | 12.1% [9.9%, 14.5%] |
| other | 100+ | 69 | 13.0% [5.6%, 22.0%] |
| plumbing | 0 | 1394 | 11.5% [9.6%, 13.4%] |
| plumbing | 1 | 1007 | 14.0% [11.8%, 16.4%] |
| plumbing | 2-4 | 1833 | 11.8% [10.2%, 13.6%] |
| plumbing | 5-19 | 2492 | 15.0% [13.3%, 16.7%] |
| plumbing | 20-99 | 2526 | 16.3% [14.3%, 18.3%] |
| plumbing | 100+ | 1813 | 17.4% [15.2%, 19.9%] |

Geometric-mean reuse of other lemmas cited at switches / at stays: 0.93 [0.87, 1.01] (2.6 vs 2.9 other citing proofs; 1456 and 10504 citations).

Geometric-mean reuse of plumbing lemmas cited at switches / at stays: 1.31 [1.18, 1.45] (14.2 vs 10.6 other citing proofs; 1620 and 9445 citations).

## 3. Bridges: non-plumbing lemmas cited from the most areas

| lemma | file area | reuse | from other areas | areas citing | pilot citations (at switches) |
|---|---|---|---|---|---|
| `List.prod_cons` | 05 | 97 | 70 | 15 | 45 (1) |
| `Finset.prod_mul_distrib` | 05 | 23 | 18 | 11 | 9 (2) |
| `map_inv₀` | 20 | 21 | 20 | 10 | 12 (3) |
| `Finset.prod_congr` | 05 | 60 | 36 | 9 | 21 (2) |
| `nhdsWithin_le_nhds` | 54 | 58 | 47 | 8 | 45 (10) |
| `LinearMap.range_eq_top` | 15 | 35 | 19 | 8 | 9 (2) |
| `Finset.insert_erase` | 05 | 39 | 16 | 8 | 21 (2) |
| `dvd_add` | 16 | 26 | 24 | 7 | 11 (0) |
| `Nat.le_induction` | 11 | 18 | 16 | 7 | 3 (0) |
| `Real.rpow_pos_of_pos` | 26 | 36 | 15 | 7 | 16 (3) |
| `Continuous.continuousOn` | 54 | 15 | 12 | 7 | 8 (3) |
| `even_two` | 16 | 12 | 11 | 7 | 4 (1) |
| `Nat.odd_iff_not_even` | 16 | 16 | 10 | 7 | 4 (0) |
| `Nat.lt_one_iff` | 11 | 13 | 10 | 7 | 4 (0) |
| `dvd_neg` | 16 | 13 | 10 | 7 | 4 (0) |
| `Finset.prod_eq_zero_iff` | 05 | 10 | 8 | 7 | 2 (1) |
| `nhdsWithin_univ` | 54 | 55 | 27 | 6 | 7 (2) |
| `pow_dvd_pow` | 08 | 29 | 27 | 6 | 20 (3) |
| `mul_dvd_mul_left` | 08 | 25 | 20 | 6 | 13 (2) |
| `ZMod.card` | 11 | 23 | 19 | 6 | 7 (3) |

Area flow (non-plumbing citations; share of an area's lemma citations made by proofs filed in another area):

| area | citations of its lemmas | exported share | top importing areas |
|---|---|---|---|
| 08 | 751 | 67.9% | 13 (119), 11 (112), 51 (103) |
| 30 | 754 | 43.5% | 26 (239), 11 (46), 46 (12) |
| 06 | 830 | 34.7% | 54 (56), 28 (46), 05 (36) |
| 05 | 2987 | 32.0% | 13 (168), 11 (139), 12 (123) |
| 54 | 3592 | 29.8% | 28 (287), 26 (220), 46 (146) |
| 20 | 1538 | 23.1% | 13 (96), 11 (79), 12 (40) |
| 46 | 1278 | 22.7% | 51 (96), 26 (35), 28 (30) |
| 15 | 3522 | 21.8% | 13 (230), 17 (95), 12 (66) |
| 26 | 3444 | 20.8% | 28 (150), 11 (131), 46 (100) |
| 12 | 3430 | 20.0% | 13 (496), 11 (70), 15 (56) |
| 28 | 5407 | 13.2% | 60 (396), 26 (196), 11 (43) |
| 13 | 2658 | 12.0% | 11 (126), 12 (65), 15 (51) |
| 11 | 3259 | 10.0% | 20 (70), 13 (60), 03 (43) |
| 03 | 1647 | 4.7% | 15 (36), 20 (15), 54 (8) |
| 68 | 616 | 2.6% | 05 (11), 03 (2), 11 (2) |
| 18 | 2520 | 1.8% | 55 (15), 54 (14), 14 (8) |
| 14 | 724 | 0.4% | 13 (3) |
| 60 | 756 | 0.0% |  |

## 4. Mathlib history and import depth

Pilot proofs: 7781 (7651 with file metadata). Headline within-proof matched ratio 0.897 [0.874, 0.919].

| grouping | group | proofs | matched ratio [CI] | adjacent switch rate [CI] | detour share of switches [CI] |
|---|---|---|---|---|---|
| year | 2018 or earlier | 1549 | 0.931 [0.864, 1.003] | 6.0% [5.4%, 6.7%] | 56.5% [53.9%, 58.8%] |
| year | 2019-2020 | 1892 | 0.910 [0.862, 0.960] | 10.6% [9.7%, 11.4%] | 60.5% [58.4%, 62.4%] |
| year | 2021-2022 | 2838 | 0.891 [0.855, 0.928] | 12.9% [12.1%, 13.6%] | 60.4% [59.0%, 61.8%] |
| year | 2023-2024 | 1372 | 0.880 [0.835, 0.925] | 13.0% [11.9%, 14.1%] | 58.5% [56.3%, 60.7%] |
| depth | shallow | 872 | 0.861 [0.765, 0.957] | 2.6% [2.0%, 3.2%] | 53.3% [47.5%, 57.8%] |
| depth | middle | 2632 | 0.877 [0.823, 0.937] | 5.8% [5.3%, 6.3%] | 57.2% [54.8%, 59.4%] |
| depth | deep | 4147 | 0.902 [0.877, 0.929] | 15.7% [15.0%, 16.3%] | 60.4% [59.3%, 61.4%] |
| dependents | few dependents | 2217 | 0.866 [0.828, 0.907] | 10.8% [10.0%, 11.5%] | 59.9% [58.1%, 61.7%] |
| dependents | middle | 3511 | 0.915 [0.884, 0.948] | 12.9% [12.2%, 13.6%] | 60.7% [59.4%, 61.9%] |
| dependents | many dependents | 1923 | 0.895 [0.836, 0.958] | 7.3% [6.6%, 8.0%] | 55.3% [52.7%, 57.7%] |

| grouping | top minus bottom: matched ratio [CI] | switch rate [CI] | detour share [CI] |
|---|---|---|---|
| year | -0.051 [-0.135, 0.030] | +6.9% [5.6%, 8.2%] | +2.0% [-1.1%, 5.3%] |
| depth | +0.041 [-0.062, 0.140] | +13.0% [12.2%, 14.0%] | +7.1% [2.3%, 12.9%] |
| dependents | +0.029 [-0.042, 0.101] | -3.5% [-4.5%, -2.5%] | -4.6% [-7.8%, -1.4%] |

Adjacent judge switch rate by year with the import-depth mix held at the all-proof mix:

| year | proofs | switch rate [CI] |
|---|---|---|
| 2018 or earlier | 1549 | 8.9% [7.9%, 10.0%] |
| 2019-2020 | 1892 | 10.3% [9.5%, 11.1%] |
| 2021-2022 | 2838 | 11.3% [10.6%, 11.9%] |
| 2023-2024 | 1372 | 11.1% [10.2%, 12.1%] |

Judge-free premise switch rate of every traced proof (standardised to the all-proof length mix):

| grouping | group | proofs | premise switch rate [CI] |
|---|---|---|---|
| year | 2018 or earlier | 2239 | 19.9% [18.5%, 21.4%] |
| year | 2019-2020 | 2759 | 27.4% [25.9%, 28.8%] |
| year | 2021-2022 | 3411 | 28.1% [26.7%, 29.5%] |
| year | 2023-2024 | 1789 | 29.9% [28.0%, 32.0%] |
| depth | shallow | 751 | 9.3% [7.2%, 11.3%] |
| depth | middle | 3572 | 18.6% [17.4%, 19.8%] |
| depth | deep | 5875 | 33.4% [32.4%, 34.5%] |
| dependents | few dependents | 2809 | 29.9% [28.2%, 31.5%] |
| dependents | middle | 4653 | 27.3% [26.1%, 28.4%] |
| dependents | many dependents | 2736 | 21.7% [20.2%, 23.0%] |
| year | depth | 2018 or earlier | 2239 | 24.1% [22.3%, 26.2%] |
| year | depth | 2019-2020 | 2759 | 27.2% [25.9%, 28.5%] |
| year | depth | 2021-2022 | 3411 | 25.9% [24.5%, 27.2%] |
| year | depth | 2023-2024 | 1789 | 26.3% [24.6%, 28.0%] |

Reuse by file history (all traced lemmas):

| grouping | group | lemmas | mean reuse | cited at least once | share of citations from other areas |
|---|---|---|---|---|---|
| year | 2018 or earlier | 19815 | 1.73 | 47.7% | 43.6% |
| year | 2019-2020 | 15597 | 0.99 | 43.5% | 24.9% |
| year | 2021-2022 | 16939 | 0.72 | 40.3% | 13.2% |
| year | 2023-2024 | 8172 | 0.71 | 40.2% | 6.7% |
| depth | shallow | 14831 | 1.54 | 39.3% | 56.5% |
| depth | middle | 23201 | 0.99 | 43.0% | 20.2% |
| depth | deep | 22491 | 0.97 | 46.9% | 14.6% |
| dependents | few dependents | 11519 | 0.62 | 40.3% | 1.9% |
| dependents | middle | 21851 | 0.91 | 44.0% | 11.0% |
| dependents | many dependents | 27153 | 1.49 | 44.5% | 45.4% |

# Bridge steps: tactics and lemmas at area switches

A move is two consecutive labelled steps of a proof, credited to the tactic at the first. Lift = P(switch | feature) / P(switch); for an area pair the base is moves out of the first area. Intervals are 95% bootstraps over proofs (1000 resamples); q is the Benjamini-Hochberg adjusted bootstrap p of lift <= 1. Features need at least 5 moves overall, and 5 switches within a pair.

## Areas from judge (consensus of claude-haiku-5-5 and claude-sonnet-5-5)

7609 proofs, 72128 moves, 5729 switches (switch rate 0.079); 360 area pairs seen.

### Tactics, all switches

| feature | switches of moves | switch rate | lift [CI] | q |
|---|---|---|---|---|
| `apply_rules` | 5 of 10 | 0.50 | 6.29 [2.05, 10.75] | 0.067 |
| `group` | 2 of 5 | 0.40 | 5.04 [0.00, 12.44] | 1.000 |
| `tauto` | 9 of 24 | 0.38 | 4.72 [2.47, 7.27] | 0.035 |
| `abel` | 11 of 32 | 0.34 | 4.33 [1.60, 6.99] | 0.062 |
| `continuity` | 2 of 6 | 0.33 | 4.20 [0.00, 12.55] | 0.617 |
| `congr!` | 8 of 27 | 0.30 | 3.73 [1.55, 5.83] | 0.047 |
| `fun_prop` | 8 of 29 | 0.28 | 3.47 [1.40, 5.29] | 0.079 |
| `nlinarith` | 5 of 19 | 0.26 | 3.31 [0.90, 7.28] | 0.234 |
| `positivity` | 62 of 250 | 0.25 | 3.12 [2.43, 3.93] | 0.014 |
| `norm_num` | 42 of 176 | 0.24 | 3.00 [2.20, 3.83] | 0.014 |
| `sz_positivity` | 3 of 13 | 0.23 | 2.91 [0.00, 7.75] | 0.514 |
| `exact_mod_cast` | 5 of 22 | 0.23 | 2.86 [0.72, 5.95] | 0.368 |
| `norm_num1` | 7 of 31 | 0.23 | 2.84 [0.44, 6.14] | 0.426 |
| `exacts` | 16 of 72 | 0.22 | 2.80 [1.54, 4.15] | 0.047 |
| `ring` | 43 of 199 | 0.22 | 2.72 [1.99, 3.52] | 0.014 |

### Cited lemmas, all switches

| feature | switches of moves | switch rate | lift [CI] | q |
|---|---|---|---|---|
| `memℓp_gen` | 5 of 5 | 1.00 | 12.59 [12.08, 13.18] | 0.163 |
| `map_smul_eq_mul` | 5 of 6 | 0.83 | 10.49 [0.00, 13.00] | 1.000 |
| `subset_sUnion_of_mem` | 5 of 6 | 0.83 | 10.49 [4.19, 13.05] | 0.635 |
| `Gamma_pos_of_pos` | 4 of 5 | 0.80 | 10.07 [0.00, 13.07] | 0.819 |
| `Ioo_subset_Icc_self.trans` | 4 of 5 | 0.80 | 10.07 [0.00, 13.08] | 0.855 |
| `const_ext` | 4 of 5 | 0.80 | 10.07 [8.30, 13.01] | 0.163 |
| `exists_seq_strictAnti_tendsto` | 4 of 5 | 0.80 | 10.07 [4.10, 13.03] | 0.519 |
| `measurable_nnnorm.coe_nnreal_ennreal` | 4 of 5 | 0.80 | 10.07 [0.00, 13.06] | 1.000 |
| `one_div_pos.2` | 4 of 5 | 0.80 | 10.07 [8.33, 13.03] | 0.163 |
| `or_not` | 4 of 5 | 0.80 | 10.07 [6.27, 12.96] | 0.163 |
| `setIntegral_congr` | 18 of 23 | 0.78 | 9.85 [7.81, 12.16] | 0.163 |
| `sum_le_tsum` | 6 of 8 | 0.75 | 9.44 [7.19, 12.85] | 0.163 |
| `Complex.I` | 4 of 6 | 0.67 | 8.39 [2.55, 12.87] | 0.593 |
| `NNReal.rpow_le_rpow_iff` | 4 of 6 | 0.67 | 8.39 [6.12, 12.76] | 0.163 |
| `mul_le_of_le_one_right` | 8 of 12 | 0.67 | 8.39 [5.42, 11.21] | 0.167 |

### Busiest area pairs

**28 Measure and integration → 26 Real functions** (319 switches of 8737 moves out)

- tactics: `congr!` 13.7 [6.9, 26.8], `filter_upwards` 2.8 [1.5, 4.3], `convert` 2.1 [0.6, 3.8]
- lemmas: `measurableSet_Ioi` 11.4 [6.9, 15.9], `setIntegral_congr` 11.2 [4.4, 17.5], `zero_lt_one` 6.0 [1.3, 11.4]

**26 Real functions → 28 Measure and integration** (272 switches of 6115 moves out)

- tactics: `obtain` 2.8 [1.5, 4.1], `exact` 2.6 [2.1, 3.1], `simpa` 2.0 [0.9, 3.2]
- lemmas: `mem_Ioi.mp` 12.3 [7.5, 18.5], `lt_of_lt_of_le` 4.7 [1.1, 9.1], `Or.inl` 3.6 [0.9, 7.2]

**28 Measure and integration → 54 General topology** (215 switches of 8737 moves out)

- tactics: `unfold` 20.3 [9.2, 34.0], `simpa` 3.2 [0.5, 6.6], `rcases` 2.8 [1.4, 4.7]
- lemmas: `measure_mono` 1.6 [0.5, 3.0]

**54 General topology → 28 Measure and integration** (204 switches of 5785 moves out)

- tactics: `letI` 5.9 [1.6, 11.2], `simpa` 2.9 [1.0, 5.1], `exact` 2.3 [1.8, 2.7]
- lemmas: `continuous_apply` 10.1 [1.9, 20.4], `tendsto_const_nhds` 9.0 [3.3, 16.3]

**26 Real functions → 54 General topology** (172 switches of 6115 moves out)

- tactics: `obtain` 2.9 [1.3, 5.2], `simpa` 2.5 [1.0, 4.1], `rcases` 2.0 [0.6, 3.6]

## Areas from macrostate (PCCA+ macrostates)

8423 proofs, 120136 moves, 87 switches (switch rate 0.001); 18 area pairs seen.

### Tactics, all switches

| feature | switches of moves | switch rate | lift [CI] | q |
|---|---|---|---|---|
| `aesop_cat` | 1 of 22 | 0.05 | 62.77 [0.00, 202.99] | 1.000 |
| `fun_prop` | 1 of 45 | 0.02 | 30.69 [0.00, 97.28] | 1.000 |
| `induction'` | 2 of 669 | 0.00 | 4.13 [0.00, 11.46] | 1.000 |
| `suffices` | 3 of 1126 | 0.00 | 3.68 [0.00, 8.41] | 1.000 |
| `split_ifs` | 1 of 400 | 0.00 | 3.45 [0.00, 11.11] | 1.000 |
| `positivity` | 1 of 426 | 0.00 | 3.24 [0.00, 12.73] | 1.000 |
| `set` | 1 of 548 | 0.00 | 2.52 [0.00, 8.80] | 1.000 |
| `rwa` | 2 of 1128 | 0.00 | 2.45 [0.00, 6.01] | 1.000 |
| `refine` | 14 of 8531 | 0.00 | 2.27 [1.22, 3.49] | 1.000 |
| `replace` | 1 of 709 | 0.00 | 1.95 [0.00, 6.70] | 1.000 |
| `rintro` | 4 of 2870 | 0.00 | 1.92 [0.00, 4.67] | 1.000 |
| `constructor` | 2 of 1442 | 0.00 | 1.92 [0.00, 4.59] | 1.000 |
| `obtain` | 5 of 3923 | 0.00 | 1.76 [0.38, 3.32] | 1.000 |
| `exact` | 13 of 11013 | 0.00 | 1.63 [0.77, 2.55] | 1.000 |
| `cases` | 1 of 892 | 0.00 | 1.55 [0.00, 5.56] | 1.000 |

### Cited lemmas, all switches

| feature | switches of moves | switch rate | lift [CI] | q |
|---|---|---|---|---|
| `mem_slitPlane_of_norm_lt_one` | 2 of 6 | 0.33 | 460.29 [0.00, 871.30] | 1.000 |
| `QuotientAddGroup.induction_on'` | 2 of 8 | 0.25 | 345.22 [0.00, 907.33] | 1.000 |
| `sub_eq_zero.1` | 1 of 5 | 0.20 | 276.17 [0.00, 1252.66] | 1.000 |
| `thickening_of_nonpos` | 1 of 5 | 0.20 | 276.17 [201.52, 388.97] | 1.000 |
| `filter_true_of_mem` | 2 of 11 | 0.18 | 251.07 [0.00, 910.18] | 1.000 |
| `mem_offDiag` | 1 of 6 | 0.17 | 230.15 [0.00, 826.94] | 1.000 |
| `mem_singleton_self` | 1 of 7 | 0.14 | 197.27 [0.00, 946.34] | 1.000 |
| `Continuous.continuousOn` | 1 of 11 | 0.09 | 125.53 [0.00, 426.94] | 1.000 |
| `or_assoc` | 1 of 11 | 0.09 | 125.53 [0.00, 519.35] | 1.000 |
| `Pi.single_eq_same` | 1 of 12 | 0.08 | 115.07 [0.00, 425.04] | 1.000 |
| `iUnion_mono` | 1 of 12 | 0.08 | 115.07 [0.00, 404.42] | 1.000 |
| `mem_map_of_mem` | 1 of 12 | 0.08 | 115.07 [0.00, 441.54] | 1.000 |
| `neg_sq` | 1 of 14 | 0.07 | 98.63 [0.00, 336.66] | 1.000 |
| `singleton_subset_iff.2` | 1 of 14 | 0.07 | 98.63 [0.00, 365.29] | 1.000 |
| `map_div₀` | 1 of 15 | 0.07 | 92.06 [0.00, 332.67] | 1.000 |

### Busiest area pairs

**macrostate 9 → macrostate 7** (10 switches of 115670 moves out)

- tactics: `refine` 7.1 [2.8, 11.4]

Cited lemmas are read from the tactic text (see `markov_lean.bridges`), not from LeanDojo's premise annotations, which the steps table does not keep.

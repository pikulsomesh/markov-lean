# Bridge lemmas and premise retrieval

Steps the judges saw: 128,559 in 8,423 proofs; judge rule: consensus of claude-haiku-5-5 and claude-sonnet-5-5; 91,195 steps with a goal area; 72,128 moves, judge switch rate 0.079. Premise areas reproduced from the cited names: True. 95% intervals: 2000 bootstraps over proofs.

## Variant `main`

all resolver tiers; glue folders (logic, sets, basic order, basic algebra identities) give no area. 58,086 citations of 17,052 lemmas; 28,639 steps with a goal area and a resolved lemma (29.9% of judged steps have a resolved lemma).

### 1. Step-level judge validation

| comparison | steps | accuracy | kappa |
|---|---|---|---|
| judge vs unanimous premise area (2+ premises) | 3,834 | 70.2% [68.1, 72.2] | 0.674 [0.652, 0.696] |
| judge vs the single premise's area | 20,421 | 61.1% [60.0, 62.1] | 0.579 [0.568, 0.590] |
| judge vs majority of mixed premises | 4,384 | 43.4% [41.6, 45.3] | 0.389 [0.371, 0.409] |
| judge vs file area (unanimous steps) | 3,740 | 70.8% [68.5, 72.9] | 0.682 [0.658, 0.705] |
| judge vs file area (all steps) | 89,060 | 67.8% [66.7, 68.8] | 0.655 [0.643, 0.666] |
| unanimous premise area vs file area | 4,894 | 60.3% [58.2, 62.5] | 0.567 [0.544, 0.590] |

By judge consensus confidence (judge vs unanimous premise area):

| confidence | steps | accuracy | kappa |
|---|---|---|---|
| [0.0, 0.6) | 655 | 53.9% [48.9, 58.7] | 0.482 [0.429, 0.531] |
| [0.6, 0.7) | 964 | 53.3% [49.2, 57.6] | 0.493 [0.450, 0.538] |
| [0.7, 0.8) | 1,248 | 76.3% [73.0, 79.3] | 0.741 [0.705, 0.773] |
| [0.8, 1.0) | 967 | 90.3% [87.6, 92.6] | 0.888 [0.857, 0.914] |

Confusion (rows: unanimous premise area, columns: judge; row shares):

| premise \ judge | 11 | 05 | 28 | 15 | 13 | 26 | 12 | 54 | other |
|---|---|---|---|---|---|---|---|---|---|
| 11 | 0.69 | 0.04 | 0.00 | 0.00 | 0.01 | 0.07 | 0.02 | 0.00 | 0.17 |
| 05 | 0.04 | 0.40 | 0.05 | 0.04 | 0.10 | 0.01 | 0.05 | 0.05 | 0.27 |
| 28 | 0.00 | 0.00 | 0.88 | 0.00 | 0.01 | 0.02 | 0.00 | 0.01 | 0.08 |
| 15 | 0.01 | 0.00 | 0.01 | 0.57 | 0.22 | 0.00 | 0.01 | 0.00 | 0.18 |
| 13 | 0.03 | 0.00 | 0.00 | 0.01 | 0.90 | 0.00 | 0.03 | 0.00 | 0.04 |
| 26 | 0.00 | 0.00 | 0.08 | 0.01 | 0.00 | 0.66 | 0.00 | 0.01 | 0.23 |
| 12 | 0.00 | 0.00 | 0.00 | 0.00 | 0.17 | 0.01 | 0.82 | 0.00 | 0.00 |
| 54 | 0.00 | 0.01 | 0.07 | 0.00 | 0.01 | 0.07 | 0.00 | 0.73 | 0.13 |
| other | 0.02 | 0.01 | 0.01 | 0.00 | 0.04 | 0.02 | 0.01 | 0.01 | 0.88 |

### 2. Cross-area citation while the goal stays

| steps | n | cite another area | citations out of area | conservative |
|---|---|---|---|---|
| all | 28,639 | 47.1% [46.1, 48.0] | 44.6% [43.6, 45.7] | 38.5% [37.6, 39.4] |
| stay | 20,328 | 45.4% [44.2, 46.5] | 43.0% [41.8, 44.2] | 37.9% [36.9, 38.9] |
| switch | 2,092 | 54.8% [52.5, 57.0] | 51.9% [49.6, 54.0] | 41.0% [38.7, 43.3] |
| no_next_label | 6,219 | 50.0% [48.5, 51.5] | 47.5% [46.0, 49.0] | 39.9% [38.4, 41.4] |

Switch minus stay: 9.5% [6.9, 11.9] points. Same-taxonomy control (lemma area vs theorem file area): 54.1% [53.1, 55.0] of steps (stay 46.9% [45.9, 48.0], switch 65.9% [63.5, 68.2]). Steps with 2+ lemmas spanning 2+ areas: 54.3% [53.1, 55.7].

Cross-area share by resolver tier: namespace_majority 53.8% of 14,072 citations (39.2% of all cross); namespace_open 18.7% of 10,226 citations (9.9% of all cross); exact 46.0% of 10,113 citations (24.1% of all cross); suffix 58.3% of 8,841 citations (26.7% of all cross).

### 3. Coupling of judge switches and premise-area changes

| pairs | n | P(premise change) | P(switch \| change) | P(switch \| no change) | odds ratio |
|---|---|---|---|---|---|
| all_pairs | 21,798 | 42.5% [41.4, 43.5] | 26.3% [25.0, 27.6] | 6.3% [5.9, 6.9] | 5.26 [4.75, 5.84] |
| adjacent | 8,949 | 40.7% [39.3, 42.0] | 16.6% [15.3, 18.1] | 4.4% [3.9, 5.1] | 4.29 [3.66, 5.05] |

Against a within-proof shuffle on the same 21,798 pairs: premise switch rate 0.425 [0.414, 0.435] vs shuffle 0.439 [0.430, 0.449] (ratio 0.966 [0.958, 0.976]); judge 0.148 [0.141, 0.156] vs 0.176 [0.168, 0.185] (ratio 0.840 [0.823, 0.858]).

At 2,092 judge switches a→b with a resolved lemma, the tactic cites a lemma from b in 18.6% [16.8, 20.3] of moves, against 7.6% [7.0, 8.2] expected from moves that stay in a (lift 2.46 [2.21, 2.72]). It cites a lemma from a in 58.0% [55.8, 60.3] of switches and 65.6% [64.6, 66.7] of stays.

### 4. Concentration of cross-area citations

43,252 citations of 14,511 lemmas from steps with a goal area; 44.6% cross-area.

| citations | Gini | lemmas for 50% | lemmas for 80% | lemmas with any |
|---|---|---|---|---|
| cross | 0.822 | 568 | 2,471 | 5,931 |
| within | 0.619 | 1,712 | 5,217 | 10,007 |
| all | 0.530 | 1,696 | 6,504 | 14,511 |
| cross, thinning null | 0.646 [0.641, 0.651] | 1471 | 5261 | 9121 |

Gini of cross minus null: 0.176. Lemmas with 10+ citations that are mostly cross-area: 52.6% (null 27.0%, 667 lemmas). Top 25 bridge lemmas carry 10.8% of cross citations. Goal-area entropy, median: 0.65 bits (lemmas with 5+ citations), 3.24 bits (top list); distinct citing goal areas, median 2 and 14.

Held out (200 random half splits of the proofs; rank on one half, count on the other):

| top N | cross by cross rank | cross by popularity rank | within by within rank |
|---|---|---|---|
| 25 | 10.2% [9.6, 10.8] | 9.4% [8.5, 10.2] | 3.9% [3.4, 4.3] |
| 100 | 22.2% [21.3, 23.1] | 19.8% [18.7, 20.8] | 9.0% [8.4, 9.7] |
| 500 | 40.8% [39.7, 41.8] | 37.0% [35.9, 38.1] | 19.5% [18.7, 20.5] |

### 5. Area-restricted premise retrieval

| anchor | k | steps losing a premise | citations out | stay | switch |
|---|---|---|---|---|---|
| goal | 0 | 47.1% [46.1, 48.0] | 44.6% [43.6, 45.7] | 45.4% [44.2, 46.5] | 54.8% [52.5, 57.0] |
| goal | 1 | 34.1% [33.2, 35.0] | 30.6% [29.7, 31.5] | 32.8% [31.8, 33.8] | 40.8% [38.5, 43.0] |
| goal | 2 | 26.6% [25.8, 27.4] | 22.8% [22.0, 23.6] | 25.5% [24.6, 26.4] | 31.4% [29.2, 33.5] |
| goal | 3 | 21.3% [20.6, 22.0] | 17.7% [17.1, 18.4] | 20.2% [19.5, 21.0] | 25.5% [23.5, 27.5] |
| goal | 4 | 17.7% [17.1, 18.4] | 14.6% [14.0, 15.2] | 16.9% [16.1, 17.6] | 21.7% [19.8, 23.6] |
| goal | 5 | 14.5% [13.9, 15.1] | 11.6% [11.1, 12.1] | 13.6% [13.0, 14.3] | 18.7% [17.0, 20.6] |
| file_area | 0 | 54.1% [53.1, 55.0] | 51.5% [50.4, 52.5] | n/a | n/a |
| file_area | 1 | 41.7% [40.7, 42.7] | 38.0% [37.0, 39.0] | n/a | n/a |
| file_area | 2 | 33.4% [32.5, 34.3] | 29.4% [28.5, 30.3] | n/a | n/a |
| file_area | 3 | 25.9% [25.1, 26.7] | 22.0% [21.3, 22.8] | n/a | n/a |
| file_area | 4 | 20.8% [20.1, 21.5] | 17.3% [16.7, 18.0] | n/a | n/a |
| file_area | 5 | 16.6% [16.0, 17.3] | 13.5% [12.9, 14.1] | n/a | n/a |
| proof_area | 0 | 57.6% [56.5, 58.7] | 55.3% [54.1, 56.4] | n/a | n/a |
| proof_area | 1 | 41.9% [40.9, 43.0] | 38.2% [37.0, 39.3] | n/a | n/a |
| proof_area | 2 | 32.2% [31.2, 33.2] | 28.3% [27.3, 29.3] | n/a | n/a |
| proof_area | 3 | 25.1% [24.3, 26.0] | 21.3% [20.4, 22.1] | n/a | n/a |
| proof_area | 4 | 20.6% [19.8, 21.4] | 16.9% [16.2, 17.6] | n/a | n/a |
| proof_area | 5 | 17.0% [16.2, 17.7] | 13.6% [13.0, 14.3] | n/a | n/a |

### Top bridge lemmas

| # | lemma | area | cites | cross | share | proofs | top other citing areas |
|---|---|---|---|---|---|---|---|
| 1 | `Ordinal.smul_eq_mul` | 03 | 209 | 209 | 1.00 | 150 | 28:56, 13:42, 15:20, 26:16 |
| 2 | `Int.le_of_eq` | 11 | 129 | 124 | 0.96 | 105 | 28:33, 26:25, 13:23, 46:8 |
| 3 | `ManyOneDegree.le_refl` | 03 | 122 | 118 | 0.97 | 78 | 26:30, 11:18, 28:12, 46:10 |
| 4 | `CategoryTheory.NonPreadditiveAbelian.neg_neg` | 18 | 113 | 112 | 0.99 | 74 | 26:30, 30:26, 11:10, 15:6 |
| 5 | `FractionalIdeal.div_eq_mul_inv` | 13 | 112 | 106 | 0.95 | 82 | 26:34, 30:17, 28:15, 40:9 |
| 6 | `IsNilpotent.pow_succ` | 13 | 119 | 95 | 0.80 | 81 | 11:26, 26:21, 20:10 |
| 7 | `Ring.two_ne_zero` | 12 | 98 | 86 | 0.88 | 65 | 26:23, 11:17, 28:14 |
| 8 | `RelEmbedding.collapseF.not_lt` | 06 | 82 | 80 | 0.98 | 64 | 28:19, 11:12, 26:10, 03:9 |
| 9 | `Int.one_ne_zero` | 11 | 90 | 77 | 0.86 | 70 | 26:17, 12:14, 28:12 |
| 10 | `Finset.mem_image` | 05 | 95 | 76 | 0.80 | 81 | 03:13, 11:9, 26:9 |
| 11 | `SetLike.mem_coe` | 08 | 76 | 76 | 1.00 | 61 | 13:15, 46:13, 20:13, 15:8 |
| 12 | `smul_sub` | 20 | 74 | 74 | 1.00 | 49 | 46:27, 15:12, 13:6, 28:6 |
| 13 | `Nat.cast_one` | 11 | 96 | 73 | 0.76 | 69 | 26:19, 03:8, 05:8 |
| 14 | `CategoryTheory.NonPreadditiveAbelian.neg_sub` | 18 | 73 | 73 | 1.00 | 53 | 26:19, 46:13, 28:7, 13:6 |
| 15 | `Finset.mem_univ` | 05 | 92 | 70 | 0.76 | 65 | 15:17, 11:7, 28:7 |
| 16 | `Nat.cast_zero` | 11 | 91 | 69 | 0.76 | 60 | 16:14, 26:11, 12:10 |
| 17 | `inv_mul_cancel` | 20 | 69 | 69 | 1.00 | 51 | 26:14, 46:13, 28:9, 51:6 |
| 18 | `Finset.inter_comm` | 05 | 70 | 68 | 0.97 | 41 | 54:34, 28:22, 26:4, 03:3 |
| 19 | `MeasureTheory.Measure.map_sum` | 28 | 69 | 66 | 0.96 | 52 | 13:25, 15:23, 46:7, 12:5 |
| 20 | `map_pow` | 20 | 68 | 66 | 0.97 | 46 | 12:33, 13:22, 11:5, 40:3 |
| 21 | `Ordinal.zero_sub` | 03 | 67 | 66 | 0.98 | 49 | 26:15, 12:14, 46:10, 28:5 |
| 22 | `Real.norm_eq_abs` | 26 | 104 | 64 | 0.61 | 70 | 28:24, 46:23, 51:7 |
| 23 | `ENNReal.pow_ne_zero` | 28 | 63 | 59 | 0.94 | 51 | 13:25, 11:13, 12:9, 26:6 |
| 24 | `neg_div` | 12 | 55 | 54 | 0.98 | 36 | 26:32, 30:13, 42:3, 11:2 |
| 25 | `Finset.sum_congr` | 05 | 59 | 53 | 0.90 | 51 | 15:12, 13:12, 28:10 |

## Variant `strict`

only names resolved exactly or inside the theorem's own namespaces. 26,346 citations of 10,254 lemmas; 16,147 steps with a goal area and a resolved lemma (16.3% of judged steps have a resolved lemma).

### 1. Step-level judge validation

| comparison | steps | accuracy | kappa |
|---|---|---|---|
| judge vs unanimous premise area (2+ premises) | 1,793 | 78.4% [75.6, 81.1] | 0.763 [0.732, 0.792] |
| judge vs the single premise's area | 13,291 | 70.6% [69.4, 71.9] | 0.682 [0.669, 0.695] |
| judge vs majority of mixed premises | 1,063 | 42.6% [39.4, 45.9] | 0.383 [0.349, 0.418] |
| judge vs file area (unanimous steps) | 1,793 | 76.9% [74.1, 79.6] | 0.746 [0.716, 0.776] |
| judge vs file area (all steps) | 89,060 | 67.8% [66.7, 68.8] | 0.655 [0.643, 0.666] |
| unanimous premise area vs file area | 2,236 | 80.3% [78.0, 82.6] | 0.784 [0.759, 0.810] |

By judge consensus confidence (judge vs unanimous premise area):

| confidence | steps | accuracy | kappa |
|---|---|---|---|
| [0.0, 0.6) | 209 | 71.8% [64.2, 78.4] | 0.673 [0.590, 0.744] |
| [0.6, 0.7) | 394 | 55.6% [48.9, 62.5] | 0.522 [0.449, 0.593] |
| [0.7, 0.8) | 622 | 82.0% [78.0, 85.8] | 0.803 [0.760, 0.844] |
| [0.8, 1.0) | 568 | 92.8% [89.9, 95.4] | 0.914 [0.881, 0.945] |

Confusion (rows: unanimous premise area, columns: judge; row shares):

| premise \ judge | 28 | 11 | 26 | 15 | 12 | 03 | 13 | 05 | other |
|---|---|---|---|---|---|---|---|---|---|
| 28 | 0.89 | 0.00 | 0.01 | 0.01 | 0.00 | 0.00 | 0.00 | 0.00 | 0.09 |
| 11 | 0.01 | 0.81 | 0.07 | 0.00 | 0.03 | 0.00 | 0.01 | 0.01 | 0.06 |
| 26 | 0.12 | 0.01 | 0.61 | 0.00 | 0.00 | 0.00 | 0.00 | 0.01 | 0.26 |
| 15 | 0.00 | 0.01 | 0.00 | 0.77 | 0.01 | 0.00 | 0.04 | 0.00 | 0.17 |
| 12 | 0.00 | 0.00 | 0.03 | 0.00 | 0.81 | 0.00 | 0.15 | 0.00 | 0.01 |
| 03 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.69 | 0.00 | 0.02 | 0.28 |
| 13 | 0.00 | 0.03 | 0.00 | 0.01 | 0.03 | 0.00 | 0.89 | 0.00 | 0.05 |
| 05 | 0.01 | 0.02 | 0.00 | 0.04 | 0.01 | 0.00 | 0.03 | 0.68 | 0.20 |
| other | 0.03 | 0.04 | 0.03 | 0.01 | 0.01 | 0.00 | 0.03 | 0.00 | 0.86 |

### 2. Cross-area citation while the goal stays

| steps | n | cite another area | citations out of area | conservative |
|---|---|---|---|---|
| all | 16,147 | 33.1% [31.9, 34.4] | 32.3% [31.0, 33.6] | 20.5% [19.5, 21.4] |
| stay | 11,582 | 30.8% [29.5, 32.2] | 30.1% [28.7, 31.6] | 19.7% [18.6, 20.7] |
| switch | 1,205 | 44.3% [41.4, 47.3] | 42.5% [39.6, 45.4] | 23.5% [21.0, 25.9] |
| no_next_label | 3,360 | 37.0% [35.1, 38.9] | 36.2% [34.2, 38.2] | 22.2% [20.6, 23.9] |

Switch minus stay: 13.5% [10.5, 16.4] points. Same-taxonomy control (lemma area vs theorem file area): 33.2% [32.0, 34.3] of steps (stay 27.3% [26.1, 28.6], switch 47.2% [44.0, 50.3]). Steps with 2+ lemmas spanning 2+ areas: 39.0% [36.9, 41.2].

Cross-area share by resolver tier: namespace_open 18.7% of 10,226 citations (29.2% of all cross); exact 46.0% of 10,113 citations (70.8% of all cross).

### 3. Coupling of judge switches and premise-area changes

| pairs | n | P(premise change) | P(switch \| change) | P(switch \| no change) | odds ratio |
|---|---|---|---|---|---|
| all_pairs | 10,532 | 28.5% [27.2, 29.8] | 31.6% [29.6, 33.9] | 5.9% [5.3, 6.6] | 7.34 [6.37, 8.58] |
| adjacent | 3,341 | 26.5% [24.6, 28.4] | 20.0% [17.1, 23.2] | 3.6% [2.8, 4.4] | 6.73 [5.11, 9.17] |

Against a within-proof shuffle on the same 10,532 pairs: premise switch rate 0.285 [0.272, 0.298] vs shuffle 0.290 [0.277, 0.302] (ratio 0.983 [0.969, 0.998]); judge 0.133 [0.124, 0.141] vs 0.146 [0.136, 0.156] (ratio 0.908 [0.885, 0.931]).

At 1,205 judge switches a→b with a resolved lemma, the tactic cites a lemma from b in 17.8% [15.5, 20.2] of moves, against 6.5% [5.7, 7.5] expected from moves that stay in a (lift 2.74 [2.33, 3.16]). It cites a lemma from a in 62.3% [59.4, 65.3] of switches and 73.8% [72.6, 75.1] of stays.

### 4. Concentration of cross-area citations

20,339 citations of 8,687 lemmas from steps with a goal area; 32.3% cross-area.

| citations | Gini | lemmas for 50% | lemmas for 80% | lemmas with any |
|---|---|---|---|---|
| cross | 0.830 | 421 | 1,467 | 2,781 |
| within | 0.564 | 1,234 | 3,666 | 6,419 |
| all | 0.449 | 1,463 | 4,620 | 8,687 |
| cross, thinning null | 0.667 [0.660, 0.675] | 1004 | 2865 | 4181 |

Gini of cross minus null: 0.162. Lemmas with 10+ citations that are mostly cross-area: 37.9% (null 5.4%, 203 lemmas). Top 25 bridge lemmas carry 15.0% of cross citations. Goal-area entropy, median: 0.00 bits (lemmas with 5+ citations), 2.37 bits (top list); distinct citing goal areas, median 1 and 8.

Held out (200 random half splits of the proofs; rank on one half, count on the other):

| top N | cross by cross rank | cross by popularity rank | within by within rank |
|---|---|---|---|
| 25 | 13.9% [12.3, 15.0] | 11.5% [9.9, 13.1] | 4.6% [4.0, 5.3] |
| 100 | 22.6% [21.0, 24.1] | 18.8% [17.1, 20.2] | 9.7% [8.8, 10.7] |
| 500 | 35.8% [34.1, 37.5] | 29.7% [27.8, 31.9] | 19.8% [18.8, 21.0] |

### 5. Area-restricted premise retrieval

| anchor | k | steps losing a premise | citations out | stay | switch |
|---|---|---|---|---|---|
| goal | 0 | 33.1% [31.9, 34.4] | 32.3% [31.0, 33.6] | 30.8% [29.5, 32.2] | 44.3% [41.4, 47.3] |
| goal | 1 | 22.7% [21.7, 23.8] | 21.5% [20.5, 22.6] | 21.2% [20.1, 22.3] | 29.5% [26.8, 32.4] |
| goal | 2 | 17.9% [17.0, 18.9] | 16.5% [15.6, 17.4] | 16.8% [15.9, 17.9] | 23.1% [20.5, 25.6] |
| goal | 3 | 13.6% [12.9, 14.4] | 12.3% [11.5, 13.0] | 12.7% [11.8, 13.6] | 18.3% [15.9, 20.6] |
| goal | 4 | 10.8% [10.1, 11.5] | 9.6% [9.0, 10.3] | 10.0% [9.3, 10.8] | 14.5% [12.5, 16.7] |
| goal | 5 | 8.1% [7.6, 8.7] | 7.2% [6.6, 7.7] | 7.3% [6.7, 8.0] | 12.5% [10.6, 14.6] |
| file_area | 0 | 33.2% [32.0, 34.3] | 32.0% [30.8, 33.2] | n/a | n/a |
| file_area | 1 | 24.7% [23.7, 25.8] | 23.5% [22.4, 24.6] | n/a | n/a |
| file_area | 2 | 19.1% [18.1, 20.0] | 17.8% [16.8, 18.7] | n/a | n/a |
| file_area | 3 | 14.9% [14.0, 15.7] | 13.7% [12.9, 14.5] | n/a | n/a |
| file_area | 4 | 12.1% [11.4, 12.9] | 10.9% [10.2, 11.6] | n/a | n/a |
| file_area | 5 | 9.6% [8.9, 10.3] | 8.5% [7.9, 9.1] | n/a | n/a |
| proof_area | 0 | 40.9% [39.5, 42.4] | 39.8% [38.3, 41.2] | n/a | n/a |
| proof_area | 1 | 27.7% [26.4, 28.9] | 26.2% [24.9, 27.4] | n/a | n/a |
| proof_area | 2 | 21.0% [19.9, 22.1] | 19.5% [18.4, 20.6] | n/a | n/a |
| proof_area | 3 | 16.9% [15.9, 17.9] | 15.4% [14.4, 16.3] | n/a | n/a |
| proof_area | 4 | 13.3% [12.5, 14.2] | 12.1% [11.3, 12.9] | n/a | n/a |
| proof_area | 5 | 10.4% [9.6, 11.2] | 9.3% [8.6, 10.1] | n/a | n/a |

### Top bridge lemmas

| # | lemma | area | cites | cross | share | proofs | top other citing areas |
|---|---|---|---|---|---|---|---|
| 1 | `smul_sub` | 20 | 74 | 74 | 1.00 | 49 | 46:27, 15:12, 13:6, 28:6 |
| 2 | `Nat.cast_one` | 11 | 96 | 73 | 0.76 | 69 | 26:19, 03:8, 05:8 |
| 3 | `inv_mul_cancel` | 20 | 69 | 69 | 1.00 | 51 | 26:14, 46:13, 28:9, 51:6 |
| 4 | `map_pow` | 20 | 68 | 66 | 0.97 | 46 | 12:33, 13:22, 11:5, 40:3 |
| 5 | `neg_div` | 12 | 55 | 54 | 0.98 | 36 | 26:32, 30:13, 42:3, 11:2 |
| 6 | `Nat.cast_add` | 11 | 79 | 52 | 0.66 | 52 | 26:12, 12:8, 17:8 |
| 7 | `nsmul_eq_mul` | 11 | 56 | 52 | 0.93 | 42 | 28:14, 26:11, 05:8, 13:5 |
| 8 | `List.prod_cons` | 05 | 47 | 47 | 1.00 | 23 | 16:20, 20:13, 15:8, 11:5 |
| 9 | `neg_smul` | 15 | 55 | 45 | 0.82 | 35 | 17:9, 51:8, 42:6 |
| 10 | `norm_smul` | 46 | 110 | 42 | 0.38 | 76 | 30:17, 26:9, 28:8 |
| 11 | `smul_neg` | 20 | 39 | 39 | 1.00 | 23 | 17:11, 51:6, 46:5, 16:5 |
| 12 | `IsScalarTower.algebraMap_eq` | 16 | 38 | 38 | 1.00 | 22 | 13:30, 12:8 |
| 13 | `Nat.cast_mul` | 11 | 66 | 34 | 0.52 | 47 | 05:7, 30:6, 26:5 |
| 14 | `sub_smul` | 15 | 49 | 34 | 0.69 | 28 | 46:22, 51:5, 13:3 |
| 15 | `IsScalarTower.algebraMap_apply` | 16 | 30 | 30 | 1.00 | 20 | 13:25, 12:4, 11:1 |
| 16 | `Int.cast_one` | 11 | 43 | 29 | 0.67 | 33 | 12:7, 26:7, 46:4 |
| 17 | `nhdsWithin_le_nhds` | 54 | 49 | 27 | 0.55 | 30 | 26:17, 28:5, 30:5 |
| 18 | `Finset.coe_insert` | 05 | 27 | 26 | 0.96 | 13 | 13:13, 54:3, 51:3, 15:3 |
| 19 | `dvd_zero` | 20 | 25 | 24 | 0.96 | 21 | 11:13, 13:9, 12:2 |
| 20 | `Int.cast_neg` | 11 | 32 | 23 | 0.72 | 24 | 26:7, 30:4, 46:3 |
| 21 | `NoZeroSMulDivisors.algebraMap_injective` | 16 | 23 | 23 | 1.00 | 15 | 13:16, 12:7 |
| 22 | `pow_dvd_pow` | 08 | 23 | 23 | 1.00 | 20 | 11:11, 13:8, 20:3, 16:1 |
| 23 | `add_div` | 12 | 32 | 22 | 0.69 | 25 | 26:9, 30:5, 11:4 |
| 24 | `Int.cast_mul` | 16 | 24 | 22 | 0.92 | 18 | 11:12, 20:3, 17:2 |
| 25 | `Finset.coe_image` | 05 | 22 | 21 | 0.95 | 19 | 13:12, 03:3, 51:2 |

## Variant `no_suffix`

all tiers but the suffix tier (bare names placed by the one area of the indexed names they end). 46,117 citations of 15,338 lemmas; 23,979 steps with a goal area and a resolved lemma (25.0% of judged steps have a resolved lemma).

### 1. Step-level judge validation

| comparison | steps | accuracy | kappa |
|---|---|---|---|
| judge vs unanimous premise area (2+ premises) | 3,562 | 68.2% [66.2, 70.3] | 0.651 [0.628, 0.673] |
| judge vs the single premise's area | 17,837 | 64.2% [63.1, 65.3] | 0.613 [0.601, 0.624] |
| judge vs majority of mixed premises | 2,580 | 40.7% [38.5, 43.0] | 0.358 [0.334, 0.382] |
| judge vs file area (unanimous steps) | 3,470 | 71.9% [69.7, 74.0] | 0.693 [0.669, 0.716] |
| judge vs file area (all steps) | 89,060 | 67.8% [66.7, 68.8] | 0.655 [0.643, 0.666] |
| unanimous premise area vs file area | 4,598 | 59.9% [57.7, 62.1] | 0.560 [0.537, 0.585] |

By judge consensus confidence (judge vs unanimous premise area):

| confidence | steps | accuracy | kappa |
|---|---|---|---|
| [0.0, 0.6) | 622 | 53.7% [48.7, 58.5] | 0.477 [0.425, 0.528] |
| [0.6, 0.7) | 894 | 49.6% [45.2, 54.0] | 0.451 [0.405, 0.497] |
| [0.7, 0.8) | 1,159 | 74.3% [71.0, 77.4] | 0.718 [0.682, 0.752] |
| [0.8, 1.0) | 887 | 89.3% [86.5, 91.8] | 0.877 [0.845, 0.905] |

Confusion (rows: unanimous premise area, columns: judge; row shares):

| premise \ judge | 11 | 05 | 15 | 28 | 13 | 26 | 12 | 54 | other |
|---|---|---|---|---|---|---|---|---|---|
| 11 | 0.68 | 0.04 | 0.00 | 0.01 | 0.01 | 0.07 | 0.02 | 0.00 | 0.18 |
| 05 | 0.05 | 0.35 | 0.05 | 0.05 | 0.10 | 0.01 | 0.06 | 0.02 | 0.29 |
| 15 | 0.01 | 0.00 | 0.59 | 0.01 | 0.21 | 0.00 | 0.01 | 0.00 | 0.17 |
| 28 | 0.00 | 0.00 | 0.01 | 0.90 | 0.00 | 0.01 | 0.00 | 0.01 | 0.07 |
| 13 | 0.02 | 0.00 | 0.01 | 0.00 | 0.90 | 0.00 | 0.03 | 0.00 | 0.04 |
| 26 | 0.01 | 0.01 | 0.01 | 0.11 | 0.00 | 0.60 | 0.01 | 0.01 | 0.26 |
| 12 | 0.00 | 0.00 | 0.00 | 0.00 | 0.17 | 0.01 | 0.80 | 0.00 | 0.01 |
| 54 | 0.00 | 0.01 | 0.00 | 0.08 | 0.01 | 0.07 | 0.00 | 0.66 | 0.18 |
| other | 0.03 | 0.01 | 0.00 | 0.02 | 0.05 | 0.01 | 0.01 | 0.01 | 0.87 |

### 2. Cross-area citation while the goal stays

| steps | n | cite another area | citations out of area | conservative |
|---|---|---|---|---|
| all | 23,979 | 42.1% [41.0, 43.2] | 41.1% [39.9, 42.3] | 32.5% [31.5, 33.4] |
| stay | 17,121 | 40.6% [39.3, 41.9] | 39.8% [38.5, 41.1] | 32.1% [31.0, 33.2] |
| switch | 1,708 | 48.7% [46.1, 51.1] | 47.4% [44.7, 49.9] | 33.2% [30.8, 35.5] |
| no_next_label | 5,150 | 44.8% [43.2, 46.5] | 43.4% [41.6, 45.1] | 33.5% [31.9, 35.0] |

Switch minus stay: 8.1% [5.4, 10.8] points. Same-taxonomy control (lemma area vs theorem file area): 47.9% [46.8, 49.0] of steps (stay 40.5% [39.3, 41.7], switch 59.9% [57.2, 62.6]). Steps with 2+ lemmas spanning 2+ areas: 42.7% [41.2, 44.2].

Cross-area share by resolver tier: namespace_majority 53.8% of 14,072 citations (53.5% of all cross); namespace_open 18.7% of 10,226 citations (13.6% of all cross); exact 46.0% of 10,113 citations (32.9% of all cross).

### 3. Coupling of judge switches and premise-area changes

| pairs | n | P(premise change) | P(switch \| change) | P(switch \| no change) | odds ratio |
|---|---|---|---|---|---|
| all_pairs | 17,590 | 36.0% [34.9, 37.1] | 28.2% [26.7, 29.9] | 6.6% [6.0, 7.2] | 5.60 [5.00, 6.31] |
| adjacent | 6,862 | 34.2% [32.7, 35.8] | 17.0% [15.3, 18.9] | 4.5% [3.9, 5.2] | 4.35 [3.61, 5.28] |

Against a within-proof shuffle on the same 17,590 pairs: premise switch rate 0.360 [0.349, 0.371] vs shuffle 0.374 [0.363, 0.384] (ratio 0.963 [0.952, 0.975]); judge 0.144 [0.137, 0.152] vs 0.167 [0.159, 0.177] (ratio 0.858 [0.839, 0.879]).

At 1,708 judge switches a→b with a resolved lemma, the tactic cites a lemma from b in 18.4% [16.5, 20.4] of moves, against 6.9% [6.3, 7.6] expected from moves that stay in a (lift 2.67 [2.36, 2.98]). It cites a lemma from a in 60.7% [58.2, 63.2] of switches and 67.3% [66.1, 68.4] of stays.

### 4. Concentration of cross-area citations

34,411 citations of 12,993 lemmas from steps with a goal area; 41.1% cross-area.

| citations | Gini | lemmas for 50% | lemmas for 80% | lemmas with any |
|---|---|---|---|---|
| cross | 0.806 | 656 | 2,347 | 5,139 |
| within | 0.602 | 1,654 | 4,959 | 9,013 |
| all | 0.490 | 1,832 | 6,150 | 12,993 |
| cross, thinning null | 0.638 [0.633, 0.645] | 1528 | 4784 | 7612 |

Gini of cross minus null: 0.168. Lemmas with 10+ citations that are mostly cross-area: 51.0% (null 18.4%, 463 lemmas). Top 25 bridge lemmas carry 9.3% of cross citations. Goal-area entropy, median: 0.59 bits (lemmas with 5+ citations), 2.86 bits (top list); distinct citing goal areas, median 2 and 10.

Held out (200 random half splits of the proofs; rank on one half, count on the other):

| top N | cross by cross rank | cross by popularity rank | within by within rank |
|---|---|---|---|
| 25 | 8.3% [7.7, 9.0] | 7.3% [6.5, 8.1] | 4.1% [3.6, 4.6] |
| 100 | 19.1% [17.9, 20.2] | 16.3% [15.0, 17.5] | 8.8% [8.1, 9.4] |
| 500 | 35.1% [33.6, 36.4] | 31.2% [29.9, 32.5] | 18.7% [17.8, 19.7] |

### 5. Area-restricted premise retrieval

| anchor | k | steps losing a premise | citations out | stay | switch |
|---|---|---|---|---|---|
| goal | 0 | 42.1% [41.0, 43.2] | 41.1% [39.9, 42.3] | 40.6% [39.3, 41.9] | 48.7% [46.1, 51.1] |
| goal | 1 | 27.9% [27.0, 28.9] | 25.9% [25.0, 26.9] | 26.8% [25.7, 27.8] | 33.7% [31.2, 36.0] |
| goal | 2 | 20.6% [19.8, 21.5] | 18.3% [17.5, 19.2] | 19.7% [18.8, 20.6] | 24.9% [22.7, 27.1] |
| goal | 3 | 15.7% [15.0, 16.4] | 13.4% [12.7, 14.0] | 14.7% [13.9, 15.6] | 20.0% [18.1, 22.0] |
| goal | 4 | 11.8% [11.2, 12.5] | 10.0% [9.5, 10.6] | 11.1% [10.4, 11.8] | 15.0% [13.2, 16.8] |
| goal | 5 | 8.6% [8.1, 9.2] | 7.2% [6.7, 7.7] | 8.0% [7.4, 8.6] | 12.6% [10.9, 14.2] |
| file_area | 0 | 47.9% [46.8, 49.0] | 46.5% [45.4, 47.7] | n/a | n/a |
| file_area | 1 | 34.4% [33.4, 35.5] | 32.0% [30.9, 33.1] | n/a | n/a |
| file_area | 2 | 25.6% [24.7, 26.6] | 23.4% [22.4, 24.4] | n/a | n/a |
| file_area | 3 | 18.8% [18.1, 19.6] | 16.6% [15.8, 17.4] | n/a | n/a |
| file_area | 4 | 13.9% [13.2, 14.6] | 11.8% [11.2, 12.5] | n/a | n/a |
| file_area | 5 | 10.1% [9.6, 10.7] | 8.5% [8.0, 9.1] | n/a | n/a |
| proof_area | 0 | 52.9% [51.6, 54.1] | 51.6% [50.3, 52.9] | n/a | n/a |
| proof_area | 1 | 35.4% [34.3, 36.5] | 32.8% [31.6, 34.0] | n/a | n/a |
| proof_area | 2 | 25.4% [24.4, 26.5] | 23.0% [21.9, 24.0] | n/a | n/a |
| proof_area | 3 | 18.9% [18.1, 19.8] | 16.6% [15.7, 17.5] | n/a | n/a |
| proof_area | 4 | 14.7% [14.0, 15.5] | 12.7% [11.9, 13.4] | n/a | n/a |
| proof_area | 5 | 10.6% [10.0, 11.3] | 8.9% [8.3, 9.5] | n/a | n/a |

### Top bridge lemmas

| # | lemma | area | cites | cross | share | proofs | top other citing areas |
|---|---|---|---|---|---|---|---|
| 1 | `SetLike.mem_coe` | 08 | 76 | 76 | 1.00 | 61 | 13:15, 46:13, 20:13, 15:8 |
| 2 | `smul_sub` | 20 | 74 | 74 | 1.00 | 49 | 46:27, 15:12, 13:6, 28:6 |
| 3 | `Nat.cast_one` | 11 | 96 | 73 | 0.76 | 69 | 26:19, 03:8, 05:8 |
| 4 | `Finset.mem_univ` | 05 | 92 | 70 | 0.76 | 65 | 15:17, 11:7, 28:7 |
| 5 | `Nat.cast_zero` | 11 | 91 | 69 | 0.76 | 60 | 16:14, 26:11, 12:10 |
| 6 | `inv_mul_cancel` | 20 | 69 | 69 | 1.00 | 51 | 26:14, 46:13, 28:9, 51:6 |
| 7 | `map_pow` | 20 | 68 | 66 | 0.97 | 46 | 12:33, 13:22, 11:5, 40:3 |
| 8 | `Real.norm_eq_abs` | 26 | 104 | 64 | 0.61 | 70 | 28:24, 46:23, 51:7 |
| 9 | `neg_div` | 12 | 55 | 54 | 0.98 | 36 | 26:32, 30:13, 42:3, 11:2 |
| 10 | `Finset.sum_congr` | 05 | 59 | 53 | 0.90 | 51 | 15:12, 13:12, 28:10 |
| 11 | `Nat.cast_add` | 11 | 79 | 52 | 0.66 | 52 | 26:12, 12:8, 17:8 |
| 12 | `nsmul_eq_mul` | 11 | 56 | 52 | 0.93 | 42 | 28:14, 26:11, 05:8, 13:5 |
| 13 | `Submodule.span` | 15 | 56 | 51 | 0.91 | 35 | 13:39, 17:6, 11:2 |
| 14 | `Nat.cast_succ` | 11 | 55 | 50 | 0.91 | 35 | 26:18, 16:12, 03:5 |
| 15 | `List.prod_cons` | 05 | 47 | 47 | 1.00 | 23 | 16:20, 20:13, 15:8, 11:5 |
| 16 | `neg_smul` | 15 | 55 | 45 | 0.82 | 35 | 17:9, 51:8, 42:6 |
| 17 | `norm_smul` | 46 | 110 | 42 | 0.38 | 76 | 30:17, 26:9, 28:8 |
| 18 | `Submonoid.powers` | 20 | 44 | 42 | 0.95 | 20 | 13:42 |
| 19 | `Nat.add_assoc` | 11 | 64 | 41 | 0.64 | 36 | 68:39, 05:2 |
| 20 | `Nat.succ_eq_add_one` | 11 | 51 | 40 | 0.78 | 35 | 05:8, 68:6, 13:5 |
| 21 | `smul_neg` | 20 | 39 | 39 | 1.00 | 23 | 17:11, 51:6, 46:5, 16:5 |
| 22 | `IsScalarTower.algebraMap_eq` | 16 | 38 | 38 | 1.00 | 22 | 13:30, 12:8 |
| 23 | `Algebra.id.smul_eq_mul` | 13 | 42 | 37 | 0.88 | 31 | 28:13, 26:8, 15:4 |
| 24 | `Finset.mul_sum` | 05 | 36 | 36 | 1.00 | 23 | 15:8, 13:8, 11:5, 26:5 |
| 25 | `Nat.cast_nonneg` | 11 | 40 | 35 | 0.88 | 26 | 26:28, 05:4, 46:2 |

## Variant `glue`

all tiers, glue folders keep their MSC code. 72,134 citations of 19,745 lemmas; 32,978 steps with a goal area and a resolved lemma (35.0% of judged steps have a resolved lemma).

### 1. Step-level judge validation

| comparison | steps | accuracy | kappa |
|---|---|---|---|
| judge vs unanimous premise area (2+ premises) | 4,094 | 63.4% [61.4, 65.4] | 0.604 [0.583, 0.625] |
| judge vs the single premise's area | 22,369 | 54.9% [53.9, 55.9] | 0.515 [0.505, 0.526] |
| judge vs majority of mixed premises | 6,515 | 38.6% [37.1, 40.1] | 0.343 [0.328, 0.358] |
| judge vs file area (unanimous steps) | 3,989 | 69.5% [67.3, 71.5] | 0.671 [0.648, 0.692] |
| judge vs file area (all steps) | 89,060 | 67.8% [66.7, 68.8] | 0.655 [0.643, 0.666] |
| unanimous premise area vs file area | 5,381 | 52.8% [50.8, 54.8] | 0.490 [0.468, 0.511] |

By judge consensus confidence (judge vs unanimous premise area):

| confidence | steps | accuracy | kappa |
|---|---|---|---|
| [0.0, 0.6) | 800 | 48.8% [44.2, 53.2] | 0.427 [0.381, 0.472] |
| [0.6, 0.7) | 1,063 | 46.5% [42.5, 50.4] | 0.426 [0.386, 0.467] |
| [0.7, 0.8) | 1,296 | 69.3% [66.0, 72.3] | 0.667 [0.632, 0.699] |
| [0.8, 1.0) | 935 | 87.1% [84.1, 89.7] | 0.854 [0.819, 0.882] |

Confusion (rows: unanimous premise area, columns: judge; row shares):

| premise \ judge | 11 | 05 | 03 | 15 | 28 | 13 | 20 | 12 | other |
|---|---|---|---|---|---|---|---|---|---|
| 11 | 0.72 | 0.04 | 0.02 | 0.00 | 0.00 | 0.01 | 0.01 | 0.02 | 0.20 |
| 05 | 0.04 | 0.36 | 0.03 | 0.06 | 0.03 | 0.07 | 0.06 | 0.04 | 0.32 |
| 03 | 0.01 | 0.03 | 0.44 | 0.01 | 0.10 | 0.02 | 0.03 | 0.01 | 0.35 |
| 15 | 0.00 | 0.00 | 0.00 | 0.58 | 0.01 | 0.22 | 0.00 | 0.01 | 0.17 |
| 28 | 0.00 | 0.00 | 0.00 | 0.00 | 0.88 | 0.01 | 0.00 | 0.00 | 0.11 |
| 13 | 0.03 | 0.00 | 0.00 | 0.01 | 0.00 | 0.90 | 0.00 | 0.03 | 0.03 |
| 20 | 0.07 | 0.02 | 0.01 | 0.01 | 0.00 | 0.10 | 0.62 | 0.03 | 0.14 |
| 12 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.17 | 0.00 | 0.83 | 0.00 |
| other | 0.03 | 0.01 | 0.00 | 0.01 | 0.05 | 0.03 | 0.00 | 0.01 | 0.87 |

### 2. Cross-area citation while the goal stays

| steps | n | cite another area | citations out of area | conservative |
|---|---|---|---|---|
| all | 32,978 | 54.9% [54.0, 55.8] | 52.2% [51.3, 53.1] | 47.6% [46.7, 48.4] |
| stay | 23,310 | 53.3% [52.2, 54.2] | 50.6% [49.5, 51.7] | 46.7% [45.7, 47.6] |
| switch | 2,434 | 62.0% [59.7, 64.1] | 59.0% [57.0, 60.9] | 51.2% [48.9, 53.4] |
| no_next_label | 7,234 | 57.9% [56.5, 59.2] | 54.9% [53.4, 56.3] | 49.2% [47.9, 50.6] |

Switch minus stay: 8.7% [6.3, 10.9] points. Same-taxonomy control (lemma area vs theorem file area): 61.3% [60.4, 62.1] of steps (stay 54.5% [53.5, 55.5], switch 73.0% [71.0, 74.9]). Steps with 2+ lemmas spanning 2+ areas: 61.7% [60.7, 62.8].

Cross-area share by resolver tier: namespace_majority 60.8% of 17,952 citations (39.5% of all cross); exact 57.6% of 13,918 citations (29.0% of all cross); namespace_open 19.7% of 10,524 citations (7.5% of all cross); suffix 62.9% of 10,518 citations (24.0% of all cross).

### 3. Coupling of judge switches and premise-area changes

| pairs | n | P(premise change) | P(switch \| change) | P(switch \| no change) | odds ratio |
|---|---|---|---|---|---|
| all_pairs | 25,828 | 49.8% [48.9, 50.7] | 24.3% [23.2, 25.4] | 6.4% [5.9, 7.0] | 4.68 [4.26, 5.18] |
| adjacent | 11,150 | 48.1% [46.8, 49.3] | 16.1% [14.9, 17.3] | 4.5% [4.0, 5.1] | 4.02 [3.46, 4.69] |

Against a within-proof shuffle on the same 25,828 pairs: premise switch rate 0.498 [0.489, 0.507] vs shuffle 0.515 [0.506, 0.523] (ratio 0.967 [0.959, 0.975]); judge 0.153 [0.146, 0.160] vs 0.186 [0.178, 0.194] (ratio 0.823 [0.807, 0.839]).

At 2,434 judge switches a→b with a resolved lemma, the tactic cites a lemma from b in 17.8% [16.3, 19.4] of moves, against 7.3% [6.8, 7.8] expected from moves that stay in a (lift 2.44 [2.21, 2.68]). It cites a lemma from a in 53.2% [51.1, 55.3] of switches and 59.8% [58.8, 60.9] of stays.

### 4. Concentration of cross-area citations

52,912 citations of 16,671 lemmas from steps with a goal area; 52.2% cross-area.

| citations | Gini | lemmas for 50% | lemmas for 80% | lemmas with any |
|---|---|---|---|---|
| cross | 0.808 | 668 | 3,062 | 7,763 |
| within | 0.649 | 1,807 | 5,532 | 10,591 |
| all | 0.550 | 1,747 | 7,215 | 16,671 |
| cross, thinning null | 0.636 [0.632, 0.640] | 1598 | 6104 | 11626 |

Gini of cross minus null: 0.172. Lemmas with 10+ citations that are mostly cross-area: 61.9% (null 52.8%, 858 lemmas). Top 25 bridge lemmas carry 9.4% of cross citations. Goal-area entropy, median: 0.72 bits (lemmas with 5+ citations), 3.31 bits (top list); distinct citing goal areas, median 2 and 15.

Held out (200 random half splits of the proofs; rank on one half, count on the other):

| top N | cross by cross rank | cross by popularity rank | within by within rank |
|---|---|---|---|
| 25 | 8.9% [8.4, 9.3] | 8.6% [8.1, 9.0] | 3.7% [3.2, 4.0] |
| 100 | 20.2% [19.5, 21.0] | 18.9% [18.1, 19.8] | 8.6% [7.9, 9.1] |
| 500 | 40.0% [39.0, 41.1] | 36.9% [35.9, 37.9] | 19.1% [18.3, 20.0] |

### 5. Area-restricted premise retrieval

| anchor | k | steps losing a premise | citations out | stay | switch |
|---|---|---|---|---|---|
| goal | 0 | 54.9% [54.0, 55.8] | 52.2% [51.3, 53.1] | 53.3% [52.2, 54.2] | 62.0% [59.7, 64.1] |
| goal | 1 | 40.4% [39.5, 41.2] | 36.7% [35.8, 37.5] | 39.0% [38.0, 39.9] | 46.4% [44.3, 48.5] |
| goal | 2 | 32.1% [31.3, 32.9] | 27.9% [27.2, 28.7] | 30.8% [29.9, 31.7] | 38.5% [36.5, 40.5] |
| goal | 3 | 25.6% [24.9, 26.3] | 21.4% [20.7, 22.0] | 24.4% [23.6, 25.2] | 31.6% [29.7, 33.8] |
| goal | 4 | 20.3% [19.7, 21.0] | 16.4% [15.9, 17.1] | 19.3% [18.6, 20.0] | 24.9% [23.0, 26.6] |
| goal | 5 | 16.5% [15.9, 17.1] | 13.1% [12.6, 13.7] | 15.7% [15.1, 16.4] | 20.7% [19.0, 22.4] |
| file_area | 0 | 61.3% [60.4, 62.1] | 58.6% [57.7, 59.5] | n/a | n/a |
| file_area | 1 | 49.0% [48.1, 49.9] | 45.1% [44.2, 46.1] | n/a | n/a |
| file_area | 2 | 39.7% [38.8, 40.5] | 35.2% [34.3, 36.0] | n/a | n/a |
| file_area | 3 | 31.6% [30.8, 32.4] | 27.3% [26.5, 28.1] | n/a | n/a |
| file_area | 4 | 25.7% [24.9, 26.4] | 21.5% [20.7, 22.2] | n/a | n/a |
| file_area | 5 | 19.6% [18.9, 20.2] | 16.1% [15.5, 16.7] | n/a | n/a |
| proof_area | 0 | 64.8% [63.8, 65.7] | 62.3% [61.3, 63.4] | n/a | n/a |
| proof_area | 1 | 49.9% [49.0, 50.9] | 45.7% [44.7, 46.8] | n/a | n/a |
| proof_area | 2 | 39.8% [38.9, 40.8] | 35.0% [34.0, 35.9] | n/a | n/a |
| proof_area | 3 | 31.3% [30.5, 32.2] | 26.7% [25.8, 27.6] | n/a | n/a |
| proof_area | 4 | 24.6% [23.8, 25.4] | 20.5% [19.8, 21.3] | n/a | n/a |
| proof_area | 5 | 19.8% [19.0, 20.5] | 16.1% [15.4, 16.8] | n/a | n/a |

### Top bridge lemmas

| # | lemma | area | cites | cross | share | proofs | top other citing areas |
|---|---|---|---|---|---|---|---|
| 1 | `Ordinal.smul_eq_mul` | 03 | 209 | 209 | 1.00 | 150 | 28:56, 13:42, 15:20, 26:16 |
| 2 | `lt_of_le_of_lt` | 06 | 214 | 203 | 0.95 | 147 | 28:50, 11:37, 26:29, 12:20 |
| 3 | `Int.le_of_eq` | 11 | 129 | 124 | 0.96 | 105 | 28:33, 26:25, 13:23, 46:8 |
| 4 | `ManyOneDegree.le_refl` | 03 | 122 | 118 | 0.97 | 78 | 26:30, 11:18, 28:12, 46:10 |
| 5 | `lt_of_lt_of_le` | 06 | 126 | 116 | 0.92 | 97 | 26:30, 11:23, 28:18, 12:11 |
| 6 | `pow_add` | 20 | 119 | 115 | 0.97 | 86 | 13:54, 11:18, 12:12, 26:11 |
| 7 | `pow_one` | 20 | 127 | 112 | 0.88 | 81 | 11:40, 13:36, 12:13 |
| 8 | `Set.range` | 03 | 116 | 112 | 0.97 | 71 | 15:21, 51:21, 13:16, 54:15 |
| 9 | `CategoryTheory.NonPreadditiveAbelian.neg_neg` | 18 | 113 | 112 | 0.99 | 74 | 26:30, 30:26, 11:10, 15:6 |
| 10 | `pow_succ'` | 20 | 121 | 107 | 0.88 | 86 | 13:25, 11:21, 15:11 |
| 11 | `FractionalIdeal.div_eq_mul_inv` | 13 | 112 | 106 | 0.95 | 82 | 26:34, 30:17, 28:15, 40:9 |
| 12 | `two_mul` | 16 | 98 | 98 | 1.00 | 59 | 11:35, 26:13, 05:11, 28:11 |
| 13 | `IsNilpotent.pow_succ` | 13 | 119 | 95 | 0.80 | 81 | 11:26, 26:21, 20:10 |
| 14 | `mul_pow` | 20 | 93 | 93 | 1.00 | 75 | 13:21, 26:17, 11:15, 12:10 |
| 15 | `Fintype.card` | 05 | 116 | 88 | 0.76 | 80 | 20:20, 15:13, 46:12 |
| 16 | `Set.mem_setOf_eq` | 03 | 108 | 88 | 0.81 | 84 | 05:18, 28:13, 54:10 |
| 17 | `Ring.two_ne_zero` | 12 | 98 | 86 | 0.88 | 65 | 26:23, 11:17, 28:14 |
| 18 | `RelEmbedding.collapseF.not_lt` | 06 | 82 | 80 | 0.98 | 64 | 28:19, 11:12, 26:10, 03:9 |
| 19 | `Int.one_ne_zero` | 11 | 90 | 77 | 0.86 | 70 | 26:17, 12:14, 28:12 |
| 20 | `Finset.mem_image` | 05 | 95 | 76 | 0.80 | 81 | 03:13, 11:9, 26:9 |
| 21 | `SetLike.mem_coe` | 08 | 76 | 76 | 1.00 | 61 | 13:15, 46:13, 20:13, 15:8 |
| 22 | `smul_sub` | 20 | 74 | 74 | 1.00 | 49 | 46:27, 15:12, 13:6, 28:6 |
| 23 | `Nat.cast_one` | 11 | 96 | 73 | 0.76 | 69 | 26:19, 03:8, 05:8 |
| 24 | `CategoryTheory.NonPreadditiveAbelian.neg_sub` | 18 | 73 | 73 | 1.00 | 53 | 26:19, 46:13, 28:7, 13:6 |
| 25 | `div_pos` | 06 | 73 | 73 | 1.00 | 61 | 26:37, 54:8, 46:7, 30:7 |

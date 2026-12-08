# Structure of the area transition matrix

Existing labels only, no API call. Command: `python -m markov_lean.transition_structure --mathlib-labels data/pilot3/judge_labels.parquet --mathlib-steps data/pilot3/sample_steps.parquet --cases-root data/case_labels/results --nim-root data/case_labels --out results/robustness/transition_structure --figures paper/figures`. 1000 bootstrap resamples of proofs for corpus statistics (bias-corrected percentile intervals: the bootstrap's 2.5% and 97.5% quantiles shifted by its mean bias), 200 for cluster stability, 10 within-proof shuffles for the control. Run time 85 s.

Terms. An *area* is a two-digit MSC 2020 code given to a proof step's goal. A *move* is a pair of consecutive labelled steps of one proof; a *switch* is a move between two different areas. The *shuffle control* puts each proof's own areas in a random order, keeping the proof's mix of areas, so 'observed minus shuffle' is what the order of the steps carries. *Core areas* are those with 0.5% or more of the labelled steps. Every other term is defined where it is first used below.

## 1. Predictability, direction and mixing of each corpus

*Entropy rate*: the uncertainty, in bits, about the next step's area given the current one (first-order chain). *Mutual information* (MI): how many bits the current area tells about the next one; *order information* = MI minus its shuffle value, the part that comes from the order of steps rather than from the proof's mix of areas. *Effective destinations*: 2 to the power of the entropy of where a switch goes given where it starts. *Irreversibility*: the share of switches that are net flow in one direction (sum over area pairs of |N(a to b) - N(b to a)|, over all switches); finite samples give some even for a reversible process, so the shuffle value is the floor. *Relaxation time*: -1/ln of the second-largest eigenvalue modulus of the transition matrix on the core areas, in labelled steps.

| corpus | judge | view | proofs | moves | switch share | entropy rate (bits) | MI (bits) | order information (bits) | effective destinations | irreversibility | minus shuffle | relaxation time (steps) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mathlib | Claude consensus | 8+ tactics | 7,578 | 80,708 | 0.111 | 0.81 [0.78, 0.84] | 3.31 | 0.322 [0.305, 0.339] | 8.3 [8.0, 8.5] | 0.127 [0.118, 0.138] | 0.094 [0.083, 0.104] | 67 [47, 102] |
| Mathlib | Haiku | 8+ tactics | 8,191 | 113,575 | 0.207 | 1.42 [1.39, 1.45] | 2.82 | 0.465 [0.450, 0.481] | 10.9 [10.7, 11.1] | 0.088 [0.082, 0.095] | 0.057 [0.050, 0.064] | 17 [13, 24] |
| Mathlib | Sonnet | 8+ tactics | 8,191 | 113,576 | 0.182 | 1.26 [1.24, 1.29] | 2.98 | 0.431 [0.415, 0.448] | 9.9 [9.7, 10.2] | 0.096 [0.090, 0.102] | 0.067 [0.061, 0.073] | 21 [18, 24] |
| Human-written projects | Claude consensus | 8+ tactics | 2,096 | 27,082 | 0.226 | 1.33 [1.29, 1.37] | 1.77 | 0.559 [0.531, 0.590] | 5.9 [5.7, 6.1] | 0.109 [0.097, 0.121] | 0.075 [0.062, 0.088] | 9 [6, 17] |
| Human-written projects | Haiku | 8+ tactics | 2,167 | 42,311 | 0.309 | 1.82 [1.78, 1.86] | 1.65 | 0.715 [0.690, 0.744] | 8.4 [8.2, 8.6] | 0.088 [0.080, 0.097] | 0.055 [0.046, 0.064] | 5 [5, 8] |
| Human-written projects | Nemotron | 8+ tactics | 774 | 15,800 | 0.253 | 1.55 [1.47, 1.63] | 1.76 | 0.534 [0.495, 0.576] | 8.0 [7.6, 8.3] | 0.086 [0.068, 0.103] | 0.036 [0.018, 0.054] | 7 [2, 23] |
| Human-written projects | Sonnet | 8+ tactics | 2,167 | 42,312 | 0.294 | 1.68 [1.65, 1.72] | 1.61 | 0.641 [0.616, 0.665] | 7.1 [6.9, 7.3] | 0.086 [0.078, 0.095] | 0.055 [0.046, 0.065] | 6 [5, 7] |
| Human-written projects | Step | 8+ tactics | 539 | 8,821 | 0.096 | 0.68 [0.60, 0.76] | 2.49 | 0.405 [0.353, 0.456] | 5.7 [5.2, 6.2] | 0.173 [0.140, 0.209] | 0.117 [0.085, 0.151] | 24 [14, 56] |
| Human-written projects | Claude consensus | 8+, Mathlib length mix | 2,096 | 19,823 | 0.213 | 1.27 [1.23, 1.32] | 1.87 | 0.491 [0.465, 0.520] | 6.0 [5.7, 6.2] | 0.134 [0.119, 0.148] | 0.092 [0.076, 0.108] | 10 [7, 19] |
| Human-written projects | Haiku | 8+, Mathlib length mix | 2,167 | 30,808 | 0.305 | 1.80 [1.76, 1.84] | 1.69 | 0.635 [0.609, 0.661] | 8.5 [8.2, 8.7] | 0.105 [0.093, 0.116] | 0.065 [0.053, 0.077] | 6 [5, 10] |
| Human-written projects | Nemotron | 8+, Mathlib length mix | 774 | 11,330 | 0.233 | 1.46 [1.38, 1.53] | 1.87 | 0.461 [0.425, 0.499] | 7.9 [7.6, 8.3] | 0.111 [0.091, 0.132] | 0.050 [0.029, 0.070] | 10 [2, 31] |
| Human-written projects | Sonnet | 8+, Mathlib length mix | 2,167 | 30,808 | 0.281 | 1.63 [1.60, 1.67] | 1.70 | 0.585 [0.560, 0.608] | 7.2 [7.0, 7.4] | 0.107 [0.096, 0.118] | 0.071 [0.060, 0.083] | 6 [5, 7] |
| Human-written projects | Step | 8+, Mathlib length mix | 539 | 7,731 | 0.099 | 0.70 [0.63, 0.78] | 2.48 | 0.401 [0.350, 0.448] | 5.8 [5.3, 6.2] | 0.189 [0.153, 0.227] | 0.128 [0.091, 0.165] | 23 [13, 53] |
| Human-written projects | Claude consensus | all lengths | 3,920 | 31,337 | 0.218 | 1.30 [1.26, 1.33] | 1.82 | 0.517 [0.492, 0.542] | 5.9 [5.7, 6.1] | 0.125 [0.113, 0.137] | 0.093 [0.080, 0.106] | 9 [7, 16] |
| Human-written projects | GLM | all lengths | 140 | 813 | 0.018 | 0.15 [0.06, 0.25] | 2.44 | 0.056 [0.007, 0.112] | 2.3 [1.6, 2.9] | 0.467 [0.183, 0.802] | 0.316 [0.056, 0.683] | 59 [29, 105] |
| Human-written projects | Haiku | all lengths | 4,638 | 49,164 | 0.306 | 1.81 [1.78, 1.85] | 1.68 | 0.659 [0.635, 0.683] | 8.5 [8.2, 8.7] | 0.103 [0.095, 0.112] | 0.070 [0.061, 0.078] | 5 [5, 8] |
| Human-written projects | Nemotron | all lengths | 1,676 | 18,323 | 0.240 | 1.49 [1.42, 1.57] | 1.83 | 0.495 [0.455, 0.534] | 8.0 [7.7, 8.3] | 0.090 [0.076, 0.107] | 0.040 [0.023, 0.057] | 7 [3, 15] |
| Human-written projects | Sonnet | all lengths | 4,638 | 49,165 | 0.286 | 1.65 [1.62, 1.69] | 1.66 | 0.592 [0.570, 0.613] | 7.1 [6.9, 7.3] | 0.099 [0.090, 0.107] | 0.069 [0.060, 0.079] | 6 [5, 7] |
| Human-written projects | Step | all lengths | 1,402 | 11,216 | 0.100 | 0.72 [0.67, 0.78] | 2.51 | 0.373 [0.329, 0.419] | 6.0 [5.6, 6.4] | 0.203 [0.172, 0.234] | 0.135 [0.104, 0.167] | 20 [13, 49] |
| AI-written projects | Claude consensus | 8+ tactics | 734 | 6,488 | 0.151 | 0.88 [0.81, 0.95] | 1.31 | 0.361 [0.316, 0.405] | 4.0 [3.7, 4.4] | 0.164 [0.134, 0.198] | 0.111 [0.079, 0.142] | 17 [5, 51] |
| AI-written projects | GLM | 8+ tactics | 555 | 6,603 | 0.030 | 0.24 [0.19, 0.29] | 2.38 | 0.129 [0.090, 0.171] | 3.8 [3.4, 4.3] | 0.163 [0.103, 0.224] | 0.097 [0.042, 0.154] | 54 [5, 230] |
| AI-written projects | Haiku | 8+ tactics | 820 | 10,882 | 0.256 | 1.52 [1.45, 1.59] | 1.53 | 0.587 [0.543, 0.634] | 7.4 [7.0, 7.8] | 0.158 [0.137, 0.179] | 0.088 [0.067, 0.110] | 5 [3, 8] |
| AI-written projects | Nemotron | 8+ tactics | 820 | 10,883 | 0.257 | 1.50 [1.42, 1.57] | 1.69 | 0.407 [0.368, 0.449] | 6.5 [6.1, 6.8] | 0.103 [0.086, 0.121] | 0.048 [0.032, 0.066] | 5 [3, 14] |
| AI-written projects | Sonnet | 8+ tactics | 820 | 10,883 | 0.246 | 1.33 [1.27, 1.39] | 1.14 | 0.414 [0.377, 0.449] | 4.7 [4.4, 5.0] | 0.113 [0.098, 0.128] | 0.065 [0.049, 0.083] | 5 [4, 8] |
| AI-written projects | Step | 8+ tactics | 684 | 8,487 | 0.096 | 0.68 [0.61, 0.75] | 1.96 | 0.399 [0.350, 0.448] | 6.2 [5.8, 6.6] | 0.179 [0.144, 0.216] | 0.114 [0.080, 0.148] | 14 [8, 40] |
| AI-written projects | Claude consensus | 8+, Mathlib length mix | 734 | 6,703 | 0.151 | 0.88 [0.81, 0.95] | 1.30 | 0.365 [0.319, 0.411] | 4.0 [3.7, 4.4] | 0.160 [0.129, 0.193] | 0.107 [0.075, 0.139] | 17 [5, 51] |
| AI-written projects | GLM | 8+, Mathlib length mix | 555 | 7,695 | 0.026 | 0.21 [0.17, 0.26] | 2.32 | 0.122 [0.081, 0.168] | 3.9 [3.4, 4.3] | 0.154 [0.094, 0.217] | 0.087 [0.035, 0.143] | 57 [-11, 295] |
| AI-written projects | Haiku | 8+, Mathlib length mix | 820 | 11,535 | 0.254 | 1.51 [1.44, 1.58] | 1.52 | 0.596 [0.551, 0.645] | 7.3 [6.9, 7.7] | 0.155 [0.135, 0.177] | 0.085 [0.064, 0.107] | 5 [3, 8] |
| AI-written projects | Nemotron | 8+, Mathlib length mix | 820 | 11,536 | 0.258 | 1.50 [1.41, 1.58] | 1.68 | 0.411 [0.371, 0.454] | 6.4 [6.0, 6.8] | 0.100 [0.083, 0.118] | 0.044 [0.028, 0.062] | 6 [3, 16] |
| AI-written projects | Sonnet | 8+, Mathlib length mix | 820 | 11,536 | 0.244 | 1.31 [1.26, 1.38] | 1.12 | 0.419 [0.380, 0.457] | 4.7 [4.4, 5.0] | 0.107 [0.093, 0.123] | 0.060 [0.044, 0.076] | 5 [3, 8] |
| AI-written projects | Step | 8+, Mathlib length mix | 684 | 9,554 | 0.088 | 0.63 [0.56, 0.70] | 1.89 | 0.397 [0.341, 0.453] | 5.9 [5.5, 6.4] | 0.167 [0.134, 0.203] | 0.106 [0.073, 0.140] | 15 [7, 40] |
| AI-written projects | Claude consensus | all lengths | 2,090 | 9,550 | 0.148 | 0.89 [0.84, 0.95] | 1.44 | 0.301 [0.268, 0.338] | 4.3 [4.0, 4.6] | 0.192 [0.161, 0.224] | 0.135 [0.104, 0.167] | 12 [6, 25] |
| AI-written projects | GLM | all lengths | 2,482 | 11,968 | 0.036 | 0.29 [0.26, 0.32] | 2.52 | 0.106 [0.083, 0.128] | 4.3 [3.8, 4.7] | 0.209 [0.159, 0.267] | 0.124 [0.068, 0.183] | 39 [12, 112] |
| AI-written projects | Haiku | all lengths | 2,966 | 17,003 | 0.262 | 1.59 [1.54, 1.64] | 1.60 | 0.494 [0.460, 0.528] | 8.1 [7.8, 8.5] | 0.194 [0.173, 0.213] | 0.124 [0.104, 0.144] | 4 [3, 11] |
| AI-written projects | Nemotron | all lengths | 2,967 | 17,006 | 0.236 | 1.42 [1.37, 1.48] | 1.89 | 0.335 [0.304, 0.367] | 6.8 [6.5, 7.1] | 0.148 [0.131, 0.164] | 0.093 [0.075, 0.110] | 7 [4, 15] |
| AI-written projects | Sonnet | all lengths | 2,967 | 17,006 | 0.251 | 1.37 [1.32, 1.41] | 1.23 | 0.346 [0.316, 0.375] | 5.0 [4.7, 5.2] | 0.167 [0.151, 0.184] | 0.121 [0.103, 0.138] | 5 [4, 6] |
| AI-written projects | Step | all lengths | 2,782 | 14,416 | 0.110 | 0.79 [0.74, 0.83] | 2.13 | 0.337 [0.302, 0.373] | 7.1 [6.8, 7.5] | 0.272 [0.244, 0.301] | 0.200 [0.173, 0.228] | 12 [7, 34] |
| Riemann hypothesis (mixed) | Step | 8+ tactics | 461 | 5,554 | 0.105 | 0.71 [0.63, 0.81] | 1.96 | 0.291 [0.233, 0.353] | 5.6 [5.1, 6.1] | 0.149 [0.111, 0.191] | 0.062 [0.024, 0.100] | 20 [13, 32] |
| Riemann hypothesis (mixed) | Step | 8+, Mathlib length mix | 461 | 6,396 | 0.098 | 0.66 [0.56, 0.76] | 1.98 | 0.307 [0.238, 0.379] | 5.4 [4.9, 5.9] | 0.142 [0.103, 0.186] | 0.060 [0.024, 0.100] | 24 [14, 40] |
| Riemann hypothesis (mixed) | Step | all lengths | 1,636 | 8,782 | 0.116 | 0.80 [0.74, 0.86] | 1.98 | 0.229 [0.189, 0.274] | 6.3 [5.9, 6.7] | 0.191 [0.162, 0.223] | 0.110 [0.076, 0.142] | 44 [9, 149] |
| PNT+ | Claude consensus | 8+ tactics | 668 | 9,219 | 0.211 | 1.15 [1.08, 1.21] | 1.13 | 0.442 [0.405, 0.480] | 4.2 [3.9, 4.4] | 0.106 [0.086, 0.128] | 0.069 [0.048, 0.091] | 4 [4, 5] |
| Carleson | Claude consensus | 8+ tactics | 855 | 11,029 | 0.207 | 1.16 [1.10, 1.21] | 1.24 | 0.521 [0.482, 0.560] | 4.4 [4.1, 4.7] | 0.146 [0.126, 0.167] | 0.112 [0.091, 0.134] | 5 [4, 7] |
| Sphere packing | Claude consensus | 8+ tactics | 221 | 2,372 | 0.219 | 1.20 [1.08, 1.31] | 1.81 | 0.420 [0.342, 0.490] | 4.5 [4.0, 5.0] | 0.164 [0.118, 0.216] | 0.079 [0.029, 0.128] | 12 [8, 18] |
| PFR | Claude consensus | 8+ tactics | 352 | 4,462 | 0.307 | 1.54 [1.46, 1.63] | 1.05 | 0.535 [0.482, 0.592] | 4.5 [4.2, 4.8] | 0.103 [0.078, 0.130] | 0.054 [0.029, 0.083] | 12 [5, 43] |
| Navier-Stokes | Claude consensus | 8+ tactics | 529 | 4,621 | 0.140 | 0.80 [0.72, 0.88] | 1.22 | 0.328 [0.281, 0.379] | 3.4 [3.1, 3.7] | 0.155 [0.121, 0.192] | 0.096 [0.062, 0.135] | 17 [4, 55] |
| Euler | Claude consensus | 8+ tactics | 205 | 1,867 | 0.178 | 0.97 [0.85, 1.10] | 1.32 | 0.372 [0.291, 0.465] | 3.7 [3.2, 4.1] | 0.207 [0.142, 0.282] | 0.125 [0.059, 0.196] | 6 [1, 28] |

## 2. Mixing: how fast a proof forgets its current area

Average total-variation distance between the area k labelled steps later (given the current area) and the overall mix of areas (0 = forgotten; Mathlib, consensus). The first-order chain predicts it from P^k; the shuffle keeps each proof's areas and loses their order.

| lag k | observed [95% CI] | first-order chain | shuffled order |
|---|---|---|---|
| 1 | 0.824 [0.820, 0.829] | 0.824 | 0.773 |
| 2 | 0.792 [0.787, 0.798] | 0.742 | 0.773 |
| 3 | 0.780 [0.774, 0.786] | 0.680 | 0.771 |
| 4 | 0.771 [0.765, 0.778] | 0.635 | 0.771 |
| 5 | 0.764 [0.757, 0.772] | 0.597 | 0.768 |
| 6 | 0.759 [0.750, 0.767] | 0.563 | 0.767 |
| 7 | 0.751 [0.741, 0.760] | 0.532 | 0.763 |
| 8 | 0.745 [0.735, 0.755] | 0.503 | 0.758 |
| 9 | 0.738 [0.727, 0.749] | 0.478 | 0.753 |
| 10 | 0.735 [0.722, 0.748] | 0.455 | 0.750 |

Slowest relaxation modes of the chain (implied timescale in labelled steps; the areas at the two ends of the mode, between which probability flows slowest):

- with stays: timescale 68.0; 68, 11, 06, 05 versus 18, 17, 14, 46
- with stays: timescale 41.5; 18, 68, 14, 03 versus 17, 13, 15, 51
- with stays: timescale 37.9; 17, 18, 68, 16 versus 28, 60, 26, 30
- switches only (jump chain): timescale 1.9; 60, 28, 46, 40 versus 13, 17, 14, 16
- switches only (jump chain): timescale 1.4; 26, 60, 20, 12 versus 28, 11, 46, 14
- switches only (jump chain): timescale 1.1; 18, 20, 12, 51 versus 11, 60, 54, 15

## 3. Clusters of areas (Mathlib, consensus)

Spectral clustering of the symmetric switch counts among the core areas; the number of clusters k is the one with the highest *modularity* Q (share of switches inside clusters minus the share expected from each area's switch total alone; 0 for no cluster structure).

| k | modularity, observed order | modularity, shuffled order |
|---|---|---|
| 2 | 0.264 | 0.251 |
| 3 | 0.232 | 0.218 |
| 4 | 0.220 | 0.206 |
| 5 | 0.203 | 0.114 |
| 6 | 0.140 | 0.105 |
| 7 | 0.101 | 0.091 |
| 8 | 0.099 | 0.096 |

- cluster 1: 26 Real functions, 28 Measure, integration, 30 Complex functions, 40 Sequences, series, 46 Functional analysis, 54 General topology, 60 Probability
- cluster 2: 03 Logic, 05 Combinatorics, 06 Order, lattices, 11 Number theory, 12 Fields, polynomials, 13 Commutative algebra, 14 Algebraic geometry, 15 Linear algebra, 16 Associative rings, 17 Nonassociative rings, 18 Category theory, 20 Group theory, 51 Geometry, 52 Convex geometry, 68 Computer science

Share of switches inside clusters: 77.2% (shuffled order: 75.7%); inside the MSC's own five sections: 41.8%. Stability: median adjusted Rand index (ARI) between bootstrap partitions and the full-data partition 1.00 [0.65, 1.00]; ARI with the shuffled-order clusters 1.00; ARI with the MSC sections 0.35.

Other judges, corpora and lengths against this partition (shared core areas; ARI at each one's best k and with both cut to 2 clusters; Spearman correlation of the potentials of section 4):

| corpus / judge | shared areas | its best k | ARI, best k | ARI, k = 2 | Spearman, potential |
|---|---|---|---|---|---|
| mathlib / Haiku | 22 | 2 | 0.65 | 0.65 | 0.68 (22 areas) |
| mathlib / Sonnet | 22 | 2 | 1.00 | 1.00 | 0.86 (22 areas) |
| human projects / Claude consensus | 14 | 3 | 0.18 | 0.27 | 0.75 (13 areas) |
| AI projects / Claude consensus | 7 | 3 | -0.15 | -0.14 | 0.14 (6 areas) |
| human projects / Step | 11 | 2 | -0.02 | -0.02 | 0.40 (8 areas) |
| AI projects / Step | 11 | 2 | 0.35 | 0.35 | 0.03 (6 areas) |
| human projects / Nemotron | 13 | 3 | 0.34 | 0.43 | 0.19 (12 areas) |
| AI projects / Nemotron | 10 | 2 | 0.06 | 0.06 | 0.50 (8 areas) |
| rh / Step | 12 | 3 | -0.14 | -0.13 | -0.96 (7 areas) |
| mathlib / Claude consensus, 8-15 tactics | 22 | 2 | 1.00 | 1.00 | 0.93 (18 areas) |
| mathlib / Claude consensus, 16+ tactics | 22 | 2 | 1.00 | 1.00 | 0.97 (19 areas) |
| mathlib / Claude consensus, interior steps | 21 | 2 | 1.00 | 1.00 | 0.96 (18 areas) |

Mathlib / Haiku: k = 2, modularity 0.225 (shuffled 0.219); cluster 1: 03 Logic, 05 Combinatorics, 06 Order, lattices, 11 Number theory, 12 Fields, polynomials, 13 Commutative algebra, 14 Algebraic geometry, 15 Linear algebra, 16 Associative rings, 17 Nonassociative rings, 18 Category theory, 20 Group theory, 68 Computer science; cluster 2: 26 Real functions, 28 Measure, integration, 30 Complex functions, 40 Sequences, series, 46 Functional analysis, 51 Geometry, 52 Convex geometry, 54 General topology, 60 Probability

Mathlib / Sonnet: k = 2, modularity 0.272 (shuffled 0.258); cluster 1: 03 Logic, 05 Combinatorics, 06 Order, lattices, 11 Number theory, 12 Fields, polynomials, 13 Commutative algebra, 14 Algebraic geometry, 15 Linear algebra, 16 Associative rings, 17 Nonassociative rings, 18 Category theory, 20 Group theory, 51 Geometry, 52 Convex geometry, 68 Computer science; cluster 2: 26 Real functions, 28 Measure, integration, 30 Complex functions, 40 Sequences, series, 46 Functional analysis, 54 General topology, 60 Probability

Human-written projects / Claude consensus: k = 3, modularity 0.152 (shuffled 0.093); cluster 1: 11 Number theory, 26 Real functions, 30 Complex functions, 40 Sequences, series, 54 General topology; cluster 2: 03 Logic, 06 Order, lattices, 28 Measure, integration, 42 Harmonic analysis, 46 Functional analysis, 60 Probability, 94 Information theory; cluster 3: 05 Combinatorics, 15 Linear algebra, 20 Group theory, 52 Convex geometry

AI-written projects / Claude consensus: k = 3, modularity -0.024 (shuffled -0.128); cluster 1: 11 Number theory, 15 Linear algebra, 26 Real functions, 35 PDEs, 46 Functional analysis, 54 General topology; cluster 2: 28 Measure, integration, 30 Complex functions, 42 Harmonic analysis, 76 Fluid mechanics; cluster 3: 34 ODEs, 47 Operator theory

Human-written projects / Step: k = 2, modularity 0.197 (shuffled 0.187); cluster 1: 05 Combinatorics, 06 Order, lattices, 15 Linear algebra, 28 Measure, integration, 42 Harmonic analysis, 46 Functional analysis, 52 Convex geometry, 54 General topology; cluster 2: 11 Number theory, 26 Real functions, 30 Complex functions, 40 Sequences, series

AI-written projects / Step: k = 2, modularity 0.031 (shuffled 0.033); cluster 1: 05 Combinatorics, 06 Order, lattices, 26 Real functions, 28 Measure, integration, 30 Complex functions, 34 ODEs, 35 PDEs, 40 Sequences, series, 46 Functional analysis, 54 General topology; cluster 2: 13 Commutative algebra, 15 Linear algebra, 42 Harmonic analysis, 51 Geometry, 76 Fluid mechanics

Human-written projects / Nemotron: k = 3, modularity 0.022 (shuffled 0.001); cluster 1: 00 General, 11 Number theory, 26 Real functions, 30 Complex functions, 40 Sequences, series, 54 General topology; cluster 2: 05 Combinatorics, 28 Measure, integration, 42 Harmonic analysis, 46 Functional analysis; cluster 3: 03 Logic, 06 Order, lattices, 13 Commutative algebra, 15 Linear algebra, 52 Convex geometry

AI-written projects / Nemotron: k = 2, modularity 0.020 (shuffled 0.003); cluster 1: 00 General, 15 Linear algebra, 26 Real functions, 28 Measure, integration, 30 Complex functions, 35 PDEs, 46 Functional analysis, 51 Geometry, 76 Fluid mechanics; cluster 2: 03 Logic, 11 Number theory, 13 Commutative algebra, 54 General topology

Riemann hypothesis (mixed) / Step: k = 3, modularity 0.114 (shuffled 0.135); cluster 1: 05 Combinatorics, 06 Order, lattices, 11 Number theory, 15 Linear algebra, 20 Group theory, 26 Real functions, 28 Measure, integration, 46 Functional analysis; cluster 2: 13 Commutative algebra, 14 Algebraic geometry, 18 Category theory; cluster 3: 12 Fields, polynomials, 22 Topological groups

Mathlib / Claude consensus, 8-15 tactics: k = 2, modularity 0.279 (shuffled 0.267); cluster 1: 26 Real functions, 28 Measure, integration, 30 Complex functions, 40 Sequences, series, 46 Functional analysis, 54 General topology, 60 Probability; cluster 2: 03 Logic, 05 Combinatorics, 06 Order, lattices, 11 Number theory, 12 Fields, polynomials, 13 Commutative algebra, 14 Algebraic geometry, 15 Linear algebra, 16 Associative rings, 17 Nonassociative rings, 18 Category theory, 20 Group theory, 51 Geometry, 52 Convex geometry, 68 Computer science

Mathlib / Claude consensus, 16+ tactics: k = 2, modularity 0.249 (shuffled 0.223); cluster 1: 26 Real functions, 28 Measure, integration, 30 Complex functions, 40 Sequences, series, 46 Functional analysis, 54 General topology, 60 Probability; cluster 2: 03 Logic, 05 Combinatorics, 06 Order, lattices, 11 Number theory, 12 Fields, polynomials, 13 Commutative algebra, 14 Algebraic geometry, 15 Linear algebra, 16 Associative rings, 17 Nonassociative rings, 18 Category theory, 20 Group theory, 51 Geometry, 52 Convex geometry, 68 Computer science

Mathlib / Claude consensus, interior steps: k = 2, modularity 0.258 (shuffled 0.231); cluster 1: 26 Real functions, 28 Measure, integration, 30 Complex functions, 40 Sequences, series, 46 Functional analysis, 54 General topology, 60 Probability; cluster 2: 03 Logic, 05 Combinatorics, 06 Order, lattices, 11 Number theory, 12 Fields, polynomials, 13 Commutative algebra, 14 Algebraic geometry, 15 Linear algebra, 16 Associative rings, 17 Nonassociative rings, 18 Category theory, 20 Group theory, 51 Geometry, 68 Computer science

## 4. Areas: dwell, direction, hubs and bridges (Mathlib, consensus)

*Dwell*: mean run length 1/(1 - P[a, a]) in labelled steps. *Potential*: from a weighted least-squares (Hodge) fit to the log-odds log(N(a to b)/N(b to a)) over area pairs with 20 or more switches; the difference of two potentials approximates the log-odds of moving one way rather than the other, so a high potential marks an area that proofs move into more than out of. *Ends/starts*: the area's share of proof ends over its share of proof starts. *Switch share*: share of all switch endpoints at the area (hubs). *Participation*: 1 - sum over clusters of (share of the area's switches to that cluster)^2 (bridges score high). *Relay rate*: share of the area's visits (runs) that sit between visits to two different clusters (A, area, C with A and C in different clusters), observed and shuffled. *Betweenness*: share of most-probable switch paths between other areas through it.

The potential explains 74% [0.66, 0.82] of the pairwise asymmetry (weighted R^2 over 83 pairs); the rest is circulation (cycles). Its Spearman correlation with log(ends/starts) is 0.81.

| area | cluster | share of steps | dwell [95% CI] | effective destinations | potential [95% CI] | ends/starts | switch share | participation [95% CI] | relay rate (shuffle) | betweenness |
|---|---|---|---|---|---|---|---|---|---|---|
| 03 Logic | 2 | 5.3% | 11.1 [9.6, 12.9] | 12.0 | 0.21 [0.14, 0.28] | 1.29 | 5.1% | 0.49 [0.48, 0.50] | 0.049 (0.035) | 0.021 |
| 06 Order, lattices | 2 | 3.1% | 8.6 [7.2, 10.2] | 13.5 | 0.18 [0.11, 0.26] | 1.31 | 3.8% | 0.47 [0.43, 0.50] | 0.084 (0.041) | 0.045 |
| 26 Real functions | 1 | 9.1% | 5.7 [5.3, 6.2] | 8.8 | 0.16 [0.13, 0.19] | 1.61 | 16.6% | 0.35 [0.32, 0.39] | 0.079 (0.062) | 0.138 |
| 11 Number theory | 2 | 8.5% | 10.7 [9.6, 11.9] | 9.7 | 0.12 [0.07, 0.18] | 1.13 | 8.0% | 0.40 [0.36, 0.44] | 0.036 (0.035) | 0.107 |
| 20 Group theory | 2 | 4.3% | 12.7 [10.8, 15.0] | 8.0 | 0.09 [0.01, 0.17] | 1.03 | 3.2% | 0.24 [0.17, 0.32] | 0.044 (0.025) | 0.000 |
| 40 Sequences, series | 1 | 0.8% | 2.7 [2.3, 3.1] | 6.3 | 0.05 [-0.03, 0.13] | 0.95 | 2.8% | 0.25 [0.17, 0.33] | 0.071 (0.074) | 0.000 |
| 15 Linear algebra | 2 | 3.4% | 8.1 [7.0, 9.3] | 14.5 | 0.02 [-0.05, 0.09] | 1.08 | 4.1% | 0.38 [0.31, 0.44] | 0.048 (0.050) | 0.095 |
| 54 General topology | 1 | 8.4% | 6.4 [5.8, 7.0] | 8.7 | 0.00 [-0.03, 0.04] | 1.02 | 12.4% | 0.40 [0.37, 0.43] | 0.060 (0.057) | 0.083 |
| 16 Associative rings | 2 | 1.5% | 14.6 [10.7, 19.6] | 8.7 | -0.01 [-0.21, 0.19] | 0.97 | 1.0% | 0.10 [0.03, 0.20] | 0.000 (0.000) | 0.000 |
| 05 Combinatorics | 2 | 5.1% | 11.9 [10.1, 13.8] | 10.9 | -0.02 [-0.09, 0.06] | 0.98 | 4.0% | 0.35 [0.28, 0.42] | 0.036 (0.030) | 0.012 |
| 12 Fields, polynomials | 2 | 4.4% | 8.3 [7.3, 9.4] | 8.6 | -0.03 [-0.10, 0.04] | 0.95 | 4.9% | 0.28 [0.22, 0.34] | 0.070 (0.054) | 0.010 |
| 30 Complex functions | 1 | 1.7% | 4.9 [4.3, 5.6] | 5.6 | -0.09 [-0.18, -0.02] | 0.78 | 3.1% | 0.31 [0.24, 0.37] | 0.105 (0.088) | 0.000 |
| 46 Functional analysis | 1 | 3.3% | 5.7 [5.1, 6.4] | 5.7 | -0.11 [-0.16, -0.06] | 0.75 | 5.0% | 0.25 [0.20, 0.31] | 0.109 (0.083) | 0.000 |
| 28 Measure, integration | 1 | 12.6% | 7.8 [7.2, 8.4] | 6.2 | -0.14 [-0.17, -0.11] | 0.78 | 13.9% | 0.25 [0.22, 0.28] | 0.107 (0.083) | 0.074 |
| 51 Geometry | 2 | 1.8% | 11.1 [8.5, 14.4] | 6.6 | -0.18 [-0.30, -0.07] | 0.80 | 1.3% | 0.49 [0.43, 0.51] | 0.077 (0.031) | 0.000 |
| 13 Commutative algebra | 2 | 10.2% | 22.9 [19.8, 26.4] | 7.8 | -0.19 [-0.28, -0.11] | 0.92 | 3.8% | 0.07 [0.03, 0.12] | 0.037 (0.023) | 0.052 |
| 18 Category theory | 2 | 8.6% | 43.4 [35.6, 52.9] | 6.5 | -0.20 [-0.32, -0.08] | 0.94 | 1.6% | 0.47 [0.41, 0.51] | 0.028 (0.023) | 0.007 |
| 52 Convex geometry | 2 | 0.5% | 4.5 [3.4, 5.8] | 8.4 | -0.32 [-0.68, -0.09] | 0.58 | 1.0% | 0.50 [0.45, 0.51] | 0.143 (0.150) | 0.000 |
| 14 Algebraic geometry | 2 | 1.2% | 9.0 [7.2, 11.8] | 3.6 | -0.34 [-0.51, -0.18] | 0.82 | 1.1% | 0.42 [0.30, 0.49] | 0.083 (0.078) | 0.010 |
| 60 Probability | 1 | 1.1% | 3.2 [2.8, 3.7] | 2.9 | -0.44 [-0.55, -0.34] | 0.42 | 2.6% | 0.25 [0.18, 0.33] | 0.070 (0.099) | 0.000 |
| 17 Nonassociative rings | 2 | 1.5% | 38.6 [21.3, 70.2] | 5.8 | -0.44 [-1.04, -0.07] | 0.90 | 0.3% | 0.00 [0.00, 0.00] | 0.000 (0.000) | 0.000 |
| 68 Computer science | 2 | 3.6% | 69.3 [47.1, 103.4] | 4.1 | -0.78 [-1.72, -0.24] | 0.94 | 0.4% | 0.00 [0.00, 0.00] | 0.000 (0.000) | 0.000 |

Figures: `paper/figures/transition_structure.pdf`, `paper/figures/transition_dynamics.pdf`


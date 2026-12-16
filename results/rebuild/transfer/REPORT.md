# Cross-project transfer of Mathlib's area transitions

Existing labels only, no API call. Command: `python -m markov_lean.transfer --out results/rebuild/transfer`. 1000 bootstrap resamples of proofs (every corpus redrawn at once, every model re-estimated); 95% bias-corrected percentile intervals. Run time 558 s.

Terms. An *area* is a two-digit MSC 2020 (Mathematics Subject Classification) code given to a proof step's goal; labels are the Claude consensus (steps where Haiku 5.5 and Sonnet 5.5 give the same code). A *move* is a pair of consecutive labelled steps; a *switch* is a move between two different areas. P is the move matrix (share of moves out of a that go to b, stays included); Q is the switch matrix (P without its diagonal, rows renormalised). *Log loss* is the mean of -log2 of the probability a model gives the area that actually comes next (bits per move; uniform over the 63 codes gives 5.98 bits, over 62 codes for switches 5.95). *Top-k* is the share of moves whose true next area is among the model's k most probable (ties in random order, in expectation).

Training and evaluation data. Mathlib: all 7,779 consensus-labelled proofs of the pilot sample (81,652 moves, 8,987 switches). Research projects: proofs of 8 or more tactics. The mixed Riemann hypothesis (RH) project has no Claude labels, so it enters only the supplementary run on the StepFun judge's labels.

Models. *Mathlib*: P (all moves) or Q (switches) estimated on Mathlib. *Leave one project out* (LOPO): the same estimated on the other five research projects (8+ tactics, human- and AI-written alike, so Navier-Stokes is scored by a model that includes Euler and the reverse), never on the project scored. *Destination frequency*: each area's share of arrivals in Mathlib (all moves; for switches, the share of switch arrivals with the current area removed and the rest renormalised), the same for every current area. *Uniform*: 1/63 (1/62 for switches). Smoothing: add-one (alpha = 1) on every cell over the 63 MSC 2020 codes before normalising, off-diagonal cells only for Q and for the switch frequency; alpha = 0.1 as a sensitivity run.

## Plain-language summary

* **Switch destinations, human-written projects.** Mathlib's Q: 3.91 [3.80, 4.06] bits of log loss per switch; LOPO 4.31 [4.18, 4.45]; Mathlib's destination frequency 4.23 [4.12, 4.34]; uniform 5.95 [5.95, 5.95]. Mathlib minus LOPO -0.40 [-0.53, -0.23] bits (Mathlib better); Mathlib minus frequency -0.31 [-0.40, -0.22] (Mathlib better). Top-3 accuracy: Mathlib 53.5 [49.7, 57.2]%, LOPO 46.6 [44.3, 48.9]%, frequency 56.5 [54.8, 58.2]%.
* **All moves, human-written projects.** Mathlib's P: 1.78 [1.71, 1.85] bits per move, LOPO 2.08 [2.01, 2.16] (Mathlib minus LOPO -0.31 [-0.37, -0.25], Mathlib better); top-1 75.2 [74.2, 76.3]% (mostly the stay prediction).
* **Switch destinations, AI-written projects.** Mathlib's Q: 5.16 [4.86, 5.47] bits of log loss per switch; LOPO 3.74 [3.47, 4.03]; Mathlib's destination frequency 5.16 [4.92, 5.43]; uniform 5.95 [5.95, 5.95]. Mathlib minus LOPO +1.42 [+1.04, +1.84] bits (baseline better); Mathlib minus frequency +0.00 [-0.15, +0.16] (interval includes zero). Top-3 accuracy: Mathlib 43.9 [38.7, 48.8]%, LOPO 54.6 [51.4, 58.1]%, frequency 61.6 [58.6, 64.6]%.
* **All moves, AI-written projects.** Mathlib's P: 2.60 [2.40, 2.80] bits per move, LOPO 1.33 [1.22, 1.46] (Mathlib minus LOPO +1.27 [+1.08, +1.47], baseline better); top-1 63.1 [59.9, 66.2]% (mostly the stay prediction).
* **Areas absent from Mathlib.** 3,073 of 33,570 project moves (9.2%) touch an area that no Mathlib consensus label uses: PFR 27% (94); Navier-Stokes 33% (35, 45, 53, 76); Euler 17% (35, 76). Add-one smoothing gives those areas a small probability under every Mathlib-based model. With those steps dropped (sensitivity below), Mathlib minus LOPO on switches is -0.46 [-0.62, -0.31] bits (human-written projects), -0.10 [-0.40, +0.23] bits (AI-written projects).
* **Potentials, human-written projects.** Spearman correlation with Mathlib's potentials 0.75 [0.58, 0.88] on 13 shared areas.
* **Potentials, AI-written projects.** Spearman correlation with Mathlib's potentials 0.14 [-0.27, 0.64] on 6 shared areas.

## (a) Next-area prediction

**next area, all moves** (log loss in bits per move, lower is better; top-1 and top-3 accuracy in %)

| corpus | moves | model | log loss | top-1 | top-3 |
|---|---|---|---|---|---|
| Human-written projects | 27,082 | Mathlib | 1.78 [1.71, 1.85] | 75.2 [74.2, 76.3] | 86.1 [85.0, 87.1] |
|  |  | leave one project out | 2.08 [2.01, 2.16] | 70.7 [69.2, 72.3] | 81.4 [79.9, 82.8] |
|  |  | destination frequency (Mathlib) | 4.68 [4.58, 4.78] | 24.0 [22.4, 25.6] | 53.8 [26.6, 57.7] |
|  |  | uniform | 5.98 [5.98, 5.98] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| AI-written projects | 6,488 | Mathlib | 2.60 [2.40, 2.80] | 63.1 [59.9, 66.2] | 69.5 [66.3, 72.6] |
|  |  | leave one project out | 1.33 [1.22, 1.46] | 84.4 [81.4, 86.2] | 92.7 [90.0, 93.9] |
|  |  | destination frequency (Mathlib) | 7.04 [6.61, 7.47] | 5.4 [4.0, 6.8] | 60.3 [9.8, 68.2] |
|  |  | uniform | 5.98 [5.98, 5.98] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| PNT+ | 9,219 | Mathlib | 1.43 [1.34, 1.52] | 78.9 [77.4, 80.5] | 89.9 [88.6, 91.0] |
|  |  | leave one project out | 1.46 [1.37, 1.55] | 78.7 [77.1, 80.2] | 89.7 [88.6, 90.8] |
|  |  | destination frequency (Mathlib) | 4.22 [4.11, 4.33] | 7.5 [5.9, 9.2] | 52.1 [11.1, 58.5] |
|  |  | uniform | 5.98 [5.98, 5.98] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| Carleson | 11,029 | Mathlib | 1.49 [1.40, 1.59] | 79.3 [78.0, 80.6] | 92.4 [90.6, 93.8] |
|  |  | leave one project out | 1.60 [1.50, 1.71] | 77.1 [75.0, 79.3] | 90.7 [88.2, 92.3] |
|  |  | destination frequency (Mathlib) | 4.06 [3.95, 4.20] | 40.8 [37.7, 43.9] | 69.8 [44.2, 74.4] |
|  |  | uniform | 5.98 [5.98, 5.98] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| Sphere packing | 2,372 | Mathlib | 1.61 [1.44, 1.78] | 78.1 [75.4, 80.8] | 86.0 [83.7, 88.1] |
|  |  | leave one project out | 1.91 [1.67, 2.20] | 78.1 [70.6, 83.2] | 88.2 [80.6, 92.8] |
|  |  | destination frequency (Mathlib) | 4.81 [4.62, 5.00] | 8.6 [5.6, 11.8] | 27.2 [9.8, 33.6] |
|  |  | uniform | 5.98 [5.98, 5.98] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| PFR | 4,462 | Mathlib | 3.29 [3.05, 3.55] | 56.0 [52.5, 59.4] | 62.9 [59.0, 66.3] |
|  |  | leave one project out | 4.65 [4.43, 4.87] | 34.6 [30.9, 38.4] | 37.8 [34.1, 41.5] |
|  |  | destination frequency (Mathlib) | 7.09 [6.70, 7.52] | 24.9 [21.3, 28.2] | 31.9 [24.8, 35.9] |
|  |  | uniform | 5.98 [5.98, 5.98] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| Navier-Stokes | 4,621 | Mathlib | 2.75 [2.48, 2.99] | 60.1 [56.2, 64.2] | 66.4 [62.4, 70.5] |
|  |  | leave one project out | 1.26 [1.14, 1.40] | 86.0 [81.9, 88.1] | 93.5 [89.8, 94.9] |
|  |  | destination frequency (Mathlib) | 7.42 [6.89, 7.95] | 4.8 [3.3, 6.6] | 60.6 [9.1, 69.0] |
|  |  | uniform | 5.98 [5.98, 5.98] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| Euler | 1,867 | Mathlib | 2.23 [1.90, 2.57] | 70.5 [65.4, 75.5] | 77.3 [72.2, 81.7] |
|  |  | leave one project out | 1.49 [1.28, 1.72] | 80.6 [77.4, 83.9] | 90.6 [87.7, 93.0] |
|  |  | destination frequency (Mathlib) | 6.10 [5.56, 6.71] | 6.7 [3.7, 10.0] | 59.7 [10.8, 69.7] |
|  |  | uniform | 5.98 [5.98, 5.98] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |

Mathlib minus each baseline, paired (next area, all moves; log loss in bits, negative = Mathlib better; accuracy in percentage points, positive = Mathlib better):

| corpus | baseline | log loss | top-1 | top-3 |
|---|---|---|---|---|
| Human-written projects | leave one project out | -0.31 [-0.37, -0.25] | +4.5 [+3.4, +5.7] | +4.7 [+3.3, +6.2] |
|  | destination frequency (Mathlib) | -2.90 [-2.99, -2.82] | +51.2 [+49.3, +53.2] | +32.3 [+28.4, +59.4] |
|  | uniform | -4.20 [-4.27, -4.13] | +73.6 [+72.6, +74.7] | +81.4 [+80.2, +82.3] |
| AI-written projects | leave one project out | +1.27 [+1.08, +1.47] | -21.3 [-24.9, -17.5] | -23.2 [-26.6, -19.3] |
|  | destination frequency (Mathlib) | -4.44 [-4.70, -4.19] | +57.7 [+54.2, +61.2] | +9.2 [+3.0, +60.0] |
|  | uniform | -3.38 [-3.58, -3.18] | +61.5 [+58.3, +64.7] | +64.7 [+61.6, +67.9] |
| PNT+ | leave one project out | -0.03 [-0.08, +0.01] | +0.3 [-0.0, +0.6] | +0.2 [-0.9, +1.0] |
|  | destination frequency (Mathlib) | -2.79 [-2.90, -2.67] | +71.4 [+69.1, +73.7] | +37.8 [+31.5, +78.8] |
|  | uniform | -4.54 [-4.63, -4.46] | +77.3 [+75.8, +78.9] | +85.1 [+83.8, +86.2] |
| Carleson | leave one project out | -0.11 [-0.21, -0.02] | +2.2 [+0.8, +3.9] | +1.7 [-0.7, +4.6] |
|  | destination frequency (Mathlib) | -2.57 [-2.70, -2.45] | +38.5 [+35.2, +41.7] | +22.6 [+17.7, +48.7] |
|  | uniform | -4.48 [-4.58, -4.39] | +77.7 [+76.4, +79.1] | +87.6 [+85.8, +89.0] |
| Sphere packing | leave one project out | -0.31 [-0.54, -0.13] | +0.0 [-2.8, +7.0] | -2.2 [-6.2, +5.1] |
|  | destination frequency (Mathlib) | -3.21 [-3.44, -3.00] | +69.5 [+65.2, +73.7] | +58.8 [+52.4, +75.8] |
|  | uniform | -4.37 [-4.54, -4.20] | +76.5 [+73.8, +79.2] | +81.2 [+78.9, +83.3] |
| PFR | leave one project out | -1.36 [-1.56, -1.18] | +21.3 [+18.3, +24.8] | +25.1 [+21.8, +28.3] |
|  | destination frequency (Mathlib) | -3.80 [-4.08, -3.55] | +31.1 [+26.8, +35.5] | +30.9 [+26.6, +37.6] |
|  | uniform | -2.69 [-2.93, -2.43] | +54.4 [+50.9, +57.8] | +58.1 [+54.2, +61.6] |
| Navier-Stokes | leave one project out | +1.48 [+1.28, +1.71] | -25.8 [-30.3, -21.1] | -27.2 [-31.4, -22.4] |
|  | destination frequency (Mathlib) | -4.67 [-5.00, -4.36] | +55.3 [+51.2, +59.6] | +5.8 [-0.4, +57.5] |
|  | uniform | -3.23 [-3.49, -2.99] | +58.5 [+54.6, +62.7] | +61.6 [+57.6, +65.7] |
| Euler | leave one project out | +0.74 [+0.45, +1.05] | -10.2 [-15.3, -5.9] | -13.4 [-18.4, -9.0] |
|  | destination frequency (Mathlib) | -3.87 [-4.22, -3.54] | +63.7 [+57.7, +69.9] | +17.5 [+9.0, +66.8] |
|  | uniform | -3.74 [-4.08, -3.41] | +68.9 [+63.8, +73.9] | +72.5 [+67.4, +77.0] |

**destination of switches** (log loss in bits per move, lower is better; top-1 and top-3 accuracy in %)

| corpus | switches | model | log loss | top-1 | top-3 |
|---|---|---|---|---|---|
| Human-written projects | 6,110 | Mathlib | 3.91 [3.80, 4.06] | 35.5 [30.4, 40.3] | 53.5 [49.7, 57.2] |
|  |  | leave one project out | 4.31 [4.18, 4.45] | 30.0 [27.2, 32.4] | 46.6 [44.3, 48.9] |
|  |  | destination frequency (Mathlib) | 4.23 [4.12, 4.34] | 33.7 [29.1, 36.9] | 56.5 [54.8, 58.2] |
|  |  | uniform | 5.95 [5.95, 5.95] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| AI-written projects | 979 | Mathlib | 5.16 [4.86, 5.47] | 24.4 [17.7, 30.8] | 43.9 [38.7, 48.8] |
|  |  | leave one project out | 3.74 [3.47, 4.03] | 48.0 [44.2, 52.0] | 54.6 [51.4, 58.1] |
|  |  | destination frequency (Mathlib) | 5.16 [4.92, 5.43] | 50.5 [47.2, 53.8] | 61.6 [58.6, 64.6] |
|  |  | uniform | 5.95 [5.95, 5.95] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| PNT+ | 1,943 | Mathlib | 3.20 [3.07, 3.33] | 41.9 [33.9, 49.7] | 54.6 [50.1, 62.4] |
|  |  | leave one project out | 3.42 [3.25, 3.60] | 42.8 [35.5, 45.8] | 56.0 [52.8, 59.0] |
|  |  | destination frequency (Mathlib) | 3.52 [3.41, 3.62] | 43.9 [39.4, 47.6] | 61.2 [58.1, 64.2] |
|  |  | uniform | 5.95 [5.95, 5.95] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| Carleson | 2,279 | Mathlib | 3.62 [3.39, 3.89] | 42.1 [33.6, 49.5] | 65.9 [58.8, 69.6] |
|  |  | leave one project out | 3.68 [3.48, 3.88] | 35.0 [30.0, 39.3] | 60.2 [55.7, 63.7] |
|  |  | destination frequency (Mathlib) | 3.75 [3.59, 3.93] | 42.3 [34.4, 47.8] | 71.9 [69.3, 74.4] |
|  |  | uniform | 5.95 [5.95, 5.95] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| Sphere packing | 519 | Mathlib | 3.74 [3.46, 4.03] | 28.4 [23.0, 34.4] | 43.7 [36.5, 51.5] |
|  |  | leave one project out | 3.98 [3.60, 4.39] | 27.2 [22.0, 32.5] | 52.5 [44.4, 60.8] |
|  |  | destination frequency (Mathlib) | 4.01 [3.85, 4.20] | 27.6 [21.5, 33.1] | 38.2 [31.8, 44.3] |
|  |  | uniform | 5.95 [5.95, 5.95] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| PFR | 1,369 | Mathlib | 5.48 [5.23, 5.71] | 18.0 [14.4, 21.2] | 34.8 [26.8, 40.3] |
|  |  | leave one project out | 6.75 [6.63, 6.86] | 4.6 [2.7, 7.2] | 8.4 [6.0, 10.7] |
|  |  | destination frequency (Mathlib) | 6.10 [5.85, 6.36] | 7.2 [5.4, 9.5] | 31.0 [28.2, 33.7] |
|  |  | uniform | 5.95 [5.95, 5.95] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| Navier-Stokes | 646 | Mathlib | 5.26 [4.88, 5.60] | 20.4 [12.2, 28.6] | 42.6 [36.8, 48.8] |
|  |  | leave one project out | 3.57 [3.26, 3.89] | 51.0 [45.6, 55.6] | 56.7 [53.0, 60.7] |
|  |  | destination frequency (Mathlib) | 5.18 [4.86, 5.50] | 53.3 [50.0, 56.8] | 65.6 [62.2, 69.2] |
|  |  | uniform | 5.95 [5.95, 5.95] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |
| Euler | 333 | Mathlib | 4.98 [4.45, 5.54] | 32.1 [21.6, 40.6] | 46.5 [37.5, 55.1] |
|  |  | leave one project out | 4.08 [3.65, 4.54] | 42.2 [36.0, 48.9] | 50.6 [44.0, 57.2] |
|  |  | destination frequency (Mathlib) | 5.12 [4.67, 5.60] | 45.0 [38.6, 52.1] | 53.8 [48.7, 59.0] |
|  |  | uniform | 5.95 [5.95, 5.95] | 1.6 [1.6, 1.6] | 4.8 [4.8, 4.8] |

Mathlib minus each baseline, paired (destination of switches; log loss in bits, negative = Mathlib better; accuracy in percentage points, positive = Mathlib better):

| corpus | baseline | log loss | top-1 | top-3 |
|---|---|---|---|---|
| Human-written projects | leave one project out | -0.40 [-0.53, -0.23] | +5.5 [-0.4, +10.8] | +6.9 [+3.2, +10.8] |
|  | destination frequency (Mathlib) | -0.31 [-0.40, -0.22] | +1.8 [-4.3, +9.3] | -3.0 [-6.4, +0.5] |
|  | uniform | -2.04 [-2.16, -1.90] | +33.9 [+28.8, +38.7] | +48.6 [+44.9, +52.4] |
| AI-written projects | leave one project out | +1.42 [+1.04, +1.84] | -23.6 [-30.3, -17.1] | -10.7 [-15.8, -5.9] |
|  | destination frequency (Mathlib) | +0.00 [-0.15, +0.16] | -26.1 [-33.1, -19.2] | -17.7 [-22.3, -13.3] |
|  | uniform | -0.79 [-1.09, -0.48] | +22.8 [+16.0, +29.2] | +39.1 [+33.8, +44.0] |
| PNT+ | leave one project out | -0.22 [-0.40, -0.06] | -0.9 [-9.1, +6.7] | -1.4 [-6.0, +6.6] |
|  | destination frequency (Mathlib) | -0.32 [-0.42, -0.23] | -2.0 [-10.9, +7.8] | -6.6 [-10.6, +0.4] |
|  | uniform | -2.75 [-2.88, -2.63] | +40.3 [+32.3, +48.1] | +49.7 [+45.3, +57.5] |
| Carleson | leave one project out | -0.06 [-0.32, +0.26] | +7.1 [-3.3, +16.3] | +5.8 [-2.4, +10.3] |
|  | destination frequency (Mathlib) | -0.13 [-0.28, +0.08] | -0.2 [-10.5, +12.3] | -5.9 [-13.4, -3.1] |
|  | uniform | -2.34 [-2.56, -2.06] | +40.5 [+32.0, +47.9] | +61.1 [+53.9, +64.8] |
| Sphere packing | leave one project out | -0.24 [-0.55, +0.06] | +1.3 [-3.0, +4.9] | -8.7 [-18.7, +0.7] |
|  | destination frequency (Mathlib) | -0.28 [-0.47, -0.05] | +0.9 [-4.1, +6.1] | +5.6 [-1.1, +12.9] |
|  | uniform | -2.22 [-2.49, -1.92] | +26.8 [+21.4, +32.8] | +38.9 [+31.6, +46.6] |
| PFR | leave one project out | -1.27 [-1.55, -1.00] | +13.3 [+9.2, +16.8] | +26.4 [+18.6, +32.1] |
|  | destination frequency (Mathlib) | -0.63 [-0.81, -0.44] | +10.7 [+6.7, +14.4] | +3.7 [-4.4, +8.8] |
|  | uniform | -0.48 [-0.73, -0.25] | +16.4 [+12.8, +19.5] | +29.9 [+21.9, +35.5] |
| Navier-Stokes | leave one project out | +1.69 [+1.34, +2.09] | -30.6 [-38.6, -22.0] | -14.1 [-20.6, -8.4] |
|  | destination frequency (Mathlib) | +0.08 [-0.08, +0.24] | -32.8 [-40.7, -25.0] | -23.1 [-27.7, -18.6] |
|  | uniform | -0.70 [-1.08, -0.36] | +18.8 [+10.6, +27.0] | +37.7 [+32.0, +43.9] |
| Euler | leave one project out | +0.89 [+0.28, +1.57] | -10.1 [-20.7, -3.7] | -4.1 [-12.1, +4.1] |
|  | destination frequency (Mathlib) | -0.15 [-0.40, +0.15] | -12.9 [-24.0, -3.8] | -7.3 [-15.1, +0.3] |
|  | uniform | -0.98 [-1.51, -0.42] | +30.5 [+20.0, +39.0] | +41.6 [+32.7, +50.3] |

### Sensitivity: smoothing

Switch destinations with alpha = 0.1 (log loss, bits):

| corpus | Mathlib | LOPO | destination frequency |
|---|---|---|---|
| Human-written projects | 3.97 [3.84, 4.15] | 4.48 [4.32, 4.66] | 4.38 [4.26, 4.52] |
| AI-written projects | 5.60 [5.24, 6.03] | 3.55 [3.25, 3.85] | 5.77 [5.46, 6.13] |
| PNT+ | 3.08 [2.94, 3.23] | 3.28 [3.08, 3.53] | 3.51 [3.41, 3.61] |
| Carleson | 3.47 [3.24, 3.78] | 3.63 [3.41, 3.87] | 3.75 [3.59, 3.94] |
| Sphere packing | 3.65 [3.31, 4.07] | 4.25 [3.73, 4.79] | 4.01 [3.84, 4.20] |
| PFR | 6.21 [5.88, 6.53] | 7.69 [7.50, 7.87] | 6.82 [6.50, 7.15] |
| Navier-Stokes | 5.83 [5.37, 6.27] | 3.36 [3.04, 3.71] | 5.88 [5.46, 6.30] |
| Euler | 5.16 [4.52, 5.97] | 3.91 [3.43, 4.46] | 5.56 [4.98, 6.18] |

### Sensitivity: moves between areas Mathlib uses

Project steps whose area no Mathlib consensus label uses are dropped before forming moves; log loss in bits, Mathlib minus LOPO paired:

| corpus | task | Mathlib | LOPO | Mathlib minus LOPO |
|---|---|---|---|---|
| Human-written projects | all | 1.54 [1.48, 1.59] | 1.88 [1.81, 1.95] | -0.34 [-0.41, -0.28] |
| Human-written projects | switch | 3.53 [3.41, 3.67] | 3.99 [3.86, 4.14] | -0.46 [-0.62, -0.31] |
| AI-written projects | all | 1.01 [0.90, 1.13] | 1.01 [0.91, 1.11] | +0.00 [-0.06, +0.07] |
| AI-written projects | switch | 3.30 [2.99, 3.66] | 3.40 [3.13, 3.70] | -0.10 [-0.40, +0.23] |
| PNT+ | all | 1.43 [1.35, 1.52] | 1.45 [1.36, 1.55] | -0.02 [-0.06, +0.02] |
| PNT+ | switch | 3.20 [3.08, 3.33] | 3.34 [3.17, 3.53] | -0.14 [-0.32, +0.03] |
| Carleson | all | 1.49 [1.40, 1.58] | 1.57 [1.47, 1.69] | -0.07 [-0.18, +0.01] |
| Carleson | switch | 3.62 [3.40, 3.92] | 3.54 [3.35, 3.75] | +0.07 [-0.18, +0.36] |
| Sphere packing | all | 1.61 [1.43, 1.78] | 1.91 [1.67, 2.18] | -0.30 [-0.54, -0.13] |
| Sphere packing | switch | 3.74 [3.45, 4.04] | 3.93 [3.58, 4.31] | -0.19 [-0.54, +0.10] |
| PFR | all | 1.90 [1.74, 2.06] | 3.99 [3.73, 4.24] | -2.09 [-2.33, -1.87] |
| PFR | switch | 3.92 [3.65, 4.20] | 6.64 [6.42, 6.84] | -2.72 [-3.09, -2.36] |
| Navier-Stokes | all | 0.87 [0.76, 0.98] | 0.83 [0.73, 0.94] | +0.04 [-0.00, +0.08] |
| Navier-Stokes | switch | 2.92 [2.62, 3.26] | 2.94 [2.62, 3.26] | -0.02 [-0.26, +0.26] |
| Euler | all | 1.30 [1.06, 1.54] | 1.36 [1.13, 1.61] | -0.06 [-0.21, +0.09] |
| Euler | switch | 3.83 [3.34, 4.54] | 4.05 [3.54, 4.67] | -0.22 [-0.82, +0.37] |

Areas absent from Mathlib's consensus labels, per project:

| project | moves | touching an absent area | areas |
|---|---|---|---|
| PNT+ | 9,219 | 0 (0.0%) | none |
| Carleson | 11,029 | 0 (0.0%) | none |
| Sphere packing | 2,372 | 0 (0.0%) | none |
| PFR | 4,462 | 1,217 (27.3%) | 94 |
| Navier-Stokes | 4,621 | 1,535 (33.2%) | 35, 45, 53, 76 |
| Euler | 1,867 | 321 (17.2%) | 35, 76 |

### Supplementary: StepFun judge labels of the projects

The projects' labels here are the StepFun judge's (the only judge whose labels of the mixed RH project are in the tables read here; PFR has none), proofs of 8+ tactics; Mathlib's model is still the Claude consensus, so it crosses judges and its gap to LOPO mixes project and judge differences; LOPO is estimated on the other StepFun-labelled projects (same judge). Log loss in bits.

| corpus | moves | switches | all moves: Mathlib | all moves: LOPO | switches: Mathlib | switches: LOPO | switches: frequency | switches: Mathlib minus LOPO |
|---|---|---|---|---|---|---|---|---|
| Human-written projects | 8,821 | 846 | 0.98 [0.89, 1.08] | 1.03 [0.93, 1.12] | 4.42 [4.16, 4.70] | 4.46 [4.19, 4.74] | 4.14 [3.95, 4.35] | -0.04 [-0.36, +0.29] |
| AI-written projects | 8,487 | 816 | 2.26 [2.07, 2.46] | 1.04 [0.93, 1.22] | 5.68 [5.41, 5.96] | 4.64 [4.38, 4.96] | 5.48 [5.19, 5.75] | +1.04 [+0.73, +1.37] |
| PNT+ | 3,437 | 326 | 0.94 [0.80, 1.09] | 0.98 [0.82, 1.16] | 4.12 [3.81, 4.47] | 4.51 [4.17, 4.84] | 3.75 [3.55, 3.95] | -0.39 [-0.75, -0.04] |
| Carleson | 4,534 | 428 | 1.01 [0.87, 1.16] | 1.03 [0.91, 1.14] | 4.73 [4.33, 5.18] | 4.39 [4.03, 4.81] | 4.37 [4.07, 4.68] | +0.34 [-0.09, +0.82] |
| Sphere packing | 850 | 92 | 1.02 [0.80, 1.26] | 1.21 [0.89, 1.59] | 4.04 [3.46, 4.65] | 4.59 [4.11, 5.12] | 4.48 [4.13, 4.87] | -0.55 [-1.19, +0.11] |
| Navier-Stokes | 5,931 | 619 | 2.45 [2.21, 2.70] | 1.12 [0.96, 1.34] | 5.82 [5.51, 6.12] | 4.78 [4.49, 5.12] | 5.61 [5.26, 5.95] | +1.03 [+0.68, +1.39] |
| Euler | 2,556 | 197 | 1.81 [1.49, 2.15] | 0.87 [0.72, 1.04] | 5.26 [4.82, 5.73] | 4.21 [3.86, 4.61] | 5.06 [4.61, 5.56] | +1.06 [+0.58, +1.56] |
| Riemann hypothesis (mixed) | 5,554 | 585 | 0.97 [0.85, 1.09] | 1.81 [1.58, 2.06] | 4.47 [4.21, 4.77] | 5.60 [5.28, 5.92] | 4.40 [4.22, 4.58] | -1.13 [-1.53, -0.73] |

## (b) Potentials

Hodge potentials (least-squares fit of the pairwise log-odds log(N(a to b) / N(b to a)) over area pairs with 20 or more switches, on each corpus's core areas; a high potential marks an area proofs flow into). Spearman correlation between Mathlib's and each corpus's potentials on the areas both give one; intervals redraw the proofs of both corpora (area pairs fixed).

| corpus | shared core areas | areas with both potentials | Spearman [95% CI] | areas |
|---|---|---|---|---|
| Human-written projects | 14 | 13 | 0.75 [0.58, 0.88] | 03 05 06 11 20 26 28 30 40 46 52 54 60 |
| AI-written projects | 7 | 6 | 0.14 [-0.27, 0.64] | 11 15 26 28 46 54 |
| PNT+ | 9 | 8 | 0.38 [-0.23, 0.75] | 03 11 12 26 28 30 40 54 |
| Carleson | 10 | 9 | 0.75 [0.41, 0.97] | 03 05 06 11 26 28 30 46 54 |
| Sphere packing | 11 | 8 | 0.33 [0.01, 0.65] | 11 20 26 28 30 40 52 54 |
| PFR | 8 | 6 | 0.71 [0.34, 0.91] | 03 05 20 26 28 60 |
| Navier-Stokes | 7 | 4 | -0.20 [-0.99, 0.61] | 26 28 46 54 |
| Euler | 7 | 3 | n/a | 26 28 46 |

With six or fewer areas a rank correlation has a wide interval; read those rows as indicative.

## (c) Where each project's destinations differ from Mathlib's

Source areas with 20 or more switches out of them in both the project and Mathlib. JSD: Jensen-Shannon divergence (bits, 0 = same destination distribution, 1 = disjoint) between the project's and Mathlib's empirical destination distributions; floor: the mean JSD between two samples of the same sizes drawn from Mathlib's own distribution, the part sampling noise alone gives; excess = JSD minus floor. The three largest excesses per corpus (all rows in `deviations.csv`):

| corpus | source area | switches (project / Mathlib) | JSD [95% CI] | floor | excess | largest gap: destination, project vs Mathlib share |
|---|---|---|---|---|---|---|
| Human-written projects | 20 Group theory | 123 / 275 | 0.50 [0.40, 0.61] | 0.04 | 0.46 | 11 Number theory: 10% vs 40% |
|  | 12 Fields, polynomials | 25 / 430 | 0.58 [0.44, 0.78] | 0.13 | 0.45 | 30 Complex functions: 64% vs 3% |
|  | 15 Linear algebra | 21 / 344 | 0.58 [0.49, 0.71] | 0.19 | 0.39 | 11 Number theory: 38% vs 5% |
| AI-written projects | 26 Real functions | 363 / 1,310 | 0.34 [0.28, 0.39] | 0.01 | 0.32 | 35 PDEs: 36% vs 0% |
|  | 54 General topology | 77 / 1,090 | 0.36 [0.28, 0.45] | 0.06 | 0.30 | 26 Real functions: 70% vs 26% |
|  | 28 Measure, integration | 84 / 1,317 | 0.33 [0.27, 0.40] | 0.04 | 0.29 | 26 Real functions: 74% vs 37% |
| PNT+ | 12 Fields, polynomials | 21 / 430 | 0.62 [0.46, 0.81] | 0.15 | 0.47 | 30 Complex functions: 76% vs 3% |
|  | 11 Number theory | 296 / 649 | 0.38 [0.32, 0.44] | 0.02 | 0.36 | 26 Real functions: 68% vs 21% |
|  | 54 General topology | 124 / 1,090 | 0.39 [0.31, 0.47] | 0.04 | 0.35 | 30 Complex functions: 48% vs 3% |
| Carleson | 05 Combinatorics | 48 / 350 | 0.50 [0.38, 0.64] | 0.08 | 0.42 | 54 General topology: 25% vs 1% |
|  | 11 Number theory | 59 / 649 | 0.45 [0.39, 0.52] | 0.07 | 0.38 | 26 Real functions: 47% vs 21% |
|  | 46 Functional analysis | 60 / 474 | 0.35 [0.28, 0.44] | 0.06 | 0.29 | 28 Measure, integration: 52% vs 11% |
| Sphere packing | 52 Convex geometry | 47 / 98 | 0.45 [0.30, 0.63] | 0.07 | 0.37 | 28 Measure, integration: 36% vs 3% |
|  | 11 Number theory | 78 / 649 | 0.40 [0.31, 0.49] | 0.06 | 0.34 | 30 Complex functions: 45% vs 4% |
|  | 20 Group theory | 27 / 275 | 0.43 [0.31, 0.60] | 0.13 | 0.30 | 52 Convex geometry: 30% vs 1% |
| PFR | 20 Group theory | 95 / 275 | 0.67 [0.58, 0.77] | 0.05 | 0.63 | 94 Information theory: 39% vs 0% |
|  | 28 Measure, integration | 299 / 1,317 | 0.60 [0.55, 0.66] | 0.02 | 0.59 | 60 Probability: 44% vs 9% |
|  | 03 Logic | 78 / 387 | 0.58 [0.51, 0.64] | 0.06 | 0.52 | 60 Probability: 41% vs 4% |
| Navier-Stokes | 54 General topology | 67 / 1,090 | 0.40 [0.32, 0.50] | 0.07 | 0.33 | 26 Real functions: 78% vs 26% |
|  | 26 Real functions | 254 / 1,310 | 0.35 [0.29, 0.41] | 0.02 | 0.33 | 35 PDEs: 42% vs 0% |
|  | 28 Measure, integration | 54 / 1,317 | 0.33 [0.27, 0.41] | 0.06 | 0.27 | 26 Real functions: 78% vs 37% |
| Euler | 26 Real functions | 109 / 1,310 | 0.48 [0.39, 0.58] | 0.04 | 0.44 | 34 ODEs: 28% vs 0% |
|  | 28 Measure, integration | 30 / 1,317 | 0.44 [0.38, 0.51] | 0.10 | 0.34 | 26 Real functions: 67% vs 37% |
|  | 46 Functional analysis | 48 / 474 | 0.23 [0.14, 0.36] | 0.07 | 0.16 | 35 PDEs: 19% vs 0% |

## Files

* `prediction.csv`: every corpus, task, model and metric (`run`: main, smoothing sensitivity, Mathlib areas only, StepFun supplementary).
* `differences.csv`: Mathlib minus each baseline, paired.
* `potential_spearman.csv`, `potentials.csv`: (b).
* `deviations.csv`: (c), every eligible source area.
* `absent_areas.csv`: project areas absent from Mathlib's labels, by moves touched.

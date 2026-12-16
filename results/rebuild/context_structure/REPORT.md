# Transition structure under each reading context, a stronger order control, matched-size transfer and fewer switches

Existing labels only, no API call. Command: `python -m markov_lean.context_structure --cases-root <case-labels checkout>/results --out results/rebuild/context_structure --figure paper/figures/context_structure`. Run time 390 s. 1000 paired bootstrap resamples of proofs (bias-corrected percentile intervals: the bootstrap's 2.5% and 97.5% quantiles shifted by its mean bias), 200 random splits for the split-half references, 5 within-proof shuffles.

Terms are defined in the module docstring (`src/markov_lean/context_structure.py`); in short: an *area* is a two-digit MSC 2020 (Mathematics Subject Classification) code; a *switch* is a move between two areas at consecutive labelled steps; the *potential* orders areas by net flow (Hodge decomposition); *order information* is the mutual information of consecutive areas minus its within-proof shuffle value; the *mixing excess* is the total-variation distance to the proof's mix of areas at lag k, observed minus shuffled; JSD is the Jensen-Shannon divergence between switch-matrix rows.

## 0. Reproduction of Section 4 on the consensus (7,578 proofs)

Proofs 7,578, moves 80,708, switches 8,942. Effective destinations 8.28 [8.03, 8.54] (paper 8.3 [8.0, 8.5]); order information 0.321 [0.304, 0.338] bits (paper 0.32 [0.31, 0.34], 10 shuffles); irreversibility 0.127 [0.118, 0.138] (paper 0.127), excess 0.092 [0.082, 0.102] (paper 0.094); share of asymmetry explained 0.74 [0.66, 0.81] on 83 pairs; endpoint shares 26 16.6%, 28 14.0%, 54 12.5%, 11 8.0%; mixing at lag 10 observed 0.735, shuffled 0.750. The paper's potentials, endpoint shares and mixing curve come from `transition_structure.structure` on all 7,779 consensus proofs (no 8-tactic filter), so these can differ from it in the third digit.

The 2,114-proof context sample is not a random draw of these proofs (it is the 2,000-proof sample of the context runs plus 114 proofs of the expert sample). On its consensus steps (1,979 proofs, 2,506 switches) the same quantities are: effective destinations 6.00, order information 0.286 bits, irreversibility excess 0.081, endpoint shares 26 19.5%, 28 23.1%, 54 14.3%, 11 11.1%. Every comparison below is paired on one set of proofs and steps, so the sample's mix does not enter a difference, but levels differ from Section 4's.

## 1. Structure under each reading context (same proofs, same steps)

Each row: a reference labelling and another labelling of the same steps. Potentials are compared over the *shared core* (areas with 0.5% or more of the steps under both) using the area pairs with 20 or more switches under both, the same pairs in every resample; *arrival rank* is the Spearman correlation of the areas' shares of switch arrivals over the shared core; JSD is over source areas with 20 or more switches out under both. Split-half: the JSD between two random halves of the proofs under the reference alone. Matched halves: JSD(other on one half, reference on the other half) minus JSD(reference, reference) on the same split; 0 = the other labelling's rows differ from the reference's no more than sampling makes them.

| reference | other | proofs | steps | switches (ref / other) | potential Pearson | potential Spearman | areas / pairs | arrival rank | JSD | split-half | matched-halves excess |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Haiku, whole proof | Haiku, goal + statement | 2,065 | 30,030 | 5,636 / 4,268 | 0.34 [-0.11, 0.71] | 0.35 [-0.12, 0.74] | 13 / 27 | 0.74 [0.66, 0.82] | 0.121 [0.105, 0.140] | 0.066 [0.058, 0.077] | 0.097 [0.075, 0.119] |
| Haiku, whole proof | Haiku, goal only | 2,065 | 30,030 | 5,636 / 3,982 | 0.24 [-0.18, 0.64] | 0.22 [-0.22, 0.65] | 14 / 30 | 0.71 [0.63, 0.79] | 0.140 [0.122, 0.158] | 0.064 [0.055, 0.074] | 0.118 [0.094, 0.136] |
| Haiku, whole proof | Haiku, proof view (one label per request) | 1,787 | 27,209 | 5,162 / 3,492 | 0.02 [-0.56, 0.55] | 0.02 [-0.48, 0.49] | 12 / 25 | 0.72 [0.62, 0.83] | 0.122 [0.104, 0.140] | 0.071 [0.061, 0.083] | 0.099 [0.078, 0.120] |
| Haiku, whole proof | Haiku, goal + neighbours | 1,959 | 29,818 | 5,601 / 6,213 | 0.31 [-0.18, 0.71] | 0.29 [-0.15, 0.69] | 14 / 39 | 0.94 [0.87, 0.99] | 0.052 [0.043, 0.060] | 0.069 [0.059, 0.083] | 0.024 [0.008, 0.038] |
| Haiku, whole proof | Haiku, goal + lemmas | 1,959 | 29,818 | 5,601 / 4,187 | 0.47 [0.02, 0.82] | 0.52 [0.03, 0.95] | 13 / 29 | 0.70 [0.60, 0.78] | 0.134 [0.117, 0.151] | 0.063 [0.055, 0.077] | 0.112 [0.091, 0.131] |
| Haiku, whole proof | Haiku, whole proof, no bookkeeping line | 1,959 | 29,818 | 5,601 / 6,061 | 0.94 [0.60, 1.00] | 0.87 [0.59, 1.00] | 16 / 44 | 0.98 [0.95, 1.00] | 0.021 [0.015, 0.027] | 0.069 [0.059, 0.083] | -0.000 [-0.012, 0.009] |
| consensus (whole proof) | Haiku, goal + statement | 1,972 | 23,148 | 2,279 / 2,593 | 0.47 [-0.34, 1.00] | 0.64 [-0.06, 1.00] | 12 / 17 | 0.76 [0.64, 0.85] | 0.121 [0.101, 0.143] | 0.089 [0.073, 0.111] | 0.084 [0.054, 0.113] |
| consensus (whole proof) | Haiku, goal only | 1,972 | 23,148 | 2,279 / 2,422 | 0.45 [-0.18, 0.93] | 0.33 [-0.29, 0.80] | 12 / 19 | 0.72 [0.61, 0.81] | 0.140 [0.117, 0.163] | 0.090 [0.075, 0.111] | 0.105 [0.070, 0.136] |
| consensus (whole proof) | Haiku, proof view (one label per request) | 1,697 | 20,867 | 2,096 / 1,955 | 0.31 [-0.34, 0.81] | 0.25 [-0.34, 0.79] | 11 / 15 | 0.89 [0.81, 0.96] | 0.117 [0.095, 0.141] | 0.082 [0.064, 0.099] | 0.091 [0.064, 0.120] |
| consensus (whole proof) | Haiku, goal + neighbours | 1,866 | 22,936 | 2,244 / 3,543 | 0.56 [0.11, 0.88] | 0.58 [0.13, 0.90] | 13 / 23 | 0.90 [0.80, 0.97] | 0.075 [0.063, 0.089] | 0.091 [0.073, 0.108] | 0.042 [0.019, 0.063] |
| consensus (whole proof) | Haiku, goal + lemmas | 1,866 | 22,936 | 2,244 / 2,472 | 0.57 [-0.06, 1.00] | 0.54 [-0.11, 0.97] | 12 / 18 | 0.71 [0.59, 0.81] | 0.135 [0.114, 0.158] | 0.091 [0.073, 0.108] | 0.098 [0.062, 0.128] |
| consensus (whole proof) | Haiku, whole proof, no bookkeeping line | 1,866 | 22,936 | 2,244 / 3,296 | 0.74 [0.33, 0.97] | 0.69 [0.35, 0.93] | 13 / 21 | 0.93 [0.87, 0.97] | 0.054 [0.043, 0.066] | 0.091 [0.073, 0.108] | 0.026 [0.008, 0.046] |
| Haiku, goal + statement | Haiku, goal + statement (repeat) | 2,065 | 30,030 | 4,268 / 4,236 | 0.83 [0.48, 1.00] | 0.76 [0.37, 1.00] | 13 / 27 | 0.99 [0.97, 1.00] | 0.011 [0.008, 0.015] | 0.088 [0.073, 0.105] | 0.001 [-0.009, 0.009] |
| Haiku, goal only | Haiku, goal only (repeat) | 2,065 | 30,030 | 3,982 / 3,958 | 0.92 [0.60, 1.00] | 0.91 [0.50, 1.00] | 14 / 32 | 0.99 [0.96, 1.00] | 0.012 [0.008, 0.015] | 0.097 [0.084, 0.114] | -0.001 [-0.009, 0.007] |
| Haiku, whole proof | Sonnet, whole proof | 2,072 | 32,462 | 6,124 / 5,259 | 0.54 [0.20, 0.81] | 0.55 [0.22, 0.84] | 15 / 40 | 0.85 [0.79, 0.90] | 0.094 [0.082, 0.109] | 0.069 [0.060, 0.080] | 0.071 [0.053, 0.089] |
| Haiku, whole proof, no bookkeeping line | Haiku, proof view (one label per request) | 1,787 | 27,209 | 5,571 / 3,492 | -0.01 [-0.55, 0.49] | -0.13 [-0.62, 0.35] | 12 / 25 | 0.78 [0.68, 0.88] | 0.116 [0.098, 0.136] | 0.074 [0.063, 0.086] | 0.090 [0.070, 0.110] |

Potentials of the shared core under both labellings (pairs with 20 or more switches under both), for the whole-proof reference against the three one-goal-at-a-time contexts:

- Haiku, goal + statement: 06 +0.13 / +0.07; 05 +0.09 / +0.03; 26 +0.08 / +0.07; 11 +0.06 / -0.03; 30 +0.03 / +0.07; 54 +0.03 / +0.00; 03 +0.02 / +0.00; 12 -0.01 / +0.02; 16 -0.03 / +0.07; 18 -0.04 / +0.05; 28 -0.11 / -0.12; 13 -0.18 / +0.00; 46 -0.22 / +0.03
- Haiku, goal only: 06 +0.09 / +0.02; 26 +0.09 / +0.06; 05 +0.08 / +0.03; 15 +0.05 / +0.08; 11 +0.05 / +0.01; 54 +0.03 / -0.04; 16 +0.02 / -0.02; 30 +0.02 / +0.05; 03 +0.02 / +0.06; 12 -0.02 / -0.01; 18 -0.03 / +0.00; 28 -0.10 / -0.12; 46 -0.13 / +0.08; 13 -0.19 / +0.01
- Haiku, proof view (one label per request): 26 +0.10 / -0.01; 11 +0.04 / +0.04; 54 +0.03 / -0.01; 30 +0.02 / +0.15; 05 +0.01 / -0.08; 03 +0.01 / -0.05; 18 -0.01 / -0.01; 12 -0.04 / +0.01; 16 -0.05 / +0.12; 28 -0.09 / -0.08; 46 -0.13 / -0.04; 13 -0.18 / +0.05

Per labelling on the same steps (other minus reference, paired):

| reference | other | effective destinations (ref; other - ref) | asymmetry explained (ref; other - ref) | order information, bits (ref; other - ref) | irreversibility excess (ref; other - ref) |
|---|---|---|---|---|---|
| Haiku, whole proof | Haiku, goal + statement | 7.45 [7.11, 7.78]; -1.56 [-1.94, -1.20] | 0.57 [0.44, 0.71]; 0.03 [-0.20, 0.26] | 0.381 [0.351, 0.408]; -0.275 [-0.305, -0.246] | 0.055 [0.042, 0.068]; -0.027 [-0.045, -0.009] |
| Haiku, whole proof | Haiku, goal only | 7.45 [7.11, 7.78]; -1.33 [-1.73, -0.91] | 0.57 [0.44, 0.71]; 0.13 [-0.08, 0.34] | 0.381 [0.351, 0.408]; -0.267 [-0.296, -0.240] | 0.055 [0.042, 0.068]; -0.040 [-0.059, -0.021] |
| Haiku, whole proof | Haiku, proof view (one label per request) | 7.40 [7.05, 7.76]; -1.07 [-1.48, -0.68] | 0.54 [0.42, 0.67]; -0.08 [-0.32, 0.22] | 0.379 [0.349, 0.409]; -0.259 [-0.288, -0.229] | 0.050 [0.038, 0.063]; -0.042 [-0.060, -0.024] |
| Haiku, whole proof | Haiku, goal + neighbours | 7.41 [7.06, 7.77]; -0.05 [-0.38, 0.27] | 0.57 [0.44, 0.70]; -0.19 [-0.36, -0.02] | 0.380 [0.350, 0.409]; -0.233 [-0.261, -0.207] | 0.052 [0.039, 0.066]; -0.039 [-0.056, -0.023] |
| Haiku, whole proof | Haiku, goal + lemmas | 7.41 [7.06, 7.77]; -1.08 [-1.51, -0.66] | 0.57 [0.44, 0.70]; 0.03 [-0.21, 0.25] | 0.380 [0.350, 0.409]; -0.270 [-0.301, -0.243] | 0.052 [0.039, 0.066]; -0.038 [-0.058, -0.020] |
| Haiku, whole proof | Haiku, whole proof, no bookkeeping line | 7.41 [7.06, 7.77]; 0.29 [0.06, 0.53] | 0.57 [0.44, 0.70]; -0.02 [-0.19, 0.15] | 0.380 [0.350, 0.409]; -0.023 [-0.046, -0.000] | 0.052 [0.039, 0.066]; 0.001 [-0.015, 0.015] |
| consensus (whole proof) | Haiku, goal + statement | 5.68 [5.34, 6.06]; -0.45 [-0.82, -0.05] | 0.93 [0.76, 1.05]; -0.13 [-0.38, 0.09] | 0.260 [0.232, 0.288]; -0.185 [-0.211, -0.157] | 0.093 [0.071, 0.115]; -0.054 [-0.079, -0.029] |
| consensus (whole proof) | Haiku, goal only | 5.68 [5.34, 6.06]; -0.06 [-0.50, 0.35] | 0.93 [0.76, 1.05]; -0.19 [-0.42, 0.05] | 0.260 [0.232, 0.288]; -0.185 [-0.211, -0.159] | 0.093 [0.071, 0.115]; -0.062 [-0.089, -0.036] |
| consensus (whole proof) | Haiku, proof view (one label per request) | 5.57 [5.21, 5.93]; 0.22 [-0.17, 0.62] | 0.91 [0.74, 1.04]; -0.18 [-0.47, 0.12] | 0.266 [0.237, 0.294]; -0.179 [-0.206, -0.152] | 0.094 [0.072, 0.116]; -0.069 [-0.096, -0.044] |
| consensus (whole proof) | Haiku, goal + neighbours | 5.60 [5.24, 5.99]; 1.08 [0.74, 1.43] | 0.93 [0.77, 1.05]; -0.33 [-0.55, -0.11] | 0.267 [0.240, 0.295]; -0.140 [-0.163, -0.118] | 0.091 [0.073, 0.110]; -0.067 [-0.089, -0.046] |
| consensus (whole proof) | Haiku, goal + lemmas | 5.60 [5.24, 5.99]; 0.15 [-0.31, 0.55] | 0.93 [0.77, 1.05]; -0.11 [-0.39, 0.14] | 0.267 [0.240, 0.295]; -0.181 [-0.208, -0.155] | 0.091 [0.073, 0.110]; -0.067 [-0.090, -0.044] |
| consensus (whole proof) | Haiku, whole proof, no bookkeeping line | 5.60 [5.24, 5.99]; 1.14 [0.87, 1.44] | 0.93 [0.77, 1.05]; -0.17 [-0.34, 0.01] | 0.267 [0.240, 0.295]; -0.001 [-0.018, 0.016] | 0.091 [0.073, 0.110]; -0.037 [-0.055, -0.018] |
| Haiku, goal + statement | Haiku, goal + statement (repeat) | 5.89 [5.56, 6.21]; 0.05 [-0.09, 0.20] | 0.59 [0.42, 0.78]; -0.09 [-0.26, 0.08] | 0.106 [0.088, 0.124]; 0.010 [-0.001, 0.022] | 0.028 [0.015, 0.040]; -0.004 [-0.017, 0.009] |
| Haiku, goal only | Haiku, goal only (repeat) | 6.12 [5.77, 6.48]; 0.03 [-0.11, 0.16] | 0.69 [0.52, 0.86]; 0.02 [-0.16, 0.22] | 0.114 [0.095, 0.133]; 0.005 [-0.007, 0.017] | 0.015 [0.002, 0.028]; -0.000 [-0.014, 0.013] |
| Haiku, whole proof | Sonnet, whole proof | 7.84 [7.48, 8.20]; -0.45 [-0.78, -0.14] | 0.54 [0.41, 0.67]; 0.05 [-0.11, 0.21] | 0.411 [0.382, 0.441]; -0.031 [-0.058, -0.006] | 0.050 [0.037, 0.063]; 0.009 [-0.007, 0.026] |
| Haiku, whole proof, no bookkeeping line | Haiku, proof view (one label per request) | 7.70 [7.37, 8.04]; -1.38 [-1.82, -0.98] | 0.53 [0.41, 0.66]; -0.07 [-0.31, 0.23] | 0.358 [0.329, 0.387]; -0.237 [-0.267, -0.209] | 0.050 [0.038, 0.064]; -0.042 [-0.060, -0.025] |

Endpoint shares (% of switch endpoints; reference -> other, paired difference in points):

| reference | other | 26 | 28 | 54 | 11 |
|---|---|---|---|---|---|
| Haiku, whole proof | Haiku, goal + statement | 14.6 -> 14.3 (-0.3 [-2.0, 1.3]) | 17.3 -> 15.1 (-2.2 [-3.8, -0.6]) | 10.9 -> 7.1 (-3.9 [-5.1, -2.5]) | 12.1 -> 13.4 (1.3 [-0.2, 2.8]) |
| Haiku, whole proof | Haiku, goal only | 14.6 -> 11.5 (-3.1 [-4.7, -1.5]) | 17.3 -> 13.3 (-4.0 [-5.7, -2.3]) | 10.9 -> 7.1 (-3.8 [-5.2, -2.4]) | 12.1 -> 14.7 (2.6 [1.1, 4.2]) |
| Haiku, whole proof | Haiku, proof view (one label per request) | 14.6 -> 13.1 (-1.5 [-3.1, 0.2]) | 16.9 -> 14.7 (-2.2 [-4.0, -0.4]) | 10.9 -> 7.4 (-3.4 [-4.9, -2.0]) | 12.4 -> 16.1 (3.7 [1.9, 5.7]) |
| Haiku, whole proof | Haiku, goal + neighbours | 14.6 -> 13.3 (-1.3 [-2.5, -0.1]) | 17.3 -> 15.8 (-1.5 [-2.7, -0.5]) | 10.9 -> 9.2 (-1.7 [-2.8, -0.7]) | 12.1 -> 13.0 (0.9 [-0.1, 2.0]) |
| Haiku, whole proof | Haiku, goal + lemmas | 14.6 -> 12.2 (-2.4 [-3.9, -0.7]) | 17.3 -> 13.3 (-4.0 [-5.6, -2.4]) | 10.9 -> 7.4 (-3.6 [-5.0, -2.1]) | 12.1 -> 14.6 (2.5 [1.0, 4.0]) |
| Haiku, whole proof | Haiku, whole proof, no bookkeeping line | 14.6 -> 15.1 (0.5 [-0.4, 1.4]) | 17.3 -> 16.8 (-0.5 [-1.3, 0.3]) | 10.9 -> 9.7 (-1.2 [-2.0, -0.4]) | 12.1 -> 12.1 (-0.0 [-0.9, 0.9]) |
| consensus (whole proof) | Haiku, goal + statement | 19.4 -> 15.7 (-3.7 [-5.8, -1.6]) | 24.2 -> 17.1 (-7.1 [-9.0, -5.2]) | 14.5 -> 8.7 (-5.8 [-7.6, -4.0]) | 10.5 -> 12.7 (2.1 [0.3, 3.9]) |
| consensus (whole proof) | Haiku, goal only | 19.4 -> 13.3 (-6.1 [-8.2, -4.1]) | 24.2 -> 15.3 (-8.9 [-10.9, -6.8]) | 14.5 -> 8.6 (-5.9 [-7.9, -4.1]) | 10.5 -> 14.5 (4.0 [2.0, 6.0]) |
| consensus (whole proof) | Haiku, proof view (one label per request) | 19.6 -> 15.9 (-3.6 [-5.7, -1.5]) | 23.7 -> 17.5 (-6.3 [-8.6, -4.0]) | 14.4 -> 9.4 (-5.0 [-7.0, -2.8]) | 11.0 -> 16.6 (5.6 [3.4, 7.9]) |
| consensus (whole proof) | Haiku, goal + neighbours | 19.4 -> 15.3 (-4.1 [-5.6, -2.6]) | 24.3 -> 17.5 (-6.8 [-8.2, -5.4]) | 14.5 -> 10.7 (-3.8 [-5.1, -2.5]) | 10.6 -> 13.0 (2.4 [1.2, 3.6]) |
| consensus (whole proof) | Haiku, goal + lemmas | 19.4 -> 13.6 (-5.8 [-7.8, -3.7]) | 24.3 -> 15.0 (-9.3 [-11.2, -7.2]) | 14.5 -> 8.5 (-6.0 [-7.8, -4.0]) | 10.6 -> 14.5 (3.9 [1.9, 5.8]) |
| consensus (whole proof) | Haiku, whole proof, no bookkeeping line | 19.4 -> 17.2 (-2.3 [-3.7, -1.0]) | 24.3 -> 19.8 (-4.4 [-5.8, -3.1]) | 14.5 -> 10.4 (-4.0 [-5.1, -2.9]) | 10.6 -> 12.1 (1.5 [0.3, 2.8]) |
| Haiku, goal + statement | Haiku, goal + statement (repeat) | 14.3 -> 14.0 (-0.3 [-0.9, 0.2]) | 15.1 -> 15.2 (0.1 [-0.4, 0.7]) | 7.1 -> 7.2 (0.2 [-0.2, 0.6]) | 13.4 -> 13.3 (-0.1 [-0.8, 0.4]) |
| Haiku, goal only | Haiku, goal only (repeat) | 11.5 -> 12.0 (0.5 [-0.1, 1.0]) | 13.3 -> 13.7 (0.4 [-0.1, 1.0]) | 7.1 -> 7.1 (-0.1 [-0.5, 0.4]) | 14.7 -> 14.1 (-0.6 [-1.2, 0.0]) |
| Haiku, whole proof | Sonnet, whole proof | 14.4 -> 16.2 (1.7 [0.7, 2.8]) | 16.8 -> 18.5 (1.6 [0.7, 2.6]) | 11.0 -> 11.2 (0.2 [-0.7, 1.1]) | 11.4 -> 10.8 (-0.6 [-1.6, 0.4]) |
| Haiku, whole proof, no bookkeeping line | Haiku, proof view (one label per request) | 15.3 -> 13.1 (-2.2 [-3.8, -0.5]) | 16.4 -> 14.7 (-1.7 [-3.5, 0.0]) | 9.8 -> 7.4 (-2.4 [-3.6, -1.0]) | 12.1 -> 16.1 (4.0 [2.2, 6.0]) |

Mixing excess (observed minus shuffled total-variation distance; reference; other):

| reference | other | lag 1 | lag 3 | lag 5 | lag 10 |
|---|---|---|---|---|---|
| Haiku, whole proof | Haiku, goal + statement | 0.077 [0.069, 0.084]; 0.016 [0.012, 0.020] | 0.014 [0.009, 0.019]; 0.004 [0.002, 0.007] | -0.001 [-0.006, 0.004]; 0.001 [-0.002, 0.004] | -0.010 [-0.018, -0.004]; -0.002 [-0.007, 0.002] |
| Haiku, whole proof | Haiku, goal only | 0.077 [0.069, 0.084]; 0.019 [0.015, 0.023] | 0.014 [0.009, 0.019]; 0.003 [0.000, 0.006] | -0.001 [-0.006, 0.004]; 0.001 [-0.002, 0.003] | -0.010 [-0.018, -0.004]; -0.006 [-0.010, -0.002] |
| Haiku, whole proof | Haiku, proof view (one label per request) | 0.076 [0.068, 0.083]; 0.020 [0.016, 0.023] | 0.014 [0.008, 0.019]; 0.002 [-0.000, 0.005] | -0.002 [-0.006, 0.003]; -0.002 [-0.005, 0.000] | -0.006 [-0.013, 0.001]; -0.001 [-0.005, 0.004] |
| Haiku, whole proof | Haiku, goal + neighbours | 0.076 [0.069, 0.083]; 0.027 [0.022, 0.031] | 0.017 [0.011, 0.022]; 0.004 [-0.000, 0.007] | -0.000 [-0.005, 0.005]; 0.001 [-0.002, 0.005] | -0.008 [-0.016, -0.001]; -0.007 [-0.012, -0.002] |
| Haiku, whole proof | Haiku, goal + lemmas | 0.076 [0.069, 0.083]; 0.017 [0.014, 0.021] | 0.017 [0.011, 0.022]; 0.006 [0.003, 0.009] | -0.000 [-0.005, 0.005]; 0.002 [-0.001, 0.005] | -0.008 [-0.016, -0.001]; -0.003 [-0.007, 0.001] |
| Haiku, whole proof | Haiku, whole proof, no bookkeeping line | 0.076 [0.069, 0.083]; 0.072 [0.064, 0.080] | 0.017 [0.011, 0.022]; 0.009 [0.003, 0.015] | -0.000 [-0.005, 0.005]; 0.003 [-0.002, 0.008] | -0.008 [-0.016, -0.001]; -0.015 [-0.021, -0.008] |
| consensus (whole proof) | Haiku, goal + statement | 0.047 [0.041, 0.054]; 0.012 [0.008, 0.015] | 0.008 [0.004, 0.012]; 0.004 [0.001, 0.006] | -0.003 [-0.007, 0.001]; 0.000 [-0.003, 0.003] | -0.011 [-0.018, -0.004]; -0.009 [-0.014, -0.004] |
| consensus (whole proof) | Haiku, goal only | 0.047 [0.041, 0.054]; 0.012 [0.009, 0.015] | 0.008 [0.004, 0.012]; 0.002 [-0.001, 0.004] | -0.003 [-0.007, 0.001]; -0.000 [-0.003, 0.002] | -0.011 [-0.018, -0.004]; -0.006 [-0.011, -0.001] |
| consensus (whole proof) | Haiku, proof view (one label per request) | 0.051 [0.044, 0.057]; 0.014 [0.011, 0.018] | 0.009 [0.004, 0.013]; 0.000 [-0.002, 0.003] | -0.001 [-0.006, 0.003]; -0.002 [-0.005, 0.001] | -0.013 [-0.020, -0.005]; -0.003 [-0.007, 0.001] |
| consensus (whole proof) | Haiku, goal + neighbours | 0.050 [0.044, 0.056]; 0.023 [0.018, 0.027] | 0.009 [0.004, 0.013]; -0.000 [-0.003, 0.003] | -0.001 [-0.006, 0.003]; -0.008 [-0.013, -0.004] | -0.011 [-0.018, -0.004]; -0.007 [-0.013, -0.001] |
| consensus (whole proof) | Haiku, goal + lemmas | 0.050 [0.044, 0.056]; 0.014 [0.011, 0.018] | 0.009 [0.004, 0.013]; 0.003 [0.000, 0.005] | -0.001 [-0.006, 0.003]; -0.002 [-0.005, 0.001] | -0.011 [-0.018, -0.004]; -0.006 [-0.011, -0.001] |
| consensus (whole proof) | Haiku, whole proof, no bookkeeping line | 0.050 [0.044, 0.056]; 0.053 [0.047, 0.059] | 0.009 [0.004, 0.013]; 0.009 [0.004, 0.014] | -0.001 [-0.006, 0.003]; -0.002 [-0.007, 0.003] | -0.011 [-0.018, -0.004]; -0.012 [-0.020, -0.004] |
| Haiku, goal + statement | Haiku, goal + statement (repeat) | 0.016 [0.012, 0.020]; 0.017 [0.013, 0.021] | 0.004 [0.002, 0.007]; 0.002 [-0.001, 0.005] | 0.001 [-0.002, 0.004]; -0.001 [-0.004, 0.003] | -0.002 [-0.007, 0.002]; -0.005 [-0.009, -0.000] |
| Haiku, goal only | Haiku, goal only (repeat) | 0.019 [0.015, 0.023]; 0.020 [0.016, 0.024] | 0.003 [0.000, 0.006]; 0.004 [0.001, 0.007] | 0.001 [-0.002, 0.003]; 0.000 [-0.003, 0.003] | -0.006 [-0.010, -0.002]; -0.003 [-0.007, 0.002] |
| Haiku, whole proof | Sonnet, whole proof | 0.079 [0.073, 0.087]; 0.073 [0.068, 0.079] | 0.015 [0.010, 0.021]; 0.015 [0.010, 0.020] | -0.000 [-0.005, 0.005]; 0.001 [-0.003, 0.006] | -0.010 [-0.017, -0.004]; -0.009 [-0.015, -0.002] |
| Haiku, whole proof, no bookkeeping line | Haiku, proof view (one label per request) | 0.072 [0.063, 0.080]; 0.020 [0.016, 0.023] | 0.007 [0.001, 0.013]; 0.002 [-0.000, 0.005] | -0.001 [-0.006, 0.004]; -0.002 [-0.005, 0.000] | -0.012 [-0.019, -0.005]; -0.001 [-0.005, 0.004] |

### All four labellings on one common step set (1,787 proofs, 27,209 steps)

Steps labelled under whole proof, goal + statement, goal only and proof view; differences are against the whole-proof labels, paired.

| labelling | switches | effective destinations | asymmetry explained | order information (bits) | irreversibility excess | mixing excess lag 1 | lag 3 | lag 10 |
|---|---|---|---|---|---|---|---|---|
| Haiku, whole proof | 5,162 | 7.40 [7.05, 7.76] | 0.54 [0.42, 0.67] | 0.379 [0.349, 0.409] | 0.050 [0.038, 0.063] | 0.076 [0.068, 0.083] | 0.014 [0.008, 0.019] | -0.006 [-0.013, 0.001] |
| Haiku, goal + statement | 3,939 | 5.84 [5.49, 6.19] | 0.61 [0.43, 0.80] | 0.110 [0.092, 0.128] | 0.024 [0.011, 0.038] | 0.017 [0.013, 0.022] | 0.005 [0.002, 0.008] | -0.002 [-0.007, 0.003] |
| Haiku, goal only | 3,699 | 6.14 [5.76, 6.50] | 0.71 [0.51, 0.90] | 0.121 [0.103, 0.141] | 0.017 [0.005, 0.031] | 0.020 [0.017, 0.024] | 0.003 [0.000, 0.007] | -0.005 [-0.010, -0.001] |
| Haiku, proof view (one label per request) | 3,492 | 6.32 [5.90, 6.71] | 0.46 [0.26, 0.73] | 0.121 [0.104, 0.139] | 0.008 [-0.005, 0.021] | 0.020 [0.016, 0.023] | 0.002 [-0.000, 0.005] | -0.001 [-0.005, 0.004] |

## 2. Order against the goal-only classifier

The classifier's accuracy against the consensus on consensus steps is 0.743. Each row: a judge's labels and the classifier's labels of the same steps; the classifier labels each goal alone, so its order information and irreversibility excess are what consecutive goals that look alike give. *Judge minus classifier* is the order the judge's labels carry beyond that. The classifier is deterministic (the same goal text always gets the same label) and was trained on whole-proof consensus labels, so near-copies of a goal always share a label; a language-model judge reading one goal gives the same goal different labels now and then, so the classifier's order information can exceed a one-goal judge's. It is the stricter of the two controls for order that comes from goals looking alike.

| judge labels | proofs | steps | order information: judge | classifier | judge minus classifier | irreversibility excess: judge | classifier | judge minus classifier |
|---|---|---|---|---|---|---|---|---|
| consensus (whole proof) | 7,578 | 88,286 | 0.321 [0.304, 0.338] | 0.257 [0.243, 0.272] | 0.064 [0.045, 0.084] | 0.092 [0.082, 0.102] | 0.065 [0.053, 0.079] | 0.027 [0.010, 0.042] |
| Haiku, whole proof | 2,072 | 32,462 | 0.411 [0.382, 0.441] | 0.290 [0.263, 0.317] | 0.121 [0.086, 0.155] | 0.050 [0.037, 0.063] | 0.067 [0.046, 0.090] | -0.018 [-0.043, 0.007] |
| Haiku, goal + statement | 2,065 | 30,030 | 0.106 [0.088, 0.124] | 0.290 [0.264, 0.319] | -0.184 [-0.215, -0.155] | 0.028 [0.015, 0.040] | 0.071 [0.049, 0.092] | -0.043 [-0.069, -0.019] |
| Haiku, goal only | 2,065 | 30,030 | 0.114 [0.095, 0.133] | 0.290 [0.264, 0.319] | -0.176 [-0.205, -0.149] | 0.015 [0.002, 0.028] | 0.071 [0.049, 0.092] | -0.056 [-0.082, -0.030] |
| Haiku, proof view (one label per request) | 1,787 | 27,209 | 0.121 [0.104, 0.139] | 0.285 [0.256, 0.315] | -0.164 [-0.198, -0.133] | 0.008 [-0.005, 0.021] | 0.074 [0.053, 0.095] | -0.066 [-0.093, -0.041] |

With goal-only labels (Haiku, goal only) as the reference instead, the whole-proof minus goal-only differences are the rows of section 1 with Haiku whole proof as reference and goal only as other (sign reversed).

## 3. Transfer at matched size

Mathlib: 7,779 consensus proofs, 8,987 switches. LOPO training switches per scored project: pnt 5,146, carleson 4,810, sphere_packing 6,570, pfr 5,720, navier_stokes 6,443, euler 6,756. Mathlib subsampled by proof (random order, the shortest prefix that reaches the LOPO count; 50 draws for the estimate, one per bootstrap resample for the interval). Log loss in bits per switch on the switch-destination task (add-one smoothing over the 63 codes); negative = Mathlib better.

| projects | switches scored | Mathlib (all) | Mathlib (subsampled) | LOPO | all minus LOPO | subsampled minus LOPO | range over draws | subsampled minus all |
|---|---|---|---|---|---|---|---|---|
| human | 6,110 | 3.91 [3.79, 4.05] | 3.96 [3.82, 4.11] | 4.31 [4.16, 4.45] | -0.40 [-0.54, -0.24] | -0.35 [-0.50, -0.16] | -0.40 to -0.26 | 0.05 [-0.01, 0.14] |
| AI | 979 | 5.16 [4.85, 5.47] | 5.12 [4.82, 5.42] | 3.74 [3.50, 4.05] | 1.42 [1.04, 1.81] | 1.38 [1.02, 1.78] | 1.34 to 1.43 | -0.04 [-0.08, 0.03] |

## 4. Label-error sensitivity: random switch removal (consensus, 7,578 proofs)

A sensitivity analysis, not a correction. The blind expert gave different areas at the two ends of 7 of 50 judge switches (results/reframe/blind_check/summary.json, `confirm_A1`), an implied non-switch rate of 0.86. Each switch is removed independently with probability 0.5, 0.7 or 0.86 and counted as a stay of its source area; 200 draws per rate. **Random removal assumes that label errors are unrelated to area**: it thins the counts without changing their expected proportions, so it measures how much the quantities rest on the number of switches, not what area-dependent errors would do. Potentials are refitted on the full data's 83 pairs (22 areas); *refit* re-selects pairs with 20 or more remaining switches. Ranges are the 2.5% and 97.5% quantiles over draws.

Full data: 8,942 switches; asymmetry explained 0.74; effective destinations 8.28; endpoint shares 26 16.6%, 28 14.0%, 54 12.5%, 11 8.0%.

| removal rate | switches kept | potential Pearson | potential Spearman | refit: pairs, Spearman | largest potential shift | asymmetry explained | effective destinations | endpoint 26 (%) | endpoint 28 (%) | endpoint 54 (%) | endpoint 11 (%) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.5 | 4,471 | 0.85 [0.47, 0.95] | 0.87 [0.61, 0.96] | 54, 0.87 [0.66, 0.95] | 0.50 [0.20, 1.16] | 0.55 [0.44, 0.66] | 8.09 [7.89, 8.27] | 16.7 [16.2, 17.1] | 14.0 [13.5, 14.4] | 12.5 [12.1, 12.9] | 8.0 [7.6, 8.3] |
| 0.7 | 2,683 | 0.73 [0.20, 0.90] | 0.73 [0.42, 0.90] | 33, 0.63 [0.23, 0.90] | 0.77 [0.34, 2.15] | 0.45 [0.31, 0.60] | 7.85 [7.61, 8.12] | 16.6 [15.9, 17.4] | 13.9 [13.3, 14.7] | 12.5 [11.8, 13.1] | 8.0 [7.4, 8.5] |
| 0.86 | 1,252 | 0.52 [-0.11, 0.86] | 0.52 [0.13, 0.84] | 14, 0.48 [-0.01, 0.85] | 1.17 [0.56, 2.47] | 0.37 [0.24, 0.52] | 7.32 [6.92, 7.72] | 16.7 [15.3, 17.8] | 13.9 [12.6, 15.2] | 12.4 [11.4, 13.5] | 8.0 [7.2, 8.9] |

## Not computed

- matched-similarity (rho_wp-style) control for order information and irreversibility: rho_wp compares switch indicators of adjacent and far pairs within goal-similarity cells (confound.matched_ratio); it has no area-to-area count matrix, so it does not give these two quantities. The goal-only classifier control (section 2) is used instead.

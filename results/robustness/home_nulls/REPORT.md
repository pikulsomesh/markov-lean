# Home area or heterogeneity? The home-and-excursion model against heterogeneity-aware chains

Inputs: {'labels': 'data/repro/pilot_judge_labels.parquet', 'steps': 'data/repro/pilot_steps.parquet'}. 7781 Mathlib proofs with two or more consensus-labelled steps (steps where both Claude judges give the same two-digit Mathematics Subject Classification (MSC) code), 83269 moves between consecutive labelled steps, 9069 of them switches, 39 areas; 64.1% of proofs never switch. No API call. Command: `python -m markov_lean.home_nulls --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet --out results/robustness/home_nulls --paper-figure paper/figures/fig_home_nulls.pdf` (2549 s).

## Question

Mathlib proofs stay in an area far longer than a first-order area chain predicts. The home-and-excursion model (M2, `home_model.py`) explains this with a hidden home area that each proof returns to. A simpler explanation is heterogeneity alone: each proof has a dominant area, and pooling proofs with different dominant areas makes the same-area curve decay slowly with no memory of where the proof has been. The models below know about heterogeneity but have no home state.

## Models

* **M0, M1, M2**: the first-order chain, the second-order chain and the home-and-excursion model, unchanged from `home_model.py`.
* **Folder chain**: a first-order chain per Mathlib folder, each row backed off to the pooled chain with `lam` pseudo-moves.
* **Mixture of chains**: K first-order chains, each with its own first-area distribution and transition matrix, mixed per proof; fitted by expectation-maximisation (EM, three restarts). The prediction weights the chains by their posterior given the proof so far.
* **Dominant-area model**: each proof draws every labelled step from its own fixed area distribution, with no ordering (an exchangeable Polya urn). The next area is predicted from the proof's past area counts plus `beta` pseudo-steps from the folder's area mix (shrunk to the pooled mix).
* **Cache chain**: `(1 - w)` times the pooled first-order chain plus `w` times the proof's own past-area frequencies (smoothed as in the dominant-area model).
* **Within-proof shuffle** (simulation only): each proof's own areas in random order.

Hyperparameters (`lam`, K, `beta`, `w`) are chosen on each training fold by an inner three-fold split grouped by Mathlib file, never on the held-out fold. Chosen values:

| fold   | model                             |   lam |   K |   beta |   w | pooled   |
|:-------|:----------------------------------|------:|----:|-------:|----:|:---------|
| 0      | Folder chain                      |    30 |     |        |     |          |
| 0      | Mixture of chains                 |       |  64 |    3   |     |          |
| 0      | Dominant-area model               |       |     |    0.3 |     |          |
| 0      | Cache chain                       |       |     |    0.1 | 0.7 |          |
| 0      | Dominant-area model, pooled prior |       |     |    0.3 |     | True     |
| 1      | Folder chain                      |   100 |     |        |     |          |
| 1      | Mixture of chains                 |       |  64 |    3   |     |          |
| 1      | Dominant-area model               |       |     |    0.3 |     |          |
| 1      | Cache chain                       |       |     |    0.3 | 0.7 |          |
| 1      | Dominant-area model, pooled prior |       |     |    0.3 |     | True     |
| 2      | Folder chain                      |    30 |     |        |     |          |
| 2      | Mixture of chains                 |       |  64 |    3   |     |          |
| 2      | Dominant-area model               |       |     |    0.3 |     |          |
| 2      | Cache chain                       |       |     |    0.1 | 0.7 |          |
| 2      | Dominant-area model, pooled prior |       |     |    0.3 |     | True     |
| 3      | Folder chain                      |    30 |     |        |     |          |
| 3      | Mixture of chains                 |       |  64 |    3   |     |          |
| 3      | Dominant-area model               |       |     |    0.3 |     |          |
| 3      | Cache chain                       |       |     |    0.1 | 0.7 |          |
| 3      | Dominant-area model, pooled prior |       |     |    0.3 |     | True     |
| 4      | Folder chain                      |    30 |     |        |     |          |
| 4      | Mixture of chains                 |       |  64 |    3   |     |          |
| 4      | Dominant-area model               |       |     |    0.3 |     |          |
| 4      | Cache chain                       |       |     |    0.1 | 0.7 |          |
| 4      | Dominant-area model, pooled prior |       |     |    0.3 |     | True     |
| all    | Folder chain                      |   100 |     |        |     |          |
| all    | Mixture of chains                 |       |  64 |    3   |     |          |
| all    | Dominant-area model               |       |     |    0.3 |     |          |
| all    | Cache chain                       |       |     |    0.3 | 0.7 |          |
| all    | Dominant-area model, pooled prior |       |     |    0.3 |     | True     |

Note: for the mixture of chains, `K` = 64 was chosen in every fold, the largest value tried; its held-out score may improve further beyond the grid.
Note: for the mixture of chains, `beta` = 3 was chosen in every fold, the largest value tried; its held-out score may improve further beyond the grid.

## 1. Held-out prediction of the next area (5 folds grouped by Mathlib file)

Per move, averaged over held-out moves; 95% intervals from 1000 bootstrap resamples of proofs. Log loss is minus the mean log probability of the area that came next, in nats (lower is better). Destination accuracy is for switches only, ranking the true destination among the other areas. The switch AUROC (area under the receiver operating characteristic curve) is the chance that a random switching move gets a higher switch probability than a random staying move (0.5 is chance).

| model | log loss | next area top-1 | next area top-3 | destination top-1 | destination top-3 | switch AUROC |
|---|---|---|---|---|---|---|
| M0 first-order chain | 0.575 [0.557, 0.594] | 0.891 [0.887, 0.896] | 0.946 [0.944, 0.949] | 0.298 [0.285, 0.312] | 0.598 [0.582, 0.612] | 0.666 [0.656, 0.675] |
| M1 second-order chain | 0.527 [0.510, 0.546] | 0.891 [0.887, 0.895] | 0.957 [0.955, 0.959] | 0.451 [0.437, 0.464] | 0.677 [0.664, 0.690] | 0.741 [0.733, 0.749] |
| M2 home and excursion | 0.459 [0.444, 0.474] | 0.891 [0.887, 0.895] | 0.969 [0.967, 0.971] | 0.552 [0.539, 0.565] | 0.793 [0.782, 0.804] | 0.778 [0.772, 0.784] |
| Folder chain | 0.513 [0.496, 0.532] | 0.891 [0.887, 0.896] | 0.958 [0.956, 0.960] | 0.437 [0.422, 0.451] | 0.707 [0.692, 0.721] | 0.763 [0.756, 0.771] |
| Mixture of chains | 0.454 [0.439, 0.471] | 0.890 [0.886, 0.894] | 0.969 [0.967, 0.971] | 0.572 [0.558, 0.586] | 0.783 [0.772, 0.794] | 0.814 [0.808, 0.820] |
| Dominant-area model | 0.457 [0.442, 0.472] | 0.866 [0.860, 0.871] | 0.974 [0.972, 0.975] | 0.623 [0.610, 0.635] | 0.827 [0.818, 0.835] | 0.819 [0.813, 0.824] |
| Cache chain | 0.416 [0.402, 0.429] | 0.882 [0.878, 0.887] | 0.976 [0.975, 0.977] | 0.632 [0.619, 0.644] | 0.835 [0.827, 0.843] | 0.823 [0.818, 0.828] |
| Dominant-area model, pooled prior | 0.487 [0.472, 0.502] | 0.866 [0.860, 0.871] | 0.961 [0.959, 0.962] | 0.542 [0.531, 0.553] | 0.707 [0.697, 0.717] | 0.806 [0.800, 0.812] |

Paired differences of each model from M2 on the same bootstrap resamples (positive log loss difference and negative AUROC or accuracy difference mean the model is worse than M2):

| model minus M2 | log loss | switch AUROC | destination top-1 |
|---|---|---|---|
| M0 first-order chain | +0.1162 [+0.1108, +0.1219] | -0.112 [-0.122, -0.103] | -0.254 [-0.267, -0.241] |
| M1 second-order chain | +0.0683 [+0.0632, +0.0735] | -0.037 [-0.044, -0.031] | -0.102 [-0.112, -0.090] |
| Folder chain | +0.0539 [+0.0485, +0.0595] | -0.015 [-0.021, -0.008] | -0.115 [-0.128, -0.103] |
| Mixture of chains | -0.0050 [-0.0088, -0.0008] | +0.036 [+0.032, +0.040] | +0.019 [+0.010, +0.029] |
| Dominant-area model | -0.0026 [-0.0075, +0.0023] | +0.041 [+0.038, +0.043] | +0.070 [+0.060, +0.082] |
| Cache chain | -0.0436 [-0.0471, -0.0398] | +0.045 [+0.042, +0.048] | +0.079 [+0.070, +0.090] |
| Dominant-area model, pooled prior | +0.0275 [+0.0231, +0.0324] | +0.028 [+0.025, +0.030] | -0.010 [-0.022, +0.002] |

## 2. Simulated against observed

Each model is fitted on all proofs and run forward 20 times with the observed proof lengths, first areas and folders; the shuffle permutes each proof's own areas the same number of times. Observed values carry 95% bootstrap intervals over proofs; simulated values are the mean of the runs with the 2.5 to 97.5 percentile range of the runs in brackets. A detour is a switch away from an area to which the proof later returns; an immediate return is a detour that comes back at the next labelled step. Figure: `home_nulls.png` (A: held-out log loss; B: same area k steps later; C: detour share, immediate-return share and share of proofs that never switch).

| statistic | Observed | Within-proof shuffle | M0 first-order chain | M2 home and excursion | Folder chain | Mixture of chains | Dominant-area model | Cache chain | M1 second-order chain | Dominant-area model, pooled prior |
|---|---|---|---|---|---|---|---|---|---|---|
| same area lag 1 | 0.891 [0.887, 0.895] | 0.834 [0.833, 0.835] | 0.884 [0.883, 0.886] | 0.889 [0.886, 0.892] | 0.893 [0.890, 0.895] | 0.893 [0.890, 0.896] | 0.882 [0.879, 0.885] | 0.853 [0.850, 0.856] | 0.895 [0.893, 0.897] | 0.785 [0.780, 0.789] |
| same area lag 2 | 0.855 [0.849, 0.860] | 0.833 [0.832, 0.835] | 0.791 [0.789, 0.792] | 0.842 [0.837, 0.846] | 0.813 [0.809, 0.816] | 0.845 [0.840, 0.850] | 0.882 [0.879, 0.887] | 0.819 [0.813, 0.823] | 0.853 [0.851, 0.856] | 0.785 [0.780, 0.790] |
| same area lag 3 | 0.842 [0.836, 0.848] | 0.833 [0.831, 0.834] | 0.714 [0.711, 0.716] | 0.822 [0.816, 0.827] | 0.753 [0.748, 0.756] | 0.819 [0.814, 0.826] | 0.883 [0.880, 0.887] | 0.808 [0.804, 0.812] | 0.803 [0.799, 0.806] | 0.785 [0.780, 0.790] |
| same area lag 4 | 0.832 [0.825, 0.839] | 0.832 [0.830, 0.833] | 0.649 [0.645, 0.652] | 0.809 [0.804, 0.815] | 0.705 [0.699, 0.709] | 0.803 [0.797, 0.810] | 0.884 [0.880, 0.889] | 0.804 [0.800, 0.808] | 0.760 [0.756, 0.764] | 0.785 [0.778, 0.789] |
| same area lag 5 | 0.825 [0.817, 0.833] | 0.831 [0.829, 0.832] | 0.593 [0.589, 0.598] | 0.803 [0.797, 0.808] | 0.667 [0.661, 0.672] | 0.792 [0.785, 0.799] | 0.884 [0.881, 0.889] | 0.800 [0.795, 0.805] | 0.721 [0.716, 0.726] | 0.785 [0.779, 0.790] |
| same area lag 6 | 0.819 [0.810, 0.827] | 0.829 [0.827, 0.830] | 0.546 [0.540, 0.551] | 0.799 [0.793, 0.805] | 0.636 [0.629, 0.642] | 0.784 [0.777, 0.792] | 0.885 [0.880, 0.891] | 0.798 [0.793, 0.804] | 0.685 [0.680, 0.691] | 0.785 [0.777, 0.790] |
| same area lag 7 | 0.811 [0.801, 0.821] | 0.826 [0.823, 0.827] | 0.505 [0.498, 0.512] | 0.798 [0.792, 0.803] | 0.609 [0.602, 0.617] | 0.777 [0.769, 0.786] | 0.885 [0.882, 0.891] | 0.795 [0.789, 0.801] | 0.652 [0.645, 0.661] | 0.785 [0.780, 0.790] |
| same area lag 8 | 0.803 [0.793, 0.814] | 0.820 [0.818, 0.822] | 0.467 [0.460, 0.475] | 0.797 [0.790, 0.803] | 0.585 [0.577, 0.595] | 0.770 [0.761, 0.781] | 0.886 [0.881, 0.893] | 0.791 [0.785, 0.797] | 0.621 [0.612, 0.630] | 0.785 [0.777, 0.792] |
| same area lag 9 | 0.797 [0.785, 0.809] | 0.816 [0.814, 0.820] | 0.435 [0.427, 0.443] | 0.796 [0.789, 0.802] | 0.565 [0.555, 0.576] | 0.764 [0.754, 0.776] | 0.886 [0.880, 0.894] | 0.789 [0.783, 0.797] | 0.592 [0.581, 0.602] | 0.785 [0.776, 0.792] |
| same area lag 10 | 0.793 [0.780, 0.806] | 0.813 [0.811, 0.816] | 0.407 [0.397, 0.416] | 0.795 [0.786, 0.803] | 0.549 [0.536, 0.561] | 0.759 [0.748, 0.772] | 0.887 [0.880, 0.895] | 0.787 [0.780, 0.796] | 0.565 [0.553, 0.577] | 0.786 [0.775, 0.796] |
| detour share | 0.596 [0.586, 0.606] | 0.736 [0.734, 0.737] | 0.114 [0.108, 0.120] | 0.420 [0.414, 0.425] | 0.234 [0.226, 0.243] | 0.522 [0.513, 0.532] | 0.716 [0.711, 0.723] | 0.621 [0.614, 0.628] | 0.297 [0.288, 0.306] | 0.710 [0.706, 0.714] |
| immediate return share | 0.258 [0.248, 0.267] | 0.397 [0.392, 0.404] | 0.022 [0.020, 0.024] | 0.205 [0.197, 0.210] | 0.056 [0.049, 0.061] | 0.204 [0.199, 0.211] | 0.423 [0.413, 0.431] | 0.303 [0.296, 0.308] | 0.232 [0.222, 0.239] | 0.402 [0.395, 0.409] |
| detour share leaving first area | 0.644 [0.630, 0.656] | 0.814 [0.809, 0.820] | 0.117 [0.113, 0.125] | 0.677 [0.663, 0.689] | 0.308 [0.298, 0.321] | 0.598 [0.589, 0.611] | 0.811 [0.803, 0.821] | 0.750 [0.742, 0.756] | 0.305 [0.291, 0.314] | 0.810 [0.803, 0.817] |
| detour share leaving other area | 0.544 [0.528, 0.559] | 0.662 [0.657, 0.668] | 0.111 [0.103, 0.120] | 0.141 [0.129, 0.150] | 0.159 [0.146, 0.167] | 0.449 [0.431, 0.461] | 0.612 [0.601, 0.622] | 0.489 [0.477, 0.499] | 0.288 [0.275, 0.299] | 0.611 [0.603, 0.617] |
| switch rate | 0.109 [0.105, 0.113] | 0.166 [0.165, 0.167] | 0.116 [0.114, 0.117] | 0.111 [0.108, 0.114] | 0.107 [0.105, 0.110] | 0.107 [0.104, 0.110] | 0.118 [0.115, 0.121] | 0.147 [0.144, 0.150] | 0.105 [0.103, 0.107] | 0.215 [0.211, 0.220] |
| share of proofs that never switch | 0.641 [0.630, 0.652] | 0.641 [0.641, 0.641] | 0.411 [0.405, 0.417] | 0.531 [0.524, 0.539] | 0.502 [0.495, 0.508] | 0.640 [0.631, 0.652] | 0.690 [0.684, 0.698] | 0.561 [0.555, 0.572] | 0.507 [0.501, 0.513] | 0.490 [0.477, 0.499] |

Gaps between simulated and observed (mean absolute gap of the same-area curve; signed differences otherwise):

| series | same area, lags 2-10 | same area, lags 6-10 | lag 1 | lag 6 | lag 10 | detour share | immediate return | never switch |
|---|---|---|---|---|---|---|---|---|
| Within-proof shuffle | 0.013 | 0.016 | -0.058 | +0.010 | +0.020 | +0.140 | +0.139 | -0.000 |
| M0 first-order chain | 0.252 | 0.332 | -0.007 | -0.273 | -0.386 | -0.482 | -0.236 | -0.231 |
| M2 home and excursion | 0.013 | 0.008 | -0.002 | -0.019 | +0.002 | -0.177 | -0.053 | -0.111 |
| Folder chain | 0.166 | 0.215 | +0.002 | -0.183 | -0.244 | -0.363 | -0.202 | -0.139 |
| Mixture of chains | 0.029 | 0.034 | +0.002 | -0.035 | -0.034 | -0.074 | -0.054 | -0.001 |
| Dominant-area model | 0.065 | 0.081 | -0.009 | +0.067 | +0.094 | +0.119 | +0.165 | +0.049 |
| Cache chain | 0.021 | 0.013 | -0.038 | -0.021 | -0.006 | +0.025 | +0.045 | -0.080 |
| M1 second-order chain | 0.125 | 0.181 | +0.004 | -0.133 | -0.228 | -0.300 | -0.026 | -0.134 |
| Dominant-area model, pooled prior | 0.034 | 0.019 | -0.106 | -0.034 | -0.007 | +0.113 | +0.144 | -0.151 |

## 3. Numbers in words

* Held out by Mathlib file, the best heterogeneity-aware model is the cache chain (log loss 0.416 [0.402, 0.429]); M2 scores 0.459 [0.444, 0.474]. Paired over proofs, the cache chain minus M2 is -0.0436 [-0.0471, -0.0398] nats per move (the heterogeneity model is better).
* Folder chain: log loss 0.513 [0.496, 0.532], minus M2 +0.0539 [+0.0485, +0.0595]; switch AUROC 0.763 (M2 0.778); destination top-1 0.437 (M2 0.552).
* Mixture of chains: log loss 0.454 [0.439, 0.471], minus M2 -0.0050 [-0.0088, -0.0008]; switch AUROC 0.814 (M2 0.778); destination top-1 0.572 (M2 0.552).
* Dominant-area model: log loss 0.457 [0.442, 0.472], minus M2 -0.0026 [-0.0075, +0.0023]; switch AUROC 0.819 (M2 0.778); destination top-1 0.623 (M2 0.552).
* Cache chain: log loss 0.416 [0.402, 0.429], minus M2 -0.0436 [-0.0471, -0.0398]; switch AUROC 0.823 (M2 0.778); destination top-1 0.632 (M2 0.552).
* Same area 6 labelled steps later: observed 0.819; within-proof shuffle 0.829, M0 first-order chain 0.546, M2 home and excursion 0.799, folder chain 0.636, mixture of chains 0.784, dominant-area model 0.885, cache chain 0.798, M1 second-order chain 0.685, dominant-area model, pooled prior 0.785.
* Detour share: observed 0.596; within-proof shuffle 0.736, M0 first-order chain 0.114, M2 home and excursion 0.420, folder chain 0.234, mixture of chains 0.522, dominant-area model 0.716, cache chain 0.621, M1 second-order chain 0.297, dominant-area model, pooled prior 0.710.
* Share of proofs that never switch: observed 0.641; within-proof shuffle 0.641, M0 first-order chain 0.411, M2 home and excursion 0.531, folder chain 0.502, mixture of chains 0.640, dominant-area model 0.690, cache chain 0.561, M1 second-order chain 0.507, dominant-area model, pooled prior 0.490.

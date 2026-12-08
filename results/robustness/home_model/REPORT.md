# Does a proof remember a home area? State models of the area sequence

Inputs: {'consensus': '/tmp/work/consensus.parquet', 'transitions': '/tmp/work/transitions.parquet'}. 7781 Mathlib proofs with two or more consensus-labelled steps (steps where both Claude judges give the same two-digit Mathematics Subject Classification (MSC) code), 83269 moves between consecutive labelled steps, 9069 of them switches, 39 areas. No API call. Command: `python -m markov_lean.home_model --consensus /tmp/work/consensus.parquet --transitions /tmp/work/transitions.parquet --out results/robustness/home_model` (834 s).

## The models

* **M0, first-order chain**: the next area depends only on the current area (one pooled table).
* **M1, second-order chain**: the next area depends on the current and the previous area; rare pairs fall back on M0.
* **M2, home and excursion**: each proof has a hidden *home* area. When the current area is the home the proof is *at home*, otherwise it is on an *excursion*. The chance of leaving home depends on how long the proof has been at home in this run, and the chance of returning, staying or hopping to another area on an excursion depends on how long it has been away (a separate chance for each length from 1 to 10 steps, the last meaning 10 or more: a semi-Markov model with discrete hazards). The excursion area depends on the home. A switch to a non-home area can instead be a *lasting move* that makes the destination the new home. The first home has a prior from the proof's Mathlib folder and its first labelled step. Fitted by expectation-maximisation (EM), summing over every possible history of homes.
* **M3**: M2 with constant chances (no dependence on time spent): a plain hidden Markov model.
* **M2 with a fixed first-area home** (ablation): the home is the first area and never changes.

## 1. Held-out prediction of the next area (5 folds grouped by Mathlib file)

Per move, averaged over held-out moves; 95% intervals from 1000 bootstrap resamples of proofs. Log loss is the average of minus the log probability given to the area that came next (lower is better). Destination accuracy is for switches only: the rank of the true destination among the areas other than the current one. AUROC (area under the receiver operating characteristic curve) for a switch is the chance that a random switching move gets a higher switch probability than a random staying move (0.5 is chance).

| model | log loss | next area top-1 | next area top-3 | destination top-1 | destination top-3 | switch AUROC |
|---|---|---|---|---|---|---|
| M0 first-order chain | 0.575 [0.557, 0.594] | 0.891 [0.887, 0.896] | 0.946 [0.944, 0.949] | 0.298 [0.285, 0.312] | 0.598 [0.582, 0.612] | 0.666 [0.656, 0.675] |
| M1 second-order chain | 0.527 [0.510, 0.546] | 0.891 [0.887, 0.895] | 0.957 [0.955, 0.959] | 0.451 [0.437, 0.464] | 0.677 [0.664, 0.690] | 0.741 [0.733, 0.749] |
| M2 home and excursion | 0.459 [0.444, 0.474] | 0.891 [0.887, 0.895] | 0.969 [0.967, 0.971] | 0.552 [0.539, 0.565] | 0.793 [0.782, 0.804] | 0.778 [0.772, 0.784] |
| M3 home and excursion, constant hazards | 0.470 [0.454, 0.485] | 0.891 [0.887, 0.895] | 0.970 [0.968, 0.971] | 0.554 [0.542, 0.567] | 0.789 [0.779, 0.801] | 0.745 [0.738, 0.752] |
| M2 with fixed first-area home | 0.479 [0.463, 0.494] | 0.891 [0.887, 0.895] | 0.964 [0.962, 0.966] | 0.521 [0.508, 0.536] | 0.747 [0.734, 0.759] | 0.777 [0.771, 0.783] |

Paired differences from M0 on the same bootstrap resamples (negative log loss difference means better than M0):

| model | log loss minus M0 | AUROC minus M0 | destination top-1 minus M0 |
|---|---|---|---|
| M1 second-order chain | -0.0479 [-0.0525, -0.0434] | +0.075 [+0.070, +0.081] | +0.152 [+0.142, +0.164] |
| M2 home and excursion | -0.1162 [-0.1219, -0.1108] | +0.112 [+0.103, +0.122] | +0.254 [+0.241, +0.267] |
| M3 home and excursion, constant hazards | -0.1058 [-0.1114, -0.1005] | +0.079 [+0.070, +0.088] | +0.256 [+0.244, +0.269] |
| M2 with fixed first-area home | -0.0964 [-0.1022, -0.0905] | +0.111 [+0.102, +0.120] | +0.223 [+0.208, +0.237] |

Paired differences of M2 from each other model (negative log loss difference and positive AUROC or accuracy difference mean M2 is better):

| M2 minus | log loss | AUROC | destination top-1 |
|---|---|---|---|
| M0 first-order chain | -0.1162 [-0.1219, -0.1108] | +0.112 [+0.103, +0.122] | +0.254 [+0.241, +0.267] |
| M1 second-order chain | -0.0683 [-0.0735, -0.0632] | +0.037 [+0.031, +0.044] | +0.102 [+0.090, +0.112] |
| M3 home and excursion, constant hazards | -0.0104 [-0.0115, -0.0092] | +0.033 [+0.028, +0.038] | -0.002 [-0.006, +0.002] |
| M2 with fixed first-area home | -0.0198 [-0.0229, -0.0170] | +0.001 [-0.000, +0.003] | +0.031 [+0.023, +0.040] |

Next-area top-1 accuracy is the same for every model because every model's most likely next area is the current one (89% of moves stay); the informative columns are log loss, the destination of a switch, and the switch AUROC.

## 2. Simulated against observed

Each model is fitted on all proofs and run forward 20 times with the observed proof lengths, first areas and folders. Observed values carry 95% bootstrap intervals over proofs; simulated values are the mean of the 20 runs with the 2.5 to 97.5 percentile range of the runs in brackets. Figure: `home_model.png` (A: same area k steps later, the Chapman-Kolmogorov curve; B: chance of leaving the current area after d steps in it; C: chance of returning to the first area after d steps away; D: share of switches that are detours (all, leaving the first area, leaving another area) and immediate returns).

| statistic | observed | M0 first-order chain | M1 second-order chain | M2 home and excursion | M3 home and excursion, constant hazards |
|---|---|---|---|---|---|
| same area at lag 1 | 0.891 [0.887, 0.895] | 0.884 [0.883, 0.886] | 0.895 [0.893, 0.897] | 0.889 [0.886, 0.892] | 0.892 [0.890, 0.894] |
| same area at lag 2 | 0.855 [0.849, 0.860] | 0.791 [0.789, 0.792] | 0.853 [0.851, 0.856] | 0.842 [0.837, 0.846] | 0.837 [0.833, 0.840] |
| same area at lag 3 | 0.842 [0.836, 0.848] | 0.714 [0.711, 0.716] | 0.803 [0.799, 0.806] | 0.822 [0.816, 0.827] | 0.808 [0.803, 0.811] |
| same area at lag 4 | 0.832 [0.825, 0.839] | 0.649 [0.645, 0.652] | 0.760 [0.756, 0.764] | 0.809 [0.804, 0.815] | 0.791 [0.787, 0.795] |
| same area at lag 5 | 0.825 [0.817, 0.833] | 0.593 [0.589, 0.598] | 0.721 [0.716, 0.726] | 0.803 [0.797, 0.808] | 0.780 [0.776, 0.784] |
| same area at lag 6 | 0.819 [0.810, 0.827] | 0.546 [0.540, 0.551] | 0.685 [0.680, 0.691] | 0.799 [0.793, 0.805] | 0.771 [0.768, 0.776] |
| same area at lag 7 | 0.811 [0.801, 0.821] | 0.505 [0.498, 0.512] | 0.652 [0.645, 0.661] | 0.798 [0.792, 0.803] | 0.764 [0.759, 0.770] |
| same area at lag 8 | 0.803 [0.793, 0.814] | 0.467 [0.460, 0.475] | 0.621 [0.612, 0.630] | 0.797 [0.790, 0.803] | 0.756 [0.751, 0.762] |
| detour share | 0.596 [0.586, 0.606] | 0.114 [0.108, 0.120] | 0.297 [0.288, 0.306] | 0.420 [0.414, 0.425] | 0.406 [0.398, 0.411] |
| immediate-return share | 0.258 [0.248, 0.267] | 0.022 [0.020, 0.024] | 0.232 [0.222, 0.239] | 0.205 [0.197, 0.210] | 0.190 [0.185, 0.196] |
| share of switches that leave the first area | 0.523 [0.514, 0.531] | 0.507 [0.502, 0.510] | 0.527 [0.522, 0.532] | 0.519 [0.515, 0.524] | 0.525 [0.521, 0.529] |
| detour share, switches leaving the first area | 0.644 [0.630, 0.656] | 0.117 [0.113, 0.125] | 0.305 [0.291, 0.314] | 0.677 [0.663, 0.689] | 0.655 [0.641, 0.668] |
| detour share, switches leaving another area | 0.544 [0.528, 0.559] | 0.111 [0.103, 0.120] | 0.288 [0.275, 0.299] | 0.141 [0.129, 0.150] | 0.130 [0.120, 0.137] |
| switch rate per move | 0.109 [0.105, 0.113] | 0.116 [0.114, 0.117] | 0.105 [0.103, 0.107] | 0.111 [0.108, 0.114] | 0.108 [0.106, 0.110] |
| leave after 1 steps in area | 0.243 [0.235, 0.251] | 0.142 [0.139, 0.148] | 0.226 [0.220, 0.231] | 0.239 [0.232, 0.245] | 0.196 [0.190, 0.200] |
| leave after 2 steps in area | 0.177 [0.168, 0.185] | 0.129 [0.126, 0.135] | 0.090 [0.086, 0.095] | 0.179 [0.172, 0.186] | 0.139 [0.133, 0.143] |
| leave after 3 steps in area | 0.110 [0.103, 0.118] | 0.120 [0.116, 0.124] | 0.085 [0.080, 0.089] | 0.114 [0.111, 0.121] | 0.104 [0.099, 0.108] |
| leave after 4 steps in area | 0.087 [0.080, 0.093] | 0.114 [0.108, 0.118] | 0.081 [0.077, 0.087] | 0.089 [0.084, 0.093] | 0.084 [0.079, 0.090] |
| leave after 5 steps in area | 0.066 [0.060, 0.072] | 0.109 [0.104, 0.116] | 0.078 [0.073, 0.082] | 0.069 [0.062, 0.073] | 0.074 [0.068, 0.079] |
| leave after 6 steps in area | 0.060 [0.053, 0.067] | 0.104 [0.099, 0.109] | 0.074 [0.067, 0.080] | 0.059 [0.054, 0.066] | 0.068 [0.063, 0.075] |
| leave after 7 steps in area | 0.046 [0.040, 0.053] | 0.098 [0.092, 0.103] | 0.073 [0.065, 0.078] | 0.045 [0.040, 0.050] | 0.067 [0.061, 0.071] |
| leave after 8 steps in area | 0.039 [0.033, 0.045] | 0.096 [0.088, 0.105] | 0.070 [0.061, 0.077] | 0.038 [0.034, 0.043] | 0.067 [0.061, 0.070] |
| leave after 9 steps in area | 0.035 [0.027, 0.042] | 0.095 [0.087, 0.102] | 0.070 [0.058, 0.077] | 0.033 [0.027, 0.040] | 0.066 [0.056, 0.076] |
| leave after 10 steps in area | 0.039 [0.032, 0.047] | 0.093 [0.080, 0.101] | 0.070 [0.064, 0.078] | 0.023 [0.019, 0.027] | 0.066 [0.059, 0.073] |
| return home after 1 steps away | 0.357 [0.342, 0.373] | 0.024 [0.020, 0.026] | 0.264 [0.250, 0.273] | 0.370 [0.355, 0.380] | 0.356 [0.347, 0.370] |
| return home after 2 steps away | 0.291 [0.272, 0.309] | 0.021 [0.018, 0.025] | 0.019 [0.014, 0.025] | 0.304 [0.284, 0.319] | 0.309 [0.287, 0.321] |
| return home after 3 steps away | 0.214 [0.193, 0.235] | 0.019 [0.016, 0.024] | 0.017 [0.011, 0.021] | 0.212 [0.198, 0.230] | 0.250 [0.232, 0.265] |
| return home after 4 steps away | 0.188 [0.166, 0.212] | 0.018 [0.015, 0.021] | 0.015 [0.012, 0.018] | 0.171 [0.150, 0.185] | 0.185 [0.164, 0.216] |
| return home after 5+ steps away | 0.113 [0.101, 0.127] | 0.014 [0.012, 0.015] | 0.012 [0.011, 0.013] | 0.058 [0.051, 0.065] | 0.050 [0.044, 0.059] |

Mean absolute gap between simulated and observed curves (lags 2 to 8; dwell d = 1 to 10; return d = 1 to 5+):

| model | same-area curve | dwell hazard | return-home hazard | detour share | immediate-return share |
|---|---|---|---|---|---|
| M0 first-order chain | 0.217 | 0.050 | 0.213 | -0.482 | -0.236 |
| M1 second-order chain | 0.099 | 0.028 | 0.167 | -0.300 | -0.026 |
| M2 home and excursion | 0.017 | 0.004 | 0.020 | -0.177 | -0.053 |
| M3 home and excursion, constant hazards | 0.040 | 0.022 | 0.024 | -0.191 | -0.068 |

## 3. What the fitted home-and-excursion model (M2) says

* Leaving home: chance 0.128 after one step at home, 0.080 after three, 0.021 after ten or more.
* On an excursion: chance of returning home at the next step 0.448 after one step away, 0.358 after three, 0.292 after five and 0.323 after ten or more; chance of hopping to a third area 0.069 after one step away.
* A switch away from home is a lasting move (new home) with chance 0.14; a hop during an excursion with chance 0.06. The first labelled step is at home with chance 0.96.
* Excursion length, if the proof did not end: median 2 steps, mean 2.5, 90th percentile 5; 99.0% would end by returning home rather than by a lasting move.
* Counted with the fitted model on the observed proofs: 4599 excursions (expected count), of which 77.3% return home before the proof ends; 671 lasting moves straight from home and 34 during excursions; the first labelled step is off home in 4.4% of proofs.
* The home changes at least once in 8.3% of all proofs [7.9%, 8.8%] and in 23.2% of proofs that switch at all (posterior probability, averaged over proofs).

Most common excursion areas for the five most common first homes (share of excursions from that home):

| home | proofs (expected) | excursion areas |
|---|---|---|
| 28 Measure, integration | 928 | 26 Real functions (37%); 54 General topology (32%); 03 Logic (8%) |
| 13 Commutative algebra | 768 | 11 Number theory (27%); 12 Fields, polynomials (21%); 06 Order, lattices (15%) |
| 11 Number theory | 663 | 26 Real functions (36%); 12 Fields, polynomials (17%); 30 Complex functions (8%) |
| 18 Category theory | 649 | 54 General topology (29%); 03 Logic (24%); 11 Number theory (20%) |
| 54 General topology | 567 | 26 Real functions (35%); 03 Logic (16%); 06 Order, lattices (10%) |

## 4. Each judge alone (simulation fit on all proofs, 5 runs each)

The same models fitted on the areas from one Claude judge alone (every step labelled, so many more switches, some of them disagreements between neighbouring labels rather than real moves). Gaps are mean absolute differences between simulated and observed curves, as in section 2.

| labels | proofs | switches | model | same-area gap | dwell gap | return-home gap | detour share, simulated (observed) |
|---|---|---|---|---|---|---|---|
| Haiku alone | 8423 | 23999 | M0 first-order chain | 0.287 | 0.082 | 0.196 | 0.163 (0.651) |
| Haiku alone | 8423 | 23999 | M1 second-order chain | 0.136 | 0.051 | 0.146 | 0.350 (0.651) |
| Haiku alone | 8423 | 23999 | M2 home and excursion | 0.015 | 0.004 | 0.019 | 0.468 (0.651) |
| Haiku alone | 8423 | 23999 | M3 home and excursion, constant hazards | 0.042 | 0.040 | 0.025 | 0.454 (0.651) |
| Sonnet alone | 8423 | 21048 | M0 first-order chain | 0.273 | 0.066 | 0.240 | 0.150 (0.668) |
| Sonnet alone | 8423 | 21048 | M1 second-order chain | 0.122 | 0.037 | 0.185 | 0.356 (0.668) |
| Sonnet alone | 8423 | 21048 | M2 home and excursion | 0.021 | 0.004 | 0.017 | 0.467 (0.668) |
| Sonnet alone | 8423 | 21048 | M3 home and excursion, constant hazards | 0.043 | 0.029 | 0.030 | 0.455 (0.668) |

## 5. Reading

* Held out by Mathlib file, the home-and-excursion model (M2) gives the next area a log loss of 0.459 per move, against 0.575 for the first-order chain and 0.527 for the second-order chain (M2 minus M1: -0.0683 [-0.0735, -0.0632]). It ranks the true destination of a switch first 55% of the time (M0 30%, M1 45%) and separates switching from staying moves with AUROC 0.778 (M0 0.666, M1 0.741).
* Explicit durations matter mainly for *when* a proof switches: the constant-hazard version (M3) has almost the same destination accuracy but a switch AUROC of 0.745 (M2 minus M3: +0.033 [+0.028, +0.038]) and a slightly worse log loss (M2 minus M3: -0.0104 [-0.0115, -0.0092]). Letting the home change matters mainly for *where* it goes: with the home fixed to the first area, destination top-1 drops by 0.031 [0.023, 0.040].
* Simulated forward, M2 reproduces the memory that the first-order chain misses: same area 6 steps later 0.799 (observed 0.819, M0 0.546, M1 0.685); mean gap over lags 2 to 8 is 0.217 for M0, 0.099 for M1, 0.017 for M2 and 0.040 for M3. It also reproduces the falling dwell hazard (mean gap 0.004, against 0.022 with constant hazards) and the return-home hazard for one to four steps away; it underpredicts returns after five or more steps away (0.058 against 0.113).
* What M2 still misses is the detour share (0.420 simulated against 0.596 observed). The gap is in switches that leave an area other than the first one: their detour share is 0.544 observed but 0.141 simulated, while for switches leaving the first area it is 0.644 against 0.677. Real proofs come back not only to their home but also to the *same* side area again and again; M2 draws each excursion area afresh from the home's list, so it has one area of memory where proofs seem to have two.
* For a mathematician: a proof mostly works in one home area. It leaves home with chance about 0.13 at the next step just after arriving, falling to 0.02 after ten steps there; once away it comes back with chance about 0.45 per step at first and about 0.29 later, so a typical side trip lasts 2 steps (mean 2.5). The falling chance of ever coming back to the first area, seen in the raw data, is therefore largely a mixture: about 14% of departures from home are lasting moves to a new home, and those proofs never come back; the home changes in 23% of proofs that switch at all. Side trips go to a few areas that depend on the home: from Measure, integration mostly to Real functions and General topology; from Commutative algebra mostly to Number theory and Fields, polynomials; from Number theory mostly to Real functions and Fields, polynomials.


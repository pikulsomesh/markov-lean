# Next area on held-out files, with labels made one goal at a time

**PARTIAL**: 15959 of 15969 one-goal requests labelled; rerun when the rest land

Command: `python -m markov_lean.next_area_heldout --fetch` (614 s). No API call.

Labels: `origin/one-goal-bare-labels:results/one_goal/stepfun-ai_step-5-preview_goal/labels.parquet`, branch commit `daa4f54f331a309f14ec0064252cc2109f985162` (2026-12-14T04:04:43+00:00). Judge `nim/stepfun-ai/step-5-preview#one_goal_bare`: one request per step showing only that step's tactic and the goal before it (theorem name, statement and other steps hidden). 15959 of 15969 one-goal requests labelled. Steps: `data/repro/pilot_steps.parquet`.

## Setup

1000 proofs from 489 Mathlib files with two or more labelled steps; 15959 labelled steps, 14959 prediction targets (every labelled step after a proof's first), 38 areas (two-digit MSC 2020 codes). With one-goal labels 15.8% of targets change area from the previous labelled step and 50.8% of proofs change area at least once. 91.6% of targets have a linked parent in the goal tree; for 18.7% (*branch steps*) that parent is not the previous labelled step, so the goal-tree and chain models read different areas.

Visible when predicting step t: the goal states of steps 1..t (the goal of step t is shown once the tactic of step t-1 has run), the tactics of steps 1..t-1 and the one-goal labels of steps 1..t-1. Not visible: the tactic of step t and its label. No model reads a Claude label.

Scored steps: 12035 targets in 808 proofs of file folds 1-4 (1828 switch steps, 2269 branch steps, 520 both), the same steps for both splits. *By file*: each fold scored by models fitted on the other four, fold 0 tunes. *By folder*: each top-level Mathlib folder predicted by models fitted on all other folders (folders with fewer than 20 sampled proofs held out together as one group); weights tuned on the steps of file fold 0, which are never scored. Brackets: 95% percentile intervals over 1000 bootstrap resamples of proofs; differences are paired on the same resamples.

*Switch*: target whose one-goal area differs from the previous labelled step's. *Branch*: target whose tree parent is not the previous labelled step. *Macro-F1*: mean F1 of the top-1 prediction over the 24 areas with at least 20 scored steps (a fixed set, so resamples do not change it); areas cluster in few proofs, so its bootstrap distribution is skewed and the estimate can sit near the upper end of its interval. *ECE*, expected calibration error: gap between top-1 probability and hit rate over ten equal-width bins, weighted by their share of steps.

## One-goal labels, held out by file

| model | top-1 | top-3 | macro-F1 | ECE | log loss |
|---|---|---|---|---|---|
| most frequent area | 0.342 [0.306, 0.380] | 0.730 [0.702, 0.758] | 0.021 [0.020, 0.023] | 0.014 [0.001, 0.052] | 2.151 [2.048, 2.261] |
| goal text | 0.746 [0.721, 0.772] | 0.884 [0.865, 0.901] | 0.223 [0.188, 0.242] | 0.028 [0.020, 0.048] | 1.208 [1.031, 1.450] |
| goal text, previous goal | 0.743 [0.718, 0.769] | 0.880 [0.861, 0.897] | 0.226 [0.191, 0.245] | 0.029 [0.022, 0.049] | 1.229 [1.053, 1.472] |
| first-order chain | 0.835 [0.817, 0.853] | 0.913 [0.899, 0.925] | 0.510 [0.464, 0.527] | 0.029 [0.020, 0.041] | 0.769 [0.701, 0.839] |
| proof home | 0.854 [0.838, 0.871] | 0.945 [0.939, 0.952] | 0.668 [0.520, 0.674] | 0.013 [0.010, 0.019] | 0.631 [0.577, 0.687] |
| home and excursion | 0.860 [0.846, 0.874] | 0.941 [0.934, 0.948] | 0.685 [0.552, 0.692] | 0.007 [0.005, 0.015] | 0.610 [0.552, 0.663] |
| goal tree | 0.854 [0.838, 0.871] | 0.917 [0.905, 0.929] | 0.543 [0.497, 0.560] | 0.032 [0.023, 0.044] | 0.722 [0.655, 0.790] |
| goal tree + goal text | 0.851 [0.834, 0.867] | 0.929 [0.917, 0.941] | 0.506 [0.459, 0.525] | 0.055 [0.044, 0.066] | 0.730 [0.649, 0.822] |
| chain + goal text | 0.835 [0.816, 0.853] | 0.925 [0.913, 0.936] | 0.470 [0.427, 0.486] | 0.053 [0.043, 0.064] | 0.766 [0.683, 0.857] |

| model | switch top-1 | switch top-3 | branch top-1 | branch top-3 |
|---|---|---|---|---|
| most frequent area | 0.165 [0.141, 0.189] | 0.376 [0.350, 0.404] | 0.359 [0.318, 0.402] | 0.740 [0.709, 0.771] |
| goal text | 0.329 [0.309, 0.349] | 0.665 [0.635, 0.698] | 0.736 [0.704, 0.767] | 0.877 [0.855, 0.899] |
| goal text, previous goal | 0.318 [0.298, 0.337] | 0.640 [0.609, 0.673] | 0.730 [0.697, 0.762] | 0.867 [0.844, 0.890] |
| first-order chain | 0.020 [0.011, 0.030] | 0.495 [0.461, 0.528] | 0.764 [0.739, 0.791] | 0.885 [0.865, 0.904] |
| proof home | 0.335 [0.316, 0.352] | 0.650 [0.625, 0.673] | 0.844 [0.822, 0.864] | 0.950 [0.938, 0.960] |
| home and excursion | 0.216 [0.196, 0.236] | 0.612 [0.586, 0.637] | 0.824 [0.801, 0.846] | 0.924 [0.912, 0.937] |
| goal tree | 0.171 [0.157, 0.187] | 0.550 [0.515, 0.582] | 0.853 [0.831, 0.875] | 0.914 [0.896, 0.931] |
| goal tree + goal text | 0.222 [0.204, 0.241] | 0.624 [0.592, 0.657] | 0.849 [0.827, 0.871] | 0.926 [0.909, 0.940] |
| chain + goal text | 0.127 [0.107, 0.147] | 0.576 [0.542, 0.610] | 0.784 [0.758, 0.810] | 0.903 [0.884, 0.921] |

Paired differences:

| difference | top-1 | top-3 | switch top-1 | branch top-1 | log loss |
|---|---|---|---|---|---|
| goal tree minus first-order chain | 0.019 [0.014, 0.025] | 0.005 [0.002, 0.008] | 0.151 [0.134, 0.169] | 0.089 [0.073, 0.107] | -0.047 [-0.057, -0.036] |
| goal tree + goal text minus chain + goal text | 0.016 [0.012, 0.021] | 0.005 [0.002, 0.007] | 0.095 [0.079, 0.113] | 0.065 [0.050, 0.082] | -0.036 [-0.045, -0.028] |
| goal tree + goal text minus goal text | 0.105 [0.088, 0.123] | 0.046 [0.034, 0.057] | -0.107 [-0.128, -0.085] | 0.113 [0.090, 0.136] | -0.478 [-0.638, -0.370] |
| chain + goal text minus goal text | 0.089 [0.074, 0.105] | 0.041 [0.030, 0.053] | -0.202 [-0.224, -0.180] | 0.048 [0.027, 0.070] | -0.442 [-0.603, -0.333] |
| goal text minus first-order chain | -0.089 [-0.107, -0.072] | -0.029 [-0.041, -0.017] | 0.309 [0.288, 0.329] | -0.028 [-0.054, -0.003] | 0.439 [0.300, 0.646] |
| proof home minus first-order chain | 0.019 [0.009, 0.031] | 0.033 [0.024, 0.044] | 0.315 [0.294, 0.334] | 0.079 [0.062, 0.096] | -0.138 [-0.181, -0.099] |
| goal tree minus proof home | 0.000 [-0.012, 0.010] | -0.028 [-0.040, -0.018] | -0.164 [-0.185, -0.140] | 0.010 [-0.005, 0.025] | 0.091 [0.052, 0.134] |

Tuned on file fold 0: proof home: shrinkage 0.5; goal tree + goal text: a = 0.25, b = 0.75; chain + goal text: a = 0.25, b = 0.75 (mixtures: p proportional to text^a times sequence^b).

## One-goal labels, held out by top-level folder

| model | top-1 | top-3 | macro-F1 | ECE | log loss |
|---|---|---|---|---|---|
| most frequent area | 0.034 [0.022, 0.047] | 0.421 [0.385, 0.458] | 0.003 [0.002, 0.004] | 0.332 [0.318, 0.344] | 3.043 [2.956, 3.134] |
| goal text | 0.645 [0.616, 0.675] | 0.834 [0.813, 0.855] | 0.169 [0.149, 0.186] | 0.052 [0.031, 0.079] | 1.606 [1.417, 1.861] |
| goal text, previous goal | 0.643 [0.615, 0.674] | 0.830 [0.809, 0.851] | 0.171 [0.151, 0.189] | 0.049 [0.029, 0.076] | 1.618 [1.427, 1.871] |
| first-order chain | 0.835 [0.817, 0.853] | 0.894 [0.881, 0.908] | 0.501 [0.461, 0.526] | 0.104 [0.094, 0.115] | 0.864 [0.798, 0.934] |
| proof home | 0.854 [0.838, 0.871] | 0.943 [0.936, 0.950] | 0.665 [0.516, 0.670] | 0.019 [0.015, 0.026] | 0.655 [0.600, 0.712] |
| home and excursion | 0.858 [0.843, 0.873] | 0.934 [0.925, 0.941] | 0.679 [0.541, 0.688] | 0.009 [0.007, 0.017] | 0.656 [0.595, 0.716] |
| goal tree | 0.852 [0.834, 0.869] | 0.907 [0.894, 0.920] | 0.516 [0.478, 0.538] | 0.097 [0.087, 0.107] | 0.801 [0.735, 0.870] |
| goal tree + goal text | 0.826 [0.806, 0.845] | 0.918 [0.904, 0.931] | 0.385 [0.350, 0.410] | 0.037 [0.030, 0.052] | 0.869 [0.753, 1.015] |
| chain + goal text | 0.805 [0.783, 0.824] | 0.911 [0.896, 0.925] | 0.351 [0.314, 0.377] | 0.036 [0.030, 0.049] | 0.913 [0.791, 1.059] |

| model | switch top-1 | switch top-3 | branch top-1 | branch top-3 |
|---|---|---|---|---|
| most frequent area | 0.043 [0.025, 0.063] | 0.250 [0.218, 0.283] | 0.040 [0.026, 0.057] | 0.420 [0.381, 0.464] |
| goal text | 0.291 [0.266, 0.314] | 0.586 [0.553, 0.620] | 0.643 [0.606, 0.679] | 0.832 [0.807, 0.857] |
| goal text, previous goal | 0.272 [0.246, 0.295] | 0.563 [0.529, 0.596] | 0.636 [0.603, 0.673] | 0.827 [0.801, 0.852] |
| first-order chain | 0.009 [0.005, 0.013] | 0.358 [0.328, 0.391] | 0.763 [0.737, 0.789] | 0.852 [0.832, 0.872] |
| proof home | 0.333 [0.314, 0.350] | 0.635 [0.610, 0.657] | 0.843 [0.822, 0.863] | 0.948 [0.937, 0.959] |
| home and excursion | 0.201 [0.181, 0.218] | 0.562 [0.535, 0.590] | 0.817 [0.794, 0.840] | 0.919 [0.906, 0.932] |
| goal tree | 0.170 [0.155, 0.185] | 0.483 [0.452, 0.516] | 0.850 [0.828, 0.873] | 0.907 [0.888, 0.923] |
| goal tree + goal text | 0.220 [0.201, 0.239] | 0.590 [0.558, 0.623] | 0.822 [0.798, 0.847] | 0.916 [0.900, 0.932] |
| chain + goal text | 0.113 [0.093, 0.132] | 0.533 [0.502, 0.567] | 0.749 [0.721, 0.779] | 0.890 [0.872, 0.909] |

Paired differences:

| difference | top-1 | top-3 | switch top-1 | branch top-1 | log loss |
|---|---|---|---|---|---|
| goal tree minus first-order chain | 0.017 [0.013, 0.020] | 0.013 [0.008, 0.018] | 0.161 [0.147, 0.177] | 0.087 [0.071, 0.105] | -0.064 [-0.076, -0.052] |
| goal tree + goal text minus chain + goal text | 0.021 [0.016, 0.027] | 0.007 [0.004, 0.010] | 0.107 [0.091, 0.124] | 0.073 [0.059, 0.088] | -0.044 [-0.054, -0.034] |
| goal tree + goal text minus goal text | 0.181 [0.159, 0.206] | 0.084 [0.069, 0.099] | -0.071 [-0.092, -0.049] | 0.179 [0.152, 0.208] | -0.738 [-0.852, -0.644] |
| chain + goal text minus goal text | 0.160 [0.138, 0.184] | 0.077 [0.062, 0.092] | -0.178 [-0.203, -0.153] | 0.106 [0.077, 0.136] | -0.694 [-0.806, -0.600] |
| goal text minus first-order chain | -0.191 [-0.217, -0.166] | -0.060 [-0.078, -0.043] | 0.282 [0.257, 0.305] | -0.120 [-0.153, -0.087] | 0.742 [0.578, 0.951] |
| proof home minus first-order chain | 0.018 [0.008, 0.030] | 0.049 [0.038, 0.059] | 0.324 [0.305, 0.342] | 0.080 [0.063, 0.097] | -0.209 [-0.250, -0.171] |
| goal tree minus proof home | -0.002 [-0.013, 0.009] | -0.036 [-0.048, -0.025] | -0.164 [-0.184, -0.140] | 0.007 [-0.007, 0.022] | 0.145 [0.105, 0.191] |

Tuned on file fold 0: proof home: shrinkage 0.5; goal tree + goal text: a = 0.5, b = 0.75; chain + goal text: a = 0.5, b = 0.75 (mixtures: p proportional to text^a times sequence^b).

## Folder split minus file split (same steps, paired)

| model | top-1 | top-3 | switch top-1 |
|---|---|---|---|
| most frequent area | -0.308 [-0.345, -0.272] | -0.309 [-0.346, -0.274] | -0.122 [-0.146, -0.099] |
| goal text | -0.101 [-0.122, -0.082] | -0.049 [-0.062, -0.037] | -0.038 [-0.054, -0.022] |
| goal text, previous goal | -0.100 [-0.120, -0.081] | -0.049 [-0.062, -0.038] | -0.046 [-0.062, -0.031] |
| first-order chain | 0.000 [-0.006, 0.006] | -0.018 [-0.025, -0.011] | -0.011 [-0.022, -0.003] |
| goal tree | -0.002 [-0.006, 0.001] | -0.010 [-0.015, -0.004] | -0.002 [-0.007, 0.003] |
| home and excursion | -0.002 [-0.004, -0.001] | -0.008 [-0.012, -0.004] | -0.015 [-0.027, -0.005] |
| proof home | -0.000 [-0.001, 0.000] | -0.002 [-0.003, -0.002] | -0.002 [-0.005, 0.001] |
| goal tree + goal text | -0.025 [-0.034, -0.017] | -0.011 [-0.018, -0.004] | -0.002 [-0.017, 0.012] |
| chain + goal text | -0.030 [-0.040, -0.020] | -0.013 [-0.021, -0.006] | -0.014 [-0.035, 0.008] |

## Leakage comparison: Claude whole-proof consensus labels

The same models, splits and proofs, with the Claude consensus (steps where both Claude judges agree; each judge read the whole proof) as labels for past steps and targets. These labels carry context an online tool would not have; scored on their own steps, so the step sets differ from the tables above.

959 proofs, 11155 targets, 36 areas; 12.3% of targets switch; scored: 8999 targets (1079 switch steps, 1737 branch steps).

### Consensus labels, held out by file

| model | top-1 | top-3 | macro-F1 | ECE | switch top-1 | branch top-1 |
|---|---|---|---|---|---|---|
| most frequent area | 0.349 [0.313, 0.388] | 0.732 [0.702, 0.761] | 0.035 [0.032, 0.037] | 0.016 [0.001, 0.055] | 0.243 [0.214, 0.272] | 0.370 [0.326, 0.416] |
| goal text | 0.768 [0.743, 0.792] | 0.914 [0.898, 0.930] | 0.306 [0.271, 0.330] | 0.030 [0.019, 0.049] | 0.366 [0.341, 0.392] | 0.767 [0.738, 0.796] |
| goal text, previous goal | 0.764 [0.738, 0.788] | 0.912 [0.896, 0.928] | 0.305 [0.271, 0.331] | 0.031 [0.020, 0.050] | 0.339 [0.314, 0.365] | 0.762 [0.729, 0.793] |
| first-order chain | 0.873 [0.858, 0.886] | 0.947 [0.938, 0.957] | 0.715 [0.671, 0.739] | 0.027 [0.019, 0.037] | 0.006 [0.001, 0.012] | 0.819 [0.793, 0.844] |
| proof home | 0.850 [0.834, 0.867] | 0.962 [0.957, 0.967] | 0.609 [0.539, 0.645] | 0.026 [0.019, 0.035] | 0.297 [0.277, 0.318] | 0.838 [0.812, 0.862] |
| home and excursion | 0.880 [0.867, 0.893] | 0.966 [0.960, 0.971] | 0.724 [0.681, 0.747] | 0.004 [0.004, 0.013] | 0.000 [0.000, 0.000] | 0.823 [0.797, 0.846] |
| goal tree | 0.886 [0.873, 0.899] | 0.950 [0.941, 0.958] | 0.737 [0.690, 0.760] | 0.026 [0.018, 0.036] | 0.177 [0.155, 0.199] | 0.888 [0.868, 0.908] |
| goal tree + goal text | 0.886 [0.873, 0.899] | 0.950 [0.941, 0.958] | 0.737 [0.690, 0.760] | 0.026 [0.018, 0.036] | 0.177 [0.155, 0.199] | 0.888 [0.868, 0.908] |
| chain + goal text | 0.873 [0.858, 0.886] | 0.947 [0.938, 0.957] | 0.715 [0.671, 0.739] | 0.027 [0.019, 0.037] | 0.006 [0.001, 0.012] | 0.819 [0.793, 0.844] |

| difference | top-1 | switch top-1 | branch top-1 |
|---|---|---|---|
| goal tree minus first-order chain | 0.013 [0.009, 0.017] | 0.171 [0.150, 0.194] | 0.069 [0.049, 0.088] |
| goal tree + goal text minus chain + goal text | 0.013 [0.009, 0.017] | 0.171 [0.150, 0.194] | 0.069 [0.049, 0.088] |
| goal tree + goal text minus goal text | 0.118 [0.099, 0.138] | -0.189 [-0.221, -0.157] | 0.120 [0.096, 0.146] |
| chain + goal text minus goal text | 0.105 [0.086, 0.125] | -0.361 [-0.387, -0.334] | 0.051 [0.025, 0.078] |
| goal text minus first-order chain | -0.105 [-0.125, -0.086] | 0.361 [0.334, 0.387] | -0.051 [-0.078, -0.025] |
| proof home minus first-order chain | -0.023 [-0.032, -0.012] | 0.292 [0.271, 0.314] | 0.019 [0.002, 0.037] |
| goal tree minus proof home | 0.036 [0.025, 0.046] | -0.120 [-0.147, -0.094] | 0.050 [0.032, 0.068] |

### Consensus labels, held out by top-level folder

| model | top-1 | top-3 | macro-F1 | ECE | switch top-1 | branch top-1 |
|---|---|---|---|---|---|---|
| most frequent area | 0.035 [0.023, 0.050] | 0.291 [0.256, 0.329] | 0.005 [0.003, 0.007] | 0.337 [0.321, 0.349] | 0.062 [0.039, 0.087] | 0.041 [0.026, 0.062] |
| goal text | 0.678 [0.649, 0.704] | 0.872 [0.852, 0.891] | 0.291 [0.250, 0.320] | 0.054 [0.037, 0.077] | 0.339 [0.313, 0.367] | 0.671 [0.635, 0.706] |
| goal text, previous goal | 0.676 [0.647, 0.702] | 0.868 [0.848, 0.887] | 0.287 [0.247, 0.315] | 0.050 [0.034, 0.074] | 0.306 [0.279, 0.333] | 0.662 [0.623, 0.697] |
| first-order chain | 0.872 [0.857, 0.886] | 0.940 [0.930, 0.950] | 0.708 [0.662, 0.733] | 0.086 [0.075, 0.097] | 0.004 [0.000, 0.010] | 0.819 [0.793, 0.844] |
| proof home | 0.850 [0.833, 0.866] | 0.957 [0.952, 0.962] | 0.610 [0.539, 0.645] | 0.020 [0.014, 0.028] | 0.296 [0.276, 0.316] | 0.838 [0.811, 0.862] |
| home and excursion | 0.880 [0.867, 0.893] | 0.965 [0.959, 0.970] | 0.724 [0.681, 0.747] | 0.008 [0.005, 0.017] | 0.000 [0.000, 0.000] | 0.823 [0.797, 0.846] |
| goal tree | 0.886 [0.873, 0.899] | 0.940 [0.931, 0.949] | 0.737 [0.690, 0.760] | 0.074 [0.064, 0.086] | 0.175 [0.153, 0.197] | 0.888 [0.868, 0.908] |
| goal tree + goal text | 0.885 [0.872, 0.898] | 0.951 [0.942, 0.959] | 0.739 [0.692, 0.765] | 0.041 [0.033, 0.052] | 0.178 [0.156, 0.201] | 0.887 [0.867, 0.907] |
| chain + goal text | 0.868 [0.854, 0.883] | 0.946 [0.937, 0.955] | 0.683 [0.634, 0.710] | 0.046 [0.038, 0.056] | 0.011 [0.004, 0.020] | 0.815 [0.789, 0.841] |

| difference | top-1 | switch top-1 | branch top-1 |
|---|---|---|---|
| goal tree minus first-order chain | 0.014 [0.010, 0.018] | 0.171 [0.150, 0.194] | 0.069 [0.049, 0.088] |
| goal tree + goal text minus chain + goal text | 0.017 [0.012, 0.021] | 0.167 [0.146, 0.189] | 0.072 [0.051, 0.092] |
| goal tree + goal text minus goal text | 0.207 [0.183, 0.230] | -0.161 [-0.194, -0.130] | 0.216 [0.186, 0.247] |
| chain + goal text minus goal text | 0.191 [0.167, 0.214] | -0.328 [-0.356, -0.300] | 0.144 [0.113, 0.177] |
| goal text minus first-order chain | -0.194 [-0.218, -0.170] | 0.335 [0.309, 0.364] | -0.147 [-0.179, -0.116] |
| proof home minus first-order chain | -0.022 [-0.031, -0.012] | 0.292 [0.271, 0.314] | 0.019 [0.002, 0.037] |
| goal tree minus proof home | 0.036 [0.025, 0.046] | -0.120 [-0.147, -0.093] | 0.050 [0.032, 0.068] |

## Headline

- held out by file: top-1 goal text 0.746 [0.721, 0.772], first-order chain 0.835 [0.817, 0.853], goal tree 0.854 [0.838, 0.871], goal tree + goal text 0.851 [0.834, 0.867], chain + goal text 0.835 [0.816, 0.853]
- held out by file: goal tree minus chain top-1 0.019 [0.014, 0.025] (branch steps 0.089 [0.073, 0.107]); with goal text 0.016 [0.012, 0.021] (branch steps 0.065 [0.050, 0.082])
- held out by top-level folder: top-1 goal text 0.645 [0.616, 0.675], first-order chain 0.835 [0.817, 0.853], goal tree 0.852 [0.834, 0.869], goal tree + goal text 0.826 [0.806, 0.845], chain + goal text 0.805 [0.783, 0.824]
- held out by top-level folder: goal tree minus chain top-1 0.017 [0.013, 0.020] (branch steps 0.087 [0.071, 0.105]); with goal text 0.021 [0.016, 0.027] (branch steps 0.073 [0.059, 0.088])

# Where the order effect lives, and how much judge error would explain it

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`. 91050 consensus-labelled steps of 7781 proofs, 515906 pairs. Nulls: 100 replicates each; known order effect: 200 replicates per labeller; 2000 proof bootstrap draws; seed 0. No API call.

rho_wp: within-proof matched ratio (adjacent switch rate over the far switch rate at matched goal similarity, all-three-measures cells). Trims drop the proofs with the most negative (most coherent) or most positive (least coherent) A_p - rho F_p, as in `headline_checks` section 3.

## Judges

rho_wp 0.897 [0.874, 0.919]; goal-only classifier on the same pairs 0.957.

| trim | judges [95% CI] |
|---|---|
| 1% most coherent | 0.958 [0.937, 0.980] |
| 1% least coherent | 0.854 [0.834, 0.876] |
| 1% both ends | 0.915 [0.896, 0.934] |
| 5% most coherent | 1.096 [1.074, 1.118] |
| 5% least coherent | 0.756 [0.737, 0.775] |
| 5% both ends | 0.936 [0.921, 0.953] |

## Per-area error rates

Gold problems (pooled 0.118, 11 areas with gold items) and expert step labels (pooled 0.229, 25 areas), shrunk toward the pooled rate with a prior worth 10 items. Weighted by the areas' shares of labelled steps: gold 0.123, expert 0.196. Table: `rates.csv`.

## 1. Trims under no-order labellers

Judges' trimmed ratio, the null's mean [2.5%, 97.5% of replicates], and the calibrated value (judges over null mean, interval from the judges' proof bootstrap and the null's spread).

| labeller | null | trim | judges | null mean [range] | calibrated [95% CI] |
|---|---|---|---|---|---|
| soft full-state | no errors | none | 0.897 | 0.991 [0.972, 1.009] | 0.905 [0.875, 0.935] |
| soft full-state | no errors | 1% most coherent | 0.958 | 1.035 [1.017, 1.052] | 0.926 [0.900, 0.954] |
| soft full-state | no errors | 1% least coherent | 0.854 | 0.955 [0.936, 0.974] | 0.895 [0.868, 0.926] |
| soft full-state | no errors | 1% both ends | 0.915 | 0.997 [0.979, 1.013] | 0.918 [0.893, 0.945] |
| soft full-state | no errors | 5% most coherent | 1.096 | 1.144 [1.122, 1.164] | 0.958 [0.931, 0.986] |
| soft full-state | no errors | 5% least coherent | 0.756 | 0.870 [0.855, 0.888] | 0.869 [0.840, 0.897] |
| soft full-state | no errors | 5% both ends | 0.936 | 1.006 [0.987, 1.023] | 0.931 [0.909, 0.956] |
| soft full-state | independent, gold per-area | none | 0.897 | 0.996 [0.982, 1.012] | 0.900 [0.874, 0.926] |
| soft full-state | independent, gold per-area | 1% most coherent | 0.958 | 1.022 [1.007, 1.036] | 0.938 [0.914, 0.963] |
| soft full-state | independent, gold per-area | 1% least coherent | 0.854 | 0.975 [0.961, 0.991] | 0.876 [0.853, 0.901] |
| soft full-state | independent, gold per-area | 1% both ends | 0.915 | 1.000 [0.985, 1.014] | 0.915 [0.892, 0.939] |
| soft full-state | independent, gold per-area | 5% most coherent | 1.096 | 1.084 [1.067, 1.099] | 1.011 [0.986, 1.036] |
| soft full-state | independent, gold per-area | 5% least coherent | 0.756 | 0.924 [0.911, 0.940] | 0.818 [0.795, 0.841] |
| soft full-state | independent, gold per-area | 5% both ends | 0.936 | 1.005 [0.989, 1.021] | 0.931 [0.911, 0.952] |
| soft full-state | runs 1-4, gold per-area | none | 0.897 | 0.665 [0.651, 0.676] | 1.348 [1.308, 1.391] |
| soft full-state | runs 1-4, gold per-area | 1% most coherent | 0.958 | 0.692 [0.678, 0.705] | 1.384 [1.346, 1.427] |
| soft full-state | runs 1-4, gold per-area | 1% least coherent | 0.854 | 0.640 [0.627, 0.650] | 1.336 [1.297, 1.378] |
| soft full-state | runs 1-4, gold per-area | 1% both ends | 0.915 | 0.667 [0.653, 0.678] | 1.372 [1.336, 1.414] |
| soft full-state | runs 1-4, gold per-area | 5% most coherent | 1.096 | 0.762 [0.747, 0.775] | 1.438 [1.400, 1.481] |
| soft full-state | runs 1-4, gold per-area | 5% least coherent | 0.756 | 0.581 [0.570, 0.591] | 1.301 [1.261, 1.345] |
| soft full-state | runs 1-4, gold per-area | 5% both ends | 0.936 | 0.673 [0.660, 0.686] | 1.392 [1.358, 1.431] |
| soft full-state | independent, expert per-area | none | 0.897 | 0.998 [0.990, 1.008] | 0.898 [0.874, 0.923] |
| soft full-state | independent, expert per-area | 1% most coherent | 0.958 | 1.019 [1.011, 1.029] | 0.941 [0.918, 0.964] |
| soft full-state | independent, expert per-area | 1% least coherent | 0.854 | 0.980 [0.971, 0.990] | 0.872 [0.848, 0.896] |
| soft full-state | independent, expert per-area | 1% both ends | 0.915 | 1.000 [0.991, 1.010] | 0.915 [0.894, 0.936] |
| soft full-state | independent, expert per-area | 5% most coherent | 1.096 | 1.069 [1.060, 1.079] | 1.025 [1.002, 1.048] |
| soft full-state | independent, expert per-area | 5% least coherent | 0.756 | 0.937 [0.928, 0.947] | 0.807 [0.785, 0.828] |
| soft full-state | independent, expert per-area | 5% both ends | 0.936 | 1.003 [0.994, 1.013] | 0.934 [0.915, 0.953] |
| soft full-state | runs 1-4, expert per-area | none | 0.897 | 0.601 [0.592, 0.612] | 1.491 [1.443, 1.539] |
| soft full-state | runs 1-4, expert per-area | 1% most coherent | 0.958 | 0.622 [0.612, 0.633] | 1.542 [1.499, 1.587] |
| soft full-state | runs 1-4, expert per-area | 1% least coherent | 0.854 | 0.581 [0.571, 0.591] | 1.471 [1.426, 1.518] |
| soft full-state | runs 1-4, expert per-area | 1% both ends | 0.915 | 0.601 [0.591, 0.612] | 1.523 [1.480, 1.565] |
| soft full-state | runs 1-4, expert per-area | 5% most coherent | 1.096 | 0.674 [0.663, 0.687] | 1.625 [1.584, 1.667] |
| soft full-state | runs 1-4, expert per-area | 5% least coherent | 0.756 | 0.534 [0.525, 0.544] | 1.416 [1.372, 1.461] |
| soft full-state | runs 1-4, expert per-area | 5% both ends | 0.936 | 0.602 [0.591, 0.615] | 1.556 [1.517, 1.594] |
| soft full-state | runs 1-4, expert profile, far matched | none | 0.897 | 0.992 [0.976, 1.008] | 0.904 [0.875, 0.932] |
| soft full-state | runs 1-4, expert profile, far matched | 1% most coherent | 0.958 | 1.035 [1.020, 1.053] | 0.926 [0.900, 0.951] |
| soft full-state | runs 1-4, expert profile, far matched | 1% least coherent | 0.854 | 0.955 [0.942, 0.971] | 0.894 [0.868, 0.922] |
| soft full-state | runs 1-4, expert profile, far matched | 1% both ends | 0.915 | 0.998 [0.983, 1.014] | 0.917 [0.893, 0.941] |
| soft full-state | runs 1-4, expert profile, far matched | 5% most coherent | 1.096 | 1.145 [1.127, 1.165] | 0.957 [0.931, 0.984] |
| soft full-state | runs 1-4, expert profile, far matched | 5% least coherent | 0.756 | 0.871 [0.857, 0.887] | 0.868 [0.842, 0.894] |
| soft full-state | runs 1-4, expert profile, far matched | 5% both ends | 0.936 | 1.007 [0.991, 1.022] | 0.930 [0.908, 0.954] |
| full-state | no errors | none | 0.897 | 0.957 [0.957, 0.957] | 0.937 [0.913, 0.961] |
| full-state | no errors | 1% most coherent | 0.958 | 1.038 [1.038, 1.038] | 0.923 [0.903, 0.943] |
| full-state | no errors | 1% least coherent | 0.854 | 0.896 [0.896, 0.896] | 0.954 [0.930, 0.978] |
| full-state | no errors | 1% both ends | 0.915 | 0.974 [0.974, 0.974] | 0.939 [0.920, 0.959] |
| full-state | no errors | 5% most coherent | 1.096 | 1.222 [1.222, 1.222] | 0.897 [0.879, 0.915] |
| full-state | no errors | 5% least coherent | 0.756 | 0.762 [0.762, 0.762] | 0.992 [0.967, 1.016] |
| full-state | no errors | 5% both ends | 0.936 | 0.988 [0.988, 0.988] | 0.948 [0.932, 0.964] |
| full-state | independent, gold per-area | none | 0.897 | 0.990 [0.974, 1.004] | 0.905 [0.878, 0.935] |
| full-state | independent, gold per-area | 1% most coherent | 0.958 | 1.021 [1.006, 1.036] | 0.938 [0.914, 0.964] |
| full-state | independent, gold per-area | 1% least coherent | 0.854 | 0.965 [0.950, 0.980] | 0.885 [0.859, 0.913] |
| full-state | independent, gold per-area | 1% both ends | 0.915 | 0.996 [0.979, 1.010] | 0.919 [0.896, 0.945] |
| full-state | independent, gold per-area | 5% most coherent | 1.096 | 1.098 [1.082, 1.114] | 0.997 [0.973, 1.023] |
| full-state | independent, gold per-area | 5% least coherent | 0.756 | 0.905 [0.889, 0.920] | 0.835 [0.811, 0.861] |
| full-state | independent, gold per-area | 5% both ends | 0.936 | 1.004 [0.986, 1.018] | 0.933 [0.912, 0.956] |
| full-state | runs 1-4, gold per-area | none | 0.897 | 0.564 [0.552, 0.576] | 1.590 [1.537, 1.642] |
| full-state | runs 1-4, gold per-area | 1% most coherent | 0.958 | 0.591 [0.578, 0.603] | 1.621 [1.572, 1.673] |
| full-state | runs 1-4, gold per-area | 1% least coherent | 0.854 | 0.539 [0.527, 0.551] | 1.584 [1.530, 1.638] |
| full-state | runs 1-4, gold per-area | 1% both ends | 0.915 | 0.566 [0.552, 0.577] | 1.617 [1.569, 1.669] |
| full-state | runs 1-4, gold per-area | 5% most coherent | 1.096 | 0.665 [0.649, 0.678] | 1.648 [1.602, 1.701] |
| full-state | runs 1-4, gold per-area | 5% least coherent | 0.756 | 0.484 [0.472, 0.496] | 1.561 [1.508, 1.614] |
| full-state | runs 1-4, gold per-area | 5% both ends | 0.936 | 0.574 [0.558, 0.586] | 1.633 [1.589, 1.684] |
| full-state | independent, expert per-area | none | 0.897 | 0.996 [0.983, 1.009] | 0.900 [0.875, 0.926] |
| full-state | independent, expert per-area | 1% most coherent | 0.958 | 1.019 [1.006, 1.032] | 0.940 [0.917, 0.966] |
| full-state | independent, expert per-area | 1% least coherent | 0.854 | 0.975 [0.963, 0.988] | 0.876 [0.853, 0.901] |
| full-state | independent, expert per-area | 1% both ends | 0.915 | 0.998 [0.985, 1.011] | 0.916 [0.895, 0.939] |
| full-state | independent, expert per-area | 5% most coherent | 1.096 | 1.077 [1.061, 1.092] | 1.017 [0.993, 1.043] |
| full-state | independent, expert per-area | 5% least coherent | 0.756 | 0.927 [0.916, 0.939] | 0.816 [0.793, 0.838] |
| full-state | independent, expert per-area | 5% both ends | 0.936 | 1.002 [0.989, 1.014] | 0.935 [0.915, 0.955] |
| full-state | runs 1-4, expert per-area | none | 0.897 | 0.525 [0.517, 0.534] | 1.709 [1.658, 1.763] |
| full-state | runs 1-4, expert per-area | 1% most coherent | 0.958 | 0.544 [0.536, 0.554] | 1.761 [1.713, 1.812] |
| full-state | runs 1-4, expert per-area | 1% least coherent | 0.854 | 0.506 [0.499, 0.515] | 1.687 [1.637, 1.739] |
| full-state | runs 1-4, expert per-area | 1% both ends | 0.915 | 0.525 [0.517, 0.535] | 1.741 [1.696, 1.787] |
| full-state | runs 1-4, expert per-area | 5% most coherent | 1.096 | 0.596 [0.586, 0.606] | 1.837 [1.791, 1.885] |
| full-state | runs 1-4, expert per-area | 5% least coherent | 0.756 | 0.464 [0.456, 0.472] | 1.630 [1.579, 1.679] |
| full-state | runs 1-4, expert per-area | 5% both ends | 0.936 | 0.528 [0.519, 0.537] | 1.774 [1.732, 1.819] |
| full-state | runs 1-4, expert profile, far matched | none | 0.897 | 0.688 [0.673, 0.704] | 1.303 [1.259, 1.350] |
| full-state | runs 1-4, expert profile, far matched | 1% most coherent | 0.958 | 0.741 [0.726, 0.759] | 1.293 [1.251, 1.337] |
| full-state | runs 1-4, expert profile, far matched | 1% least coherent | 0.854 | 0.647 [0.632, 0.662] | 1.320 [1.274, 1.373] |
| full-state | runs 1-4, expert profile, far matched | 1% both ends | 0.915 | 0.699 [0.683, 0.716] | 1.309 [1.269, 1.358] |
| full-state | runs 1-4, expert profile, far matched | 5% most coherent | 1.096 | 0.879 [0.857, 0.902] | 1.246 [1.205, 1.287] |
| full-state | runs 1-4, expert profile, far matched | 5% least coherent | 0.756 | 0.557 [0.542, 0.569] | 1.358 [1.310, 1.415] |
| full-state | runs 1-4, expert profile, far matched | 5% both ends | 0.936 | 0.726 [0.707, 0.745] | 1.289 [1.250, 1.335] |
| target only | no errors | none | 0.897 | 1.003 [1.003, 1.003] | 0.894 [0.871, 0.916] |
| target only | no errors | 1% most coherent | 0.958 | 1.025 [1.025, 1.025] | 0.935 [0.914, 0.956] |
| target only | no errors | 1% least coherent | 0.854 | 0.983 [0.983, 0.983] | 0.869 [0.848, 0.891] |
| target only | no errors | 1% both ends | 0.915 | 1.004 [1.004, 1.004] | 0.911 [0.892, 0.930] |
| target only | no errors | 5% most coherent | 1.096 | 1.076 [1.076, 1.076] | 1.018 [0.998, 1.039] |
| target only | no errors | 5% least coherent | 0.756 | 0.938 [0.938, 0.938] | 0.806 [0.786, 0.826] |
| target only | no errors | 5% both ends | 0.936 | 1.007 [1.007, 1.007] | 0.930 [0.915, 0.947] |
| target only | independent, gold per-area | none | 0.897 | 1.001 [0.993, 1.008] | 0.896 [0.872, 0.920] |
| target only | independent, gold per-area | 1% most coherent | 0.958 | 1.020 [1.013, 1.028] | 0.940 [0.918, 0.961] |
| target only | independent, gold per-area | 1% least coherent | 0.854 | 0.984 [0.976, 0.992] | 0.869 [0.846, 0.891] |
| target only | independent, gold per-area | 1% both ends | 0.915 | 1.003 [0.995, 1.011] | 0.912 [0.892, 0.932] |
| target only | independent, gold per-area | 5% most coherent | 1.096 | 1.066 [1.058, 1.074] | 1.028 [1.006, 1.050] |
| target only | independent, gold per-area | 5% least coherent | 0.756 | 0.944 [0.937, 0.953] | 0.801 [0.780, 0.821] |
| target only | independent, gold per-area | 5% both ends | 0.936 | 1.006 [0.998, 1.014] | 0.931 [0.913, 0.949] |
| target only | runs 1-4, gold per-area | none | 0.897 | 0.769 [0.760, 0.776] | 1.166 [1.134, 1.201] |
| target only | runs 1-4, gold per-area | 1% most coherent | 0.958 | 0.792 [0.783, 0.800] | 1.210 [1.181, 1.243] |
| target only | runs 1-4, gold per-area | 1% least coherent | 0.854 | 0.751 [0.743, 0.759] | 1.137 [1.106, 1.170] |
| target only | runs 1-4, gold per-area | 1% both ends | 0.915 | 0.775 [0.766, 0.782] | 1.181 [1.153, 1.209] |
| target only | runs 1-4, gold per-area | 5% most coherent | 1.096 | 0.849 [0.841, 0.858] | 1.291 [1.261, 1.320] |
| target only | runs 1-4, gold per-area | 5% least coherent | 0.756 | 0.711 [0.701, 0.719] | 1.064 [1.035, 1.094] |
| target only | runs 1-4, gold per-area | 5% both ends | 0.936 | 0.789 [0.781, 0.799] | 1.187 [1.163, 1.212] |
| target only | independent, expert per-area | none | 0.897 | 1.002 [0.993, 1.011] | 0.894 [0.870, 0.919] |
| target only | independent, expert per-area | 1% most coherent | 0.958 | 1.021 [1.012, 1.029] | 0.939 [0.916, 0.962] |
| target only | independent, expert per-area | 1% least coherent | 0.854 | 0.987 [0.978, 0.995] | 0.866 [0.844, 0.889] |
| target only | independent, expert per-area | 1% both ends | 0.915 | 1.004 [0.996, 1.013] | 0.911 [0.891, 0.931] |
| target only | independent, expert per-area | 5% most coherent | 1.096 | 1.063 [1.054, 1.072] | 1.030 [1.008, 1.053] |
| target only | independent, expert per-area | 5% least coherent | 0.756 | 0.950 [0.941, 0.958] | 0.796 [0.774, 0.818] |
| target only | independent, expert per-area | 5% both ends | 0.936 | 1.007 [0.999, 1.016] | 0.930 [0.913, 0.949] |
| target only | runs 1-4, expert per-area | none | 0.897 | 0.711 [0.702, 0.719] | 1.262 [1.226, 1.297] |
| target only | runs 1-4, expert per-area | 1% most coherent | 0.958 | 0.731 [0.721, 0.739] | 1.312 [1.281, 1.345] |
| target only | runs 1-4, expert per-area | 1% least coherent | 0.854 | 0.695 [0.687, 0.703] | 1.230 [1.197, 1.264] |
| target only | runs 1-4, expert per-area | 1% both ends | 0.915 | 0.715 [0.706, 0.723] | 1.280 [1.249, 1.310] |
| target only | runs 1-4, expert per-area | 5% most coherent | 1.096 | 0.781 [0.770, 0.790] | 1.403 [1.372, 1.435] |
| target only | runs 1-4, expert per-area | 5% least coherent | 0.756 | 0.657 [0.649, 0.664] | 1.151 [1.120, 1.184] |
| target only | runs 1-4, expert per-area | 5% both ends | 0.936 | 0.724 [0.715, 0.733] | 1.293 [1.266, 1.321] |
| target only | runs 1-4, expert profile, far matched | none | 0.897 | 1.003 [1.003, 1.003] | 0.894 [0.871, 0.916] |
| target only | runs 1-4, expert profile, far matched | 1% most coherent | 0.958 | 1.025 [1.025, 1.025] | 0.935 [0.914, 0.956] |
| target only | runs 1-4, expert profile, far matched | 1% least coherent | 0.854 | 0.983 [0.983, 0.983] | 0.869 [0.848, 0.891] |
| target only | runs 1-4, expert profile, far matched | 1% both ends | 0.915 | 1.004 [1.004, 1.004] | 0.911 [0.892, 0.930] |
| target only | runs 1-4, expert profile, far matched | 5% most coherent | 1.096 | 1.076 [1.076, 1.076] | 1.018 [0.998, 1.039] |
| target only | runs 1-4, expert profile, far matched | 5% least coherent | 0.756 | 0.938 [0.938, 0.938] | 0.806 [0.786, 0.826] |
| target only | runs 1-4, expert profile, far matched | 5% both ends | 0.936 | 1.007 [1.007, 1.007] | 0.930 [0.915, 0.947] |

Known order effect spread over all proofs (tau 0.90, independent errors 0.02):

| labeller | trim | mean [2.5%, 97.5%] |
|---|---|---|
| soft full-state | none | 0.890 [0.873, 0.908] |
| soft full-state | 1% most coherent | 0.929 [0.912, 0.946] |
| soft full-state | 1% least coherent | 0.860 [0.844, 0.877] |
| soft full-state | 1% both ends | 0.897 [0.881, 0.914] |
| soft full-state | 5% most coherent | 1.027 [1.009, 1.047] |
| soft full-state | 5% least coherent | 0.788 [0.772, 0.806] |
| soft full-state | 5% both ends | 0.911 [0.892, 0.929] |
| full-state | none | 0.856 [0.839, 0.876] |
| full-state | 1% most coherent | 0.916 [0.897, 0.937] |
| full-state | 1% least coherent | 0.815 [0.798, 0.834] |
| full-state | 1% both ends | 0.873 [0.853, 0.894] |
| full-state | 5% most coherent | 1.071 [1.048, 1.097] |
| full-state | 5% least coherent | 0.713 [0.698, 0.734] |
| full-state | 5% both ends | 0.899 [0.877, 0.924] |
| target only | none | 0.893 [0.884, 0.902] |
| target only | 1% most coherent | 0.918 [0.908, 0.927] |
| target only | 1% least coherent | 0.874 [0.865, 0.883] |
| target only | 1% both ends | 0.898 [0.888, 0.908] |
| target only | 5% most coherent | 0.975 [0.965, 0.985] |
| target only | 5% least coherent | 0.829 [0.820, 0.838] |
| target only | 5% both ends | 0.908 [0.898, 0.917] |

## 2. Where the gap 1 - rho_wp sits

Judges' gap 0.103. Proofs sorted by contribution (F_p - A_p) / sum F; each slice's sum. 95% CI for the judges from 200 proof bootstrap draws.

| slice | judges [95% CI] |
|---|---|
| top 1% | 0.066 [0.060, 0.072] |
| top 5% | 0.170 [0.159, 0.181] |
| top 10% | 0.230 [0.217, 0.242] |
| middle 80% | 0.017 [0.010, 0.024] |
| bottom 10% | -0.144 [-0.155, -0.132] |
| bottom 5% | -0.101 [-0.109, -0.092] |
| bottom 1% | -0.035 [-0.039, -0.032] |

| labeller | null | slice | judges | null mean [range] | judges minus null |
|---|---|---|---|---|---|
| soft full-state | no errors | top 1% | 0.066 | 0.040 [0.036, 0.044] | 0.025 |
| soft full-state | no errors | top 5% | 0.170 | 0.114 [0.105, 0.119] | 0.056 |
| soft full-state | no errors | top 10% | 0.230 | 0.161 [0.152, 0.167] | 0.068 |
| soft full-state | no errors | middle 80% | 0.017 | -0.003 [-0.010, 0.005] | 0.020 |
| soft full-state | no errors | bottom 10% | -0.144 | -0.149 [-0.157, -0.141] | 0.006 |
| soft full-state | no errors | bottom 5% | -0.101 | -0.101 [-0.108, -0.095] | 0.001 |
| soft full-state | no errors | bottom 1% | -0.035 | -0.035 [-0.038, -0.031] | -0.001 |
| soft full-state | independent, gold per-area | top 1% | 0.066 | 0.024 [0.022, 0.026] | 0.042 |
| soft full-state | independent, gold per-area | top 5% | 0.170 | 0.074 [0.069, 0.077] | 0.096 |
| soft full-state | independent, gold per-area | top 10% | 0.230 | 0.112 [0.107, 0.116] | 0.118 |
| soft full-state | independent, gold per-area | middle 80% | 0.017 | -0.006 [-0.015, 0.004] | 0.023 |
| soft full-state | independent, gold per-area | bottom 10% | -0.144 | -0.103 [-0.107, -0.097] | -0.041 |
| soft full-state | independent, gold per-area | bottom 5% | -0.101 | -0.066 [-0.070, -0.062] | -0.035 |
| soft full-state | independent, gold per-area | bottom 1% | -0.035 | -0.021 [-0.022, -0.019] | -0.015 |
| soft full-state | runs 1-4, gold per-area | top 1% | 0.066 | 0.047 [0.044, 0.050] | 0.019 |
| soft full-state | runs 1-4, gold per-area | top 5% | 0.170 | 0.149 [0.145, 0.155] | 0.021 |
| soft full-state | runs 1-4, gold per-area | top 10% | 0.230 | 0.230 [0.224, 0.236] | -0.000 |
| soft full-state | runs 1-4, gold per-area | middle 80% | 0.017 | 0.168 [0.161, 0.177] | -0.151 |
| soft full-state | runs 1-4, gold per-area | bottom 10% | -0.144 | -0.064 [-0.068, -0.060] | -0.080 |
| soft full-state | runs 1-4, gold per-area | bottom 5% | -0.101 | -0.042 [-0.045, -0.039] | -0.059 |
| soft full-state | runs 1-4, gold per-area | bottom 1% | -0.035 | -0.014 [-0.015, -0.013] | -0.021 |
| soft full-state | independent, expert per-area | top 1% | 0.066 | 0.019 [0.018, 0.021] | 0.046 |
| soft full-state | independent, expert per-area | top 5% | 0.170 | 0.060 [0.057, 0.063] | 0.110 |
| soft full-state | independent, expert per-area | top 10% | 0.230 | 0.093 [0.089, 0.097] | 0.137 |
| soft full-state | independent, expert per-area | middle 80% | 0.017 | -0.003 [-0.010, 0.002] | 0.020 |
| soft full-state | independent, expert per-area | bottom 10% | -0.144 | -0.088 [-0.092, -0.084] | -0.055 |
| soft full-state | independent, expert per-area | bottom 5% | -0.101 | -0.057 [-0.060, -0.054] | -0.044 |
| soft full-state | independent, expert per-area | bottom 1% | -0.035 | -0.018 [-0.020, -0.016] | -0.017 |
| soft full-state | runs 1-4, expert per-area | top 1% | 0.066 | 0.044 [0.041, 0.047] | 0.022 |
| soft full-state | runs 1-4, expert per-area | top 5% | 0.170 | 0.140 [0.135, 0.145] | 0.030 |
| soft full-state | runs 1-4, expert per-area | top 10% | 0.230 | 0.220 [0.214, 0.225] | 0.010 |
| soft full-state | runs 1-4, expert per-area | middle 80% | 0.017 | 0.225 [0.217, 0.232] | -0.207 |
| soft full-state | runs 1-4, expert per-area | bottom 10% | -0.144 | -0.045 [-0.048, -0.043] | -0.098 |
| soft full-state | runs 1-4, expert per-area | bottom 5% | -0.101 | -0.030 [-0.032, -0.028] | -0.070 |
| soft full-state | runs 1-4, expert per-area | bottom 1% | -0.035 | -0.010 [-0.011, -0.009] | -0.025 |
| soft full-state | runs 1-4, expert profile, far matched | top 1% | 0.066 | 0.040 [0.037, 0.043] | 0.026 |
| soft full-state | runs 1-4, expert profile, far matched | top 5% | 0.170 | 0.113 [0.108, 0.120] | 0.057 |
| soft full-state | runs 1-4, expert profile, far matched | top 10% | 0.230 | 0.161 [0.155, 0.168] | 0.069 |
| soft full-state | runs 1-4, expert profile, far matched | middle 80% | 0.017 | -0.004 [-0.010, 0.003] | 0.021 |
| soft full-state | runs 1-4, expert profile, far matched | bottom 10% | -0.144 | -0.149 [-0.159, -0.141] | 0.006 |
| soft full-state | runs 1-4, expert profile, far matched | bottom 5% | -0.101 | -0.101 [-0.108, -0.094] | 0.001 |
| soft full-state | runs 1-4, expert profile, far matched | bottom 1% | -0.035 | -0.034 [-0.038, -0.031] | -0.001 |
| full-state | no errors | top 1% | 0.066 | 0.076 [0.076, 0.076] | -0.010 |
| full-state | no errors | top 5% | 0.170 | 0.190 [0.190, 0.190] | -0.020 |
| full-state | no errors | top 10% | 0.230 | 0.229 [0.229, 0.229] | 0.001 |
| full-state | no errors | middle 80% | 0.017 | 0.000 [0.000, 0.000] | 0.017 |
| full-state | no errors | bottom 10% | -0.144 | -0.186 [-0.186, -0.186] | 0.042 |
| full-state | no errors | bottom 5% | -0.101 | -0.153 [-0.153, -0.153] | 0.052 |
| full-state | no errors | bottom 1% | -0.035 | -0.055 [-0.055, -0.055] | 0.020 |
| full-state | independent, gold per-area | top 1% | 0.066 | 0.030 [0.027, 0.032] | 0.036 |
| full-state | independent, gold per-area | top 5% | 0.170 | 0.090 [0.086, 0.093] | 0.080 |
| full-state | independent, gold per-area | top 10% | 0.230 | 0.135 [0.130, 0.139] | 0.095 |
| full-state | independent, gold per-area | middle 80% | 0.017 | -0.005 [-0.013, 0.004] | 0.022 |
| full-state | independent, gold per-area | bottom 10% | -0.144 | -0.120 [-0.125, -0.115] | -0.024 |
| full-state | independent, gold per-area | bottom 5% | -0.101 | -0.078 [-0.081, -0.074] | -0.023 |
| full-state | independent, gold per-area | bottom 1% | -0.035 | -0.024 [-0.026, -0.022] | -0.011 |
| full-state | runs 1-4, gold per-area | top 1% | 0.066 | 0.060 [0.056, 0.065] | 0.006 |
| full-state | runs 1-4, gold per-area | top 5% | 0.170 | 0.188 [0.182, 0.196] | -0.018 |
| full-state | runs 1-4, gold per-area | top 10% | 0.230 | 0.290 [0.283, 0.298] | -0.060 |
| full-state | runs 1-4, gold per-area | middle 80% | 0.017 | 0.207 [0.200, 0.217] | -0.190 |
| full-state | runs 1-4, gold per-area | bottom 10% | -0.144 | -0.061 [-0.065, -0.058] | -0.082 |
| full-state | runs 1-4, gold per-area | bottom 5% | -0.101 | -0.043 [-0.046, -0.041] | -0.058 |
| full-state | runs 1-4, gold per-area | bottom 1% | -0.035 | -0.014 [-0.015, -0.014] | -0.021 |
| full-state | independent, expert per-area | top 1% | 0.066 | 0.022 [0.020, 0.024] | 0.043 |
| full-state | independent, expert per-area | top 5% | 0.170 | 0.069 [0.066, 0.072] | 0.101 |
| full-state | independent, expert per-area | top 10% | 0.230 | 0.106 [0.102, 0.109] | 0.124 |
| full-state | independent, expert per-area | middle 80% | 0.017 | -0.003 [-0.010, 0.006] | 0.020 |
| full-state | independent, expert per-area | bottom 10% | -0.144 | -0.099 [-0.103, -0.095] | -0.045 |
| full-state | independent, expert per-area | bottom 5% | -0.101 | -0.063 [-0.067, -0.061] | -0.037 |
| full-state | independent, expert per-area | bottom 1% | -0.035 | -0.020 [-0.022, -0.019] | -0.015 |
| full-state | runs 1-4, expert per-area | top 1% | 0.066 | 0.051 [0.048, 0.055] | 0.015 |
| full-state | runs 1-4, expert per-area | top 5% | 0.170 | 0.165 [0.160, 0.172] | 0.005 |
| full-state | runs 1-4, expert per-area | top 10% | 0.230 | 0.258 [0.251, 0.265] | -0.028 |
| full-state | runs 1-4, expert per-area | middle 80% | 0.017 | 0.261 [0.254, 0.268] | -0.243 |
| full-state | runs 1-4, expert per-area | bottom 10% | -0.144 | -0.043 [-0.046, -0.041] | -0.100 |
| full-state | runs 1-4, expert per-area | bottom 5% | -0.101 | -0.030 [-0.032, -0.029] | -0.070 |
| full-state | runs 1-4, expert per-area | bottom 1% | -0.035 | -0.010 [-0.011, -0.009] | -0.025 |
| full-state | runs 1-4, expert profile, far matched | top 1% | 0.066 | 0.079 [0.074, 0.085] | -0.013 |
| full-state | runs 1-4, expert profile, far matched | top 5% | 0.170 | 0.233 [0.223, 0.243] | -0.063 |
| full-state | runs 1-4, expert profile, far matched | top 10% | 0.230 | 0.334 [0.323, 0.343] | -0.104 |
| full-state | runs 1-4, expert profile, far matched | middle 80% | 0.017 | 0.086 [0.077, 0.094] | -0.069 |
| full-state | runs 1-4, expert profile, far matched | bottom 10% | -0.144 | -0.108 [-0.115, -0.101] | -0.036 |
| full-state | runs 1-4, expert profile, far matched | bottom 5% | -0.101 | -0.080 [-0.084, -0.077] | -0.020 |
| full-state | runs 1-4, expert profile, far matched | bottom 1% | -0.035 | -0.028 [-0.030, -0.026] | -0.007 |
| target only | no errors | top 1% | 0.066 | 0.020 [0.020, 0.020] | 0.046 |
| target only | no errors | top 5% | 0.170 | 0.060 [0.060, 0.060] | 0.110 |
| target only | no errors | top 10% | 0.230 | 0.089 [0.089, 0.089] | 0.140 |
| target only | no errors | middle 80% | 0.017 | -0.005 [-0.005, -0.005] | 0.022 |
| target only | no errors | bottom 10% | -0.144 | -0.088 [-0.088, -0.088] | -0.056 |
| target only | no errors | bottom 5% | -0.101 | -0.059 [-0.059, -0.059] | -0.042 |
| target only | no errors | bottom 1% | -0.035 | -0.020 [-0.020, -0.020] | -0.016 |
| target only | independent, gold per-area | top 1% | 0.066 | 0.018 [0.017, 0.020] | 0.047 |
| target only | independent, gold per-area | top 5% | 0.170 | 0.056 [0.053, 0.059] | 0.114 |
| target only | independent, gold per-area | top 10% | 0.230 | 0.085 [0.081, 0.088] | 0.145 |
| target only | independent, gold per-area | middle 80% | 0.017 | -0.005 [-0.010, -0.001] | 0.023 |
| target only | independent, gold per-area | bottom 10% | -0.144 | -0.080 [-0.082, -0.077] | -0.064 |
| target only | independent, gold per-area | bottom 5% | -0.101 | -0.052 [-0.054, -0.050] | -0.049 |
| target only | independent, gold per-area | bottom 1% | -0.035 | -0.016 [-0.017, -0.015] | -0.019 |
| target only | runs 1-4, gold per-area | top 1% | 0.066 | 0.034 [0.032, 0.037] | 0.031 |
| target only | runs 1-4, gold per-area | top 5% | 0.170 | 0.108 [0.104, 0.112] | 0.062 |
| target only | runs 1-4, gold per-area | top 10% | 0.230 | 0.166 [0.162, 0.172] | 0.063 |
| target only | runs 1-4, gold per-area | middle 80% | 0.017 | 0.116 [0.110, 0.122] | -0.099 |
| target only | runs 1-4, gold per-area | bottom 10% | -0.144 | -0.052 [-0.054, -0.050] | -0.092 |
| target only | runs 1-4, gold per-area | bottom 5% | -0.101 | -0.033 [-0.035, -0.032] | -0.067 |
| target only | runs 1-4, gold per-area | bottom 1% | -0.035 | -0.011 [-0.012, -0.010] | -0.024 |
| target only | independent, expert per-area | top 1% | 0.066 | 0.017 [0.016, 0.018] | 0.049 |
| target only | independent, expert per-area | top 5% | 0.170 | 0.052 [0.049, 0.054] | 0.118 |
| target only | independent, expert per-area | top 10% | 0.230 | 0.079 [0.076, 0.082] | 0.151 |
| target only | independent, expert per-area | middle 80% | 0.017 | -0.006 [-0.011, -0.000] | 0.023 |
| target only | independent, expert per-area | bottom 10% | -0.144 | -0.076 [-0.079, -0.072] | -0.068 |
| target only | independent, expert per-area | bottom 5% | -0.101 | -0.049 [-0.051, -0.046] | -0.052 |
| target only | independent, expert per-area | bottom 1% | -0.035 | -0.016 [-0.017, -0.014] | -0.020 |
| target only | runs 1-4, expert per-area | top 1% | 0.066 | 0.035 [0.033, 0.037] | 0.031 |
| target only | runs 1-4, expert per-area | top 5% | 0.170 | 0.111 [0.108, 0.115] | 0.059 |
| target only | runs 1-4, expert per-area | top 10% | 0.230 | 0.173 [0.168, 0.177] | 0.057 |
| target only | runs 1-4, expert per-area | middle 80% | 0.017 | 0.160 [0.153, 0.165] | -0.142 |
| target only | runs 1-4, expert per-area | bottom 10% | -0.144 | -0.043 [-0.045, -0.041] | -0.101 |
| target only | runs 1-4, expert per-area | bottom 5% | -0.101 | -0.028 [-0.029, -0.026] | -0.073 |
| target only | runs 1-4, expert per-area | bottom 1% | -0.035 | -0.009 [-0.010, -0.009] | -0.026 |
| target only | runs 1-4, expert profile, far matched | top 1% | 0.066 | 0.020 [0.020, 0.020] | 0.046 |
| target only | runs 1-4, expert profile, far matched | top 5% | 0.170 | 0.060 [0.060, 0.060] | 0.110 |
| target only | runs 1-4, expert profile, far matched | top 10% | 0.230 | 0.089 [0.089, 0.089] | 0.140 |
| target only | runs 1-4, expert profile, far matched | middle 80% | 0.017 | -0.005 [-0.005, -0.005] | 0.022 |
| target only | runs 1-4, expert profile, far matched | bottom 10% | -0.144 | -0.088 [-0.088, -0.088] | -0.056 |
| target only | runs 1-4, expert profile, far matched | bottom 5% | -0.101 | -0.059 [-0.059, -0.059] | -0.042 |
| target only | runs 1-4, expert profile, far matched | bottom 1% | -0.035 | -0.020 [-0.020, -0.020] | -0.016 |

| labeller (known order effect) | slice | mean [2.5%, 97.5%] |
|---|---|---|
| soft full-state | top 1% | 0.044 [0.041, 0.048] |
| soft full-state | top 5% | 0.132 [0.125, 0.139] |
| soft full-state | top 10% | 0.191 [0.182, 0.200] |
| soft full-state | middle 80% | 0.040 [0.031, 0.048] |
| soft full-state | bottom 10% | -0.121 [-0.127, -0.116] |
| soft full-state | bottom 5% | -0.079 [-0.084, -0.075] |
| soft full-state | bottom 1% | -0.026 [-0.028, -0.023] |
| full-state | top 1% | 0.068 [0.065, 0.074] |
| full-state | top 5% | 0.195 [0.188, 0.204] |
| full-state | top 10% | 0.275 [0.265, 0.284] |
| full-state | middle 80% | 0.037 [0.027, 0.047] |
| full-state | bottom 10% | -0.168 [-0.177, -0.160] |
| full-state | bottom 5% | -0.111 [-0.117, -0.106] |
| full-state | bottom 1% | -0.036 [-0.038, -0.034] |
| target only | top 1% | 0.028 [0.027, 0.031] |
| target only | top 5% | 0.087 [0.084, 0.091] |
| target only | top 10% | 0.132 [0.128, 0.136] |
| target only | middle 80% | 0.050 [0.044, 0.056] |
| target only | bottom 10% | -0.075 [-0.077, -0.072] |
| target only | bottom 5% | -0.049 [-0.051, -0.047] |
| target only | bottom 1% | -0.016 [-0.017, -0.015] |

## 3. Interval coverage at a known tau

Order effect by copying (gamma) set so that the true effect tau is 0.90, independent errors 0.02. Coverage of tau itself; of the estimator's own mean over replicates (how well the interval measures its estimand); and of tau after dividing the interval by the labeller's rho_wp with no order (50 replicates). Clopper-Pearson intervals.

| labeller | gamma | rho_wp with no order | rho_wp mean (sd) | interval | covers tau | covers the mean | covers tau, calibrated | mean width |
|---|---|---|---|---|---|---|---|---|
| soft full-state | 0.1281 | 0.993 | 0.890 (0.009) | percentile | 0.84 [0.79, 0.89] | 0.98 [0.95, 0.99] | 0.95 [0.92, 0.98] | 0.037 |
| soft full-state | 0.1281 | 0.993 | 0.890 (0.009) | BCa | 0.82 [0.77, 0.87] | 0.97 [0.94, 0.99] | 0.94 [0.90, 0.97] | 0.037 |
| soft full-state | 0.1281 | 0.993 | 0.890 (0.009) | log Wald | 0.85 [0.79, 0.90] | 0.98 [0.95, 0.99] | 0.95 [0.92, 0.98] | 0.037 |
| full-state | 0.1750 | 0.970 | 0.856 (0.010) | percentile | 0.06 [0.03, 0.10] | 0.99 [0.96, 1.00] | 0.82 [0.76, 0.87] | 0.051 |
| full-state | 0.1750 | 0.970 | 0.856 (0.010) | BCa | 0.04 [0.02, 0.08] | 0.99 [0.96, 1.00] | 0.81 [0.75, 0.87] | 0.051 |
| full-state | 0.1750 | 0.970 | 0.856 (0.010) | log Wald | 0.06 [0.03, 0.10] | 0.99 [0.96, 1.00] | 0.81 [0.75, 0.87] | 0.051 |
| target only | 0.1223 | 1.003 | 0.893 (0.005) | percentile | 0.90 [0.85, 0.94] | 0.99 [0.97, 1.00] | 0.76 [0.69, 0.82] | 0.025 |
| target only | 0.1223 | 1.003 | 0.893 (0.005) | BCa | 0.90 [0.84, 0.93] | 0.99 [0.97, 1.00] | 0.76 [0.69, 0.81] | 0.025 |
| target only | 0.1223 | 1.003 | 0.893 (0.005) | log Wald | 0.90 [0.85, 0.94] | 1.00 [0.98, 1.00] | 0.78 [0.71, 0.83] | 0.025 |

## 4. Breakdown point

Smallest share of consensus-labelled steps whose relabelling brings rho_wp to the target. Lower: sum of per-step bounds; upper: greedy relabelling (checked by recomputing rho_wp). Upper interval: 500 proof bootstrap draws along the same greedy order.

| target | errors allowed at | steps there | need (A - tF) | lower | upper [95% CI] | proofs touched | check rho_wp |
|---|---|---|---|---|---|---|---|
| rho_wp = 1 | any step | 91050 | 550.8 | 0.10% (95) | 0.14% [0.10%, 0.18%] (125) | 122 | 1.000 |
| rho_wp = 1 | steps with a judge confidence below 0.7 | 62899 | 550.8 | 0.11% (100) | 0.14% (131) | 128 | 1.000 |
| rho_wp = 1 | steps the judges disagree on, or next to one | 19207 | 550.8 | 0.15% (138) | 0.19% (174) | 161 | 1.000 |
| rho_wp = 0.957 (calibrated 1) | any step | 91050 | 320.8 | 0.05% (50) | 0.07% [0.04%, 0.11%] (63) | 62 | 0.957 |
| rho_wp = 0.957 (calibrated 1) | steps with a judge confidence below 0.7 | 62899 | 320.8 | 0.06% (52) | 0.07% (66) | 65 | 0.957 |
| rho_wp = 0.957 (calibrated 1) | steps the judges disagree on, or next to one | 19207 | 320.8 | 0.08% (73) | 0.10% (90) | 88 | 0.957 |

Structured counterpart: share of steps in error runs of 1 to 4, shaped like the per-area profile, at which a no-order labeller's mean rho_wp (30 replicates per point, linear interpolation) reaches the judges' 0.897.

| profile | labeller | rho_wp without errors | error share reaching the judges |
|---|---|---|---|
| gold | soft full-state | 0.995 | 1.87% |
| gold | full-state | 0.957 | 0.55% |
| gold | target only | 1.003 | 4.22% |
| expert | soft full-state | 0.995 | 1.86% |
| expert | full-state | 0.957 | 0.54% |
| expert | target only | 1.003 | 4.29% |

Total time 220 s.

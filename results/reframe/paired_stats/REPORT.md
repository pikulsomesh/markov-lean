# Paired goal-tree contrasts and the no-order reference by shift share

`PYTHONPATH=src python -m markov_lean.paired_stats tree|shift|report`. CPU only, existing data, no API call.

## Part 1: paired goal-tree contrasts between reading contexts

Tree-edge ratio: within-proof matched ratio of area switches on goal-tree edges against pairs 3 to 10 tree edges apart (same proof and goal-similarity cell), as in `tree_edges`. Calibrated: that ratio over the same ratio of the goal-only classifier trained on the same context's labels. Contrasts use the proofs common to both contexts and one set of proof resamples for both sides (paired); 95% percentile intervals.

Set `de`: 2000 proofs, 2000 resamples, seed 0; tree-edge pairs identical in every context: True.

Set `abc`: 2114 proofs, 2000 resamples, seed 0; tree-edge pairs identical in every context: True.

| set | context | tree edges | ratio [95%] | calibrated [95%] |
|---|---|---:|---|---|
| de | A, whole proof | 26,151 | 0.694 [0.660, 0.729] | 0.728 [0.660, 0.804] |
| de | B, goal and statement | 26,151 | 0.919 [0.864, 0.971] | 0.939 [0.838, 1.046] |
| de | C, goal only | 26,151 | 0.964 [0.904, 1.030] | 0.973 [0.868, 1.099] |
| de | D, goal and neighbouring goals | 26,151 | 0.855 [0.813, 0.896] | 0.928 [0.834, 1.037] |
| de | E, goal and cited lemma names | 26,151 | 0.953 [0.899, 1.013] | 0.950 [0.854, 1.064] |
| abc | A, whole proof | 26,209 | 0.693 [0.659, 0.729] | 0.728 [0.664, 0.799] |
| abc | B, goal and statement | 26,209 | 0.918 [0.868, 0.971] | 0.943 [0.844, 1.048] |
| abc | C, goal only | 26,209 | 0.964 [0.908, 1.028] | 0.961 [0.864, 1.068] |

| set | whole over / minus | ratio: A / X | A - X | calibrated: A / X | A - X |
|---|---|---|---|---|---|
| de | B, goal and statement | 0.755 [0.702, 0.814] | -0.225 [-0.284, -0.163] | 0.775 [0.679, 0.887] | -0.211 [-0.328, -0.098] |
| de | C, goal only | 0.719 [0.667, 0.775] | -0.271 [-0.341, -0.209] | 0.747 [0.650, 0.854] | -0.246 [-0.375, -0.130] |
| de | D, goal and neighbouring goals | 0.811 [0.763, 0.861] | -0.161 [-0.209, -0.116] | 0.784 [0.688, 0.896] | -0.200 [-0.315, -0.089] |
| de | E, goal and cited lemma names | 0.728 [0.676, 0.781] | -0.259 [-0.324, -0.200] | 0.766 [0.664, 0.875] | -0.223 [-0.351, -0.111] |
| abc | B, goal and statement | 0.755 [0.703, 0.809] | -0.225 [-0.284, -0.167] | 0.771 [0.677, 0.880] | -0.216 [-0.334, -0.101] |
| abc | C, goal only | 0.719 [0.667, 0.776] | -0.271 [-0.337, -0.207] | 0.757 [0.661, 0.870] | -0.234 [-0.355, -0.115] |

## Part 2: the no-order reference by off-by-one shift share

`no_order_null`'s replicate with the error settings of its Part 3 and the share of labels shifted one step early set to each value below (no late shift). 200 replicates per labeller, setting and share (one for a deterministic labeller with no errors and no shift), seed 0. Cells: mean rho_wp (all three measures) over replicates; range = lowest to highest of the three labellers' means. Error settings (eps, pi): none 0.0000, 0.000; weakest 0.0654, 0.000; central 0.0965, 0.039; strongest 0.1853, 0.144.

| errors | shift | soft full-state | full-state | target only | range of means | replicates, 2.5% to 97.5% |
|---|---|---|---|---|---|---|
| none | 0.000 | 0.992 | 0.957 | 1.003 | 0.957 to 1.003 | 0.957 to 1.010 |
| none | 0.020 | 0.973 | 0.940 | 0.984 | 0.940 to 0.984 | 0.933 to 0.990 |
| none | 0.046 | 0.951 | 0.920 | 0.959 | 0.920 to 0.959 | 0.910 to 0.969 |
| none | 0.075 | 0.924 | 0.897 | 0.933 | 0.897 to 0.933 | 0.885 to 0.941 |
| none | 0.100 | 0.904 | 0.879 | 0.912 | 0.879 to 0.912 | 0.866 to 0.923 |
| none | 0.150 | 0.866 | 0.843 | 0.871 | 0.843 to 0.871 | 0.824 to 0.885 |
| none | 0.200 | 0.832 | 0.810 | 0.832 | 0.810 to 0.832 | 0.792 to 0.851 |
| weakest | 0.000 | 0.996 | 0.983 | 1.002 | 0.983 to 1.002 | 0.966 to 1.011 |
| weakest | 0.020 | 0.976 | 0.966 | 0.983 | 0.966 to 0.983 | 0.947 to 0.992 |
| weakest | 0.046 | 0.952 | 0.944 | 0.958 | 0.944 to 0.958 | 0.925 to 0.968 |
| weakest | 0.075 | 0.928 | 0.919 | 0.933 | 0.919 to 0.933 | 0.898 to 0.942 |
| weakest | 0.100 | 0.908 | 0.899 | 0.911 | 0.899 to 0.911 | 0.881 to 0.923 |
| weakest | 0.150 | 0.869 | 0.860 | 0.871 | 0.860 to 0.871 | 0.842 to 0.884 |
| weakest | 0.200 | 0.835 | 0.827 | 0.833 | 0.827 to 0.835 | 0.808 to 0.851 |
| central | 0.000 | 0.976 | 0.963 | 0.989 | 0.963 to 0.989 | 0.947 to 0.997 |
| central | 0.020 | 0.959 | 0.945 | 0.970 | 0.945 to 0.970 | 0.928 to 0.979 |
| central | 0.046 | 0.935 | 0.924 | 0.946 | 0.924 to 0.946 | 0.909 to 0.954 |
| central | 0.075 | 0.911 | 0.898 | 0.921 | 0.898 to 0.921 | 0.884 to 0.930 |
| central | 0.100 | 0.892 | 0.880 | 0.901 | 0.880 to 0.901 | 0.865 to 0.910 |
| central | 0.150 | 0.854 | 0.844 | 0.861 | 0.844 to 0.861 | 0.829 to 0.872 |
| central | 0.200 | 0.822 | 0.812 | 0.825 | 0.812 to 0.825 | 0.795 to 0.836 |
| strongest | 0.000 | 0.908 | 0.887 | 0.933 | 0.887 to 0.933 | 0.874 to 0.941 |
| strongest | 0.020 | 0.891 | 0.871 | 0.916 | 0.871 to 0.916 | 0.859 to 0.927 |
| strongest | 0.046 | 0.871 | 0.852 | 0.894 | 0.852 to 0.894 | 0.839 to 0.904 |
| strongest | 0.075 | 0.850 | 0.832 | 0.871 | 0.832 to 0.871 | 0.821 to 0.881 |
| strongest | 0.100 | 0.832 | 0.815 | 0.853 | 0.815 to 0.853 | 0.802 to 0.862 |
| strongest | 0.150 | 0.801 | 0.785 | 0.819 | 0.785 to 0.819 | 0.774 to 0.829 |
| strongest | 0.200 | 0.773 | 0.758 | 0.787 | 0.758 to 0.787 | 0.744 to 0.795 |

Largest Monte Carlo standard error of a mean: 0.0007. Observed consensus rho_wp 0.897 [0.874, 0.919].

Shift share at which the mean reaches each target (linear between grid points; n/a: not reached by 0.20):

| errors | target | low end of range | high end (all three) | soft full-state | full-state | target only |
|---|---|---|---|---|---|---|
| none | 0.900 | 0.071 | 0.114 | 0.105 | 0.071 | 0.114 |
| none | 0.897 | 0.075 | 0.118 | 0.109 | 0.075 | 0.118 |
| weakest | 0.900 | 0.098 | 0.114 | 0.110 | 0.098 | 0.114 |
| weakest | 0.897 | 0.102 | 0.118 | 0.114 | 0.102 | 0.118 |
| central | 0.900 | 0.073 | 0.101 | 0.089 | 0.073 | 0.101 |
| central | 0.897 | 0.077 | 0.105 | 0.093 | 0.077 | 0.105 |
| strongest | 0.900 | 0.000 | 0.039 | 0.010 | 0.000 | 0.039 |
| strongest | 0.897 | 0.000 | 0.043 | 0.013 | 0.000 | 0.043 |

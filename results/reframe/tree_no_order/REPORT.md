# No-order range for goal-tree relations

The calibrated no-order simulation of `no_order_null` (goal-only content, error runs along the trace, off-by-one shifts; Claude consensus calibration), read on the goal-tree relations of `tree_edges` with the same trees, pairs and cells. A sensitivity analysis: it asks how far label errors at measured rates can move each ratio below 1 with no order effect. No API call; existing labels only.

Command: `PYTHONPATH=src python -m markov_lean.tree_no_order --out results/reframe/tree_no_order --reps 1000 --jobs 4 --n-boot 1000 --seed 0`

91050 consensus-labelled steps in 7781 proofs. 1000 replicates per labeller and setting (one for the deterministic labellers without errors), seed 0; 1000 bootstrap resamples over proofs for the observed intervals; 727 s.

Calibration: error share central 0.0965, range 0.065 to 0.185; persistence pi central 0.039, range 0 to 0.144; off-by-one shift central 0.046 early, open up to 0.202 early or 0.103 late.

## Summary

| statistic | observed [95%] | central mean | drawn mean | drawn 2.5% to 97.5% | strongest mean | full range | drawn reps at or below observed |
|---|---|---|---|---|---|---|---|
| tree edges (A and B) | 0.680 [0.653, 0.709] | 0.936 to 0.960 | 0.910 to 0.938 | 0.846 to 0.989 | 0.833 to 0.853 | 0.816 to 1.015 | 0.000 to 0.000 |
| siblings (C) | 0.909 [0.873, 0.945] | 0.968 to 0.999 | 0.967 to 0.993 | 0.928 to 1.018 | 0.960 to 0.981 | 0.922 to 1.031 | 0.000 to 0.002 |
| trace-adjacent, not a tree edge (F) | 0.984 [0.963, 1.006] | 0.947 to 0.964 | 0.913 to 0.937 | 0.835 to 0.991 | 0.812 to 0.843 | 0.798 to 1.012 | 0.944 to 0.989 |
| trace rho_wp (adjacent against 3 to 10 positions apart) | 0.897 [0.874, 0.919] | 0.922 to 0.946 | 0.879 to 0.909 | 0.784 to 0.984 | 0.757 to 0.786 | 0.744 to 1.013 | 0.362 to 0.621 |

Central: point estimates; drawn: eps and pi uniform over their ranges, a shift direction w.p. 1/2 and its share uniform up to the open bound; strongest: highest error share, highest pi, largest open early shift; full range: lowest 2.5% to highest 97.5% quantile over the three labellers and the four settings (weakest, central, strongest, drawn).

## By labeller and setting

| setting | labeller | eps | pi | early / late | tree edges (A and B) | siblings (C) | trace-adjacent, not a tree edge (F) | trace rho_wp (adjacent against 3 to 10 positions apart) |
|---|---|---|---|---|---|---|---|---|
| no errors | sampled | 0.000 | 0.000 | 0.000 / 0.000 | 0.982 [0.956, 1.010] | 0.989 [0.951, 1.027] | 0.995 [0.978, 1.012] | 0.992 [0.974, 1.009] |
| no errors | argmax | 0.000 | 0.000 | 0.000 / 0.000 | 0.912 [0.912, 0.912] | 0.906 [0.906, 0.906] | 0.986 [0.986, 0.986] | 0.957 [0.957, 0.957] |
| no errors | target | 0.000 | 0.000 | 0.000 / 0.000 | 0.998 [0.998, 0.998] | 1.005 [1.005, 1.005] | 1.004 [1.004, 1.004] | 1.003 [1.003, 1.003] |
| weakest | sampled | 0.065 | 0.000 | 0.000 / 0.000 | 0.991 [0.968, 1.015] | 0.995 [0.961, 1.031] | 0.997 [0.981, 1.012] | 0.996 [0.980, 1.013] |
| weakest | argmax | 0.065 | 0.000 | 0.000 / 0.000 | 0.971 [0.943, 0.999] | 0.965 [0.922, 1.006] | 0.995 [0.978, 1.011] | 0.985 [0.967, 1.003] |
| weakest | target | 0.065 | 0.000 | 0.000 / 0.000 | 0.999 [0.987, 1.010] | 1.004 [0.987, 1.020] | 1.003 [0.997, 1.009] | 1.002 [0.995, 1.011] |
| central | sampled | 0.097 | 0.039 | 0.046 / 0.000 | 0.952 [0.931, 0.974] | 0.989 [0.956, 1.024] | 0.952 [0.937, 0.967] | 0.935 [0.920, 0.950] |
| central | argmax | 0.097 | 0.039 | 0.046 / 0.000 | 0.936 [0.912, 0.960] | 0.968 [0.932, 1.008] | 0.947 [0.930, 0.964] | 0.922 [0.906, 0.940] |
| central | target | 0.097 | 0.039 | 0.046 / 0.000 | 0.960 [0.947, 0.974] | 0.999 [0.980, 1.017] | 0.964 [0.957, 0.972] | 0.946 [0.936, 0.955] |
| strongest | sampled | 0.185 | 0.144 | 0.202 / 0.000 | 0.847 [0.831, 0.864] | 0.970 [0.945, 0.998] | 0.822 [0.810, 0.836] | 0.772 [0.761, 0.784] |
| strongest | argmax | 0.185 | 0.144 | 0.202 / 0.000 | 0.833 [0.816, 0.852] | 0.960 [0.933, 0.989] | 0.812 [0.798, 0.827] | 0.757 [0.744, 0.769] |
| strongest | target | 0.185 | 0.144 | 0.202 / 0.000 | 0.853 [0.840, 0.867] | 0.981 [0.962, 0.998] | 0.843 [0.834, 0.852] | 0.786 [0.777, 0.796] |
| drawn | sampled | 0.126 | 0.071 | 0.045 / 0.028 | 0.929 [0.867, 0.983] | 0.985 [0.952, 1.018] | 0.923 [0.850, 0.986] | 0.898 [0.809, 0.976] |
| drawn | argmax | 0.126 | 0.073 | 0.052 / 0.024 | 0.910 [0.846, 0.973] | 0.967 [0.928, 1.001] | 0.913 [0.835, 0.979] | 0.879 [0.784, 0.964] |
| drawn | target | 0.123 | 0.071 | 0.050 / 0.026 | 0.938 [0.874, 0.989] | 0.993 [0.972, 1.013] | 0.937 [0.869, 0.991] | 0.909 [0.818, 0.984] |
| central, no shift | sampled | 0.097 | 0.039 | 0.000 / 0.000 | 0.980 [0.958, 1.000] | 0.994 [0.961, 1.028] | 0.985 [0.970, 0.999] | 0.977 [0.963, 0.992] |
| central, no shift | argmax | 0.097 | 0.039 | 0.000 / 0.000 | 0.961 [0.938, 0.985] | 0.971 [0.935, 1.007] | 0.978 [0.962, 0.994] | 0.963 [0.946, 0.979] |
| central, no shift | target | 0.097 | 0.039 | 0.000 / 0.000 | 0.990 [0.978, 1.003] | 1.002 [0.983, 1.020] | 0.995 [0.988, 1.003] | 0.989 [0.980, 0.998] |
| central shift only | sampled | 0.000 | 0.000 | 0.046 / 0.000 | 0.956 [0.931, 0.981] | 0.984 [0.945, 1.022] | 0.962 [0.945, 0.982] | 0.949 [0.931, 0.967] |
| central shift only | argmax | 0.000 | 0.000 | 0.046 / 0.000 | 0.891 [0.876, 0.905] | 0.906 [0.886, 0.923] | 0.957 [0.947, 0.967] | 0.919 [0.909, 0.930] |
| central shift only | target | 0.000 | 0.000 | 0.046 / 0.000 | 0.967 [0.959, 0.974] | 1.002 [0.993, 1.010] | 0.974 [0.969, 0.978] | 0.959 [0.954, 0.965] |

## Notes

- Errors and shifts are laid along the printed trace (as in no_order_null), not along the tree: a whole-proof judge reads the trace, so this is the error process the trace envelope already assumes. Error runs that follow the tree instead (carry-forward from a goal to the goals it produces) are not modelled.
- The trace rho_wp row uses the goal-tree module's cells (quantile edges fixed on the trace pairs) and so differs slightly from no_order_null's values; it is a check, not a replacement.
- The goal-only labellers already give tree edges a ratio below 1 without errors (the no-errors rows): neighbouring goals in the tree look alike beyond the similarity cells.

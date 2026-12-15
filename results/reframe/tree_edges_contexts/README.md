# Goal-tree edges in three reading contexts (Claude Haiku 5.5, 2,114 proofs)

`PYTHONPATH=src python -m markov_lean.tree_edges_contexts` (500 bootstrap resamples over proofs, 50 relabel
permutations, 10 random topological orders, seed 0). No API call. Same proofs, steps, goal trees, reference pairs and
goal-only classifier in every run; only Haiku's labels change. Full reports in each subdirectory; `summary.csv` holds
the rows below.

| context | tree-edge pairs | matched ratio [95%] | calibrated [95%] | observed over relabel null [95%] |
|---|---:|---|---|---|
| A, whole proof | 28,429 | 0.682 [0.651, 0.715] | 0.749 [0.683, 0.816] | 0.915 [0.893, 0.936] |
| B, one goal, statement shown | 26,209 | 0.918 [0.869, 0.970] | 0.943 [0.837, 1.048] | 0.974 [0.948, 1.000] |
| C, one goal, name and statement hidden | 26,209 | 0.964 [0.911, 1.026] | 0.961 [0.856, 1.063] | 1.003 [0.977, 1.028] |

Reading: the runs on goal-tree edges that whole-proof labels show (0.68) mostly disappear when the same judge labels
one goal at a time. With the statement shown a small effect may remain (0.92, interval below 1; calibrated interval
includes 1); with name and statement hidden the ratio is at the level of the goal-only classifier and of the relabel
null. Like the trace ratio, the tree-edge ratio depends on the labeller's reading context.

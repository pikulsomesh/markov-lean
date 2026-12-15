# Goal-tree edges in five reading contexts (Claude Haiku 5.5, 2,000 proofs)

`PYTHONPATH=src python -m markov_lean.tree_edges_contexts --set de` (500 bootstrap resamples over proofs, 50 relabel
permutations, 10 random topological orders, seed 0). No API call. The 2,000 proofs are those Haiku labelled in
contexts D and E (`data/repro/claude_contexts`); A to C are restricted to the same proofs. Same steps, goal trees,
reference pairs and goal-only classifier in every run; only Haiku's labels change. Full reports in each
subdirectory; `summary.csv` holds the rows below. `results/reframe/tree_edges_contexts` is the same analysis for A to
C on all 2,114 one-goal proofs.

| context | tree-edge pairs | matched ratio [95%] | calibrated [95%] | observed over relabel null [95%] |
|---|---:|---|---|---|
| A, whole proof | 26,151 | 0.694 [0.661, 0.729] | 0.728 [0.660, 0.803] | 0.920 [0.897, 0.944] |
| B, one goal, statement shown | 26,151 | 0.919 [0.862, 0.971] | 0.939 [0.831, 1.051] | 0.975 [0.950, 1.000] |
| C, one goal, name and statement hidden | 26,151 | 0.964 [0.909, 1.039] | 0.973 [0.869, 1.098] | 0.998 [0.973, 1.024] |
| D, goal with the previous and next goal | 26,151 | 0.855 [0.812, 0.897] | 0.928 [0.833, 1.040] | 0.955 [0.933, 0.976] |
| E, one goal with cited lemma names | 26,151 | 0.953 [0.899, 1.011] | 0.950 [0.849, 1.055] | 0.997 [0.970, 1.026] |

Reading: neighbouring goals (D) put the matched ratio between whole-proof and one-goal labels (0.86 against 0.69
and 0.96), and below the relabel null; after the classifier calibration the interval includes 1. Cited lemma names
(E) leave the ratio where one goal alone puts it.

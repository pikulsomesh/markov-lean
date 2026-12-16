# Haiku with the whole proof in view, one step per request, against its other contexts

Command: `PYTHONPATH=src python -m markov_lean.haiku_proof_view_compare --out results/reframe/haiku_proof_view --n-boot 2000 --seed 0 --tree`. No API call. 95% percentile bootstrap intervals over proofs (2000 resamples, seed 0); cells: all three goal-similarity measures.

- Run: 28,025 requests, $15.83 (`data/repro/claude_proof_view/summary.json`); 1,921 proofs labelled, of which 95 were dropped by the trim after the pilot and keep only pilot steps; they are left out. 1,826 proofs labelled in full.
- Echo: 0 of 28,025 answers wrote back a step other than the one asked (0.00%), 0 wrote back none; each label is kept at the asked step (proof_view.parse_answer); the written-back step and its offset in the shown proof are stored beside it and not used to move the label.

- `proof_view`: whole proof, one step per request; 27,869 steps on the covered proofs (data/repro/claude_proof_view/labels.parquet)
- `whole`: whole proof, all labels in one answer (haiku/A); 27,869 steps on the covered proofs (pilot_judge_labels.parquet)
- `statement`: one goal, statement shown (haiku/B); 27,869 steps on the covered proofs (claude_one_goal/labels.parquet)
- `goal`: one goal, name and statement hidden (haiku/C); 27,869 steps on the covered proofs (claude_one_goal/labels.parquet)
- `whole_nobk`: whole proof, all labels in one answer, no bookkeeping line (haiku/A-nobk); 27,869 steps on the covered proofs (claude_one_goal/labels.parquet)

## Each labelling on the 27,869 steps all of them labelled

| labelling | proofs | steps | share of proofs with a switch | rho_wp (all three cells) |
|---|---|---|---|---|
| proof_view | 1,826 | 27,869 | 0.404 [0.382, 0.427] | 0.907 [0.869, 0.951] |
| whole | 1,826 | 27,869 | 0.598 [0.576, 0.620] | 0.857 [0.827, 0.888] |
| statement | 1,826 | 27,869 | 0.449 [0.428, 0.472] | 0.988 [0.948, 1.029] |
| goal | 1,826 | 27,869 | 0.412 [0.391, 0.435] | 1.022 [0.982, 1.066] |
| whole_nobk | 1,826 | 27,869 | 0.590 [0.567, 0.613] | 0.864 [0.834, 0.893] |

## Pairs, on the same steps

| a | b | agreement | kappa | rho_wp a | rho_wp b | a / b | switch share a - b |
|---|---|---|---|---|---|---|---|
| proof_view | whole | 0.748 [0.734, 0.761] | 0.706 [0.691, 0.720] | 0.907 [0.869, 0.951] | 0.857 [0.827, 0.888] | 1.059 [1.002, 1.123] | -0.194 [-0.219, -0.169] |
| proof_view | statement | 0.838 [0.827, 0.849] | 0.808 [0.796, 0.821] | 0.907 [0.869, 0.951] | 0.988 [0.948, 1.029] | 0.919 [0.870, 0.972] | -0.045 [-0.065, -0.025] |
| proof_view | goal | 0.837 [0.826, 0.848] | 0.807 [0.794, 0.819] | 0.907 [0.869, 0.951] | 1.022 [0.982, 1.066] | 0.888 [0.838, 0.942] | -0.008 [-0.028, 0.013] |
| proof_view | whole_nobk | 0.739 [0.726, 0.753] | 0.698 [0.682, 0.712] | 0.907 [0.869, 0.951] | 0.864 [0.834, 0.893] | 1.051 [0.996, 1.112] | -0.186 [-0.209, -0.161] |
| whole | statement | 0.736 [0.723, 0.749] | 0.694 [0.679, 0.708] | 0.857 [0.827, 0.888] | 0.988 [0.948, 1.029] | 0.868 [0.820, 0.915] | 0.149 [0.124, 0.173] |
| whole | goal | 0.722 [0.708, 0.736] | 0.678 [0.662, 0.693] | 0.857 [0.827, 0.888] | 1.022 [0.982, 1.066] | 0.838 [0.796, 0.882] | 0.186 [0.160, 0.212] |
| whole | whole_nobk | 0.842 [0.832, 0.852] | 0.819 [0.807, 0.830] | 0.857 [0.827, 0.888] | 0.864 [0.834, 0.893] | 0.992 [0.957, 1.030] | 0.008 [-0.009, 0.027] |
| statement | goal | 0.860 [0.851, 0.870] | 0.836 [0.825, 0.846] | 0.988 [0.948, 1.029] | 1.022 [0.982, 1.066] | 0.966 [0.916, 1.018] | 0.037 [0.019, 0.054] |
| statement | whole_nobk | 0.733 [0.720, 0.746] | 0.691 [0.677, 0.706] | 0.988 [0.948, 1.029] | 0.864 [0.834, 0.893] | 1.144 [1.086, 1.205] | -0.141 [-0.164, -0.116] |
| goal | whole_nobk | 0.715 [0.701, 0.728] | 0.671 [0.656, 0.685] | 1.022 [0.982, 1.066] | 0.864 [0.834, 0.893] | 1.184 [1.126, 1.248] | -0.177 [-0.203, -0.152] |

## Matched adjacent and far switch rates

Same matched adjacent pairs for every labelling (the cells depend on the goals only). Differences are reference minus other; the two log parts add to log rho_wp(reference) - log rho_wp(other).

| reference | other | adjacent, reference | adjacent, other | far, reference | far, other | adjacent diff (pp) | far diff (pp) | dlog rho from adjacent | dlog rho from far |
|---|---|---|---|---|---|---|---|---|---|
| whole | proof_view | 22.6% [21.4, 24.0] | 14.1% [12.9, 15.4] | 26.4% [24.9, 28.0] | 15.6% [14.1, 17.0] | 8.5% [7.1, 10.0] | 10.8% [9.2, 12.5] | 0.472 [0.383, 0.561] | -0.529 [-0.618, -0.447] |
| whole | statement | 22.6% [21.4, 24.0] | 16.4% [15.0, 17.7] | 26.4% [24.9, 28.0] | 16.6% [15.1, 18.0] | 6.3% [4.7, 7.9] | 9.8% [8.1, 11.6] | 0.324 [0.238, 0.414] | -0.466 [-0.560, -0.379] |
| whole | goal | 22.6% [21.4, 24.0] | 15.6% [14.3, 17.0] | 26.4% [24.9, 28.0] | 15.2% [13.9, 16.6] | 7.1% [5.5, 8.6] | 11.2% [9.4, 13.0] | 0.374 [0.286, 0.466] | -0.550 [-0.642, -0.456] |
| whole | whole_nobk | 22.6% [21.4, 24.0] | 23.9% [22.5, 25.3] | 26.4% [24.9, 28.0] | 27.7% [26.1, 29.4] | -1.3% [-2.4, -0.3] | -1.3% [-2.6, -0.0] | -0.056 [-0.101, -0.011] | 0.048 [0.001, 0.098] |
| whole_nobk | proof_view | 23.9% [22.5, 25.3] | 14.1% [12.9, 15.4] | 27.7% [26.1, 29.4] | 15.6% [14.1, 17.0] | 9.8% [8.3, 11.3] | 12.1% [10.4, 14.0] | 0.528 [0.443, 0.618] | -0.577 [-0.673, -0.494] |

## Goal-tree edges on the covered proofs

`tree_edges.run` per labelling (500 resamples, 50 relabel permutations, 10 random topological orders, seed 0), as `tree_edges_contexts --set de`.

| labelling | tree-edge pairs | matched ratio | calibrated | observed over relabel null |
|---|---|---|---|---|
| proof_view | 23,872 | 0.844 [0.797, 0.900] | 0.850 [0.755, 0.960] | 0.970 [0.943, 0.995] |
| whole | 23,872 | 0.704 [0.669, 0.745] | 0.726 [0.648, 0.809] | 0.922 [0.895, 0.948] |
| statement | 23,872 | 0.914 [0.857, 0.973] | 0.942 [0.825, 1.061] | 0.969 [0.941, 0.995] |
| goal | 23,872 | 0.971 [0.918, 1.038] | 1.012 [0.906, 1.152] | 0.997 [0.970, 1.025] |
| whole_nobk | 23,872 | 0.712 [0.675, 0.750] | 0.705 [0.636, 0.786] | 0.911 [0.889, 0.932] |

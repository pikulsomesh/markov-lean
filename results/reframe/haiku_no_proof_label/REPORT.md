# Haiku without the proof-level label, against its other labellings

Command: `PYTHONPATH=src python -m markov_lean.haiku_no_proof_label_compare --out results/reframe/haiku_no_proof_label --n-boot 2000 --seed 0`. No API call. 95% percentile bootstrap intervals over proofs (2000 resamples, seed 0); cells: all three goal-similarity measures.

- Run: 4,000 requests, $1.89 (`data/repro/claude_no_proof_label/summary.json`); 2,000 proofs labelled by both calls; 1,826 of them also labelled in full by the proof-view run and used here.

- `no_pl`: whole proof, all labels in one answer, no proof-level label (call 1); 27,869 steps on these proofs (data/repro/claude_no_proof_label/labels.parquet)
- `no_pl_r2`: the same request, call 2; 27,868 steps on these proofs (data/repro/claude_no_proof_label/labels.parquet)
- `whole_nobk`: whole proof, all labels in one answer, proof-level label asked (no bookkeeping line) (haiku/A-nobk); 27,869 steps on these proofs (claude_one_goal/labels.parquet)
- `whole`: whole proof, production prompt (haiku/A); 27,869 steps on these proofs (pilot_judge_labels.parquet)
- `proof_view`: whole proof, one step per request; 27,869 steps on these proofs (data/repro/claude_proof_view/labels.parquet)
- `goal`: one goal, name and statement hidden (haiku/C); 27,869 steps on these proofs (claude_one_goal/labels.parquet)

## Each labelling on the 27,868 steps all of them labelled

| labelling | proofs | steps | share of proofs with a switch | rho_wp (all three cells) |
|---|---|---|---|---|
| no_pl | 1,826 | 27,868 | 0.582 [0.560, 0.604] | 0.854 [0.825, 0.884] |
| no_pl_r2 | 1,826 | 27,868 | 0.566 [0.544, 0.589] | 0.854 [0.822, 0.884] |
| whole_nobk | 1,826 | 27,868 | 0.590 [0.567, 0.613] | 0.864 [0.835, 0.893] |
| whole | 1,826 | 27,868 | 0.598 [0.576, 0.620] | 0.857 [0.827, 0.888] |
| proof_view | 1,826 | 27,868 | 0.404 [0.382, 0.427] | 0.907 [0.869, 0.951] |
| goal | 1,826 | 27,868 | 0.412 [0.391, 0.435] | 1.023 [0.983, 1.067] |

## Pairs, on the same steps

| a | b | agreement | kappa | rho_wp a | rho_wp b | a / b | switch share a - b |
|---|---|---|---|---|---|---|---|
| no_pl | no_pl_r2 | 0.891 [0.883, 0.900] | 0.876 [0.866, 0.885] | 0.854 [0.825, 0.884] | 0.854 [0.822, 0.884] | 1.000 [0.972, 1.031] | 0.016 [0.001, 0.030] |
| no_pl | whole_nobk | 0.854 [0.844, 0.863] | 0.833 [0.822, 0.844] | 0.854 [0.825, 0.884] | 0.864 [0.835, 0.893] | 0.988 [0.958, 1.021] | -0.008 [-0.025, 0.010] |
| no_pl | whole | 0.842 [0.832, 0.853] | 0.819 [0.807, 0.831] | 0.854 [0.825, 0.884] | 0.857 [0.827, 0.888] | 0.997 [0.962, 1.033] | -0.016 [-0.033, 0.001] |
| no_pl | proof_view | 0.748 [0.735, 0.761] | 0.707 [0.693, 0.722] | 0.854 [0.825, 0.884] | 0.907 [0.869, 0.951] | 0.942 [0.889, 0.995] | 0.178 [0.153, 0.201] |
| no_pl | goal | 0.731 [0.718, 0.744] | 0.689 [0.675, 0.704] | 0.854 [0.825, 0.884] | 1.023 [0.983, 1.067] | 0.835 [0.792, 0.880] | 0.170 [0.144, 0.194] |
| no_pl_r2 | whole_nobk | 0.858 [0.848, 0.868] | 0.838 [0.826, 0.848] | 0.854 [0.822, 0.884] | 0.864 [0.835, 0.893] | 0.988 [0.958, 1.022] | -0.024 [-0.041, -0.006] |
| no_pl_r2 | whole | 0.844 [0.834, 0.854] | 0.821 [0.810, 0.832] | 0.854 [0.822, 0.884] | 0.857 [0.827, 0.888] | 0.996 [0.960, 1.034] | -0.032 [-0.051, -0.013] |
| no_pl_r2 | proof_view | 0.757 [0.743, 0.769] | 0.717 [0.702, 0.731] | 0.854 [0.822, 0.884] | 0.907 [0.869, 0.951] | 0.941 [0.890, 0.997] | 0.162 [0.137, 0.186] |
| no_pl_r2 | goal | 0.735 [0.722, 0.748] | 0.693 [0.678, 0.708] | 0.854 [0.822, 0.884] | 1.023 [0.983, 1.067] | 0.835 [0.792, 0.878] | 0.154 [0.129, 0.179] |
| whole_nobk | whole | 0.842 [0.832, 0.852] | 0.819 [0.807, 0.830] | 0.864 [0.835, 0.893] | 0.857 [0.827, 0.888] | 1.008 [0.971, 1.046] | -0.008 [-0.027, 0.009] |
| whole_nobk | proof_view | 0.739 [0.726, 0.753] | 0.698 [0.682, 0.712] | 0.864 [0.835, 0.893] | 0.907 [0.869, 0.951] | 0.953 [0.900, 1.006] | 0.186 [0.161, 0.209] |
| whole_nobk | goal | 0.715 [0.701, 0.728] | 0.671 [0.656, 0.685] | 0.864 [0.835, 0.893] | 1.023 [0.983, 1.067] | 0.845 [0.801, 0.888] | 0.177 [0.152, 0.203] |
| whole | proof_view | 0.748 [0.734, 0.761] | 0.706 [0.691, 0.720] | 0.857 [0.827, 0.888] | 0.907 [0.869, 0.951] | 0.945 [0.891, 0.998] | 0.194 [0.169, 0.219] |
| whole | goal | 0.722 [0.708, 0.736] | 0.678 [0.662, 0.693] | 0.857 [0.827, 0.888] | 1.023 [0.983, 1.067] | 0.838 [0.795, 0.882] | 0.186 [0.160, 0.212] |
| proof_view | goal | 0.837 [0.826, 0.848] | 0.807 [0.794, 0.819] | 0.907 [0.869, 0.951] | 1.023 [0.983, 1.067] | 0.887 [0.837, 0.941] | -0.008 [-0.028, 0.013] |

## Matched adjacent and far switch rates

Same matched adjacent pairs for every labelling (the cells depend on the goals only). Differences are reference minus other; the two log parts add to log rho_wp(reference) - log rho_wp(other).

| reference | other | adjacent, reference | adjacent, other | far, reference | far, other | adjacent diff (pp) | far diff (pp) | dlog rho from adjacent | dlog rho from far |
|---|---|---|---|---|---|---|---|---|---|
| whole_nobk | no_pl | 23.9% [22.5, 25.3] | 23.7% [22.3, 25.1] | 27.7% [26.1, 29.4] | 27.7% [26.1, 29.4] | 0.3% [-0.7, 1.2] | -0.0% [-1.1, 1.1] | 0.011 [-0.030, 0.052] | 0.000 [-0.040, 0.040] |
| no_pl | no_pl_r2 | 23.7% [22.3, 25.1] | 23.2% [21.8, 24.6] | 27.7% [26.1, 29.4] | 27.2% [25.6, 28.9] | 0.5% [-0.4, 1.4] | 0.6% [-0.6, 1.7] | 0.020 [-0.019, 0.058] | -0.020 [-0.062, 0.020] |
| whole | no_pl | 22.6% [21.4, 24.0] | 23.7% [22.3, 25.1] | 26.4% [24.9, 28.0] | 27.7% [26.1, 29.4] | -1.0% [-2.0, -0.1] | -1.3% [-2.7, 0.1] | -0.045 [-0.088, -0.003] | 0.048 [-0.002, 0.099] |
| no_pl | proof_view | 23.7% [22.3, 25.1] | 14.1% [12.9, 15.4] | 27.7% [26.1, 29.4] | 15.6% [14.1, 17.0] | 9.6% [8.1, 11.1] | 12.2% [10.5, 14.0] | 0.517 [0.432, 0.605] | -0.577 [-0.671, -0.491] |
| no_pl | goal | 23.7% [22.3, 25.1] | 15.6% [14.3, 17.0] | 27.7% [26.1, 29.4] | 15.2% [13.9, 16.6] | 8.1% [6.5, 9.7] | 12.5% [10.7, 14.4] | 0.419 [0.332, 0.506] | -0.599 [-0.691, -0.512] |

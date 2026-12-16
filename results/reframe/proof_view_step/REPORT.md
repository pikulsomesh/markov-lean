# Leakage test of the proof view: tactics and Mathlib names hidden (Step 5 preview)

**PARTIAL: runs not complete: proof_bare: no labels yet; proof_view: 3,889/32,454 requests answered, 3,887 ok; run submit again to resume  Not a final result; rerun with --final once the run is complete.**

- `proof_view`: whole proof, one step per call; 1,700 steps (origin/proof-view-labels:results/one_goal/stepfun-ai_step-5-preview_proof)
- `proof_view_r1`: whole proof, one step per call, repeat 1; 1,671 steps (origin/proof-view-labels:results/one_goal/stepfun-ai_step-5-preview_proof)
- `batched`: whole proof in one request; 15,260 steps (data/repro/error_persistence/step_one_goal_bare_labels.parquet)
- `one_goal`: one goal per call, names hidden; 15,967 steps (data/repro/error_persistence/step_one_goal_bare_labels.parquet)

## Each labelling on the 1,648 steps all of them labelled

95% bootstrap intervals over proofs.

| labelling | proofs | share of proofs with a switch | rho_wp (all three cells) | rho_wp (cosine) |
|---|---|---|---|---|
| proof_view | 111 | 0.685 [0.595, 0.775] | 1.007 [0.899, 1.125] | 0.879 |
| batched | 111 | 0.378 [0.297, 0.468] | 0.935 [0.800, 1.098] | 0.827 |
| one_goal | 111 | 0.577 [0.486, 0.667] | 1.136 [0.995, 1.282] | 1.032 |

## Pairs, on the steps both labelled

| a | b | steps | agreement | kappa | rho_wp a | rho_wp b | a / b | switch share a - b |
|---|---|---|---|---|---|---|---|---|
| proof_view | batched | 1,648 | 0.812 [0.774, 0.847] | 0.744 [0.688, 0.791] | 1.007 [0.899, 1.125] | 0.935 [0.800, 1.098] | 1.078 [0.917, 1.254] | 0.306 [0.216, 0.396] |
| proof_view | one_goal | 1,700 | 0.804 [0.763, 0.844] | 0.737 [0.689, 0.784] | 1.011 [0.900, 1.127] | 1.152 [1.011, 1.289] | 0.878 [0.761, 1.012] | 0.123 [0.061, 0.193] |
| batched | one_goal | 15,258 | 0.866 [0.852, 0.879] | 0.831 [0.815, 0.846] | 0.867 [0.809, 0.928] | 1.017 [0.964, 1.069] | 0.853 [0.793, 0.915] | -0.214 [-0.243, -0.185] |
| proof_view | proof_view_r1 | 1,669 | 0.866 [0.827, 0.899] | 0.824 [0.779, 0.863] | 1.013 [0.913, 1.112] | 1.002 [0.885, 1.114] | 1.010 [0.904, 1.143] | 0.018 [-0.027, 0.062] |

A view's `_r1` pair is its two repeats: the agreement expected from sampling alone.

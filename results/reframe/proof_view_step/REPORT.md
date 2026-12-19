# Leakage test of the proof view: tactics and Mathlib names hidden (Step 5 preview)

**PARTIAL: runs not complete: proof_bare: no labels yet; proof_view: 23,666/32,454 requests answered, 23,666 ok; run submit again to resume  Not a final result; rerun with --final once the run is complete.**

- `proof_view`: whole proof, one step per call; 11,575 steps (origin/proof-view-labels:results/one_goal/stepfun-ai_step-5-preview_proof)
- `proof_view_r1`: whole proof, one step per call, repeat 1; 11,575 steps (origin/proof-view-labels:results/one_goal/stepfun-ai_step-5-preview_proof)
- `batched`: whole proof in one request; 15,260 steps (data/repro/error_persistence/step_one_goal_bare_labels.parquet)
- `one_goal`: one goal per call, names hidden; 15,967 steps (data/repro/error_persistence/step_one_goal_bare_labels.parquet)

## Each labelling on the 11,111 steps all of them labelled

95% bootstrap intervals over proofs.

| labelling | proofs | share of proofs with a switch | rho_wp (all three cells) | rho_wp (cosine) |
|---|---|---|---|---|
| proof_view | 698 | 0.668 [0.633, 0.702] | 0.959 [0.911, 1.007] | 0.849 |
| batched | 698 | 0.317 [0.281, 0.352] | 0.840 [0.781, 0.899] | 0.760 |
| one_goal | 698 | 0.524 [0.489, 0.564] | 1.031 [0.974, 1.092] | 0.910 |

## Pairs, on the steps both labelled

| a | b | steps | agreement | kappa | rho_wp a | rho_wp b | a / b | switch share a - b |
|---|---|---|---|---|---|---|---|---|
| proof_view | batched | 11,112 | 0.839 [0.824, 0.853] | 0.793 [0.775, 0.811] | 0.959 [0.912, 1.008] | 0.840 [0.781, 0.899] | 1.142 [1.070, 1.229] | 0.351 [0.312, 0.387] |
| proof_view | one_goal | 11,574 | 0.844 [0.832, 0.857] | 0.802 [0.787, 0.817] | 0.950 [0.907, 0.994] | 1.011 [0.953, 1.068] | 0.940 [0.884, 1.000] | 0.143 [0.111, 0.176] |
| batched | one_goal | 15,258 | 0.866 [0.852, 0.879] | 0.831 [0.815, 0.846] | 0.867 [0.811, 0.928] | 1.017 [0.964, 1.069] | 0.853 [0.792, 0.919] | -0.214 [-0.245, -0.185] |
| proof_view | proof_view_r1 | 11,567 | 0.896 [0.885, 0.905] | 0.870 [0.858, 0.881] | 0.951 [0.908, 0.996] | 0.950 [0.902, 1.000] | 1.001 [0.954, 1.050] | 0.007 [-0.014, 0.028] |

A view's `_r1` pair is its two repeats: the agreement expected from sampling alone.

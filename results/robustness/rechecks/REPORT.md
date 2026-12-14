# Four checks: goal-tree split with StepFun labels, chance baseline of the judge-free confirmations, step order, accuracy at switches

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`, `data/repro/error_persistence/step_one_goal_bare_labels.parquet` (StepFun, stepfun-ai/step-5-preview), `results/goal-constants/pilot_labels.parquet`, `results/gold_by_area/predictions_step.csv`, `results/robustness/goal_tree/summary.json`. 2000 proof-bootstrap resamples, 1000 permutations, seed 0. No API call.

## Headline

- Claude consensus (own steps): rho_wp 0.715 [0.629, 0.820] on trace moves that are tree edges, 0.982 [0.917, 1.050] on the others (gap +0.267 [0.146, 0.379]); same goal 0.727 [0.629, 0.851], focus change 0.942 [0.881, 1.005].
- StepFun, whole proof (own steps): rho_wp 0.742 [0.652, 0.837] on trace moves that are tree edges, 0.965 [0.904, 1.028] on the others (gap +0.223 [0.113, 0.331]); same goal 0.743 [0.644, 0.850], focus change 0.945 [0.886, 1.007].
- StepFun, one goal, names hidden (own steps): rho_wp 0.964 [0.878, 1.050] on trace moves that are tree edges, 1.056 [1.007, 1.112] on the others (gap +0.092 [-0.006, 0.195]); same goal 1.006 [0.908, 1.107], focus change 1.022 [0.976, 1.074].
- Claude consensus (common steps): rho_wp 0.715 [0.629, 0.820] on trace moves that are tree edges, 0.982 [0.917, 1.050] on the others (gap +0.267 [0.146, 0.379]); same goal 0.727 [0.629, 0.851], focus change 0.942 [0.881, 1.005].
- StepFun, whole proof (common steps): rho_wp 0.758 [0.635, 0.903] on trace moves that are tree edges, 0.881 [0.794, 0.964] on the others (gap +0.124 [-0.035, 0.275]); same goal 0.744 [0.606, 0.932], focus change 0.874 [0.792, 0.951].
- StepFun, one goal, names hidden (common steps): rho_wp 1.028 [0.895, 1.178] on trace moves that are tree edges, 1.029 [0.958, 1.106] on the others (gap +0.001 [-0.161, 0.155]); same goal 1.103 [0.941, 1.293], focus change 1.002 [0.937, 1.071].
- Judge-free confirmations (whole goal): 7.0% [6.5, 7.6] of proofs against 6.0% by chance placement; excess +1.0 points [0.7, 1.3], ratio 1.17 [1.12, 1.22].
- Judge-free confirmations (target only): 10.4% [9.8, 11.1] of proofs against 8.1% by chance placement; excess +2.3 points [2.0, 2.7], ratio 1.28 [1.24, 1.33].
- Claude consensus accuracy on the expert's sure steps: stays 0.896 (exact [0.844, 0.936]), switch endpoints 0.557 (exact [0.424, 0.685]); difference +0.339 [0.219, 0.450] (proof bootstrap).

## 1. Goal-tree split with StepFun labels

982 proofs (those StepFun labelled whole). Labelled steps: Claude consensus 11701, StepFun, whole proof 15260, StepFun, one goal, names hidden 15258; all three label 11701 steps. rho_wp = adjacent pairs of the kind against pairs 3 to 10 labelled positions apart (tree relations: 3 to 10 tree edges apart) of the same proof in the same 'all three' goal-similarity cell; not classifier-adjusted. 95% proof-bootstrap intervals (same resamples for every labelling).

### each labelling on its own labelled steps

| labelling | relation | pairs | switch rate | rho_wp [95% CI] | coverage |
|---|---|---|---|---|---|
| Claude consensus | trace moves (all) | 10747 | 0.116 | 0.866 [0.810, 0.927] | 45.1% |
| Claude consensus | trace moves that are tree edges | 7634 | 0.091 | 0.715 [0.629, 0.820] | 35.8% |
| Claude consensus | trace moves that are not tree edges | 3113 | 0.179 | 0.982 [0.917, 1.050] | 68.0% |
| Claude consensus | same-goal moves | 6722 | 0.090 | 0.727 [0.629, 0.851] | 33.5% |
| Claude consensus | focus changes | 4025 | 0.161 | 0.942 [0.881, 1.005] | 64.5% |
| Claude consensus | tree edges (tree distance) | 9691 | 0.093 | 0.655 [0.587, 0.734] | 35.1% |
| Claude consensus | siblings (tree distance) | 2396 | 0.149 | 0.920 [0.825, 1.013] | 58.3% |
| StepFun, whole proof | trace moves (all) | 14278 | 0.064 | 0.871 [0.818, 0.926] | 49.0% |
| StepFun, whole proof | trace moves that are tree edges | 10427 | 0.045 | 0.742 [0.652, 0.837] | 40.0% |
| StepFun, whole proof | trace moves that are not tree edges | 3851 | 0.116 | 0.965 [0.904, 1.028] | 73.5% |
| StepFun, whole proof | same-goal moves | 9320 | 0.045 | 0.743 [0.644, 0.850] | 37.9% |
| StepFun, whole proof | focus changes | 4958 | 0.099 | 0.945 [0.886, 1.007] | 69.8% |
| StepFun, whole proof | tree edges (tree distance) | 13098 | 0.049 | 0.669 [0.606, 0.743] | 39.7% |
| StepFun, whole proof | siblings (tree distance) | 3008 | 0.085 | 0.818 [0.715, 0.925] | 60.7% |
| StepFun, one goal, names hidden | trace moves (all) | 14276 | 0.147 | 1.016 [0.967, 1.067] | 49.0% |
| StepFun, one goal, names hidden | trace moves that are tree edges | 10426 | 0.117 | 0.964 [0.878, 1.050] | 40.0% |
| StepFun, one goal, names hidden | trace moves that are not tree edges | 3850 | 0.228 | 1.056 [1.007, 1.112] | 73.5% |
| StepFun, one goal, names hidden | same-goal moves | 9319 | 0.118 | 1.006 [0.908, 1.107] | 37.9% |
| StepFun, one goal, names hidden | focus changes | 4957 | 0.200 | 1.022 [0.976, 1.074] | 69.9% |
| StepFun, one goal, names hidden | tree edges (tree distance) | 13097 | 0.121 | 0.843 [0.784, 0.910] | 39.7% |
| StepFun, one goal, names hidden | siblings (tree distance) | 3008 | 0.169 | 0.854 [0.767, 0.941] | 60.7% |

| labelling | moves | share of moves that are tree edges | share of switches on tree edges | share of same-goal moves | not-edge minus edge rho [95% CI] | focus minus same-goal rho [95% CI] |
|---|---|---|---|---|---|---|
| Claude consensus | 10747 | 71.0% | 55.4% | 62.5% | +0.267 [0.146, 0.379] | +0.215 [0.082, 0.328] |
| StepFun, whole proof | 14278 | 73.0% | 51.3% | 65.3% | +0.223 [0.113, 0.331] | +0.202 [0.076, 0.313] |
| StepFun, one goal, names hidden | 14276 | 73.0% | 58.1% | 65.3% | +0.092 [-0.006, 0.195] | +0.016 [-0.095, 0.123] |

Paired contrasts between labellings (first minus second, same resamples):

| contrast | edge rho | not-edge rho | gap (not edge minus edge) | gap (focus minus same goal) |
|---|---|---|---|---|
| StepFun, one goal, names hidden minus StepFun, whole proof | +0.223 [0.115, 0.335] | +0.091 [0.023, 0.159] | -0.132 [-0.265, 0.003] | -0.186 [-0.329, -0.043] |
| StepFun, whole proof minus Claude consensus | +0.027 [-0.089, 0.138] | -0.017 [-0.098, 0.060] | -0.044 [-0.183, 0.091] | -0.013 [-0.153, 0.132] |
| StepFun, one goal, names hidden minus Claude consensus | +0.249 [0.131, 0.362] | +0.074 [-0.004, 0.156] | -0.175 [-0.316, -0.021] | -0.199 [-0.342, -0.043] |

### the steps all three label

| labelling | relation | pairs | switch rate | rho_wp [95% CI] | coverage |
|---|---|---|---|---|---|
| Claude consensus | trace moves (all) | 10747 | 0.116 | 0.866 [0.810, 0.927] | 45.1% |
| Claude consensus | trace moves that are tree edges | 7634 | 0.091 | 0.715 [0.629, 0.820] | 35.8% |
| Claude consensus | trace moves that are not tree edges | 3113 | 0.179 | 0.982 [0.917, 1.050] | 68.0% |
| Claude consensus | same-goal moves | 6722 | 0.090 | 0.727 [0.629, 0.851] | 33.5% |
| Claude consensus | focus changes | 4025 | 0.161 | 0.942 [0.881, 1.005] | 64.5% |
| Claude consensus | tree edges (tree distance) | 9691 | 0.093 | 0.655 [0.587, 0.734] | 35.1% |
| Claude consensus | siblings (tree distance) | 2396 | 0.149 | 0.920 [0.825, 1.013] | 58.3% |
| StepFun, whole proof | trace moves (all) | 10747 | 0.056 | 0.838 [0.762, 0.914] | 45.1% |
| StepFun, whole proof | trace moves that are tree edges | 7634 | 0.037 | 0.758 [0.635, 0.903] | 35.8% |
| StepFun, whole proof | trace moves that are not tree edges | 3113 | 0.100 | 0.881 [0.794, 0.964] | 68.0% |
| StepFun, whole proof | same-goal moves | 6722 | 0.036 | 0.744 [0.606, 0.932] | 33.5% |
| StepFun, whole proof | focus changes | 4025 | 0.089 | 0.874 [0.792, 0.951] | 64.5% |
| StepFun, whole proof | tree edges (tree distance) | 9691 | 0.044 | 0.698 [0.611, 0.795] | 35.1% |
| StepFun, whole proof | siblings (tree distance) | 2396 | 0.084 | 0.884 [0.769, 1.003] | 58.3% |
| StepFun, one goal, names hidden | trace moves (all) | 10747 | 0.117 | 1.029 [0.961, 1.100] | 45.1% |
| StepFun, one goal, names hidden | trace moves that are tree edges | 7634 | 0.089 | 1.028 [0.895, 1.178] | 35.8% |
| StepFun, one goal, names hidden | trace moves that are not tree edges | 3113 | 0.187 | 1.029 [0.958, 1.106] | 68.0% |
| StepFun, one goal, names hidden | same-goal moves | 6722 | 0.089 | 1.103 [0.941, 1.293] | 33.5% |
| StepFun, one goal, names hidden | focus changes | 4025 | 0.164 | 1.002 [0.937, 1.071] | 64.5% |
| StepFun, one goal, names hidden | tree edges (tree distance) | 9691 | 0.095 | 0.865 [0.775, 0.958] | 35.1% |
| StepFun, one goal, names hidden | siblings (tree distance) | 2396 | 0.142 | 0.821 [0.720, 0.921] | 58.3% |

| labelling | moves | share of moves that are tree edges | share of switches on tree edges | share of same-goal moves | not-edge minus edge rho [95% CI] | focus minus same-goal rho [95% CI] |
|---|---|---|---|---|---|---|
| Claude consensus | 10747 | 71.0% | 55.4% | 62.5% | +0.267 [0.146, 0.379] | +0.215 [0.082, 0.328] |
| StepFun, whole proof | 10747 | 71.0% | 47.9% | 62.5% | +0.124 [-0.035, 0.275] | +0.130 [-0.065, 0.285] |
| StepFun, one goal, names hidden | 10747 | 71.0% | 53.8% | 62.5% | +0.001 [-0.161, 0.155] | -0.101 [-0.299, 0.070] |

Paired contrasts between labellings (first minus second, same resamples):

| contrast | edge rho | not-edge rho | gap (not edge minus edge) | gap (focus minus same goal) |
|---|---|---|---|---|
| StepFun, one goal, names hidden minus StepFun, whole proof | +0.270 [0.108, 0.434] | +0.148 [0.064, 0.239] | -0.122 [-0.308, 0.058] | -0.231 [-0.434, -0.029] |
| StepFun, whole proof minus Claude consensus | +0.042 [-0.084, 0.175] | -0.101 [-0.182, -0.017] | -0.143 [-0.293, 0.010] | -0.085 [-0.253, 0.076] |
| StepFun, one goal, names hidden minus Claude consensus | +0.313 [0.162, 0.461] | +0.047 [-0.037, 0.138] | -0.266 [-0.436, -0.081] | -0.316 [-0.512, -0.129] |

Reference (results/robustness/goal_tree, all 7,781 pilot proofs): the goal-only classifier, which labels each goal on its own, and the Claude consensus on the same pairs:

| relation | goal-only classifier rho [95% CI] | Claude consensus rho [95% CI] |
|---|---|---|
| trace moves that are tree edges | 0.925 [0.876, 0.978] | 0.760 [0.724, 0.798] |
| trace moves that are not tree edges | 0.979 [0.947, 1.016] | 0.996 [0.970, 1.022] |
| tree edges | 0.912 [0.870, 0.956] | 0.680 [0.652, 0.709] |
| siblings (first steps of two child subtrees) | 0.906 [0.851, 0.962] | 0.909 [0.874, 0.945] |

## 2. Chance baseline for the judge-free confirmations

7781 proofs with two or more consensus steps, 83269 moves. Chance: each proof keeps its consensus switches and its number of constants-labeller switches on checkable moves; the constants switches are placed on the checkable moves at random (closed-form hypergeometric expectation; 1000 seeded permutations for the Monte Carlo spread). Intervals: 95% proof bootstrap, 2000 resamples, seed 0 (the headline's).

| constants labeller reads | observed prevalence [95% CI] | chance prevalence [95% CI] | chance, Monte Carlo mean [2.5-97.5% of permutations] | excess, points [95% CI] | observed / chance [95% CI] | permutations at or above observed |
|---|---|---|---|---|---|---|
| whole goal (`const_main`) | 7.0% [6.5, 7.6] | 6.0% [5.6, 6.5] | 6.03% [5.71, 6.36] | +1.0 [0.7, 1.3] | 1.17 [1.12, 1.22] | 0.000 |
| target only (`const_target`) | 10.4% [9.8, 11.1] | 8.1% [7.6, 8.6] | 8.12% [7.76, 8.44] | +2.3 [2.0, 2.7] | 1.28 [1.24, 1.33] | 0.000 |

Move level (as in `judge_free_agree`): share of checkable judge switches the constants labeller also switches at, against its own switch rate on the proof's checkable moves weighted by the proof's judge switches:

| constants labeller reads | confirmed share of checkable switches [95% CI] | chance [95% CI] | chance, Monte Carlo |
|---|---|---|---|
| whole goal | 10.6% [9.8, 11.6] | 7.8% [7.2, 8.4] | 7.8% |
| target only | 28.1% [26.5, 29.7] | 19.2% [18.3, 20.1] | 19.2% |

Proofs with a checkable judge switch: 34.2% (whole goal), 22.8% (target only); of all proofs, those with both a checkable judge switch and a constants switch: 11.2% and 14.4%. The chance prevalence is the same with the roles swapped (judge switches placed at random), since the hypergeometric probability is symmetric in the two counts.

## 3. Step order

Columns of `pilot_steps.parquet`: proof_id, step, source, split, theorem, file_path, tactic, state_before, state_after. Source positions present: no.

The pilot step table keeps, per tactic, the proof, the step index in LeanDojo's trace, the theorem, the file, the tactic text and the printed states before and after; it has no source position. LeanDojo Benchmark 4's JSON (the input of `markov-lean build-data`, `data.py`) gives each theorem a start and end position in its file but each traced tactic only `tactic`, `annotated_tactic`, `state_before` and `state_after`; the per-tactic positions exist only in a traced Mathlib repository (LeanDojo's `TracedTactic` start and end), which is not in this repository, and no Mathlib source checkout is here either (`mathlib_files.csv.gz` has per-file metadata, not text). So a source-order rho_wp needs a new extraction (re-tracing Mathlib at the benchmark commit, or matching each tactic's text inside its theorem's source span) and is not computed here.
What exists: the three orders of `goal_tree` (results/robustness/goal_tree/summary.json), all on the Claude consensus of the 7,781 pilot proofs:
- trace order (LeanDojo, the headline): 0.897 [0.874, 0.919]
- author order (depth first, each `have` body right after its `have`, inferred from the goal tree): 0.817 [0.795, 0.839]
- depth first with children in trace order: 0.896 [0.872, 0.919]
- mean of 200 random sibling orders: 0.863 [0.845, 0.883]
- trace minus author: +0.080 [0.062, 0.098]

## 4. Accuracy at switch endpoints and at stays (expert's sure steps)

Source: `results/gold_by_area/predictions_step.csv` (strata A1, F1 are switch endpoints; A0, F0 stays). Bootstrap: 95% percentile over the 137 proofs of these steps (a sampled pair's two steps share a proof).

| judge | kind | correct / n | accuracy | Wilson | exact (Clopper-Pearson) | proof bootstrap |
|---|---|---|---|---|---|---|
| Claude consensus | stay | 173 / 193 | 0.896 | [0.845, 0.932] | [0.844, 0.936] | [0.833, 0.955] |
| Claude consensus | switch | 34 / 61 | 0.557 | [0.433, 0.675] | [0.424, 0.685] | [0.464, 0.662] |
| Claude consensus | stay minus switch | | +0.339 | | | [0.219, 0.450] |
| StepFun, one goal | stay | 168 / 193 | 0.870 | [0.816, 0.911] | [0.815, 0.914] | [0.811, 0.924] |
| StepFun, one goal | switch | 53 / 61 | 0.869 | [0.762, 0.932] | [0.758, 0.942] | [0.774, 0.952] |
| StepFun, one goal | stay minus switch | | +0.002 | | | [-0.102, 0.112] |

Run time 63 s.

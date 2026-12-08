# Judge checks: every judge on the gold set, and the shuffled-order control

Gold labels under `results/gold` scored against `data/gold/msc_gold.csv`; control labels `results/context_control/claude/labels.parquet` with the production labels `data/pilot3/judge_labels.parquet` and steps `data/pilot3/sample_steps.parquet`. 2000 bootstrap resamples, seed 0. No API call.

## 1. Every judge before selection (C3-C5)

Proof-level labels on strict gold problems; 'common NIM set' is the 160 strict problems every NIM judge labelled. Kappa is with each Claude judge on the strict problems both labelled.

| judge | scope | problems | accuracy [95% CI] | balanced accuracy [95% CI] | macro-F1 | kappa with Haiku [95% CI] | kappa with Sonnet [95% CI] |
|---|---|---|---|---|---|---|---|
| Claude Haiku 5.5 | all labelled | 546 | 0.888 [0.861, 0.914] | 0.804 [0.738, 0.870] | 0.781 |   | 0.927 [0.902, 0.951] |
| Claude Haiku 5.5 | common NIM set | 160 | 0.869 [0.812, 0.919] | 0.786 [0.733, 0.885] | 0.793 |   | 0.929 [0.887, 0.971] |
| Claude Sonnet 5.5 | all labelled | 546 | 0.875 [0.846, 0.905] | 0.769 [0.694, 0.850] | 0.749 | 0.927 [0.901, 0.950] |   |
| Claude Sonnet 5.5 | common NIM set | 160 | 0.875 [0.825, 0.925] | 0.802 [0.749, 0.909] | 0.807 | 0.929 [0.881, 0.965] |   |
| MiniMax M3.1 Flash | all labelled | 176 | 0.733 [0.665, 0.795] | 0.676 [0.586, 0.766] | 0.690 | 0.814 [0.751, 0.871] | 0.802 [0.738, 0.859] |
| MiniMax M3.1 Flash | common NIM set | 160 | 0.781 [0.719, 0.844] | 0.676 [0.600, 0.787] | 0.693 | 0.844 [0.781, 0.900] | 0.838 [0.775, 0.894] |
| Mistral Large 4 | all labelled | 160 | 0.894 [0.844, 0.938] | 0.806 [0.751, 0.906] | 0.818 | 0.922 [0.878, 0.964] | 0.950 [0.914, 0.986] |
| Mistral Large 4 | common NIM set | 160 | 0.894 [0.844, 0.938] | 0.806 [0.751, 0.906] | 0.818 | 0.922 [0.874, 0.964] | 0.950 [0.914, 0.979] |
| Nemotron 3.5 Super | all labelled | 176 | 0.784 [0.722, 0.841] | 0.690 [0.612, 0.774] | 0.709 | 0.782 [0.714, 0.844] | 0.814 [0.744, 0.870] |
| Nemotron 3.5 Super | common NIM set | 160 | 0.825 [0.769, 0.881] | 0.724 [0.649, 0.838] | 0.746 | 0.844 [0.781, 0.900] | 0.858 [0.795, 0.914] |
| Step 5 (preview) | all labelled | 176 | 0.830 [0.773, 0.881] | 0.771 [0.695, 0.852] | 0.788 | 0.879 [0.828, 0.928] | 0.930 [0.885, 0.968] |
| Step 5 (preview) | common NIM set | 160 | 0.881 [0.825, 0.931] | 0.799 [0.745, 0.906] | 0.806 | 0.915 [0.866, 0.957] | 0.958 [0.922, 0.986] |
| GLM 5.3 Flash | all labelled | 176 | 0.835 [0.778, 0.887] | 0.782 [0.704, 0.867] | 0.795 | 0.898 [0.847, 0.942] | 0.942 [0.903, 0.974] |
| GLM 5.3 Flash | common NIM set | 160 | 0.894 [0.844, 0.938] | 0.818 [0.769, 0.925] | 0.822 | 0.929 [0.886, 0.965] | 0.972 [0.943, 0.993] |
| Qwen 2.5 7B | all labelled | 361 | 0.654 [0.607, 0.704] | 0.586 [0.514, 0.652] | 0.529 | 0.634 [0.581, 0.685] | 0.603 [0.552, 0.655] |
| Qwen 2.5 7B | common NIM set | 160 | 0.562 [0.487, 0.644] | 0.607 [0.517, 0.670] | 0.563 | 0.563 [0.481, 0.643] | 0.538 [0.458, 0.616] |
| Qwen 2.5 7B (prompt v2) | all labelled | 261 | 0.801 [0.751, 0.847] | 0.789 [0.677, 0.862] | 0.686 | 0.788 [0.731, 0.841] | 0.819 [0.766, 0.870] |
| Qwen 2.5 7B (prompt v2) | common NIM set | 66 | 0.848 [0.758, 0.924] | 0.834 [0.713, 0.921] | 0.834 | 0.827 [0.725, 0.913] | 0.896 [0.808, 0.965] |

Per-class recall on the common NIM set (columns: gold MSC class, problems):

| judge | 03 (2) | 05 (20) | 11 (25) | 12 (7) | 15 (20) | 20 (24) | 26 (12) | 30 (12) | 40 (11) | 54 (23) | 60 (4) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Claude Haiku 5.5 | 0.00 | 0.95 | 0.96 | 0.86 | 0.80 | 0.92 | 1.00 | 0.75 | 0.45 | 0.96 | 1.00 |
| Claude Sonnet 5.5 | 0.00 | 0.90 | 0.96 | 0.86 | 0.75 | 0.92 | 0.83 | 0.92 | 0.73 | 0.96 | 1.00 |
| GLM 5.3 Flash | 0.00 | 0.95 | 0.96 | 0.86 | 0.80 | 0.92 | 0.92 | 0.92 | 0.73 | 0.96 | 1.00 |
| MiniMax M3.1 Flash | 0.00 | 0.90 | 0.96 | 0.43 | 0.65 | 0.79 | 1.00 | 0.58 | 0.45 | 0.91 | 0.75 |
| Mistral Large 4 | 0.00 | 1.00 | 1.00 | 0.71 | 0.80 | 0.92 | 0.83 | 0.92 | 0.73 | 0.96 | 1.00 |
| Nemotron 3.5 Super | 0.00 | 0.75 | 1.00 | 0.57 | 0.80 | 0.83 | 0.92 | 0.75 | 0.64 | 0.96 | 0.75 |
| Qwen 2.5 7B | 1.00 | 0.20 | 0.88 | 0.71 | 0.60 | 0.29 | 1.00 | 0.50 | 0.00 | 0.74 | 0.75 |
| Qwen 2.5 7B (prompt v2) |  | 1.00 | 0.78 | 1.00 | 0.89 | 0.91 | 0.60 | 0.50 | 0.67 | 1.00 | 1.00 |
| Step 5 (preview) | 0.00 | 0.95 | 1.00 | 0.86 | 0.80 | 0.92 | 0.83 | 0.75 | 0.73 | 0.96 | 1.00 |

## 2. Shuffled-order control in the headline metric (D3)

300 proofs; Haiku and Sonnet labelled each proof's steps in a shuffled order. Matched ratio rho_wp (all3 cells, lag 1 vs lags 3-10, true step order) on the steps labelled in all three conditions; the difference resamples the same proofs. Near-zero differences say the coherence is in the steps, not in the reading order.

| judge | ordered labels | proofs | steps | adjacent pairs matched | rho_wp ordered [95% CI] | rho_wp shuffled [95% CI] | shuffled - ordered [95% CI] |
|---|---|---|---|---|---|---|---|
| Claude consensus | production | 257 | 2763 | 1076 | 0.943 [0.822, 1.056] | 0.914 [0.781, 1.043] | -0.028 [-0.068, 0.013] |
| Claude consensus | fresh ordered | 257 | 2763 | 1076 | 0.891 [0.764, 1.016] | 0.914 [0.781, 1.043] | +0.023 [-0.037, 0.110] |
| Claude Haiku 5.5 | production | 280 | 4573 | 2086 | 0.867 [0.803, 0.940] | 0.958 [0.888, 1.036] | +0.090 [0.011, 0.175] |
| Claude Haiku 5.5 | fresh ordered | 280 | 4573 | 2086 | 0.875 [0.819, 0.938] | 0.958 [0.888, 1.036] | +0.082 [0.003, 0.164] |
| Claude Sonnet 5.5 | production | 300 | 5165 | 2383 | 0.912 [0.853, 0.974] | 0.912 [0.855, 0.975] | +0.000 [-0.061, 0.065] |
| Claude Sonnet 5.5 | fresh ordered | 300 | 5165 | 2383 | 0.918 [0.862, 0.981] | 0.912 [0.855, 0.975] | -0.006 [-0.067, 0.052] |

The raw shuffle-ratio comparison of the same control is in `results/context_control/claude/REPORT.md`.

Total time 45 s.

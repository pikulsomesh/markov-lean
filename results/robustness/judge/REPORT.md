# Judge checks: every judge on the gold set, and the shuffled-order control

Gold labels under `results/gold` scored against `data/gold/msc_gold.csv`; control labels `results/context_control/claude/labels.parquet` with the production labels `data/pilot3/judge_labels.parquet` and steps `data/pilot3/sample_steps.parquet`. 2000 bootstrap resamples, seed 0. No API call.

## 1. Every judge before selection (C3-C5)

Proof-level labels on strict gold problems; 'common NIM set' is the 158 strict problems every NIM judge labelled. Kappa is with each Claude judge on the strict problems both labelled.

| judge | scope | problems | accuracy [95% CI] | balanced accuracy [95% CI] | macro-F1 | kappa with Haiku [95% CI] | kappa with Sonnet [95% CI] |
|---|---|---|---|---|---|---|---|
| Claude Haiku 5.5 | all labelled | 533 | 0.910 [0.886, 0.934] | 0.817 [0.748, 0.883] | 0.808 |   | 0.929 [0.904, 0.953] |
| Claude Haiku 5.5 | common NIM set | 158 | 0.880 [0.829, 0.930] | 0.794 [0.745, 0.894] | 0.798 |   | 0.928 [0.879, 0.971] |
| Claude Sonnet 5.5 | all labelled | 533 | 0.897 [0.871, 0.921] | 0.780 [0.701, 0.858] | 0.772 | 0.929 [0.904, 0.953] |   |
| Claude Sonnet 5.5 | common NIM set | 158 | 0.886 [0.835, 0.931] | 0.809 [0.758, 0.918] | 0.812 | 0.928 [0.885, 0.964] |   |
| MiniMax M3.1 Flash | all labelled | 171 | 0.754 [0.684, 0.813] | 0.688 [0.596, 0.775] | 0.705 | 0.828 [0.765, 0.886] | 0.815 [0.750, 0.873] |
| MiniMax M3.1 Flash | common NIM set | 158 | 0.791 [0.728, 0.848] | 0.682 [0.604, 0.792] | 0.701 | 0.849 [0.788, 0.905] | 0.842 [0.780, 0.905] |
| Mistral Large 4 | all labelled | 158 | 0.905 [0.861, 0.949] | 0.814 [0.759, 0.919] | 0.822 | 0.921 [0.872, 0.963] | 0.950 [0.907, 0.985] |
| Mistral Large 4 | common NIM set | 158 | 0.905 [0.861, 0.949] | 0.814 [0.759, 0.919] | 0.822 | 0.921 [0.877, 0.963] | 0.950 [0.913, 0.985] |
| Nemotron 3.5 Super | all labelled | 171 | 0.807 [0.749, 0.865] | 0.707 [0.630, 0.783] | 0.722 | 0.788 [0.718, 0.846] | 0.821 [0.755, 0.879] |
| Nemotron 3.5 Super | common NIM set | 158 | 0.835 [0.778, 0.892] | 0.732 [0.657, 0.845] | 0.751 | 0.842 [0.776, 0.898] | 0.856 [0.793, 0.912] |
| Step 5 (preview) | all labelled | 171 | 0.854 [0.801, 0.906] | 0.787 [0.710, 0.865] | 0.805 | 0.881 [0.829, 0.933] | 0.927 [0.883, 0.966] |
| Step 5 (preview) | common NIM set | 158 | 0.892 [0.842, 0.937] | 0.807 [0.757, 0.920] | 0.811 | 0.914 [0.863, 0.957] | 0.957 [0.921, 0.986] |
| GLM 5.3 Flash | all labelled | 171 | 0.860 [0.807, 0.912] | 0.796 [0.718, 0.881] | 0.810 | 0.901 [0.849, 0.947] | 0.941 [0.895, 0.974] |
| GLM 5.3 Flash | common NIM set | 158 | 0.905 [0.861, 0.949] | 0.826 [0.776, 0.929] | 0.826 | 0.928 [0.884, 0.971] | 0.971 [0.942, 0.993] |
| Qwen 2.5 7B | all labelled | 351 | 0.672 [0.624, 0.721] | 0.595 [0.528, 0.660] | 0.547 | 0.628 [0.575, 0.681] | 0.600 [0.546, 0.649] |
| Qwen 2.5 7B | common NIM set | 158 | 0.570 [0.494, 0.646] | 0.613 [0.523, 0.677] | 0.567 | 0.556 [0.472, 0.638] | 0.531 [0.446, 0.609] |
| Qwen 2.5 7B (prompt v2) | all labelled | 253 | 0.826 [0.779, 0.874] | 0.803 [0.686, 0.877] | 0.728 | 0.780 [0.725, 0.839] | 0.817 [0.761, 0.868] |
| Qwen 2.5 7B (prompt v2) | common NIM set | 66 | 0.848 [0.758, 0.924] | 0.834 [0.713, 0.921] | 0.834 | 0.827 [0.724, 0.925] | 0.896 [0.807, 0.965] |

Per-class recall on the common NIM set (columns: gold MSC class, problems):

| judge | 03 (2) | 05 (20) | 11 (25) | 12 (7) | 15 (18) | 20 (24) | 26 (12) | 30 (12) | 40 (11) | 54 (23) | 60 (4) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Claude Haiku 5.5 | 0.00 | 0.95 | 0.96 | 0.86 | 0.89 | 0.92 | 1.00 | 0.75 | 0.45 | 0.96 | 1.00 |
| Claude Sonnet 5.5 | 0.00 | 0.90 | 0.96 | 0.86 | 0.83 | 0.92 | 0.83 | 0.92 | 0.73 | 0.96 | 1.00 |
| GLM 5.3 Flash | 0.00 | 0.95 | 0.96 | 0.86 | 0.89 | 0.92 | 0.92 | 0.92 | 0.73 | 0.96 | 1.00 |
| MiniMax M3.1 Flash | 0.00 | 0.90 | 0.96 | 0.43 | 0.72 | 0.79 | 1.00 | 0.58 | 0.45 | 0.91 | 0.75 |
| Mistral Large 4 | 0.00 | 1.00 | 1.00 | 0.71 | 0.89 | 0.92 | 0.83 | 0.92 | 0.73 | 0.96 | 1.00 |
| Nemotron 3.5 Super | 0.00 | 0.75 | 1.00 | 0.57 | 0.89 | 0.83 | 0.92 | 0.75 | 0.64 | 0.96 | 0.75 |
| Qwen 2.5 7B | 1.00 | 0.20 | 0.88 | 0.71 | 0.67 | 0.29 | 1.00 | 0.50 | 0.00 | 0.74 | 0.75 |
| Qwen 2.5 7B (prompt v2) |  | 1.00 | 0.78 | 1.00 | 0.89 | 0.91 | 0.60 | 0.50 | 0.67 | 1.00 | 1.00 |
| Step 5 (preview) | 0.00 | 0.95 | 1.00 | 0.86 | 0.89 | 0.92 | 0.83 | 0.75 | 0.73 | 0.96 | 1.00 |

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

Total time 42 s.

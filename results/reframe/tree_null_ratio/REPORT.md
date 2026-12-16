# Tree-edge ratio against its relabel baseline, and by prompt adjacency

Command: `PYTHONPATH=src python -m markov_lean.tree_null_ratio --out results/reframe/tree_null_ratio --n-boot 2000 --n-perm 200 --seed 0` (153 s). No API call; existing labels only. 2000 bootstrap resamples over proofs, 200 label permutations within proof, tree depth and goal-similarity bin, seed 0.

Consensus sample: 91050 labelled steps in 7781 proofs, 74470 tree edges (54132 prompt-adjacent), 424305 reference pairs (8666 prompt-adjacent).

Context sample: 30535 steps labelled in contexts A, B and C in 2000 proofs, 26151 tree edges (20971 prompt-adjacent).

## Ratios

rho: tree-edge matched ratio against pairs 3 to 10 tree edges apart (same proof and goal-similarity cell). baseline: the same ratio expected when labels are permuted within proof, tree depth and similarity bin (Monte Carlo standard error in brackets). over baseline: rho / baseline, paired proof bootstrap.

| labelling | pairs | tree edges | rho [95%] | baseline (MC se) | over baseline [95%] | calibrated [95%] |
|---|---|---:|---|---|---|---|
| consensus (all pilot proofs) | all tree edges | 74470 | 0.680 [0.652, 0.709] | 0.746 (0.0005) | 0.911 [0.893, 0.930] | 0.745 [0.698, 0.795] |
| consensus (all pilot proofs) | prompt-adjacent tree edges | 54132 | 0.606 [0.564, 0.649] | 0.702 (0.0007) | 0.863 [0.834, 0.895] | 0.666 [0.603, 0.735] |
| consensus (all pilot proofs) | tree edges not prompt-adjacent | 20338 | 0.738 [0.704, 0.775] | 0.783 (0.0006) | 0.943 [0.922, 0.965] | 0.808 [0.748, 0.873] |
| consensus (all pilot proofs) | tree edges not prompt-adjacent, reference pairs not prompt-adjacent | 20338 | 0.735 [0.700, 0.772] | 0.781 (0.0007) | 0.941 [0.920, 0.963] | 0.814 [0.751, 0.883] |
| consensus (all pilot proofs) | tree edges 2 shown steps apart | 5318 | 0.878 [0.806, 0.962] | 0.925 (0.0014) | 0.949 [0.910, 0.990] | 0.932 [0.813, 1.073] |
| consensus (all pilot proofs) | tree edges 3 to 5 shown steps apart | 7400 | 0.747 [0.690, 0.810] | 0.780 (0.0011) | 0.957 [0.919, 0.998] | 0.782 [0.691, 0.882] |
| consensus (all pilot proofs) | tree edges 6 or more shown steps apart | 7620 | 0.665 [0.615, 0.716] | 0.716 (0.0009) | 0.928 [0.896, 0.961] | 0.767 [0.676, 0.872] |
| Haiku A, whole proof (2,000 proofs) | all tree edges | 26151 | 0.694 [0.660, 0.729] | 0.757 (0.0006) | 0.917 [0.892, 0.942] |  |
| Haiku A, whole proof (2,000 proofs) | prompt-adjacent tree edges | 20971 | 0.732 [0.689, 0.778] | 0.801 (0.0008) | 0.914 [0.883, 0.944] |  |
| Haiku A, whole proof (2,000 proofs) | tree edges not prompt-adjacent | 5180 | 0.607 [0.549, 0.668] | 0.654 (0.0009) | 0.928 [0.884, 0.970] |  |
| Haiku A, whole proof (2,000 proofs) | tree edges not prompt-adjacent, reference pairs not prompt-adjacent | 5180 | 0.602 [0.542, 0.664] | 0.649 (0.0009) | 0.928 [0.883, 0.970] |  |
| Haiku A, whole proof (2,000 proofs) | tree edges 2 shown steps apart | 920 | 0.636 [0.515, 0.769] | 0.698 (0.0026) | 0.911 [0.813, 1.013] |  |
| Haiku A, whole proof (2,000 proofs) | tree edges 3 to 5 shown steps apart | 1937 | 0.638 [0.551, 0.733] | 0.676 (0.0015) | 0.944 [0.874, 1.014] |  |
| Haiku A, whole proof (2,000 proofs) | tree edges 6 or more shown steps apart | 2323 | 0.578 [0.486, 0.677] | 0.626 (0.0013) | 0.923 [0.860, 0.982] |  |
| Haiku B, one goal, statement shown (2,000 proofs) | all tree edges | 26151 | 0.919 [0.864, 0.971] | 0.942 (0.0010) | 0.975 [0.949, 1.001] |  |
| Haiku B, one goal, statement shown (2,000 proofs) | prompt-adjacent tree edges | 20971 | 0.934 [0.870, 0.995] | 0.955 (0.0012) | 0.978 [0.946, 1.008] |  |
| Haiku B, one goal, statement shown (2,000 proofs) | tree edges not prompt-adjacent | 5180 | 0.881 [0.797, 0.970] | 0.909 (0.0015) | 0.969 [0.924, 1.015] |  |
| Haiku B, one goal, statement shown (2,000 proofs) | tree edges not prompt-adjacent, reference pairs not prompt-adjacent | 5180 | 0.889 [0.805, 0.981] | 0.914 (0.0015) | 0.973 [0.927, 1.021] |  |
| Haiku B, one goal, statement shown (2,000 proofs) | tree edges 2 shown steps apart | 920 | 0.812 [0.641, 1.012] | 0.897 (0.0043) | 0.906 [0.772, 1.058] |  |
| Haiku B, one goal, statement shown (2,000 proofs) | tree edges 3 to 5 shown steps apart | 1937 | 0.834 [0.720, 0.955] | 0.864 (0.0022) | 0.966 [0.900, 1.038] |  |
| Haiku B, one goal, statement shown (2,000 proofs) | tree edges 6 or more shown steps apart | 2323 | 0.946 [0.818, 1.097] | 0.951 (0.0023) | 0.994 [0.927, 1.062] |  |
| Haiku C, one goal, name and statement hidden (2,000 proofs) | all tree edges | 26151 | 0.964 [0.904, 1.030] | 0.965 (0.0008) | 1.000 [0.974, 1.025] |  |
| Haiku C, one goal, name and statement hidden (2,000 proofs) | prompt-adjacent tree edges | 20971 | 0.975 [0.907, 1.056] | 0.975 (0.0010) | 1.000 [0.971, 1.028] |  |
| Haiku C, one goal, name and statement hidden (2,000 proofs) | tree edges not prompt-adjacent | 5180 | 0.942 [0.859, 1.031] | 0.942 (0.0013) | 1.001 [0.959, 1.042] |  |
| Haiku C, one goal, name and statement hidden (2,000 proofs) | tree edges not prompt-adjacent, reference pairs not prompt-adjacent | 5180 | 0.966 [0.877, 1.061] | 0.959 (0.0013) | 1.007 [0.964, 1.051] |  |
| Haiku C, one goal, name and statement hidden (2,000 proofs) | tree edges 2 shown steps apart | 920 | 0.843 [0.658, 1.073] | 0.867 (0.0037) | 0.973 [0.845, 1.105] |  |
| Haiku C, one goal, name and statement hidden (2,000 proofs) | tree edges 3 to 5 shown steps apart | 1937 | 1.018 [0.875, 1.183] | 0.957 (0.0024) | 1.064 [0.995, 1.134] |  |
| Haiku C, one goal, name and statement hidden (2,000 proofs) | tree edges 6 or more shown steps apart | 2323 | 0.923 [0.817, 1.029] | 0.957 (0.0018) | 0.964 [0.913, 1.015] |  |
| consensus, context-sample proofs | all tree edges | 19496 | 0.650 [0.599, 0.705] | 0.721 (0.0010) | 0.901 [0.862, 0.941] |  |
| consensus, context-sample proofs | prompt-adjacent tree edges | 14386 | 0.588 [0.513, 0.675] | 0.701 (0.0018) | 0.838 [0.776, 0.902] |  |
| consensus, context-sample proofs | tree edges not prompt-adjacent | 5110 | 0.695 [0.633, 0.758] | 0.737 (0.0011) | 0.943 [0.901, 0.985] |  |
| consensus, context-sample proofs | tree edges not prompt-adjacent, reference pairs not prompt-adjacent | 5110 | 0.689 [0.629, 0.751] | 0.731 (0.0011) | 0.943 [0.901, 0.985] |  |
| consensus, context-sample proofs | tree edges 2 shown steps apart | 1321 | 0.868 [0.737, 1.003] | 0.894 (0.0027) | 0.971 [0.896, 1.049] |  |
| consensus, context-sample proofs | tree edges 3 to 5 shown steps apart | 1772 | 0.716 [0.605, 0.826] | 0.744 (0.0019) | 0.963 [0.885, 1.039] |  |
| consensus, context-sample proofs | tree edges 6 or more shown steps apart | 2017 | 0.582 [0.488, 0.680] | 0.641 (0.0018) | 0.909 [0.835, 0.983] |  |
| Haiku whole proof, all pilot proofs | all tree edges | 106749 | 0.704 [0.687, 0.721] | 0.755 (0.0003) | 0.932 [0.920, 0.943] |  |
| Haiku whole proof, all pilot proofs | prompt-adjacent tree edges | 84789 | 0.739 [0.719, 0.760] | 0.789 (0.0003) | 0.937 [0.924, 0.950] |  |
| Haiku whole proof, all pilot proofs | tree edges not prompt-adjacent | 21960 | 0.624 [0.596, 0.652] | 0.677 (0.0004) | 0.922 [0.902, 0.942] |  |
| Haiku whole proof, all pilot proofs | tree edges not prompt-adjacent, reference pairs not prompt-adjacent | 21960 | 0.620 [0.593, 0.648] | 0.673 (0.0004) | 0.921 [0.901, 0.941] |  |
| Haiku whole proof, all pilot proofs | tree edges 2 shown steps apart | 4040 | 0.685 [0.620, 0.748] | 0.749 (0.0013) | 0.914 [0.864, 0.963] |  |
| Haiku whole proof, all pilot proofs | tree edges 3 to 5 shown steps apart | 8651 | 0.646 [0.604, 0.693] | 0.698 (0.0008) | 0.926 [0.891, 0.961] |  |
| Haiku whole proof, all pilot proofs | tree edges 6 or more shown steps apart | 9269 | 0.592 [0.552, 0.631] | 0.642 (0.0006) | 0.922 [0.894, 0.950] |  |
| Sonnet whole proof, all pilot proofs | all tree edges | 106751 | 0.674 [0.657, 0.692] | 0.734 (0.0003) | 0.918 [0.907, 0.930] |  |
| Sonnet whole proof, all pilot proofs | prompt-adjacent tree edges | 84790 | 0.713 [0.691, 0.735] | 0.768 (0.0004) | 0.929 [0.915, 0.943] |  |
| Sonnet whole proof, all pilot proofs | tree edges not prompt-adjacent | 21961 | 0.591 [0.562, 0.619] | 0.660 (0.0004) | 0.895 [0.875, 0.916] |  |
| Sonnet whole proof, all pilot proofs | tree edges not prompt-adjacent, reference pairs not prompt-adjacent | 21961 | 0.589 [0.560, 0.618] | 0.656 (0.0004) | 0.897 [0.876, 0.918] |  |
| Sonnet whole proof, all pilot proofs | tree edges 2 shown steps apart | 4040 | 0.625 [0.564, 0.689] | 0.727 (0.0013) | 0.859 [0.810, 0.906] |  |
| Sonnet whole proof, all pilot proofs | tree edges 3 to 5 shown steps apart | 8651 | 0.607 [0.564, 0.651] | 0.661 (0.0008) | 0.918 [0.884, 0.953] |  |
| Sonnet whole proof, all pilot proofs | tree edges 6 or more shown steps apart | 9270 | 0.569 [0.529, 0.609] | 0.638 (0.0006) | 0.892 [0.864, 0.920] |  |

## Contrasts (paired over proofs)

| contrast | scale | ratio [95%] | difference [95%] |
|---|---|---|---|
| consensus: not prompt-adjacent over prompt-adjacent tree edges | raw | 1.218 [1.127, 1.326] | +0.132 [+0.081, +0.187] |
| consensus: not prompt-adjacent over prompt-adjacent tree edges | over_baseline | 1.092 [1.050, 1.137] | +0.079 [+0.045, +0.115] |
| Haiku A: not prompt-adjacent over prompt-adjacent tree edges | raw | 0.829 [0.741, 0.922] | -0.126 [-0.195, -0.055] |
| Haiku A: not prompt-adjacent over prompt-adjacent tree edges | over_baseline | 1.015 [0.960, 1.069] | +0.014 [-0.037, +0.063] |
| Haiku B: not prompt-adjacent over prompt-adjacent tree edges | raw | 0.943 [0.842, 1.055] | -0.053 [-0.152, +0.047] |
| Haiku B: not prompt-adjacent over prompt-adjacent tree edges | over_baseline | 0.990 [0.936, 1.046] | -0.010 [-0.064, +0.044] |
| Haiku C: not prompt-adjacent over prompt-adjacent tree edges | raw | 0.967 [0.870, 1.069] | -0.032 [-0.132, +0.066] |
| Haiku C: not prompt-adjacent over prompt-adjacent tree edges | over_baseline | 1.001 [0.955, 1.048] | +0.001 [-0.045, +0.047] |
| consensus, context-sample proofs: not prompt-adjacent over prompt-adjacent tree edges | raw | 1.183 [1.009, 1.380] | +0.107 [+0.006, +0.201] |
| consensus, context-sample proofs: not prompt-adjacent over prompt-adjacent tree edges | over_baseline | 1.126 [1.039, 1.225] | +0.105 [+0.036, +0.176] |
| Haiku whole proof, all pilot proofs: not prompt-adjacent over prompt-adjacent tree edges | raw | 0.844 [0.801, 0.886] | -0.115 [-0.150, -0.083] |
| Haiku whole proof, all pilot proofs: not prompt-adjacent over prompt-adjacent tree edges | over_baseline | 0.984 [0.960, 1.008] | -0.015 [-0.037, +0.007] |
| Sonnet whole proof, all pilot proofs: not prompt-adjacent over prompt-adjacent tree edges | raw | 0.828 [0.782, 0.878] | -0.122 [-0.158, -0.086] |
| Sonnet whole proof, all pilot proofs: not prompt-adjacent over prompt-adjacent tree edges | over_baseline | 0.964 [0.938, 0.991] | -0.034 [-0.058, -0.009] |
| A_over_B_edge | raw | 0.755 [0.702, 0.814] | -0.225 [-0.284, -0.163] |
| A_over_B_edge | over_baseline | 0.940 [0.905, 0.978] | -0.058 [-0.094, -0.021] |
| A_over_B_edge_adj | raw | 0.784 [0.720, 0.857] | -0.202 [-0.273, -0.126] |
| A_over_B_edge_adj | over_baseline | 0.934 [0.893, 0.978] | -0.064 [-0.107, -0.022] |
| A_over_B_edge_nonadj | raw | 0.689 [0.610, 0.772] | -0.274 [-0.364, -0.188] |
| A_over_B_edge_nonadj | over_baseline | 0.958 [0.901, 1.016] | -0.041 [-0.100, +0.015] |
| A_over_C_edge | raw | 0.719 [0.667, 0.775] | -0.271 [-0.341, -0.209] |
| A_over_C_edge | over_baseline | 0.917 [0.887, 0.948] | -0.083 [-0.115, -0.051] |
| A_over_C_edge_adj | raw | 0.752 [0.687, 0.821] | -0.242 [-0.324, -0.163] |
| A_over_C_edge_adj | over_baseline | 0.914 [0.876, 0.952] | -0.086 [-0.126, -0.047] |
| A_over_C_edge_nonadj | raw | 0.644 [0.570, 0.728] | -0.335 [-0.432, -0.241] |
| A_over_C_edge_nonadj | over_baseline | 0.927 [0.877, 0.980] | -0.073 [-0.126, -0.020] |

## Notes

- The baseline-relative interval reweights each proof's permutation means with the same bootstrap weights as its observed parts. Permutation groups and matching strata lie inside one proof, so this equals recomputing the permutation baseline inside each resample, up to Monte Carlo error in the per-proof means (the baseline's Monte Carlo standard error is listed and is small against the interval width).
- Prompt adjacency is defined by the whole-proof prompt (the even sample of at most 48 shown steps, in trace order). Contexts B and C saw one goal per request; their split uses the same positions and shows what the two parts give without either neighbour in view.
- Contexts A, B and C use the same steps (labelled in all three), pairs, cells and permutation groups.

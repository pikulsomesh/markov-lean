# Within-proof matched ratio, whole proof vs goal only, every Mathlib proof

Free, no API call. Command: `python -m markov_lean.one_goal_wide_rho --out results/rebuild/one_goal_wide`. Run time 83 s; 1000 paired bootstrap resamples of proofs; cells: all three similarity measures (as Section 5).

| a | b | steps | rho proofs | rho_wp a | rho_wp b | a / b | agreement | prevalence a - b |
|---|---|---|---|---|---|---|---|---|
| haiku/A | haiku/C-all | 122,998 | 8,423 | 0.845 [0.831, 0.859] | 0.986 [0.966, 1.004] | 0.857 [0.837, 0.879] | 0.700 [0.694, 0.707] | 0.141 [0.129, 0.154] |
| sonnet/A | haiku/C-all | 122,999 | 8,423 | 0.863 [0.848, 0.879] | 0.986 [0.966, 1.004] | 0.876 [0.856, 0.897] | 0.700 [0.694, 0.708] | 0.083 [0.071, 0.094] |
| consensus/A | haiku/C-all | 89,188 | 7,781 | 0.892 [0.869, 0.915] | 0.989 [0.963, 1.016] | 0.902 [0.871, 0.936] | 0.817 [0.810, 0.823] | -0.014 [-0.026, -0.002] |
| haiku/A | sonnet/A | 125,469 | 8,423 | 0.846 [0.832, 0.860] | 0.865 [0.850, 0.881] | 0.978 [0.958, 0.998] | 0.727 [0.721, 0.733] | 0.059 [0.048, 0.070] |

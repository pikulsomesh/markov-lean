# Human agreement on the blinded goals, weighted to adjacent moves

Command: `PYTHONPATH=src python -m markov_lean.blind_weighted --out results/rebuild/blind_weighted`. No API call. Weights: judge switches 0.109, stays 0.891 of 83,269 adjacent moves; 95% percentile bootstrap over pairs within each stratum (5000 resamples, seed 0). Agreement is on the two-digit area; it is not accuracy against a true label.

| a | b | goals | at judge switches | at judge stays | plain mean | weighted |
|---|---|---|---|---|---|---|
| first expert | rater R1 | 200 | 0.880 (100) | 0.990 (100) | 0.935 | 0.978 [0.956, 0.992] |
| first expert | consensus (whole proof, one answer) | 200 | 0.370 (100) | 0.800 (100) | 0.585 | 0.753 [0.651, 0.844] |
| first expert | haiku_goal_only | 194 | 0.615 (96) | 0.816 (98) | 0.716 | 0.794 [0.704, 0.876] |
| first expert | haiku_one_step | 76 | 0.722 (36) | 0.800 (40) | 0.763 | 0.792 [0.637, 0.924] |
| rater R1 | consensus (whole proof, one answer) | 200 | 0.410 (100) | 0.790 (100) | 0.600 | 0.749 [0.644, 0.844] |
| rater R1 | haiku_goal_only | 194 | 0.656 (96) | 0.827 (98) | 0.742 | 0.808 [0.718, 0.888] |
| rater R1 | haiku_one_step | 76 | 0.667 (36) | 0.825 (40) | 0.750 | 0.808 [0.651, 0.940] |

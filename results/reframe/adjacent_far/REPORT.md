# Adjacent and far switch rates behind rho_wp by reading context

Command: `PYTHONPATH=src python -m markov_lean.adjacent_far --out results/reframe/adjacent_far --n-boot 2000 --seed 0`. 95% percentile bootstrap over proofs (2000 resamples, seed 0), one resample set for both sides of each pair. Cells: all three goal-similarity measures.

## Rates by label set (on the steps both label sets of the pair share)

| Judge | Pair | Context | Proofs | Adjacent rate | Far rate (matched) | rho_wp | Table 1 | Unmatched adjacent / far |
|---|---|---|---|---|---|---|---|---|
| Haiku | haiku/A vs haiku/B | A | 2,114 | 22.3% [21.1, 23.7] | 26.1% [24.6, 27.6] | 0.855 [0.826, 0.882] | 0.855 | 20.0% / 31.2% |
| Haiku | haiku/A vs haiku/B | B | 2,114 | 16.0% [14.8, 17.4] | 16.2% [14.9, 17.6] | 0.989 [0.951, 1.028] | 0.989 | 15.3% / 18.0% |
| Haiku | haiku/A vs haiku/C | A | 2,114 | 22.3% [21.1, 23.7] | 26.1% [24.6, 27.6] | 0.855 [0.826, 0.882] | 0.855 | 20.0% / 31.2% |
| Haiku | haiku/A vs haiku/C | C | 2,114 | 15.1% [13.8, 16.4] | 14.8% [13.6, 16.1] | 1.019 [0.978, 1.064] | 1.019 | 14.2% / 17.1% |
| Haiku | haiku/A vs haiku/D | A | 2,000 | 22.4% [21.1, 23.7] | 26.2% [24.7, 27.7] | 0.854 [0.825, 0.883] | 0.854 | 20.0% / 31.2% |
| Haiku | haiku/A vs haiku/D | D | 2,000 | 23.4% [22.0, 24.8] | 24.8% [23.3, 26.4] | 0.941 [0.910, 0.972] | 0.941 | 22.1% / 27.5% |
| Haiku | haiku/A vs haiku/E | A | 2,000 | 22.4% [21.1, 23.7] | 26.2% [24.7, 27.7] | 0.854 [0.825, 0.883] | 0.854 | 20.0% / 31.2% |
| Haiku | haiku/A vs haiku/E | E | 2,000 | 15.7% [14.4, 17.1] | 15.7% [14.4, 17.0] | 1.000 [0.962, 1.041] | 1.0 | 15.0% / 17.9% |
| Sonnet | sonnet/A vs sonnet/B | A | 445 | 27.9% [24.4, 31.4] | 30.2% [26.4, 34.0] | 0.923 [0.863, 0.988] | 0.923 | 24.0% / 36.5% |
| Sonnet | sonnet/A vs sonnet/B | B | 445 | 20.5% [17.0, 24.0] | 21.1% [17.6, 24.5] | 0.973 [0.881, 1.071] | 0.973 | 18.2% / 25.2% |
| Sonnet | sonnet/A vs sonnet/C | A | 445 | 27.9% [24.4, 31.4] | 30.2% [26.4, 34.0] | 0.923 [0.863, 0.988] | 0.923 | 24.0% / 36.5% |
| Sonnet | sonnet/A vs sonnet/C | C | 445 | 18.3% [14.7, 21.9] | 17.3% [14.0, 20.9] | 1.054 [0.961, 1.160] | 1.054 | 16.2% / 21.3% |
| StepFun | step/A-nh vs step/C | A | 982 | 8.0% [6.8, 9.2] | 9.2% [7.8, 10.6] | 0.867 [0.809, 0.928] | 0.867 | 6.4% / 12.8% |
| StepFun | step/A-nh vs step/C | C | 982 | 16.4% [14.8, 18.2] | 16.2% [14.5, 17.9] | 1.017 [0.964, 1.069] | 1.017 | 14.7% / 19.8% |
| StepFun | step/A-og vs step/B | A | 269 | 8.0% [6.1, 10.2] | 9.4% [7.1, 12.1] | 0.847 [0.747, 0.960] | 0.847 | 7.1% / 12.4% |
| StepFun | step/A-og vs step/B | B | 269 | 15.3% [12.5, 18.3] | 16.7% [13.5, 20.0] | 0.919 [0.839, 1.007] | 0.919 | 14.7% / 19.0% |

Largest absolute difference between a recomputed rho_wp and Table 1: 0.0005 (Table 1 rounds to three decimals; its intervals use 1,000 resamples).

Unmatched rates: share of all adjacent pairs, and of all pairs 3 to 10 labelled positions apart, whose labels differ, with no cell matching or weighting (the rates quoted in Appendix haiku_noise are of this kind, on its own step set).

## Paired differences, whole proof minus one-goal context

| Judge | One-goal | Adjacent diff (pp) | Far diff (pp) | rho_wp diff | dlog rho | dlog from adjacent | dlog from far | Share adjacent / far |
|---|---|---|---|---|---|---|---|---|
| Haiku | haiku/B | 6.3% [4.8, 7.9] | 9.9% [8.3, 11.6] | -0.135 [-0.180, -0.088] | -0.146 [-0.195, -0.097] | 0.331 [0.250, 0.421] | -0.477 [-0.563, -0.398] | -2.26 / 3.26 |
| Haiku | haiku/C | 7.2% [5.7, 8.7] | 11.3% [9.7, 13.1] | -0.165 [-0.215, -0.117] | -0.176 [-0.228, -0.127] | 0.391 [0.306, 0.480] | -0.568 [-0.658, -0.476] | -2.22 / 3.22 |
| Haiku | haiku/D | -1.0% [-2.2, 0.2] | 1.3% [-0.0, 2.7] | -0.087 [-0.127, -0.051] | -0.097 [-0.140, -0.056] | -0.045 [-0.096, 0.007] | -0.052 [-0.107, 0.000] | 0.46 / 0.54 |
| Haiku | haiku/E | 6.6% [5.2, 8.1] | 10.5% [8.9, 11.9] | -0.146 [-0.193, -0.099] | -0.158 [-0.207, -0.108] | 0.353 [0.272, 0.436] | -0.511 [-0.590, -0.433] | -2.23 / 3.23 |
| Sonnet | sonnet/B | 7.4% [4.8, 10.0] | 9.1% [6.6, 11.7] | -0.050 [-0.150, 0.050] | -0.052 [-0.156, 0.054] | 0.306 [0.196, 0.431] | -0.359 [-0.475, -0.255] | -5.85 / 6.85 |
| Sonnet | sonnet/C | 9.6% [6.4, 12.6] | 12.9% [9.5, 16.1] | -0.131 [-0.233, -0.029] | -0.133 [-0.232, -0.030] | 0.422 [0.273, 0.587] | -0.555 [-0.726, -0.399] | -3.18 / 4.18 |
| StepFun | step/C | -8.5% [-10.0, -7.1] | -7.0% [-8.6, -5.5] | -0.150 [-0.215, -0.084] | -0.159 [-0.231, -0.089] | -0.723 [-0.863, -0.597] | 0.564 [0.441, 0.708] | 4.54 / -3.54 |
| StepFun | step/B | -7.3% [-9.8, -4.9] | -7.2% [-10.1, -4.4] | -0.071 [-0.179, 0.040] | -0.081 [-0.208, 0.045] | -0.650 [-0.887, -0.428] | 0.569 [0.349, 0.802] | 8.03 / -7.03 |

dlog rho = log rho_whole - log rho_one = (log a_whole - log a_one) - (log f_whole - log f_one); the adjacent part is the first term, the far part the second (with its sign), and the shares are each part over dlog rho (they add to 1; a share above 1 means the other part moved rho the opposite way).

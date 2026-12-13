# Judge accuracy on the gold MSC set

Gold set: 253 strict problems in 10 classes and 190 family problems (from 763; 320 excluded). Intervals: 95% bootstrap over problems, 2000 resamples. Problems: the test half of the fixed dev/test split (`data/gold/msc_gold_eval_split.csv`, seed 20261125).

| judge | coverage | accuracy | macro-F1 | balanced acc. | majority baseline | family acc. |
|---|---|---|---|---|---|---|
| ollama/qwen2.5:7b-instruct | 261/443 | 0.704 [0.652, 0.759] | 0.576 [0.465, 0.637] | 0.589 [0.487, 0.635] | 0.443 | 0.690 [0.632, 0.743] |
| ollama/qwen2.5:7b-instruct@v2 | 261/443 | 0.826 [0.779, 0.870] | 0.728 [0.616, 0.805] | 0.803 [0.688, 0.879] | 0.443 | 0.808 [0.759, 0.854] |

## ollama/qwen2.5:7b-instruct

Strict problems scored: 253 of 253. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 05 Combinatorics | 8 | 0.000 | 0.000 [0.000, 0.000] | 0.000 |
| 11 Number theory | 112 | 0.927 | 0.902 [0.843, 0.954] | 0.914 |
| 12 Field theory and polynomials | 2 | 0.667 | 1.000 [1.000, 1.000] | 0.800 |
| 15 Linear and multilinear algebra; matrix theory | 31 | 0.933 | 0.452 [0.286, 0.636] | 0.609 |
| 20 Group theory and generalizations | 44 | 0.958 | 0.523 [0.372, 0.674] | 0.676 |
| 26 Real functions | 6 | 0.333 | 1.000 [1.000, 1.000] | 0.500 |
| 30 Functions of a complex variable | 8 | 1.000 | 0.250 [0.000, 0.572] | 0.400 |
| 40 Sequences, series, summability | 3 | 0.000 | 0.000 [0.000, 0.000] | 0.000 |
| 54 General topology | 38 | 1.000 | 0.763 [0.619, 0.892] | 0.866 |
| 60 Probability theory and stochastic processes | 1 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |

Codes outside the gold classes: 03 (45), 13 (4), 06 (1), 47 (1), 28 (1).

Accuracy by source: minif2f 1.000 (n=70), proofnet 0.608 (n=125), putnam 0.552 (n=58).

## ollama/qwen2.5:7b-instruct@v2

Strict problems scored: 253 of 253. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 05 Combinatorics | 8 | 0.296 | 1.000 [1.000, 1.000] | 0.457 |
| 11 Number theory | 112 | 0.968 | 0.812 [0.736, 0.883] | 0.883 |
| 12 Field theory and polynomials | 2 | 0.667 | 1.000 [1.000, 1.000] | 0.800 |
| 15 Linear and multilinear algebra; matrix theory | 31 | 1.000 | 0.645 [0.467, 0.811] | 0.784 |
| 20 Group theory and generalizations | 44 | 0.977 | 0.955 [0.886, 1.000] | 0.966 |
| 26 Real functions | 6 | 0.500 | 0.500 [0.000, 1.000] | 0.500 |
| 30 Functions of a complex variable | 8 | 1.000 | 0.500 [0.125, 0.875] | 0.667 |
| 40 Sequences, series, summability | 3 | 0.167 | 0.667 [0.000, 1.000] | 0.267 |
| 54 General topology | 38 | 0.973 | 0.947 [0.865, 1.000] | 0.960 |
| 60 Probability theory and stochastic processes | 1 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |

Codes outside the gold classes: 03 (2), 16 (2), 46 (1), 13 (1).

Accuracy by source: minif2f 0.929 (n=70), proofnet 0.848 (n=125), putnam 0.655 (n=58).

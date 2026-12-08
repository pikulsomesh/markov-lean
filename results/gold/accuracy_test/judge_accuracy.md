# Judge accuracy on the gold MSC set

Gold set: 261 strict problems in 10 classes and 182 family problems (from 763; 320 excluded). Intervals: 95% bootstrap over problems, 2000 resamples. Problems: the test half of the fixed dev/test split (`data/gold/msc_gold_eval_split.csv`, seed 20261125).

| judge | coverage | accuracy | macro-F1 | balanced acc. | majority baseline | family acc. |
|---|---|---|---|---|---|---|
| ollama/qwen2.5:7b-instruct | 261/443 | 0.682 [0.625, 0.736] | 0.543 [0.431, 0.620] | 0.580 [0.477, 0.640] | 0.429 | 0.682 [0.625, 0.739] |
| ollama/qwen2.5:7b-instruct@v2 | 261/443 | 0.801 [0.751, 0.851] | 0.686 [0.579, 0.767] | 0.789 [0.681, 0.865] | 0.429 | 0.801 [0.751, 0.851] |

## ollama/qwen2.5:7b-instruct

Strict problems scored: 261 of 261. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 05 Combinatorics | 8 | 0.000 | 0.000 [0.000, 0.000] | 0.000 |
| 11 Number theory | 112 | 0.910 | 0.902 [0.844, 0.953] | 0.906 |
| 12 Field theory and polynomials | 2 | 0.400 | 1.000 [1.000, 1.000] | 0.571 |
| 15 Linear and multilinear algebra; matrix theory | 39 | 0.933 | 0.359 [0.207, 0.514] | 0.519 |
| 20 Group theory and generalizations | 44 | 0.920 | 0.523 [0.380, 0.667] | 0.667 |
| 26 Real functions | 6 | 0.333 | 1.000 [1.000, 1.000] | 0.500 |
| 30 Functions of a complex variable | 8 | 1.000 | 0.250 [0.000, 0.601] | 0.400 |
| 40 Sequences, series, summability | 3 | 0.000 | 0.000 [0.000, 0.000] | 0.000 |
| 54 General topology | 38 | 1.000 | 0.763 [0.618, 0.889] | 0.866 |
| 60 Probability theory and stochastic processes | 1 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |

Codes outside the gold classes: 03 (46), 13 (5), 06 (1), 47 (1), 28 (1), 16 (1).

Accuracy by source: minif2f 1.000 (n=70), proofnet 0.571 (n=133), putnam 0.552 (n=58).

## ollama/qwen2.5:7b-instruct@v2

Strict problems scored: 261 of 261. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 05 Combinatorics | 8 | 0.296 | 1.000 [1.000, 1.000] | 0.457 |
| 11 Number theory | 112 | 0.948 | 0.812 [0.739, 0.881] | 0.875 |
| 12 Field theory and polynomials | 2 | 0.333 | 1.000 [1.000, 1.000] | 0.500 |
| 15 Linear and multilinear algebra; matrix theory | 39 | 1.000 | 0.513 [0.353, 0.667] | 0.678 |
| 20 Group theory and generalizations | 44 | 0.955 | 0.955 [0.884, 1.000] | 0.955 |
| 26 Real functions | 6 | 0.500 | 0.500 [0.000, 1.000] | 0.500 |
| 30 Functions of a complex variable | 8 | 1.000 | 0.500 [0.125, 0.875] | 0.667 |
| 40 Sequences, series, summability | 3 | 0.167 | 0.667 [0.000, 1.000] | 0.267 |
| 54 General topology | 38 | 0.973 | 0.947 [0.871, 1.000] | 0.960 |
| 60 Probability theory and stochastic processes | 1 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |

Codes outside the gold classes: 16 (4), 03 (2), 46 (1), 13 (1).

Accuracy by source: minif2f 0.929 (n=70), proofnet 0.797 (n=133), putnam 0.655 (n=58).

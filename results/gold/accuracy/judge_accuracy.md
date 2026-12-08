# Judge accuracy on the gold MSC set

Gold set: 546 strict problems in 11 classes and 346 family problems (from 1532; 640 excluded). Intervals: 95% bootstrap over problems, 2000 resamples.

| judge | coverage | accuracy | macro-F1 | balanced acc. | majority baseline | family acc. |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 892/892 | 0.888 [0.861, 0.914] | 0.781 [0.698, 0.837] | 0.804 [0.738, 0.870] | 0.408 | 0.867 [0.843, 0.888] |
| claude-sonnet-5-5 | 892/892 | 0.875 [0.846, 0.905] | 0.749 [0.663, 0.820] | 0.769 [0.694, 0.850] | 0.408 | 0.869 [0.846, 0.890] |
| ollama/qwen2.5:7b-instruct | 361/892 | 0.654 [0.601, 0.701] | 0.529 [0.444, 0.590] | 0.586 [0.514, 0.650] | 0.355 | 0.654 [0.604, 0.701] |
| ollama/qwen2.5:7b-instruct@v2 | 261/892 | 0.801 [0.751, 0.847] | 0.686 [0.578, 0.769] | 0.789 [0.679, 0.868] | 0.429 | 0.801 [0.751, 0.847] |

## claude-haiku-5-5

Strict problems scored: 546 of 546. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 03 Mathematical logic and foundations | 4 | 1.000 | 0.500 [0.000, 1.000] | 0.667 |
| 05 Combinatorics | 20 | 0.679 | 0.950 [0.833, 1.000] | 0.792 |
| 11 Number theory | 223 | 0.955 | 0.960 [0.931, 0.982] | 0.957 |
| 12 Field theory and polynomials | 7 | 0.400 | 0.857 [0.500, 1.000] | 0.545 |
| 15 Linear and multilinear algebra; matrix theory | 78 | 0.981 | 0.679 [0.577, 0.783] | 0.803 |
| 20 Group theory and generalizations | 93 | 0.989 | 0.935 [0.879, 0.979] | 0.961 |
| 26 Real functions | 13 | 0.591 | 1.000 [1.000, 1.000] | 0.743 |
| 30 Functions of a complex variable | 16 | 0.900 | 0.562 [0.312, 0.812] | 0.692 |
| 40 Sequences, series, summability | 11 | 0.500 | 0.455 [0.143, 0.778] | 0.476 |
| 54 General topology | 76 | 0.960 | 0.947 [0.892, 0.988] | 0.954 |
| 60 Probability theory and stochastic processes | 5 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |

Codes outside the gold classes: 46 (3), 28 (3), 16 (3), 47 (1), 22 (1), 13 (1), 08 (1).

Accuracy by source: minif2f 0.985 (n=136), proofnet 0.837 (n=282), putnam 0.898 (n=128).

## claude-sonnet-5-5

Strict problems scored: 546 of 546. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 03 Mathematical logic and foundations | 4 | 1.000 | 0.250 [0.000, 1.000] | 0.400 |
| 05 Combinatorics | 20 | 0.621 | 0.900 [0.750, 1.000] | 0.735 |
| 11 Number theory | 223 | 0.963 | 0.946 [0.916, 0.973] | 0.955 |
| 12 Field theory and polynomials | 7 | 0.462 | 0.857 [0.500, 1.000] | 0.600 |
| 15 Linear and multilinear algebra; matrix theory | 78 | 0.980 | 0.615 [0.500, 0.727] | 0.756 |
| 20 Group theory and generalizations | 93 | 0.989 | 0.957 [0.911, 0.990] | 0.973 |
| 26 Real functions | 13 | 0.526 | 0.769 [0.500, 1.000] | 0.625 |
| 30 Functions of a complex variable | 16 | 0.917 | 0.688 [0.444, 0.913] | 0.786 |
| 40 Sequences, series, summability | 11 | 0.471 | 0.727 [0.417, 1.000] | 0.571 |
| 54 General topology | 76 | 0.960 | 0.947 [0.896, 1.000] | 0.954 |
| 60 Probability theory and stochastic processes | 5 | 1.000 | 0.800 [0.333, 1.000] | 0.889 |

Codes outside the gold classes: 47 (6), 46 (4), 16 (4), 13 (2), 22 (1), 91 (1).

Accuracy by source: minif2f 0.985 (n=136), proofnet 0.826 (n=282), putnam 0.867 (n=128).

## ollama/qwen2.5:7b-instruct

Strict problems scored: 361 of 546. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 03 Mathematical logic and foundations | 4 | 0.057 | 1.000 [1.000, 1.000] | 0.108 |
| 05 Combinatorics | 20 | 1.000 | 0.200 [0.043, 0.400] | 0.333 |
| 11 Number theory | 128 | 0.906 | 0.898 [0.842, 0.947] | 0.902 |
| 12 Field theory and polynomials | 7 | 0.556 | 0.714 [0.333, 1.000] | 0.625 |
| 15 Linear and multilinear algebra; matrix theory | 50 | 0.955 | 0.420 [0.280, 0.561] | 0.583 |
| 20 Group theory and generalizations | 57 | 0.929 | 0.456 [0.327, 0.585] | 0.612 |
| 26 Real functions | 13 | 0.317 | 1.000 [1.000, 1.000] | 0.481 |
| 30 Functions of a complex variable | 16 | 1.000 | 0.375 [0.133, 0.640] | 0.545 |
| 40 Sequences, series, summability | 11 | 0.000 | 0.000 [0.000, 0.000] | 0.000 |
| 54 General topology | 50 | 1.000 | 0.780 [0.652, 0.895] | 0.876 |
| 60 Probability theory and stochastic processes | 5 | 1.000 | 0.600 [0.000, 1.000] | 0.750 |

Codes outside the gold classes: 13 (6), 16 (2), 06 (1), 47 (1), 28 (1), 91 (1).

Accuracy by source: minif2f 1.000 (n=77), proofnet 0.554 (n=195), putnam 0.573 (n=89).

## ollama/qwen2.5:7b-instruct@v2

Strict problems scored: 261 of 546. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 05 Combinatorics | 8 | 0.296 | 1.000 [1.000, 1.000] | 0.457 |
| 11 Number theory | 112 | 0.948 | 0.812 [0.735, 0.882] | 0.875 |
| 12 Field theory and polynomials | 2 | 0.333 | 1.000 [1.000, 1.000] | 0.500 |
| 15 Linear and multilinear algebra; matrix theory | 39 | 1.000 | 0.513 [0.359, 0.667] | 0.678 |
| 20 Group theory and generalizations | 44 | 0.955 | 0.955 [0.884, 1.000] | 0.955 |
| 26 Real functions | 6 | 0.500 | 0.500 [0.000, 1.000] | 0.500 |
| 30 Functions of a complex variable | 8 | 1.000 | 0.500 [0.125, 0.875] | 0.667 |
| 40 Sequences, series, summability | 3 | 0.167 | 0.667 [0.000, 1.000] | 0.267 |
| 54 General topology | 38 | 0.973 | 0.947 [0.865, 1.000] | 0.960 |
| 60 Probability theory and stochastic processes | 1 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |

Codes outside the gold classes: 16 (4), 46 (1), 13 (1).

Accuracy by source: minif2f 0.929 (n=70), proofnet 0.797 (n=133), putnam 0.655 (n=58).

# Judge accuracy on the gold MSC set

Gold set: 546 strict problems in 11 classes and 346 family problems (from 1532; 640 excluded). Intervals: 95% bootstrap over problems, 2000 resamples.

| judge | coverage | accuracy | macro-F1 | balanced acc. | majority baseline | family acc. |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 892/892 | 0.888 [0.861, 0.914] | 0.781 [0.698, 0.837] | 0.804 [0.738, 0.870] | 0.408 | 0.867 [0.843, 0.888] |
| claude-sonnet-5-5 | 892/892 | 0.875 [0.846, 0.905] | 0.749 [0.663, 0.820] | 0.769 [0.694, 0.850] | 0.408 | 0.869 [0.846, 0.890] |
| nim/nvidia/nemotron-3.5-super-vl-120b-a12b | 176/892 | 0.784 [0.722, 0.841] | 0.709 [0.621, 0.774] | 0.690 [0.612, 0.766] | 0.142 | 0.784 [0.722, 0.841] |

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

## nim/nvidia/nemotron-3.5-super-vl-120b-a12b

Strict problems scored: 176 of 546. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 03 Mathematical logic and foundations | 4 | 0.000 | 0.000 [0.000, 0.000] | 0.000 |
| 05 Combinatorics | 20 | 0.789 | 0.750 [0.533, 0.938] | 0.769 |
| 11 Number theory | 25 | 0.641 | 1.000 [1.000, 1.000] | 0.781 |
| 12 Field theory and polynomials | 7 | 0.667 | 0.571 [0.167, 1.000] | 0.615 |
| 15 Linear and multilinear algebra; matrix theory | 25 | 1.000 | 0.720 [0.529, 0.889] | 0.837 |
| 20 Group theory and generalizations | 25 | 1.000 | 0.800 [0.630, 0.947] | 0.889 |
| 26 Real functions | 13 | 0.611 | 0.846 [0.600, 1.000] | 0.710 |
| 30 Functions of a complex variable | 16 | 1.000 | 0.750 [0.500, 0.947] | 0.857 |
| 40 Sequences, series, summability | 11 | 0.700 | 0.636 [0.333, 0.917] | 0.667 |
| 54 General topology | 25 | 0.920 | 0.920 [0.792, 1.000] | 0.920 |
| 60 Probability theory and stochastic processes | 5 | 1.000 | 0.600 [0.000, 1.000] | 0.750 |

Codes outside the gold classes: 13 (3), 16 (1), 28 (1), 91 (1).

Accuracy by source: minif2f 1.000 (n=12), proofnet 0.767 (n=116), putnam 0.771 (n=48).

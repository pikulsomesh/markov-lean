# Judge accuracy on the gold MSC set

Gold set: 533 strict problems in 11 classes and 359 family problems (from 1532; 640 excluded). Intervals: 95% bootstrap over problems, 2000 resamples.

| judge | coverage | accuracy | macro-F1 | balanced acc. | majority baseline | family acc. |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 892/892 | 0.910 [0.886, 0.934] | 0.808 [0.720, 0.865] | 0.817 [0.748, 0.883] | 0.418 | 0.871 [0.849, 0.892] |
| claude-sonnet-5-5 | 892/892 | 0.897 [0.871, 0.921] | 0.772 [0.681, 0.839] | 0.780 [0.701, 0.858] | 0.418 | 0.876 [0.853, 0.898] |
| nim/nvidia/nemotron-3.5-super-vl-120b-a12b | 176/892 | 0.807 [0.743, 0.865] | 0.722 [0.634, 0.786] | 0.707 [0.629, 0.784] | 0.146 | 0.795 [0.733, 0.858] |

## claude-haiku-5-5

Strict problems scored: 533 of 533. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 03 Mathematical logic and foundations | 4 | 1.000 | 0.500 [0.000, 1.000] | 0.667 |
| 05 Combinatorics | 20 | 0.679 | 0.950 [0.833, 1.000] | 0.792 |
| 11 Number theory | 223 | 0.964 | 0.960 [0.932, 0.983] | 0.962 |
| 12 Field theory and polynomials | 7 | 0.667 | 0.857 [0.500, 1.000] | 0.750 |
| 15 Linear and multilinear algebra; matrix theory | 65 | 0.981 | 0.815 [0.712, 0.909] | 0.891 |
| 20 Group theory and generalizations | 93 | 1.000 | 0.935 [0.882, 0.980] | 0.967 |
| 26 Real functions | 13 | 0.591 | 1.000 [1.000, 1.000] | 0.743 |
| 30 Functions of a complex variable | 16 | 0.900 | 0.562 [0.316, 0.812] | 0.692 |
| 40 Sequences, series, summability | 11 | 0.500 | 0.455 [0.125, 0.786] | 0.476 |
| 54 General topology | 76 | 0.960 | 0.947 [0.889, 0.988] | 0.954 |
| 60 Probability theory and stochastic processes | 5 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |

Codes outside the gold classes: 46 (3), 28 (3), 47 (1), 22 (1), 08 (1).

Accuracy by source: minif2f 0.985 (n=136), proofnet 0.877 (n=269), putnam 0.898 (n=128).

## claude-sonnet-5-5

Strict problems scored: 533 of 533. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 03 Mathematical logic and foundations | 4 | 1.000 | 0.250 [0.000, 1.000] | 0.400 |
| 05 Combinatorics | 20 | 0.621 | 0.900 [0.750, 1.000] | 0.735 |
| 11 Number theory | 223 | 0.972 | 0.946 [0.914, 0.974] | 0.959 |
| 12 Field theory and polynomials | 7 | 0.667 | 0.857 [0.500, 1.000] | 0.750 |
| 15 Linear and multilinear algebra; matrix theory | 65 | 0.980 | 0.738 [0.631, 0.843] | 0.842 |
| 20 Group theory and generalizations | 93 | 1.000 | 0.957 [0.914, 0.990] | 0.978 |
| 26 Real functions | 13 | 0.526 | 0.769 [0.500, 1.000] | 0.625 |
| 30 Functions of a complex variable | 16 | 0.917 | 0.688 [0.438, 0.917] | 0.786 |
| 40 Sequences, series, summability | 11 | 0.471 | 0.727 [0.400, 1.000] | 0.571 |
| 54 General topology | 76 | 0.960 | 0.947 [0.893, 0.989] | 0.954 |
| 60 Probability theory and stochastic processes | 5 | 1.000 | 0.800 [0.333, 1.000] | 0.889 |

Codes outside the gold classes: 47 (6), 46 (4), 22 (1), 91 (1).

Accuracy by source: minif2f 0.985 (n=136), proofnet 0.866 (n=269), putnam 0.867 (n=128).

## nim/nvidia/nemotron-3.5-super-vl-120b-a12b

Strict problems scored: 171 of 533. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 03 Mathematical logic and foundations | 4 | 0.000 | 0.000 [0.000, 0.000] | 0.000 |
| 05 Combinatorics | 20 | 0.789 | 0.750 [0.538, 0.941] | 0.769 |
| 11 Number theory | 25 | 0.694 | 1.000 [1.000, 1.000] | 0.820 |
| 12 Field theory and polynomials | 7 | 0.667 | 0.571 [0.124, 1.000] | 0.615 |
| 15 Linear and multilinear algebra; matrix theory | 20 | 1.000 | 0.900 [0.750, 1.000] | 0.947 |
| 20 Group theory and generalizations | 25 | 1.000 | 0.800 [0.625, 0.952] | 0.889 |
| 26 Real functions | 13 | 0.611 | 0.846 [0.625, 1.000] | 0.710 |
| 30 Functions of a complex variable | 16 | 1.000 | 0.750 [0.529, 0.947] | 0.857 |
| 40 Sequences, series, summability | 11 | 0.700 | 0.636 [0.308, 0.929] | 0.667 |
| 54 General topology | 25 | 0.920 | 0.920 [0.800, 1.000] | 0.920 |
| 60 Probability theory and stochastic processes | 5 | 1.000 | 0.600 [0.000, 1.000] | 0.750 |

Codes outside the gold classes: 13 (2), 28 (1), 91 (1).

Accuracy by source: minif2f 1.000 (n=12), proofnet 0.802 (n=111), putnam 0.771 (n=48).

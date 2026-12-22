# Judge accuracy on the gold MSC set

Gold set: 546 strict problems in 11 classes and 346 family problems (from 1532; 640 excluded). Intervals: 95% bootstrap over problems, 2000 resamples.

| judge | coverage | accuracy | macro-F1 | balanced acc. | majority baseline | family acc. |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 176/892 | 0.830 [0.773, 0.881] | 0.811 [0.723, 0.871] | 0.800 [0.732, 0.870] | 0.142 | 0.830 [0.773, 0.881] |
| claude-sonnet-5-5 | 176/892 | 0.818 [0.761, 0.875] | 0.782 [0.687, 0.855] | 0.766 [0.689, 0.849] | 0.142 | 0.818 [0.761, 0.875] |
| nim/nvidia/nemotron-3.5-super-vl-120b-a12b | 176/892 | 0.784 [0.722, 0.841] | 0.709 [0.621, 0.774] | 0.690 [0.612, 0.766] | 0.142 | 0.784 [0.722, 0.841] |

## claude-haiku-5-5

Strict problems scored: 176 of 546. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 03 Mathematical logic and foundations | 4 | 1.000 | 0.500 [0.000, 1.000] | 0.667 |
| 05 Combinatorics | 20 | 0.864 | 0.950 [0.833, 1.000] | 0.905 |
| 11 Number theory | 25 | 0.857 | 0.960 [0.864, 1.000] | 0.906 |
| 12 Field theory and polynomials | 7 | 0.600 | 0.857 [0.556, 1.000] | 0.706 |
| 15 Linear and multilinear algebra; matrix theory | 25 | 0.944 | 0.680 [0.500, 0.852] | 0.791 |
| 20 Group theory and generalizations | 25 | 1.000 | 0.880 [0.737, 1.000] | 0.936 |
| 26 Real functions | 13 | 0.722 | 1.000 [1.000, 1.000] | 0.839 |
| 30 Functions of a complex variable | 16 | 1.000 | 0.562 [0.312, 0.800] | 0.720 |
| 40 Sequences, series, summability | 11 | 0.625 | 0.455 [0.154, 0.750] | 0.526 |
| 54 General topology | 25 | 0.889 | 0.960 [0.857, 1.000] | 0.923 |
| 60 Probability theory and stochastic processes | 5 | 1.000 | 1.000 [1.000, 1.000] | 1.000 |

Codes outside the gold classes: 28 (3), 46 (1), 16 (1), 13 (1), 08 (1).

Accuracy by source: minif2f 1.000 (n=12), proofnet 0.776 (n=116), putnam 0.917 (n=48).

## claude-sonnet-5-5

Strict problems scored: 176 of 546. Scored on a step label (no proof label): 0. Invalid codes: 0.

| class | n | precision | recall [95% CI] | F1 |
|---|---|---|---|---|
| 03 Mathematical logic and foundations | 4 | 1.000 | 0.250 [0.000, 1.000] | 0.400 |
| 05 Combinatorics | 20 | 0.783 | 0.900 [0.762, 1.000] | 0.837 |
| 11 Number theory | 25 | 0.857 | 0.960 [0.857, 1.000] | 0.906 |
| 12 Field theory and polynomials | 7 | 0.667 | 0.857 [0.500, 1.000] | 0.750 |
| 15 Linear and multilinear algebra; matrix theory | 25 | 0.941 | 0.640 [0.444, 0.828] | 0.762 |
| 20 Group theory and generalizations | 25 | 1.000 | 0.920 [0.800, 1.000] | 0.958 |
| 26 Real functions | 13 | 0.714 | 0.769 [0.500, 1.000] | 0.741 |
| 30 Functions of a complex variable | 16 | 1.000 | 0.688 [0.437, 0.917] | 0.815 |
| 40 Sequences, series, summability | 11 | 0.571 | 0.727 [0.429, 1.000] | 0.640 |
| 54 General topology | 25 | 0.885 | 0.920 [0.792, 1.000] | 0.902 |
| 60 Probability theory and stochastic processes | 5 | 1.000 | 0.800 [0.333, 1.000] | 0.889 |

Codes outside the gold classes: 16 (2), 46 (1), 47 (1), 13 (1), 91 (1).

Accuracy by source: minif2f 1.000 (n=12), proofnet 0.784 (n=116), putnam 0.854 (n=48).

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

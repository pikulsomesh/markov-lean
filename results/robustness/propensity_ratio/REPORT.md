# Whole-proof against one-goal labels: exact cell matching against propensity weights

Inputs: `data/repro/pilot_judge_labels.parquet` (Claude Haiku 5.5, context A), `data/repro/claude_one_goal/labels.parquet` (contexts B and C), `data/repro/pilot_steps.parquet`. Goal-text matrices on the steps of the one-goal run's proofs, as in `annotation_matrix`. 2000 proof-bootstrap draws, seed 0. No API call.

Command:

```
PYTHONPATH=src python -m markov_lean.propensity_ratio --out results/robustness/propensity_ratio --n-boot 2000 --seed 0
```

Exact: the paper's `rho_wp` (adjacent pairs matched to far pairs 3-10 labelled steps apart in the same proof and `all3` similarity cell). Propensity weights within proof: every far pair of the proof weighted by the odds of a logistic propensity of being adjacent given the same similarity variables, normalised within the proof. Within proof x coarse cell: the same weights normalised within the proof, the target Jaccard bin and the quintile of the full-state cosine distance (25 coarse cells instead of the 250 `all3` cells). All rows use the same pairs and the same bootstrap draws; the last ratio divides the whole-proof ratio by the one-goal ratio (below 1: fewer switches in whole-proof labels).

## A, whole proof against B, one goal, statement shown

30763 steps labelled in both, 2114 proofs with 2+ such steps; 28649 adjacent and 141448 far pairs.

| method | rho_wp A [95% CI] | rho_wp B [95% CI] | A over B [95% CI] | adjacent pairs used | proofs used |
|---|---|---|---|---|---|
| exact all3 cells (paper) | 0.855 [0.826, 0.882] | 0.989 [0.951, 1.028] | 0.864 [0.823, 0.907] | 13753 of 28649 (48.0%) | 1923 |
| propensity weights within proof | 0.770 [0.749, 0.792] | 0.961 [0.934, 0.990] | 0.802 [0.771, 0.831] | 28535 of 28649 (99.6%) | 2000 |
| propensity weights within proof x coarse cell | 0.830 [0.805, 0.855] | 1.006 [0.972, 1.043] | 0.825 [0.787, 0.862] | 19872 of 28649 (69.4%) | 1982 |

Propensity model: 26 features, McFadden R2 0.215; fitted propensities 1st / 50th / 99th percentile 0.043 / 0.090 / 0.835; effective number of weighted far pairs (within proof) 39653 of 141448.

Balance: standardised mean difference, adjacent pairs that enter minus far pairs as weighted (0 = balanced).

| similarity variable | unweighted | exact all3 cells (paper) | propensity weights within proof | propensity weights within proof x coarse cell |
|---|---|---|---|---|
| full-state cosine distance | -0.732 | -0.023 | -0.307 | -0.050 |
| target cosine distance | -0.606 | +0.003 | -0.158 | +0.009 |
| Jaccard bin | +0.870 | +0.000 | +0.236 | +0.000 |
| identical target | +0.566 | +0.000 | +0.187 | +0.000 |

## A, whole proof against C, one goal, name and statement hidden

30763 steps labelled in both, 2114 proofs with 2+ such steps; 28649 adjacent and 141448 far pairs.

| method | rho_wp A [95% CI] | rho_wp C [95% CI] | A over C [95% CI] | adjacent pairs used | proofs used |
|---|---|---|---|---|---|
| exact all3 cells (paper) | 0.855 [0.826, 0.882] | 1.019 [0.978, 1.064] | 0.838 [0.796, 0.881] | 13753 of 28649 (48.0%) | 1923 |
| propensity weights within proof | 0.770 [0.749, 0.792] | 0.947 [0.917, 0.976] | 0.814 [0.783, 0.845] | 28535 of 28649 (99.6%) | 2000 |
| propensity weights within proof x coarse cell | 0.830 [0.805, 0.855] | 1.002 [0.966, 1.042] | 0.828 [0.791, 0.869] | 19872 of 28649 (69.4%) | 1982 |

Propensity model: 26 features, McFadden R2 0.215; fitted propensities 1st / 50th / 99th percentile 0.043 / 0.090 / 0.835; effective number of weighted far pairs (within proof) 39653 of 141448.

Balance: standardised mean difference, adjacent pairs that enter minus far pairs as weighted (0 = balanced).

| similarity variable | unweighted | exact all3 cells (paper) | propensity weights within proof | propensity weights within proof x coarse cell |
|---|---|---|---|---|
| full-state cosine distance | -0.732 | -0.023 | -0.307 | -0.050 |
| target cosine distance | -0.606 | +0.003 | -0.158 | +0.009 |
| Jaccard bin | +0.870 | +0.000 | +0.236 | +0.000 |
| identical target | +0.566 | +0.000 | +0.187 | +0.000 |

## Reading

A/B: exact all3 cells 0.864 [0.823, 0.907], propensity weights within proof 0.802 [0.771, 0.831], propensity weights within proof x coarse cell 0.825 [0.787, 0.862]; A/C: exact all3 cells 0.838 [0.796, 0.881], propensity weights within proof 0.814 [0.783, 0.845], propensity weights within proof x coarse cell 0.828 [0.791, 0.869]. Exact matching uses 13753 of 28649 adjacent pairs (48.0%); weighting within proof keeps 28535 (99.6%) and within proof x coarse cell 19872 (69.4%). The largest absolute standardised difference left is 0.023 (exact), 0.307 (within proof) and 0.050 (within proof x coarse cell): within a proof the far pairs often do not cover the adjacent pairs' similarity, so the weights alone cannot balance it, and the more of the adjacent pairs' extra similarity is left, the lower each context's ratio (A: 0.770, 0.830, 0.855). On identical pairs and weights the whole-proof over one-goal ratio ranges from 0.802 to 0.864 (A/B) and from 0.814 to 0.838 (A/C) across the three estimators, and every interval lies below 1.

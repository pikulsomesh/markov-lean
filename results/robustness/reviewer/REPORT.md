# Reviewer-bank checks on the existing labels

Inputs: `data/pilot3/judge_labels.parquet`, `data/pilot3/sample_steps.parquet`, `data/leandojo`. 128559 steps of 8423 pilot proofs. 2000 bootstrap resamples, seed 0. Matched ratios use the headline spec (consensus, all3 cells, adjacent = lag 1, far = lags 3-10). No API call.

## 1. Prevalence: share of proofs that change area at least once (A1, A2, B1, D9)

| variant | proofs | prevalence | 95% CI, proofs resampled | 95% CI, files resampled |
|---|---|---|---|---|
| agreed steps (paper) | 7781 | 0.359 | [0.349, 0.370] | [0.341, 0.378] |
| new area lasts 2+ labelled steps | 7781 | 0.306 | [0.296, 0.317] | [0.289, 0.323] |
| new area lasts 3+ labelled steps | 7781 | 0.237 | [0.227, 0.246] | [0.223, 0.252] |
| ten most-confused pairs do not count | 7781 | 0.288 | [0.279, 0.299] | [0.270, 0.307] |
| six coarse groups | 7781 | 0.226 | [0.218, 0.236] | [0.211, 0.242] |
| confused pairs excluded and new area 2+ | 7781 | 0.250 | [0.241, 0.260] | [0.234, 0.266] |
| coarse groups and new area 2+ | 7781 | 0.193 | [0.184, 0.201] | [0.178, 0.207] |

Reweighted to the tactic-length mix of all 8,423 proofs with 8+ tactics: 0.356 [0.346, 0.366] (files resampled [0.339, 0.373]).

| tactic length | proofs | prevalence | share of labelled proofs | share of all 8+ proofs |
|---|---|---|---|---|
| 8-11 | 3669 | 0.265 | 47.2% | 48.5% |
| 12-15 | 1661 | 0.344 | 21.3% | 21.2% |
| 16-23 | 1430 | 0.457 | 18.4% | 17.8% |
| 24-31 | 511 | 0.548 | 6.6% | 6.4% |
| 32-48 | 343 | 0.609 | 4.4% | 4.2% |
| 49+ | 167 | 0.641 | 2.1% | 2.0% |

All 40,045 multi-step LeanDojo training proofs (31,342 of them have 2-7 tactics and no labels): lower bound 0.078 (short proofs counted as never switching); logistic extrapolation in log length 0.164 [0.151, 0.175]. The fit predicts 0.07, 0.10, 0.13, 0.16, 0.19, 0.21 for 2-7 tactics. This is an extrapolation below the labelled range.

## 2. Clustered intervals (D9): headline matched ratio and the calibrated ratio

| resampled unit | clusters | judges rho_wp [95% CI] | classifier rho_wp [95% CI] | calibrated [95% CI] | share of resamples >= 1 |
|---|---|---|---|---|---|
| proof | 7781 | 0.897 [0.874, 0.920] | 0.957 [0.925, 0.989] | 0.937 [0.898, 0.978] | 0.0015 |
| file | 2116 | 0.897 [0.873, 0.922] | 0.957 [0.925, 0.990] | 0.937 [0.899, 0.980] | 0.0015 |
| namespace | 2387 | 0.897 [0.874, 0.919] | 0.957 [0.925, 0.988] | 0.937 [0.900, 0.973] | 0.0005 |
| folder | 30 | 0.897 [0.863, 0.927] | 0.957 [0.913, 0.995] | 0.937 [0.889, 0.978] | 0.0015 |

## 3. Judge-free goal label from where the goal's constants are declared (twelve-question #5)

Each identifier in the goal (scope `state`: every hypothesis type and the target; scope `target`: the turnstile lines only), other than names bound in the goal's context, is placed in a Mathlib file through the LeanDojo theorem index (opened namespaces, exact name, the namespace the constant names, namespace majority, unique suffix), and the step takes the most common MSC code. A deterministic, content-only labeller.

**Scope `state`.** Labels 85.6% of steps (382,156 of 1,409,932 identifiers placed). On the 79,007 steps both label, agreement with the consensus 60.8% (kappa 0.58); Haiku 50.5%, Sonnet 54.8%.

| labeller (same steps) | raw ratio [95% CI] | matched rho_wp [95% CI] | coverage of adjacent pairs |
|---|---|---|---|
| judges (consensus) | 0.715 [0.702, 0.727] | 0.895 [0.868, 0.921] | 44% |
| constant provenance | 0.584 [0.561, 0.609] | 0.959 [0.903, 1.019] | 44% |

Judges over constant provenance on the same pairs: **0.933** [0.872, 0.997] (share of resamples >= 1: 0.0220). Constant provenance alone on all 7,304 proofs it covers: raw 0.499 [0.478, 0.518], matched 0.969 [0.921, 1.020].

**Scope `target`.** Labels 25.2% of steps (40,893 of 241,668 identifiers placed). On the 23,874 steps both label, agreement with the consensus 52.8% (kappa 0.49); Haiku 44.3%, Sonnet 48.5%.

| labeller (same steps) | raw ratio [95% CI] | matched rho_wp [95% CI] | coverage of adjacent pairs |
|---|---|---|---|
| judges (consensus) | 0.820 [0.798, 0.842] | 0.895 [0.826, 0.960] | 32% |
| constant provenance | 0.742 [0.723, 0.761] | 0.990 [0.945, 1.034] | 32% |

Judges over constant provenance on the same pairs: **0.904** [0.823, 0.982] (share of resamples >= 1: 0.0100). Constant provenance alone on all 4,075 proofs it covers: raw 0.678 [0.661, 0.697], matched 0.963 [0.925, 1.001].

## 4. Do dropped disagreement steps sit at switches? (C7)

27.3% of doubly-labelled steps are disagreements. A gap between consecutive agreed steps holds a disagreement step in 34.3% [0.332, 0.354] of consensus switches and 8.7% [0.085, 0.090] of stays.

| judge | pairs touching a disagreement step | their switch rate | switch rate of agreed pairs | share of the judge's switches touching one |
|---|---|---|---|---|
| haiku | 37.0% | 0.416 | 0.081 | 75.2% |
| sonnet | 37.0% | 0.348 | 0.081 | 71.7% |

| judge | pairs used | rho_wp [95% CI] | coverage |
|---|---|---|---|
| haiku | all pairs | 0.846 [0.832, 0.860] | 49% |
| haiku | both steps agreed | 0.814 [0.787, 0.843] | 44% |
| haiku | touching a disagreement | 0.896 [0.881, 0.911] | 44% |
| sonnet | all pairs | 0.865 [0.850, 0.881] | 49% |
| sonnet | both steps agreed | 0.814 [0.787, 0.843] | 44% |
| sonnet | touching a disagreement | 0.920 [0.904, 0.937] | 44% |

## 5. Adjacent pairs the all3 matching keeps against those it drops (D5)

| feature | matched | dropped | standardised difference |
|---|---|---|---|
| raw ratio (switch share / shuffle expectation) | 0.781 | 0.555 |  |
| pairs | 37,075 | 46,194 | |
| switch (raw) | 0.129 | 0.093 | +0.11 |
| labelled length | 19.319 | 14.678 | +0.47 |
| log labelled length | 2.815 | 2.528 | +0.52 |
| relative position | 0.474 | 0.437 | +0.13 |
| goal-target Jaccard | 0.495 | 0.670 | -0.55 |
| identical target | 0.191 | 0.322 | -0.30 |
| full-state cosine distance | 0.156 | 0.083 | +0.47 |
| target cosine distance | 0.510 | 0.331 | +0.42 |
| structural tactic between | 0.455 | 0.527 | -0.14 |
| goal count changes | 0.017 | 0.015 | +0.02 |
| state over 1,500 chars | 0.021 | 0.010 | +0.09 |
| tactic other | 0.234 | 0.223 | +0.03 |
| tactic rw | 0.147 | 0.185 | -0.10 |
| tactic have | 0.069 | 0.136 | -0.22 |
| tactic exact | 0.139 | 0.054 | +0.29 |
| tactic simp | 0.099 | 0.069 | +0.11 |
| tactic refine | 0.066 | 0.081 | -0.06 |
| tactic apply | 0.052 | 0.043 | +0.04 |
| tactic intro | 0.036 | 0.055 | -0.09 |
| area 28 | 0.127 | 0.121 | +0.02 |
| area 13 | 0.097 | 0.102 | -0.02 |
| area 26 | 0.104 | 0.081 | +0.08 |
| area 18 | 0.082 | 0.087 | -0.02 |
| area 11 | 0.091 | 0.080 | +0.04 |
| area 54 | 0.073 | 0.090 | -0.06 |
| folder Analysis | 0.133 | 0.139 | -0.02 |
| folder MeasureTheory | 0.133 | 0.123 | +0.03 |
| folder RingTheory | 0.089 | 0.094 | -0.02 |
| folder Data | 0.070 | 0.080 | -0.04 |
| folder Algebra | 0.076 | 0.075 | +0.00 |

## 6. Cut and sampled steps (B2, B4)

Goal states over 1,500 characters (cut in the middle for the judges): 1.8% of steps, 1.4% of agreed steps. Proofs shown as an even sample of 48: 2.0% of proofs, holding 6.3% of agreed steps.

| variant | proofs | adjacent pairs matched | rho_wp [95% CI] |
|---|---|---|---|
| all (headline) | 6578 | 37075 | 0.897 [0.874, 0.919] |
| without states over 1,500 chars | 6537 | 36166 | 0.893 [0.871, 0.917] |
| without sampled (49+ step) proofs | 6405 | 33562 | 0.894 [0.870, 0.919] |
| adjacent = consecutive tactics | 6127 | 30996 | 0.820 [0.792, 0.848] |
| all three | 5974 | 28632 | 0.819 [0.790, 0.848] |

## Elsewhere

- The shuffled-order control (D3) and every judge on the gold set (C3-C5) need the Mac's `results/context_control/` and `results/gold/`: see `markov_lean.judge_checks` (`results/judge_checks/`). The RH analysed-vs-missing comparison (F7) and the AI vs human leave-one-project-out need the case labels: see `markov_lean.case_checks` (`results/case_checks/`).

Total time 492 s.

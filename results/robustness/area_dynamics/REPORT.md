# Area dynamics on the consensus labels

Inputs: {'labels': 'data/pilot3/judge_labels.parquet', 'steps': 'data/pilot3/sample_steps.parquet'}. 7781 proofs with 2+ consensus-labelled steps, 83269 moves between consecutive labelled steps. No API call.

## 1. Detours and lasting moves

| | observed [95% CI over proofs] | shuffle of each proof's areas |
|---|---|---|
| detour | 59.6% [58.6%, 60.6%] | 73.5% |
| immediate return | 25.8% [24.9%, 26.7%] | 39.6% |
| later return | 33.8% | 33.9% |
| lasting move | 40.4% [39.4%, 41.4%] | 26.5% |

9069 switches. Of the 2791 proofs that switch, 60.5% end in a different area from the one they start in.

## 2. Dwell and return hazards

Leaving an area after d labelled steps in it (runs at the proof end censored):

| d | observed | shuffle |
|---|---|---|
| 1 | 0.243 | 0.410 |
| 2 | 0.177 | 0.233 |
| 3 | 0.110 | 0.140 |
| 4 | 0.087 | 0.091 |
| 5 | 0.066 | 0.065 |
| 6 | 0.060 | 0.044 |
| 7 | 0.046 | 0.032 |
| 8 | 0.039 | 0.027 |
| 9 | 0.035 | 0.024 |
| 10 | 0.039 | 0.021 |

Returning to the proof's first area after d labelled steps away (5 = 5 or more):

| d | P(return next) | at risk |
|---|---|---|
| 1 | 0.357 | 4220 |
| 2 | 0.291 | 2380 |
| 3 | 0.214 | 1482 |
| 4 | 0.188 | 997 |
| 5 | 0.113 | 3096 |

## 3. Memory: Chapman-Kolmogorov test of a first-order area chain

| lag | same area, observed | predicted by the first-order chain |
|---|---|---|
| 2 | 0.855 | 0.799 |
| 3 | 0.842 | 0.724 |
| 4 | 0.832 | 0.660 |
| 6 | 0.819 | 0.559 |

## 4. Direction (pairs with 50+ moves either way, BH q < 0.05)

| move | moves | reverse | detour share | q |
|---|---|---|---|---|
| Measure, integration -> Real functions | 503 | 385 | 66.6% | 0.0038 |
| Functional analysis -> Real functions | 193 | 130 | 59.6% | 0.01 |
| Probability -> Measure, integration | 187 | 126 | 52.4% | 0.01 |

Top pairs by moves:

| move | moves | reverse | detour share | ends in destination |
|---|---|---|---|---|
| Measure, integration -> Real functions | 503 | 385 | 66.6% | 58.4% |
| Real functions -> Measure, integration | 385 | 503 | 72.7% | 42.9% |
| Measure, integration -> General topology | 336 | 285 | 73.2% | 47.3% |
| General topology -> Real functions | 285 | 266 | 57.5% | 72.3% |
| General topology -> Measure, integration | 285 | 336 | 61.8% | 47.7% |
| Real functions -> General topology | 266 | 285 | 75.6% | 26.7% |
| Functional analysis -> Real functions | 193 | 130 | 59.6% | 67.4% |
| Probability -> Measure, integration | 187 | 126 | 52.4% | 61.0% |
| Fields, polynomials -> Number theory | 168 | 136 | 64.3% | 58.3% |
| Number theory -> Real functions | 140 | 118 | 64.3% | 57.1% |
| Number theory -> Fields, polynomials | 136 | 168 | 64.0% | 52.2% |
| Real functions -> Functional analysis | 130 | 193 | 73.1% | 31.5% |

## 5. Tactics at switches (log-odds z; base switch rate 10.9%)

| tactic | moves | switch rate | z |
|---|---|---|---|
| `exact` | 7629 | 17.3% | +19.6 |
| `filter_upwards` | 488 | 26.8% | +10.6 |
| `simpa` | 1263 | 20.0% | +10.2 |
| `positivity` | 315 | 23.5% | +6.8 |
| `linarith` | 292 | 23.6% | +6.6 |
| `convert` | 810 | 18.1% | +6.5 |
| `rwa` | 786 | 17.7% | +6.0 |
| `ring` | 257 | 22.6% | +5.7 |
| `have` | 8841 | 12.5% | +5.5 |
| `norm_num` | 215 | 22.3% | +5.1 |
| `simp_rw` | 1242 | 14.9% | +4.5 |
| `field_simp` | 132 | 21.2% | +3.6 |
| `use` | 616 | 3.9% | -5.2 |
| `dsimp` | 908 | 4.6% | -5.8 |
| `rw` | 13995 | 9.6% | -5.8 |
| `ext` | 1017 | 3.9% | -6.7 |
| `by_cases` | 1101 | 3.7% | -7.2 |
| `constructor` | 969 | 2.8% | -7.4 |
| `rintro` | 1892 | 4.6% | -8.4 |
| `intro` | 3828 | 5.2% | -11.2 |

## 6. Next-area prediction (5 folds grouped by Mathlib file)

| model | log loss | switch AUROC | dest. top-1 | dest. top-3 | top-3, returns | top-1, new area | top-3, new area |
|---|---|---|---|---|---|---|---|
| marginal | 2.878 |  | 0.148 | 0.372 | 0.406 | 0.096 | 0.321 |
| first-order chain | 0.575 | 0.671 | 0.307 | 0.607 | 0.616 | 0.298 | 0.594 |
| second-order chain | 0.526 | 0.742 | 0.454 | 0.686 | 0.752 | 0.297 | 0.590 |
| first-order chain within folder | 0.524 | 0.766 | 0.429 | 0.712 | 0.748 | 0.348 | 0.660 |
| first-order chain with dwell | 0.549 | 0.765 | 0.307 | 0.607 | 0.616 | 0.298 | 0.594 |
| first-order chain, return-home boost | 0.533 | 0.760 | 0.500 | 0.732 | 0.830 | 0.276 | 0.588 |
| goal text, current and home area (destination only) |  |  | 0.597 | 0.838 | 0.895 | 0.431 | 0.754 |
| goal text, area and dwell (switch only) |  | 0.770 |  |  |  |  |  |

Switch destinations: 59.6% go to an area already seen in the proof. Destination accuracy ranks the true area among the other areas.

## 7. Robustness

| labels | proofs | switches | detour share | CK lag 6 observed | CK lag 6 chain | return hazard d=1 | d=5+ |
|---|---|---|---|---|---|---|---|
| consensus | 7781 | 9069 | 59.6% | 0.819 | 0.559 | 0.357 | 0.113 |
| consensus, confidence >= 0.7 | 4995 | 875 | 42.1% | 0.969 | 0.886 | 0.320 | 0.098 |
| Haiku alone | 8423 | 23999 | 65.1% | 0.680 | 0.331 | 0.367 | 0.086 |
| Sonnet alone | 8423 | 21048 | 66.8% | 0.708 | 0.376 | 0.410 | 0.115 |

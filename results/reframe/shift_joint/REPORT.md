# Off-by-one labels: three estimates and the no-order range where they jointly hold

No API call. Inputs: the two identical whole-proof calls of Haiku and Sonnet on the 300 control proofs (as in rerun_blocks), the drawn no-order replicates of tree_no_order and trace_pinned, the switch-timing asymmetry of label_alignment and the shift grid of paired_stats. 95% percentile intervals from 2000 bootstrap resamples over proofs (seed 0).

Command: `PYTHONPATH=src python -m markov_lean.shift_joint --out results/reframe/shift_joint --n-boot 2000 --seed 0 --draws 20`

Observed consensus rho_wp 0.897 [0.874, 0.919]; F ratio (trace-adjacent pairs that are not tree edges) 0.984 [0.963, 1.006].

## Part A: two identical calls, by label set

| labels | proofs | steps | disagreement | displaced boundary | lone flip | other single step | block (2+) | shift per call, pooled ref. | shift per call, line ref. | shift per call, displaced boundaries |
|---|---|---|---|---|---|---|---|---|---|---|
| haiku | 300 | 5,166 | 14.9 [12.9, 17.0]% | 45: 5.9 [4.0, 8.0]% | 124: 16.1 [12.9, 19.7]% | 137: 17.8 [14.5, 21.5]% | 463: 60.2 [54.0, 66.0]% | 7.5 [3.3, 11.7]% | 6.9 [0.7, 13.3]% | 8.3 [5.8, 11.1]% |
| sonnet | 300 | 5,166 | 9.7 [8.0, 11.5]% | 39: 7.8 [5.3, 10.9]% | 91: 18.2 [14.0, 22.8]% | 98: 19.6 [15.1, 24.9]% | 272: 54.4 [45.7, 62.2]% | 4.6 [1.3, 7.8]% | 2.9 [-2.1, 8.0]% | 6.0 [4.1, 8.0]% |
| consensus | 292 | 3,506 | 0.9 [0.5, 1.6]% | 2: 6.1 [0.0, 19.0]% | 9: 27.3 [10.3, 56.0]% | 7: 21.2 [7.7, 43.8]% | 15: 45.5 [7.7, 70.5]% | 0.1 [-1.2, 1.6]% | 0.8 [-0.8, 3.0]% | 0.5 [0.0, 1.2]% |

Shares of disagreements are shares of the disagreement steps of that label set. Consensus: run 1 against run 2 on the steps with a consensus label in both runs.

Haiku disagreement steps with a consensus label in both runs: 33 of 769, 4.3 [2.2, 7.1]%; of Haiku's displaced boundaries 2 of 45, 4.4 [0.0, 11.3]%.

Labels two judges shifting independently within one call would both shift at the same step in the same direction (s_H s_S / 2, pooled reference): 0.17 [0.04, 0.35]%.

## Part B: no-order rho_wp by reading

Label restriction's shift bound (97.5% quantile, F inside its interval): 4.9%. Switch-timing asymmetry 0.0014 [-0.0033, 0.0062], read as 4.6% [-10.8, 20.2] one step early. Haiku two-call interval used for comparison: 3.3% to 11.7%.

| reading | effective n | shift 2.5% / 50% / 97.5% | no-order rho_wp 2.5% to 97.5% (median) | share at or below observed | gap, no-order minus observed [95%] |
|---|---|---|---|---|---|
| all drawn replicates (error rates and shift over their measured ranges) | 9000 | 0.3 / 6.8 / 19.2% | 0.800 to 0.978 (0.898) | 0.489 | -0.002 [-0.098, 0.083] |
| shift share at most the label restriction's 97.5% quantile, error rates free | 3238 | 0.1 / 2.4 / 4.8% | 0.874 to 0.988 (0.939) | 0.111 | 0.040 [-0.026, 0.096] |
| shift share inside the Haiku two-call interval, error rates free | 4927 | 3.5 / 7.1 / 11.1% | 0.835 to 0.952 (0.898) | 0.481 | 0.000 [-0.064, 0.061] |
| weighted by the switch-timing asymmetry | 7324 | 0.2 / 5.2 / 17.1% | 0.816 to 0.982 (0.909) | 0.398 | 0.010 [-0.082, 0.089] |
| label restriction: F ratio inside its observed 95% interval | 1399 | 0.1 / 1.6 / 4.9% | 0.936 to 0.993 (0.960) | 0.000 | 0.066 [0.031, 0.103] |
| label restriction: normal likelihood of the observed F ratio | 1307 | 0.1 / 1.5 / 4.8% | 0.933 to 0.992 (0.964) | 0.000 | 0.067 [0.029, 0.103] |
| label restriction (likelihood) times switch-timing asymmetry | 1242 | 0.1 / 1.5 / 4.6% | 0.934 to 0.992 (0.964) | 0.000 | 0.067 [0.030, 0.103] |
| label restriction (interval) times switch-timing asymmetry | 1355 | 0.1 / 1.6 / 4.6% | 0.936 to 0.993 (0.961) | 0.000 | 0.066 [0.030, 0.104] |
| label restriction (likelihood), shift share inside the Haiku two-call interval | 302 | 3.4 / 4.0 / 6.2% | 0.924 to 0.972 (0.951) | 0.000 | 0.054 [0.021, 0.085] |

Joint reading by labeller:

| labeller | effective n | shift 97.5% | no-order rho_wp 2.5% to 97.5% | gap [95%] |
|---|---|---|---|---|
| sampled | 345 | 4.6% | 0.934 to 0.994 | 0.070 [0.032, 0.105] |
| argmax | 260 | 4.2% | 0.930 to 0.986 | 0.063 [0.026, 0.098] |
| target | 637 | 4.8% | 0.935 to 0.992 | 0.068 [0.031, 0.103] |

Central error rates (paired_stats grid, labeller means) over shift 0 to 4.6%: 0.923 to 0.989 (at 0: 0.963 to 0.989; at the upper end: 0.923 to 0.946).

## Reading

- The timing asymmetry and the label restriction measure the whole shifted share of the consensus labels; the two calls measure only the part of one judge's shifting that changes between calls, and count a step the calls give to different sides of a boundary as a shift.
- A shift that one judge makes and the other does not removes the step from the consensus, so a judge's call-to-call shifting reaches the consensus only where both judges shift the same step the same way.
- The label restriction assumes that trace-adjacent pairs that are not tree edges carry no order of their own; error runs that follow the goal tree are not modelled and are not covered by it.
- The gap interval combines the weighted no-order replicates with a normal draw for the observed value; it does not include the uncertainty of the error-rate calibration beyond the drawn ranges.

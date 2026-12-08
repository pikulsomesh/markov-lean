# Judge-context control: Claude API judges

300 proofs (the Qwen control's sample). Switching is measured in the true step order on the steps labelled in both conditions; rho is the mean switch rate over the mean exact within-proof shuffle rate, with 95% proof-bootstrap CIs. The matched ratio is (1 - adjacent agreement) / (1 - far agreement) after reweighting far pairs (3+ labelled positions apart) to the adjacent pairs' goal-state content distances (context_free.order_excess).

Ordered labels: a fresh ordered rerun (main rows) and the production labels.

| judge | ordered from | proofs | steps | rho ordered | rho shuffled | shuffled - ordered | matched ordered | matched shuffled | kappa |
|---|---|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | production | 280 | 4573 | 0.72 [0.68, 0.76] | 0.80 [0.76, 0.83] | 0.07 [0.03, 0.11] | 0.78 [0.72, 0.85] | 0.84 [0.78, 0.93] | 0.71 |
| claude-haiku-5-5 | ordered | 280 | 4573 | 0.75 [0.71, 0.78] | 0.80 [0.76, 0.83] | 0.05 [0.01, 0.09] | 0.79 [0.72, 0.88] | 0.84 [0.78, 0.93] | 0.71 |
| claude-sonnet-5-5 | production | 300 | 5165 | 0.73 [0.69, 0.77] | 0.70 [0.66, 0.73] | -0.03 [-0.07, -0.00] | 0.73 [0.68, 0.80] | 0.75 [0.69, 0.83] | 0.84 |
| claude-sonnet-5-5 | ordered | 300 | 5165 | 0.69 [0.66, 0.73] | 0.70 [0.66, 0.73] | 0.00 [-0.03, 0.03] | 0.74 [0.68, 0.81] | 0.75 [0.69, 0.83] | 0.82 |
| consensus | production | 260 | 2949 | 0.75 [0.70, 0.81] | 0.74 [0.68, 0.80] | -0.01 [-0.04, 0.01] | 0.85 [0.71, 1.08] | 0.85 [0.69, 1.08] | 0.97 |
| consensus | ordered | 265 | 2978 | 0.74 [0.68, 0.80] | 0.73 [0.67, 0.79] | -0.01 [-0.04, 0.02] | 0.81 [0.69, 1.04] | 0.84 [0.72, 1.05] | 0.96 |

Run-to-run check, production vs fresh ordered labels (both in order):

- claude-haiku-5-5: kappa 0.81, raw agreement 0.85 on 5166 steps; rho 0.71 vs 0.74
- claude-sonnet-5-5: kappa 0.87, raw agreement 0.90 on 5166 steps; rho 0.73 vs 0.69
- consensus: kappa 0.99, raw agreement 0.99 on 3506 steps; rho 0.75 vs 0.73

Reading: if the judges' coherence came from smoothing along the order they read, shuffled rho rises toward 1 and the shuffled matched ratio rises above the ordered one. Shuffled values near the ordered ones say the coherence is in the steps.

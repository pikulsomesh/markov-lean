# Judge-context control: ollama/qwen2.5:7b-instruct

154 proofs and 2611 steps labelled in both conditions (154 proofs answered cleanly in both). Switching is measured in the true step order; each ratio is the mean switch rate over the mean exact within-proof shuffle rate.

| condition | switches per move | shuffle | ratio [95% CI] | proofs with a switch | share off main area |
|---|---|---|---|---|---|
| steps in order | 0.052 | 0.069 | 0.76 [0.65, 0.88] | 0.201 | 0.046 |
| steps shuffled | 0.068 | 0.104 | 0.65 [0.57, 0.74] | 0.273 | 0.073 |
| API judges (consensus of claude-haiku-5-5 and claude-sonnet-5-5), same proofs | 0.172 | 0.255 | 0.67 | 0.559 | 0.171 |

Shuffled minus ordered ratio: -0.11 [-0.24, 0.01] (bootstrap over proofs).

Step labels, ordered vs shuffled: kappa 0.59, raw agreement 0.70 on 2611 steps. Proof labels: kappa 0.71 on 300 proofs.
Agreement with the API judges' step labels: ordered kappa 0.47 (2021 steps), shuffled kappa 0.51 (2021 steps).

Reading: if the judge's coherence came from smoothing along the order it read, the shuffled ratio rises toward 1. A shuffled ratio that stays near the ordered one says the coherence is in the steps, for this judge. The local judge agrees only weakly with the API judges (kappa about 0.3), so this is weaker evidence than the same control with the API judges.

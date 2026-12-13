# Keeping the steps the judges disagree on: one model of both judges

Data: 125,470 steps of 8,423 pilot Mathlib proofs (8+ tactics) that at least one Claude judge labelled; 125,469 labelled by both, 34,274 of them (27.3%) disagreements, and 1 labelled by one judge only. 44 two-digit MSC codes. No API call. Intervals are 95% percentile bootstraps over proofs (1000 resamples; 100 for the per-proof prior), refitting the model in every resample.

Terms. The *consensus* label of a step is the code both judges give it. The *two-judge model* treats both judges as noisy observers of one unobserved true area per step (Dawid and Skene 1979): a judge gives the true area with a probability that depends on the judge and the area (its *competence*), and otherwise a code drawn from its own fallback distribution. Each step gets a posterior distribution over its true area; its *most probable area* is that distribution's mode. *Prevalence* is the share of proofs, each counted once, whose labels change area at least once. *rho_wp* is the within-proof matched switch ratio: the adjacent-step switch rate over the switch rate of steps 3 to 10 positions apart in the same proof with equally similar goals (all three similarity measures); positions count labelled steps.

## Estimates

| labels | prevalence, % | proofs | rho_wp | adjacent pairs |
|---|---|---|---|---|
| Consensus (the paper's rule): steps where the judges disagree are dropped | 35.9 [34.8, 37.0] | 7781 | 0.895 [0.873, 0.917] | 83269 |
| Haiku alone, every step it labelled | 60.3 [59.2, 61.3] | 8423 | 0.845 [0.830, 0.858] | 117046 |
| Sonnet alone, every step it labelled | 54.3 [53.2, 55.4] | 8423 | 0.864 [0.849, 0.879] | 117047 |
| More confident judge's code where they disagree (ties to Sonnet) | 50.0 [48.9, 51.1] | 8423 | 0.845 [0.830, 0.860] | 117047 |
| **Two-judge model, most probable area (primary)** | 55.5 [53.9, 60.6] | 8423 | 0.855 [0.842, 0.870] | 117047 |
| Model with the other-family judges as extra raters, where they labelled | 54.6 [53.4, 60.6] | 8423 | 0.859 [0.841, 0.872] | 117047 |
| Two-judge model, competence by confidence band | 52.1 [50.7, 53.3] | 8423 | 0.854 [0.839, 0.869] | 117047 |
| Two-judge model, prior per proof | 52.4 [50.7, 53.1] | 8423 | 0.860 [0.842, 0.873] | 117047 |
| Two-judge model, soft labels (steps independent) | 57.6 [56.5, 58.6] | 8423 | 0.869 [0.855, 0.882] | 117047 |
| Two-judge model with prior per proof, soft labels | 52.4 [51.3, 53.5] | 8423 | 0.862 [0.846, 0.876] | 117047 |

## The fitted model

- EM converged in 56 iterations. Implied accuracy (share of steps with the true area): Haiku 0.840, Sonnet 0.878.
- Disagreement steps resolved to Haiku's code 42.6%, Sonnet's 56.8%, a third code 0.6%. Agreement steps keep the agreed code in 100.0%.
- Posterior probability of the most probable area: median 0.987 on disagreement steps (10th to 90th percentile 0.797 to 1.000), 1.000 on agreement steps.
- Same pick as the primary model on disagreement steps: confidence bands 86.6%, prior per proof 58.5%, other-family judges as extra raters 94.9%.
- Fallback codes (most common): Haiku 03, 13, 16, 11, 05; Sonnet 26, 28, 54, 46, 06.

## Distinct optima of the likelihood

EM was started from the default point and from perturbed points; these are the distinct optima it reached, best first. With two judges the restricted model is only weakly identified: several optima have nearly the same likelihood but resolve the disagreements differently. The bootstrap refits each resample from the six best optima and keeps the best, so the intervals include this ambiguity.

| model | optimum | log-likelihood minus best | disagreements to Sonnet, % | same pick as best, % | prevalence, % | rho_wp |
|---|---|---|---|---|---|---|
| ds | 1 | +0.0 | 56.8 | 100.0 | 55.5 | 0.855 |
| ds | 2 | -13.1 | 59.8 | 96.8 | 54.9 | 0.858 |
| ds | 3 | -28.7 | 42.4 | 0.1 | 59.9 | 0.855 |
| ds | 4 | -42.1 | 39.9 | 3.6 | 60.5 | 0.852 |
| ds | 5 | -1155.9 | 71.9 | 29.4 | 54.8 | 0.859 |
| ds | 6 | -1243.6 | 28.8 | 70.9 | 60.6 | 0.852 |
| ds3 | 1 | +0.0 | 59.7 | 100.0 | 54.6 | 0.859 |
| ds3 | 2 | -10.3 | 56.8 | 96.6 | 55.2 | 0.856 |
| ds3 | 3 | -96.7 | 44.9 | 6.0 | 59.7 | 0.855 |
| ds3 | 4 | -104.7 | 44.9 | 5.9 | 59.8 | 0.855 |
| ds3 | 5 | -116.6 | 43.7 | 4.8 | 59.6 | 0.854 |
| ds3 | 6 | -1037.6 | 72.5 | 34.4 | 54.6 | 0.857 |

(ds: two Claude judges; ds3: plus the other-family judges as extra raters.)

## Where the prevalence difference comes from

- 642 proofs have fewer than two consensus steps and drop out of the consensus prevalence; the model counts them, and 43.3% of them switch.
- On the proofs both rules count, the model's prevalence is 56.5%: 1603 proofs gain a switch and 0 lose one.

## rho_wp: positions and pairs

- consensus labels, positions over all labelled steps (pairs of two consensus steps only): 0.810 [0.783, 0.837] (32,248 matched adjacent pairs)
- model labels, pairs of two agreement or one-judge steps: 0.810 [0.783, 0.837] (32,248 matched adjacent pairs)
- model labels, pairs with a disagreement step: 0.910 [0.895, 0.924] (19,152 matched adjacent pairs)

## Check against judges from other model families

1248 steps where the Claude judges disagree were also labelled by a third judge (90 proofs; Nemotron 3.5 Super 530, Step 5 (preview) 406, GLM 5.3 Flash 312). On 3682 agreement steps the third judge gives the consensus code 78.4% of the time.

Picks of the two-judge model (Haiku's code 46.0%, Sonnet's 54.0%). The third judge gives:

| third judge gives | share, % | 95% CI |
|---|---|---|
| model pick | 36.1 | [28.0, 44.0] |
| the other Claude code | 34.1 | [25.6, 42.0] |
| Haiku's code | 22.8 | [16.6, 30.2] |
| Sonnet's code | 47.3 | [37.7, 56.4] |
| more confident judge's code | 50.3 | [42.6, 57.7] |
| neither Claude code | 29.9 | [22.3, 37.9] |

The model with the other-family judges as extra raters, cross-fitted (each half of the proofs resolved by a fit that did not see that half's third-judge labels), picks the same codes on these steps as the two-judge model, so its shares are the ones in the table above.

## Limits

- The model assumes judge errors are independent across steps given the true areas. It resolves each step on its own, so an error that both judges repeat over neighbouring steps stays in its labels.
- With two judges, the model is identified only through its restriction (right, or a draw from one fallback distribution); the optima above show how much the resolution of disagreements depends on where EM starts. Adding the other-family judges as raters on the steps they labelled tilts the fit toward the optima that side with Sonnet more often; the prevalence moves little between the best optima.
- Soft labels draw each step independently from its posterior, which adds switches at adjacent and far pairs alike and so pulls rho_wp toward 1 and the prevalence up; they bracket the most-probable-area rows rather than replace them.

## Command

```
python -m markov_lean.two_judge --labels data/pilot3/judge_labels.parquet \
    --steps data/pilot3/sample_steps.parquet --third results/pilot3/judge/nim \
    --out results/robustness/two_judge
```

Inputs `results/pilot3/judge/labels.parquet` (copied to `data/pilot3/judge_labels.parquet`), `results/pilot3/judge/sample_steps.parquet` and `results/pilot3/judge/nim/*/labels.parquet` come from the `mac-results` branch. Run time 843 s.

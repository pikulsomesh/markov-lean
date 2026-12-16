# Goal-tree edge ratio and unlinked steps

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`: 128559 tactic steps of 8423 proofs, consensus labels. 1000 proof-bootstrap resamples, seed 0. No API call.

Command:

```
PYTHONPATH=src python -m markov_lean.unlinked_steps --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet --out results/robustness/unlinked_steps --n-boot 1000 --seed 0
```

10467 steps (8.7% of the steps after a proof's first) are linked by no rule; 3967 of 8423 proofs hold at least one.

Tree edges (A and B) against pairs 3-10 tree edges apart, same proof and goal-similarity cell; calibrated: divided by the goal-only classifier's ratio on the same pairs.

| variant | proofs | labelled steps | tree edges | reference pairs | matched edges (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|---|
| unlinked steps hung under their trace predecessor (the paper's) | 7781 | 91050 | 74470 | 424305 | 25695 (34.5%) | 0.680 [0.653, 0.709] | 0.912 | 0.745 [0.700, 0.794] |
| proofs with any unlinked step left out | 4048 | 40647 | 36058 | 146142 | 10785 (29.9%) | 0.709 [0.658, 0.758] | 0.881 | 0.804 [0.728, 0.888] |
| unlinked steps start trees of their own | 7781 | 91050 | 74470 | 296860 | 22928 (30.8%) | 0.698 [0.667, 0.728] | 0.912 | 0.765 [0.716, 0.819] |

## Reading

The headline row should reproduce `results/reframe/tree_edges` (0.680 [0.653, 0.709], calibrated 0.745 [0.700, 0.794]). Leaving out the proofs with an unlinked step gives 0.709 [0.658, 0.758], calibrated 0.804 [0.728, 0.888], on 4048 of 7781 proofs; treating unlinked steps as roots gives 0.698 [0.667, 0.728], calibrated 0.765 [0.716, 0.819], with the same 74470 tree edges and 296860 reference pairs instead of 424305.

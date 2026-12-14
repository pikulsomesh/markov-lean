# Topic-matched AI against human pairs (nim/stepfun-ai/step-5-preview)

`python scripts/topic_pairs.py`. Each pair is one AI-written and one human-written project on the same mathematics. Ratio = mean switch rate / mean within-proof shuffle rate (below 1 = proofs stay in an area more than a random order would). Difference = AI minus human, 95% bootstrap interval over proofs; length-adjusted reweights both sides to one distribution over length bins. Judge rows use the judge's sample (nested parents skipped); premise rows are the judge-free labels without nested parents. Equivalent = the 90% interval lies within ±0.05.

| pair | labels | proofs (AI / human) | AI ratio | human ratio | difference [95% CI] | length-adjusted [95% CI] | same-name theorems |
|---|---|---|---|---|---|---|---|
| Sphere packing (Math Inc) vs Sphere packing (human) | judge | 431 / 209 | 0.808 | 0.739 | +0.069 [-0.007, +0.151] | +0.081 [+0.005, +0.159] | 1 |
| Sphere packing (Math Inc) vs Sphere packing (human) | premise | 564 / 322 | 0.907 | 0.957 | -0.050 [-0.081, -0.018] | -0.037 [-0.068, -0.006] | 5 |
| Strong PNT (Math Inc) vs PNT+ | judge | 335 / 527 | 0.696 | 0.707 | -0.011 [-0.088, +0.067] | -0.021 [-0.094, +0.052] | 0 |
| Strong PNT (Math Inc) vs PNT+ | premise | 432 / 1,009 | 0.915 | 0.940 | -0.026 [-0.054, +0.003] (equivalent) | -0.035 [-0.062, -0.005] | 1 |

Bounds: one project per side, so the interval covers proofs, not projects; one authoring system on the AI side (Math Inc's Gauss).

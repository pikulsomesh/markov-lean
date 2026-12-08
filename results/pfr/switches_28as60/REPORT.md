# Within-proof area switching

Run `results/pfr`. 1000 draws per null, 2000 bootstrap resamples over proofs, seed 0. Two-sided permutation p-values; intervals are 95% percentile bootstraps.

## Judge MSC

659 proofs, 7679 area-labelled steps, 13 areas (139 proofs with under two labelled steps dropped). Source: consensus of claude-sonnet-5-5 and claude-haiku-5-5.
Noise floor epsilon = 0.148 (1 - sqrt(step agreement 0.726) of claude-sonnet-5-5 vs claude-haiku-5-5).

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) | Folder pool mean (p) | Noise floor mean (p) |
|---|---|---|---|---|---|
| Proofs with a switch | 0.473 [0.436, 0.513] | fixed by the null | 0.644 (0.0020) | 0.892 (0.0020) | 0.663 (0.0020) |
| Switches per move | 0.163 [0.147, 0.180] | 0.241 (0.0020) | 0.203 (0.0020) | 0.589 (0.0020) | 0.266 (0.0020) |
| Mean dwell (steps) | 5.035 [4.648, 5.484] | 4.497 (0.0020) | 3.849 (0.0020) | 1.696 (0.0020) | 3.441 (0.0020) |
| Share off main area | 0.164 [0.148, 0.180] | fixed by the null | 0.236 (0.0020) | 0.366 (0.0020) | 0.144 (0.0020) |

Switch rate by folder (shuffle null, Holm across folders):

| folder | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| Probability | 113 | 0.030 [0.014, 0.048] | 0.056 | -0.026 [-0.041, -0.012] | 0.0040 |
| other | 546 | 0.190 [0.171, 0.210] | 0.279 | -0.089 [-0.101, -0.077] | 0.0040 |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 165 | 0.100 [0.061, 0.142] | 0.107 | -0.007 [-0.017, 0.003] | 0.3097 |
| 4-7 | 163 | 0.149 [0.115, 0.187] | 0.190 | -0.040 [-0.058, -0.023] | 0.0100 |
| 8-15 | 165 | 0.178 [0.149, 0.208] | 0.259 | -0.081 [-0.103, -0.062] | 0.0100 |
| 16-31 | 105 | 0.210 [0.180, 0.238] | 0.381 | -0.171 [-0.199, -0.142] | 0.0100 |
| 32+ | 61 | 0.245 [0.205, 0.284] | 0.448 | -0.203 [-0.236, -0.170] | 0.0100 |

## What each null tests

- **Shuffle**: each proof's own areas in random order. Keeps composition, so share off main area is fixed; a switch rate below it means areas come in runs (segments), not flicker.
- **Markov**: first-order chain per Mathlib folder, started at the observed first area. A share of proofs with a switch below it means switching is concentrated in a minority of proofs.
- **Folder pool**: steps dealt out at random across proofs of one Mathlib folder. Switching far below it means proofs keep to an area beyond what their folder explains.
- **Noise floor**: a proof that never moves, seen through a labeller that errs with probability epsilon. Share off main area above it means movement beyond label noise.

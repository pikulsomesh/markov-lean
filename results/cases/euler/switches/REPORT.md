# Within-proof area switching

Run `results/cases/euler`. 1000 draws per null, 2000 bootstrap resamples over proofs, seed 0. Two-sided permutation p-values; intervals are 95% percentile bootstraps.

## Judge MSC

585 proofs, 3265 area-labelled steps, 20 areas (100 proofs with under two labelled steps dropped). Source: consensus of claude-haiku-5-5 and claude-sonnet-5-5.
No noise rate for this source, so the noise-floor null was skipped.

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) |
|---|---|---|---|
| Proofs with a switch | 0.361 [0.320, 0.398] | fixed by the null | 0.451 (0.0020) |
| Switches per move | 0.178 [0.156, 0.203] | 0.216 (0.0020) | 0.183 (0.6853) |
| Mean dwell (steps) | 3.625 [3.361, 3.912] | 3.427 (0.0020) | 3.194 (0.0020) |
| Share off main area | 0.126 [0.111, 0.141] | fixed by the null | 0.169 (0.0020) |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 291 | 0.187 [0.148, 0.229] | 0.188 | -0.000 [-0.010, 0.009] | 1.0000 |
| 4-7 | 180 | 0.160 [0.128, 0.194] | 0.220 | -0.060 [-0.081, -0.041] | 0.0100 |
| 8-15 | 82 | 0.191 [0.144, 0.237] | 0.268 | -0.077 [-0.105, -0.051] | 0.0100 |
| 16-31 | 26 | 0.168 [0.114, 0.223] | 0.319 | -0.151 [-0.211, -0.096] | 0.0100 |
| 32+ | 6 | 0.181 [0.082, 0.268] | 0.316 | -0.135 [-0.226, -0.044] | 0.0100 |

## What each null tests

- **Shuffle**: each proof's own areas in random order. Keeps composition, so share off main area is fixed; a switch rate below it means areas come in runs (segments), not flicker.
- **Markov**: first-order chain per Mathlib folder, started at the observed first area. A share of proofs with a switch below it means switching is concentrated in a minority of proofs.
- **Folder pool**: steps dealt out at random across proofs of one Mathlib folder. Switching far below it means proofs keep to an area beyond what their folder explains.
- **Noise floor**: a proof that never moves, seen through a labeller that errs with probability epsilon. Share off main area above it means movement beyond label noise.

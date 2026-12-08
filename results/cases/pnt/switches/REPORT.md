# Within-proof area switching

Run `results/cases/pnt`. 1000 draws per null, 2000 bootstrap resamples over proofs, seed 0. Two-sided permutation p-values; intervals are 95% percentile bootstraps.

## Judge MSC

1311 proofs, 15413 area-labelled steps, 21 areas (243 proofs with under two labelled steps dropped). Source: consensus of claude-haiku-5-5 and claude-sonnet-5-5.
No noise rate for this source, so the noise-floor null was skipped.

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) |
|---|---|---|---|
| Proofs with a switch | 0.508 [0.481, 0.535] | fixed by the null | 0.666 (0.0020) |
| Switches per move | 0.173 [0.160, 0.186] | 0.252 (0.0020) | 0.192 (0.0020) |
| Mean dwell (steps) | 5.421 [5.081, 5.795] | 4.825 (0.0020) | 4.020 (0.0020) |
| Share off main area | 0.164 [0.153, 0.174] | fixed by the null | 0.261 (0.0020) |

Switch rate by folder (shuffle null, Holm across folders):

| folder | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| Analysis | 322 | 0.148 [0.126, 0.171] | 0.221 | -0.073 [-0.088, -0.059] | 0.0060 |
| NumberTheory | 153 | 0.173 [0.133, 0.216] | 0.220 | -0.047 [-0.065, -0.031] | 0.0060 |
| other | 836 | 0.183 [0.167, 0.200] | 0.269 | -0.087 [-0.097, -0.077] | 0.0060 |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 323 | 0.161 [0.122, 0.200] | 0.162 | -0.001 [-0.008, 0.007] | 0.9391 |
| 4-7 | 356 | 0.175 [0.151, 0.200] | 0.222 | -0.047 [-0.061, -0.034] | 0.0100 |
| 8-15 | 302 | 0.166 [0.147, 0.186] | 0.268 | -0.102 [-0.118, -0.087] | 0.0100 |
| 16-31 | 202 | 0.186 [0.166, 0.210] | 0.353 | -0.167 [-0.188, -0.144] | 0.0100 |
| 32+ | 128 | 0.195 [0.170, 0.218] | 0.364 | -0.169 [-0.193, -0.147] | 0.0100 |

## What each null tests

- **Shuffle**: each proof's own areas in random order. Keeps composition, so share off main area is fixed; a switch rate below it means areas come in runs (segments), not flicker.
- **Markov**: first-order chain per Mathlib folder, started at the observed first area. A share of proofs with a switch below it means switching is concentrated in a minority of proofs.
- **Folder pool**: steps dealt out at random across proofs of one Mathlib folder. Switching far below it means proofs keep to an area beyond what their folder explains.
- **Noise floor**: a proof that never moves, seen through a labeller that errs with probability epsilon. Share off main area above it means movement beyond label noise.

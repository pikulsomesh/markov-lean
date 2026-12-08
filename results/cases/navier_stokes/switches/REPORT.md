# Within-proof area switching

Run `results/cases/navier_stokes`. 1000 draws per null, 2000 bootstrap resamples over proofs, seed 0. Two-sided permutation p-values; intervals are 95% percentile bootstraps.

## Judge MSC

1505 proofs, 8375 area-labelled steps, 26 areas (262 proofs with under two labelled steps dropped). Source: consensus of claude-haiku-5-5 and claude-sonnet-5-5.
No noise rate for this source, so the noise-floor null was skipped.

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) |
|---|---|---|---|
| Proofs with a switch | 0.326 [0.303, 0.350] | fixed by the null | 0.398 (0.0020) |
| Switches per move | 0.151 [0.137, 0.165] | 0.188 (0.0020) | 0.144 (0.2358) |
| Mean dwell (steps) | 4.001 [3.806, 4.202] | 3.812 (0.0020) | 3.550 (0.0020) |
| Share off main area | 0.111 [0.102, 0.120] | fixed by the null | 0.140 (0.0020) |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 670 | 0.166 [0.140, 0.193] | 0.174 | -0.007 [-0.013, -0.002] | 0.0280 |
| 4-7 | 540 | 0.137 [0.119, 0.156] | 0.182 | -0.045 [-0.054, -0.035] | 0.0100 |
| 8-15 | 232 | 0.146 [0.124, 0.169] | 0.235 | -0.089 [-0.108, -0.069] | 0.0100 |
| 16-31 | 54 | 0.129 [0.093, 0.167] | 0.230 | -0.101 [-0.137, -0.069] | 0.0100 |
| 32+ | 9 | 0.086 [0.029, 0.162] | 0.223 | -0.138 [-0.257, -0.038] | 0.0100 |

## What each null tests

- **Shuffle**: each proof's own areas in random order. Keeps composition, so share off main area is fixed; a switch rate below it means areas come in runs (segments), not flicker.
- **Markov**: first-order chain per Mathlib folder, started at the observed first area. A share of proofs with a switch below it means switching is concentrated in a minority of proofs.
- **Folder pool**: steps dealt out at random across proofs of one Mathlib folder. Switching far below it means proofs keep to an area beyond what their folder explains.
- **Noise floor**: a proof that never moves, seen through a labeller that errs with probability epsilon. Share off main area above it means movement beyond label noise.

# Within-proof area switching

Run `results/cases/carleson`. 1000 draws per null, 2000 bootstrap resamples over proofs, seed 0. Two-sided permutation p-values; intervals are 95% percentile bootstraps.

## Judge MSC

1562 proofs, 16310 area-labelled steps, 18 areas (276 proofs with under two labelled steps dropped). Source: consensus of claude-haiku-5-5 and claude-sonnet-5-5.
No noise rate for this source, so the noise-floor null was skipped.

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) |
|---|---|---|---|
| Proofs with a switch | 0.497 [0.471, 0.522] | fixed by the null | 0.641 (0.0020) |
| Switches per move | 0.166 [0.155, 0.178] | 0.249 (0.0020) | 0.194 (0.0020) |
| Mean dwell (steps) | 4.691 [4.466, 4.927] | 4.048 (0.0020) | 3.750 (0.0020) |
| Share off main area | 0.164 [0.154, 0.174] | fixed by the null | 0.257 (0.0020) |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 451 | 0.130 [0.104, 0.157] | 0.140 | -0.011 [-0.016, -0.005] | 0.0100 |
| 4-7 | 414 | 0.160 [0.138, 0.181] | 0.207 | -0.048 [-0.060, -0.035] | 0.0100 |
| 8-15 | 336 | 0.190 [0.170, 0.211] | 0.304 | -0.114 [-0.130, -0.098] | 0.0100 |
| 16-31 | 279 | 0.196 [0.178, 0.213] | 0.384 | -0.188 [-0.206, -0.170] | 0.0100 |
| 32+ | 82 | 0.203 [0.174, 0.233] | 0.370 | -0.168 [-0.197, -0.141] | 0.0100 |

## What each null tests

- **Shuffle**: each proof's own areas in random order. Keeps composition, so share off main area is fixed; a switch rate below it means areas come in runs (segments), not flicker.
- **Markov**: first-order chain per Mathlib folder, started at the observed first area. A share of proofs with a switch below it means switching is concentrated in a minority of proofs.
- **Folder pool**: steps dealt out at random across proofs of one Mathlib folder. Switching far below it means proofs keep to an area beyond what their folder explains.
- **Noise floor**: a proof that never moves, seen through a labeller that errs with probability epsilon. Share off main area above it means movement beyond label noise.

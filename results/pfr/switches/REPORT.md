# Within-proof area switching

Run `results/pfr`. 1000 draws per null, 2000 bootstrap resamples over proofs, seed 0. Two-sided permutation p-values; intervals are 95% percentile bootstraps.

## Judge MSC

636 proofs, 6790 area-labelled steps, 14 areas (151 proofs with under two labelled steps dropped). Source: consensus of claude-sonnet-5-5 and claude-haiku-5-5.
Noise floor epsilon = 0.197 (1 - sqrt(step agreement 0.645) of claude-sonnet-5-5 vs claude-haiku-5-5).

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) | Folder pool mean (p) | Noise floor mean (p) |
|---|---|---|---|---|---|
| Proofs with a switch | 0.619 [0.580, 0.657] | fixed by the null | 0.739 (0.0020) | 0.955 (0.0020) | 0.723 (0.0020) |
| Switches per move | 0.242 [0.223, 0.261] | 0.352 (0.0020) | 0.282 (0.0020) | 0.780 (0.0020) | 0.345 (0.0020) |
| Mean dwell (steps) | 3.651 [3.376, 3.949] | 3.105 (0.0020) | 2.918 (0.0020) | 1.275 (0.0020) | 2.766 (0.0020) |
| Share off main area | 0.238 [0.221, 0.255] | fixed by the null | 0.330 (0.0020) | 0.539 (0.0020) | 0.191 (0.0020) |

Switch rate by folder (shuffle null, Holm across folders):

| folder | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| Probability | 105 | 0.251 [0.205, 0.297] | 0.345 | -0.094 [-0.123, -0.066] | 0.0040 |
| other | 531 | 0.241 [0.220, 0.262] | 0.353 | -0.113 [-0.126, -0.100] | 0.0040 |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 172 | 0.169 [0.119, 0.218] | 0.182 | -0.014 [-0.025, -0.001] | 0.1019 |
| 4-7 | 164 | 0.266 [0.230, 0.304] | 0.346 | -0.080 [-0.101, -0.058] | 0.0100 |
| 8-15 | 154 | 0.244 [0.212, 0.276] | 0.381 | -0.137 [-0.161, -0.114] | 0.0100 |
| 16-31 | 105 | 0.296 [0.266, 0.326] | 0.515 | -0.219 [-0.245, -0.194] | 0.0100 |
| 32+ | 41 | 0.312 [0.262, 0.363] | 0.563 | -0.251 [-0.290, -0.209] | 0.0100 |

## What each null tests

- **Shuffle**: each proof's own areas in random order. Keeps composition, so share off main area is fixed; a switch rate below it means areas come in runs (segments), not flicker.
- **Markov**: first-order chain per Mathlib folder, started at the observed first area. A share of proofs with a switch below it means switching is concentrated in a minority of proofs.
- **Folder pool**: steps dealt out at random across proofs of one Mathlib folder. Switching far below it means proofs keep to an area beyond what their folder explains.
- **Noise floor**: a proof that never moves, seen through a labeller that errs with probability epsilon. Share off main area above it means movement beyond label noise.

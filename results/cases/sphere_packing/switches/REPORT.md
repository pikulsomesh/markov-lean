# Within-proof area switching

Run `results/cases/sphere_packing`. 1000 draws per null, 2000 bootstrap resamples over proofs, seed 0. Two-sided permutation p-values; intervals are 95% percentile bootstraps.

## Judge MSC

495 proofs, 3950 area-labelled steps, 17 areas (163 proofs with under two labelled steps dropped). Source: consensus of claude-sonnet-5-5 and claude-haiku-5-5.
No noise rate for this source, so the noise-floor null was skipped.

| statistic | observed [95% CI] | Shuffle mean (p) | Markov mean (p) |
|---|---|---|---|
| Proofs with a switch | 0.457 [0.412, 0.501] | fixed by the null | 0.561 (0.0020) |
| Switches per move | 0.177 [0.156, 0.200] | 0.240 (0.0020) | 0.187 (0.3796) |
| Mean dwell (steps) | 4.154 [3.799, 4.528] | 3.793 (0.0020) | 3.516 (0.0020) |
| Share off main area | 0.151 [0.134, 0.168] | fixed by the null | 0.226 (0.0020) |

Switch rate by length (shuffle null, Holm across lengths):

| length | proofs | observed [95% CI] | shuffle mean | difference [95% CI] | Holm p |
|---|---|---|---|---|---|
| 2-3 | 181 | 0.155 [0.110, 0.207] | 0.164 | -0.009 [-0.019, -0.001] | 0.1219 |
| 4-7 | 130 | 0.184 [0.148, 0.222] | 0.258 | -0.074 [-0.096, -0.051] | 0.0100 |
| 8-15 | 113 | 0.200 [0.162, 0.238] | 0.274 | -0.074 [-0.100, -0.051] | 0.0100 |
| 16-31 | 59 | 0.181 [0.146, 0.216] | 0.315 | -0.133 [-0.168, -0.099] | 0.0100 |
| 32+ | 12 | 0.215 [0.155, 0.269] | 0.512 | -0.298 [-0.370, -0.216] | 0.0100 |

## What each null tests

- **Shuffle**: each proof's own areas in random order. Keeps composition, so share off main area is fixed; a switch rate below it means areas come in runs (segments), not flicker.
- **Markov**: first-order chain per Mathlib folder, started at the observed first area. A share of proofs with a switch below it means switching is concentrated in a minority of proofs.
- **Folder pool**: steps dealt out at random across proofs of one Mathlib folder. Switching far below it means proofs keep to an area beyond what their folder explains.
- **Noise floor**: a proof that never moves, seen through a labeller that errs with probability epsilon. Share off main area above it means movement beyond label noise.

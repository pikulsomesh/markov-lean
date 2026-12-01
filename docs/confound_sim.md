# Simulation check of the fixed-similarity estimators (`markov_lean.confound_sim`)

`markov_lean.confound` (Appendix "Coherence at fixed goal similarity") reads the judges' order effect
from the within-proof matched ratio `rho_wp`: adjacent labelled steps against far steps (lag 3-10)
of the same proof in the same goal-similarity cell. This module asks whether that estimator can be
trusted: does it recover a known order effect, is it ~1 when there is none, and how far off are
the pooled (cross-proof) matched ratio and the plain shuffle ratio?

```
python -m markov_lean.confound_sim --reps 100 --jobs 4 \
    --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet \
    --out results/review3/calibration --figures paper/figures
python -m markov_lean.confound_sim --redraw --out results/review3/calibration   # re-summarize grid.csv
```

## Design

Everything except the labels is real: the 91,050 consensus-labelled steps of 7,781 pilot proofs,
their goal states, every pair up to lag 10 and its similarity cells (`confound.Pairs.cells`). The
labels come from a generative model with a known order effect, run along each proof's labelled
positions:

* **content** `c_t ~ q_t`, from a goal-only labeller trained on the judges' consensus (the paper's
  classifier control: `LinearSVC` on TF-IDF, cross-fitted by Mathlib file). Three versions:
  * `sampled` (soft full-state): `q_t = softmax(score_t / T)` of the full-state classifier, `T` set
    so that with no order effect and no noise far pairs switch as often as the judges' (0.180);
  * `argmax` (full-state argmax): the full-state classifier's label, deterministic in the goal;
  * `target` (target argmax): the label of the same classifier trained on the goal target only.
  The full-state and target labellers bracket the judges' switch profile across Jaccard bins.
* **order**: `z_t = z_{t-1}` with probability `gamma`, else `z_t = c_t` (`gamma = 0`: no order
  effect beyond content). Grid `gamma` = 0, 0.025, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4.
* **noise**: each label independently flipped to another area (drawn from the judges' marginal)
  with probability `eps` = 0, 0.02 or 0.135. 0.135 is the flip rate that alone would give the
  judges' raw agreement (0.73, kappa 0.71); it is a stress test, since it makes far pairs with
  near-identical goals switch far more often than the judges' do. 0.02 is about the largest
  independent noise those pairs allow, and is the level shown in the figure.

The **true effect** `tau` is the expected adjacent switch rate over its value at `gamma = 0` on the
same pairs, computed exactly by a forward recursion (`adjacent_switch_prob`), on the matched
adjacent pairs of each cell definition. It is the quantity the paper reads into `rho_wp`: how many
fewer switches neighbours make than goal content alone predicts.

Each replicate (100 per cell; one for the noise-free deterministic labellers) reports `rho_wp` and
the pooled ratio in the all-three-measures cells and in the headline cosine cells, the plain shuffle
ratio, the Mantel-Haenszel z and a 200-permutation stratified p for `rho_wp` (all three), all from
`confound.matched_ratio` / `permutation_null` / `naive_expectation`. Replicates share their random
draws across `gamma`.

## Outputs (`results/review3/calibration/`)

`grid.csv` (one row per replicate and gamma), `summary.json` (`cells`, `null` at gamma = 0,
`bias_at_tau` at tau = 0.90, `inversion` of the judges' observed values), `REPORT.md`, `run.log`,
`confound_calibration.{pdf,png}` with grayscale and deuteranopia previews; the figure also goes to
`paper/figures/confound_calibration.pdf` (Appendix, `fig:confound-calibration`).

## Results

See `REPORT.md` for every cell; the paper paragraph copies its numbers from `summary.json`.
Full run (100 replicates per cell, 200 permutations each, seed 0; 3 h 17 min on 4 cores).
Noise 0.02 unless stated; labellers in the order soft full-state / full-state argmax / target argmax.

| | soft full-state | full-state argmax | target argmax |
|---|---|---|---|
| `rho_wp` (all three) at gamma = 0 | 0.994 (sd 0.008) | 0.973 (0.008); 0.957 without noise | 1.003 (0.003) |
| permutation test rejects at 5%, gamma = 0 | 14% | 74% | 0% |
| bias of `rho_wp` all three at tau = 0.90 | -0.009 | -0.042 | -0.007 |
| bias of `rho_wp` headline cosine cells | -0.006 | -0.033 | -0.068 |
| bias of pooled ratio, all three / cosine cells | +0.056 / +0.033 | +0.041 / +0.040 | +0.011 / -0.083 |
| bias of plain shuffle ratio | -0.077 | -0.250 | -0.311 |
| bias of `rho_wp` / classifier's `rho_wp` (0.957) | +0.032 | -0.003 | +0.033 |
| tau matching the judges' 0.897 (all three) | 0.905 | 0.934 (0.946 without noise) | 0.903 |
| tau matching the judges' 0.826 (cosine cells) | 0.833 | 0.865 | 0.894 |

Reading: `rho_wp` with all three similarity measures tracks the true effect closely (bias -0.016 to
+0.003 over the whole grid for the soft full-state and target labellers) unless labels are a
deterministic function of the full goal, where within-cell differences between adjacent and far
pairs leave a roughly proportional residue (`rho_wp` about 0.95 tau: -0.03 to -0.05 at noise 0.02,
down to -0.075 at the strongest effect without noise); the
permutation test is then liberal (it treats that residue as order). No labeller without an order
effect comes near the judges' 0.90. The headline cosine cells miss target-driven content (-0.07 for
the target labeller), which the Jaccard bins of the all-three cells catch. The pooled ratio is not
calibrated (bias +0.03 to +0.07 or -0.08, sign depends on the labeller) and the shuffle ratio
overstates coherence badly. The judges' order effect beyond content is tau = 0.90-0.95: between
the raw (0.90) and the classifier-calibrated (0.94) reading, each right under one content model.

## Caveats

* The content models are goal-only classifiers; a residue that only features neither classifier uses
  could create is not tested, and neither model reproduces the judges' strong lag gradient (real
  shuffle ratio 0.65).
* The order effect is a first-order copy; stickiness that reaches lag 3+ would also lower the far
  pairs' switch rate, so `rho_wp` would under-state it.
* Run time: 3 h 17 min on 4 cores, most of it the permutations; `--redraw` re-summarizes in about 2 minutes.

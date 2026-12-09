# Expert-corrected adjacent switch rate with exact per-stratum intervals

Inputs: `data/expert` (design, population totals), `results/calibration/expert/labels.csv` (expert labels). Adjacent strata only: the switch rate over all 83269 adjacent moves. Seed 0; 2000 simulated samples per coverage point.

## Headline

- Expert-corrected adjacent switch rate 0.046 (x = 6 of 23 judge switches and 1 of 52 judge stays are expert switches), against the judges' 0.109.
- Exact 95% interval [0.011, 0.122]; Clopper-Pearson with Bonferroni [0.010, 0.160]; Jeffreys [0.023, 0.109]; stratified bootstrap [0.014, 0.089] (the earlier bootstrap, which also resampled proofs, gave [0.014, 0.089]); the Jeffreys upper end is 0.1090 against the judges' 0.1089.
- The exact interval contains the judges' 0.109: this expert sample cannot rule out that the expert's switch rate equals the judges'.
- Exact two-sided p-value for a rate of 0.109: 0.093.
- Ratio of the expert-corrected to the judges' rate: 0.42 (exact interval 0.10 to 1.12).
- Without the steps the expert marked unsure: 0.008, exact [0.000, 0.065].

## Strata

| stratum | moves in population (N) | weight N/total | pairs drawn | usable | expert switch (x) | share x/n |
|---|---|---|---|---|---|---|
| A1 (judges switch) | 9069 | 0.1089 | 24 | 23 | 6 | 0.261 |
| A0 (judges stay) | 74200 | 0.8911 | 52 | 52 | 1 | 0.019 |

## Intervals (95%)

| sample | estimate | exact test inversion (nuisance maximised) | Clopper-Pearson per stratum, Bonferroni-combined | Wilson per stratum, Bonferroni-combined | Jeffreys posterior per stratum (Bayesian) | stratified bootstrap of the drawn pairs (percentile) | contains 0.109 (exact) |
|---|---|---|---|---|---|---|---|
| all usable pairs | 0.046 | [0.011, 0.122] | [0.010, 0.160] | [0.015, 0.161] | [0.023, 0.109] | [0.014, 0.089] | yes |
| without unsure steps | 0.008 | [0.000, 0.065] | [0.000, 0.114] | [0.001, 0.119] | [0.002, 0.057] | [0.000, 0.023] | no |

Exact two-sided p-value of the hypothesis that the expert's rate equals the judges' 0.109: 0.0934 (all usable pairs), 0.0032 (without unsure steps).

Stratified bootstrap degeneracy (all pairs): share_of_resamples_with_no_switch_in_stratum_0 0.00, share_of_resamples_with_no_switch_in_stratum_1 0.36 (stratum 0 = A1, 1 = A0).

## Coverage check (simulation)

Share of simulated samples whose 95% interval contains the true rate, and mean width. Same strata sizes and weights as the real sample.

| true (p_A1, p_A0) | true rate | reps | exact: coverage (width) | clopper_pearson_bonferroni: coverage (width) | wilson_bonferroni: coverage (width) | jeffreys: coverage (width) | stratified_bootstrap: coverage (width) |
|---|---|---|---|---|---|---|---|
| (0.261, 0.0192) | 0.046 | 2000 | 0.996 (0.111) | 1.000 (0.145) | 0.999 (0.142) | 0.970 (0.083) | 0.853 (0.069) |
| (0.261, 0.0903) | 0.109 | 2000 | 0.967 (0.160) | 0.999 (0.217) | 0.995 (0.203) | 0.939 (0.142) | 0.939 (0.140) |
| (0.500, 0.0050) | 0.059 | 2000 | 1.000 (0.125) | 0.999 (0.131) | 0.996 (0.131) | 0.952 (0.070) | 0.890 (0.053) |

## Notes

- The population counts N_h are fixed: they are the judges' labels of all 83,269 adjacent moves of the 7,781 pilot proofs, so the only randomness is in which pairs the expert labelled. The inference is about this finite set of moves; the earlier interval also resampled proofs, which adds almost nothing here.
- Draws are with replacement within a stratum (all draws were distinct), so X_h is exactly binomial.
- One A1 pair is not usable (the expert skipped one of its steps); it is dropped within its stratum, which assumes it is missing at random there.
- The stay stratum dominates the uncertainty: it carries weight 0.891, and its expert switch share rests on one event in 52 pairs.
- Ties in the exact test count toward the tail (conservative). The nuisance split is maximised on a grid of 801 points along the line of fixed rate.

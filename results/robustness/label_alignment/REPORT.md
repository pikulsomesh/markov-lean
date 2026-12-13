# Are step labels aligned with the goal they claim to label?

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`, `results/goal-constants/pilot_labels.parquet`. 125,470 shown steps of 8,423 pilot proofs (170 proofs over 48 steps shown as an even sample of 48). Neighbours are adjacent steps in the sequence the judge was shown. 2,000 bootstrap resamples over proofs. Seed 0. No API call. Goal-only classifier agrees with the consensus on 0.746 of its steps; 0.930 of shown goals have an area-bearing constant.

## Headline

- Index check: all 250,939 step labels of the two judges sit on a step the judge was shown, none twice; 1 shown step has no label from one judge; in the 170 proofs shown as an even sample of 48 steps, 0 labels fall on unshown steps.
- Neighbour preference (constants scorer): consensus labels fit their own goal better than the previous on 0.528 [0.522, 0.534] and better than the next on 0.537 [0.531, 0.543] of steps where the fits differ (Haiku 0.520 [0.514, 0.525] / 0.535 [0.530, 0.541], Sonnet 0.526 [0.521, 0.532] / 0.538 [0.533, 0.544]; aligned goal-only classifier 0.511 [0.506, 0.517] / 0.529 [0.524, 0.534]). Moved one step early, consensus labels fit the next goal better (0.472 [0.466, 0.478]); moved late, the previous (0.463 [0.457, 0.469]).
- Lag profile (constants scorer): at 4,338 consensus switches goal content moves toward the new area at k = 0 (0.032 [0.026, 0.038]), not at k = -1 (-0.008 [-0.012, -0.004]) or k = +1 (-0.007 [-0.011, -0.002]); aligned classifier labels 0.048 [0.040, 0.056] at k = 0; moved early the peak goes to k = +1 (0.034 [0.028, 0.041]), moved late to k = -1 (0.028 [0.022, 0.035]).
- Resolution: a systematic one-step shift is ruled out; a minority is not. Under a symmetric aligned profile the consensus interval leaves open up to 20% of labels one step early or 10% late (Haiku 4% / 18%, Sonnet 12% / 12%).

## Index check

| judge | labels | duplicates | on a step not shown | shown steps with no label | labels in long proofs | of them not shown | proof-level labels |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 125,469 | 0 | 0 | 1 | 8,160 | 0 | 8,423 |
| claude-sonnet-5-5 | 125,470 | 0 | 0 | 0 | 8,160 | 0 | 8,423 |

## Neighbour preference

Share of labelled steps whose label fits its own goal better than the neighbouring shown goal, among steps where the two fits differ (0.5: the scorer cannot tell them apart). Compare rows with the same scorer: each scorer has its own lean toward earlier or later goals.

| labels | scorer | vs previous goal | vs next goal | steps (prev / next) | tied share (prev / next) |
|---|---|---|---|---|---|
| consensus (Haiku = Sonnet) | constants | 0.528 [0.522, 0.534] | 0.537 [0.531, 0.543] | 79,556 / 79,503 | 0.78 / 0.77 |
| consensus (Haiku = Sonnet) | classifier | 0.474 [0.471, 0.478] | 0.553 [0.550, 0.556] | 85,169 / 85,029 | 0.12 / 0.12 |
| Haiku | constants | 0.520 [0.514, 0.525] | 0.535 [0.530, 0.541] | 108,452 / 108,451 | 0.80 / 0.80 |
| Haiku | classifier | 0.477 [0.474, 0.480] | 0.544 [0.541, 0.547] | 117,047 / 117,046 | 0.13 / 0.13 |
| Sonnet | constants | 0.526 [0.521, 0.532] | 0.538 [0.533, 0.544] | 108,452 / 108,452 | 0.79 / 0.79 |
| Sonnet | classifier | 0.476 [0.473, 0.479] | 0.551 [0.549, 0.554] | 117,047 / 117,047 | 0.12 / 0.12 |
| goal-only classifier's own labels (aligned by construction) | constants | 0.511 [0.506, 0.517] | 0.529 [0.524, 0.534] | 108,452 / 108,452 | 0.78 / 0.78 |
| goal-constants labeller's own labels (aligned by construction) | classifier | 0.461 [0.458, 0.464] | 0.555 [0.552, 0.558] | 108,931 / 109,023 | 0.12 / 0.12 |
| consensus moved one shown step early (each step takes the next step's label) | constants | 0.510 [0.503, 0.517] | 0.472 [0.466, 0.478] | 73,833 / 79,556 | 0.78 / 0.78 |
| consensus moved one shown step early (each step takes the next step's label) | classifier | 0.464 [0.460, 0.468] | 0.526 [0.522, 0.529] | 78,991 / 85,169 | 0.12 / 0.12 |
| consensus moved one shown step late (each step takes the previous step's label) | constants | 0.463 [0.457, 0.469] | 0.534 [0.528, 0.540] | 79,503 / 73,853 | 0.77 / 0.78 |
| consensus moved one shown step late (each step takes the previous step's label) | classifier | 0.447 [0.444, 0.450] | 0.554 [0.551, 0.558] | 85,029 / 78,926 | 0.12 / 0.12 |

### Consensus by stratum (constants scorer)

| stratum | vs previous goal | vs next goal |
|---|---|---|
| proofs shown in full | 0.526 [0.520, 0.533] (n=16,350) | 0.538 [0.531, 0.544] (n=16,665) |
| proofs over 48 steps (even sample) | 0.547 [0.520, 0.571] (n=1,215) | 0.524 [0.500, 0.548] (n=1,228) |
| steps where the consensus label switches | 0.630 [0.607, 0.654] (n=1,997) | 0.536 [0.510, 0.561] (n=1,474) |
| steps where it does not | 0.515 [0.508, 0.521] (n=15,568) | 0.537 [0.531, 0.543] (n=16,419) |

## Lag profile at switches

Mean movement of goal content toward the new area, between goals k-1 and k around each switch (k = 0 is the step whose label changed; switches with all goals k = -3..+2 in the proof and, for the constants scorer, an area-bearing constant in each). Aligned labels peak at k = 0.

| labels | scorer | switches | k = -2 | k = -1 | k = +0 | k = +1 | k = +2 | k=0 minus k=-1 | k=0 minus k=+1 | k=+1 minus k=-1 |
|---|---|---|---|---|---|---|---|---|---|---|
| consensus (Haiku = Sonnet) | constants | 4,338 | -0.002 [-0.006, 0.002] | -0.008 [-0.012, -0.004] | 0.032 [0.026, 0.038] | -0.007 [-0.011, -0.002] | -0.004 [-0.008, -0.001] | 0.040 [0.032, 0.049] | 0.038 [0.029, 0.048] | 0.0014 [-0.0033, 0.0062] |
| consensus (Haiku = Sonnet) | classifier | 4,512 | -0.014 [-0.023, -0.005] | -0.027 [-0.036, -0.018] | 0.115 [0.101, 0.130] | -0.010 [-0.021, 0.000] | -0.015 [-0.025, -0.005] | 0.142 [0.123, 0.163] | 0.125 [0.104, 0.148] | 0.0165 [0.0029, 0.0290] |
| Haiku | constants | 16,123 | -0.002 [-0.004, -0.000] | -0.003 [-0.005, -0.001] | 0.017 [0.014, 0.020] | -0.004 [-0.007, -0.002] | -0.002 [-0.004, -0.000] | 0.020 [0.016, 0.024] | 0.022 [0.017, 0.026] | -0.0016 [-0.0043, 0.0009] |
| Haiku | classifier | 17,328 | -0.007 [-0.011, -0.003] | -0.015 [-0.019, -0.010] | 0.059 [0.053, 0.065] | -0.002 [-0.006, 0.003] | -0.009 [-0.014, -0.005] | 0.073 [0.064, 0.082] | 0.060 [0.050, 0.070] | 0.0130 [0.0067, 0.0195] |
| Sonnet | constants | 15,079 | -0.001 [-0.003, 0.001] | -0.004 [-0.006, -0.002] | 0.021 [0.018, 0.024] | -0.004 [-0.006, -0.002] | -0.003 [-0.006, -0.001] | 0.025 [0.021, 0.029] | 0.025 [0.020, 0.030] | -0.0000 [-0.0027, 0.0028] |
| Sonnet | classifier | 15,865 | -0.007 [-0.012, -0.002] | -0.016 [-0.020, -0.011] | 0.070 [0.063, 0.077] | -0.008 [-0.013, -0.003] | -0.009 [-0.014, -0.004] | 0.086 [0.077, 0.096] | 0.078 [0.068, 0.089] | 0.0081 [0.0013, 0.0144] |
| goal-only classifier's own labels (aligned by construction) | constants | 4,662 | -0.006 [-0.011, -0.002] | -0.012 [-0.017, -0.008] | 0.048 [0.040, 0.056] | -0.003 [-0.007, 0.002] | -0.008 [-0.012, -0.004] | 0.060 [0.049, 0.072] | 0.051 [0.040, 0.062] | 0.0092 [0.0038, 0.0152] |
| goal-constants labeller's own labels (aligned by construction) | classifier | 3,401 | -0.019 [-0.032, -0.007] | -0.027 [-0.042, -0.014] | 0.204 [0.180, 0.228] | -0.043 [-0.056, -0.030] | -0.009 [-0.022, 0.003] | 0.231 [0.200, 0.264] | 0.247 [0.215, 0.280] | -0.0155 [-0.0322, 0.0005] |
| consensus moved one shown step early (each step takes the next step's label) | constants | 4,424 | -0.001 [-0.004, 0.003] | -0.003 [-0.006, 0.001] | -0.011 [-0.015, -0.008] | 0.034 [0.028, 0.041] | -0.008 [-0.013, -0.004] | -0.008 [-0.015, -0.003] | -0.045 [-0.055, -0.037] | 0.0370 [0.0296, 0.0452] |
| consensus moved one shown step early (each step takes the next step's label) | classifier | 4,609 | -0.001 [-0.010, 0.008] | -0.018 [-0.027, -0.010] | -0.028 [-0.037, -0.019] | 0.122 [0.108, 0.137] | -0.019 [-0.029, -0.009] | -0.009 [-0.024, 0.004] | -0.150 [-0.172, -0.130] | 0.1404 [0.1208, 0.1596] |
| consensus moved one shown step late (each step takes the previous step's label) | constants | 4,252 | -0.005 [-0.009, -0.001] | 0.028 [0.022, 0.035] | -0.005 [-0.009, -0.000] | -0.005 [-0.008, -0.001] | -0.001 [-0.005, 0.003] | -0.033 [-0.043, -0.024] | 0.000 [-0.007, 0.006] | -0.0332 [-0.0409, -0.0262] |
| consensus moved one shown step late (each step takes the previous step's label) | classifier | 4,403 | -0.023 [-0.033, -0.013] | 0.106 [0.091, 0.121] | -0.007 [-0.018, 0.003] | -0.014 [-0.024, -0.004] | -0.013 [-0.022, -0.005] | -0.113 [-0.136, -0.091] | 0.007 [-0.010, 0.023] | -0.1196 [-0.1383, -0.1017] |

## Sensitivity: labels with a known share moved (constants scorer)

A random share of a judge's labels (steps whose neighbour is labelled) is replaced by the next step's label (one step early) or the previous step's (one step late); means of 10 random draws per share, slopes fitted on shares up to 0.2. A moved label changes anything only where the neighbour's label differs, so per-step measures move little.

| labels | moved | share | pref. vs next | pref. vs previous | lag k=0 minus k=+1 | lag k=0 minus k=-1 | lag k=+1 minus k=-1 |
|---|---|---|---|---|---|---|---|
| consensus | early | 0.00 | 0.537 | 0.528 | 0.0383 | 0.0398 | +0.0014 |
| consensus | early | 0.05 | 0.535 | 0.527 | 0.0356 | 0.0386 | +0.0030 |
| consensus | early | 0.10 | 0.533 | 0.526 | 0.0339 | 0.0376 | +0.0037 |
| consensus | early | 0.20 | 0.530 | 0.525 | 0.0267 | 0.0342 | +0.0075 |
| consensus | early | 0.40 | 0.523 | 0.522 | 0.0100 | 0.0257 | +0.0157 |
| consensus | late | 0.00 | 0.537 | 0.528 | 0.0383 | 0.0398 | +0.0014 |
| consensus | late | 0.05 | 0.536 | 0.526 | 0.0377 | 0.0376 | -0.0001 |
| consensus | late | 0.10 | 0.537 | 0.524 | 0.0373 | 0.0362 | -0.0011 |
| consensus | late | 0.20 | 0.536 | 0.520 | 0.0357 | 0.0308 | -0.0049 |
| consensus | late | 0.40 | 0.536 | 0.513 | 0.0299 | 0.0162 | -0.0137 |
| haiku | early | 0.00 | 0.535 | 0.520 | 0.0215 | 0.0199 | -0.0016 |
| haiku | early | 0.05 | 0.533 | 0.519 | 0.0202 | 0.0193 | -0.0009 |
| haiku | early | 0.10 | 0.530 | 0.518 | 0.0180 | 0.0185 | +0.0004 |
| haiku | early | 0.20 | 0.524 | 0.517 | 0.0152 | 0.0177 | +0.0025 |
| haiku | early | 0.40 | 0.513 | 0.516 | 0.0051 | 0.0139 | +0.0088 |
| haiku | late | 0.00 | 0.535 | 0.520 | 0.0215 | 0.0199 | -0.0016 |
| haiku | late | 0.05 | 0.535 | 0.517 | 0.0210 | 0.0187 | -0.0024 |
| haiku | late | 0.10 | 0.535 | 0.514 | 0.0204 | 0.0174 | -0.0030 |
| haiku | late | 0.20 | 0.535 | 0.508 | 0.0186 | 0.0128 | -0.0059 |
| haiku | late | 0.40 | 0.534 | 0.498 | 0.0151 | 0.0061 | -0.0090 |
| sonnet | early | 0.00 | 0.538 | 0.526 | 0.0251 | 0.0250 | -0.0000 |
| sonnet | early | 0.05 | 0.535 | 0.525 | 0.0233 | 0.0245 | +0.0012 |
| sonnet | early | 0.10 | 0.532 | 0.524 | 0.0214 | 0.0239 | +0.0025 |
| sonnet | early | 0.20 | 0.526 | 0.522 | 0.0168 | 0.0216 | +0.0048 |
| sonnet | early | 0.40 | 0.513 | 0.519 | 0.0043 | 0.0157 | +0.0114 |
| sonnet | late | 0.00 | 0.538 | 0.526 | 0.0251 | 0.0250 | -0.0000 |
| sonnet | late | 0.05 | 0.538 | 0.523 | 0.0248 | 0.0235 | -0.0013 |
| sonnet | late | 0.10 | 0.538 | 0.520 | 0.0243 | 0.0216 | -0.0027 |
| sonnet | late | 0.20 | 0.538 | 0.513 | 0.0226 | 0.0177 | -0.0048 |
| sonnet | late | 0.40 | 0.537 | 0.500 | 0.0192 | 0.0075 | -0.0117 |

## Resolution

- consensus: switch-timing asymmetry (k=+1 minus k=-1) 0.0014 [-0.0033, 0.0062], moving +0.00031 per point of labels moved early and -0.00032 per point moved late; if aligned labels give a symmetric profile, the interval leaves open up to 20% of labels one step early or 10% one step late. Per-step preference moves -0.00032 (vs next, per point early) and -0.00037 (vs previous, per point late); its interval half-widths equal 19 and 17 points.
- haiku: switch-timing asymmetry (k=+1 minus k=-1) -0.0016 [-0.0043, 0.0009], moving +0.00022 per point of labels moved early and -0.00023 per point moved late; if aligned labels give a symmetric profile, the interval leaves open up to 4% of labels one step early or 18% one step late. Per-step preference moves -0.00054 (vs next, per point early) and -0.00062 (vs previous, per point late); its interval half-widths equal 11 and 9 points.
- sonnet: switch-timing asymmetry (k=+1 minus k=-1) -0.0000 [-0.0027, 0.0028], moving +0.00024 per point of labels moved early and -0.00023 per point moved late; if aligned labels give a symmetric profile, the interval leaves open up to 12% of labels one step early or 12% one step late. Per-step preference moves -0.00059 (vs next, per point early) and -0.00066 (vs previous, per point late); its interval half-widths equal 9 and 8 points.
- Aligned goal-only classifier labels, same scorer: asymmetry 0.0092 [0.0038, 0.0152] (the symmetry assumption holds only roughly).

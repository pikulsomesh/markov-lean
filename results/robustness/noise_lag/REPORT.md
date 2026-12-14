# Label noise, lag profile and the matched subset of rho_wp

Inputs: `data/repro/pilot_steps.parquet`, `data/repro/pilot_judge_labels.parquet` (Claude consensus), `data/repro/error_persistence` (Step judge nim/stepfun-ai/step-5-preview).  One-goal sample: 1,000 proofs.  Pairs of labelled steps of one proof up to 10 labelled positions apart; cells: confound's all-three-measures cells; seed 0.

## 1. Noise-matched comparison

Independent noise added to the clean labels: each label replaced with probability q by the label of a random step (marginal: any step of the set; per proof: a step of the same proof).  q is set in closed form so that the expected value of the matching target equals the one-goal labels' value.  rho_wp over 1000 seeded replicates (mean, 2.5-97.5% range over replicates); 95% intervals from 2000 proof bootstrap resamples (noised ratio: replicate-mean numerator over denominator per proof).  Share of gap = (rho noised - rho clean) / (rho one goal - rho clean); 'all noise' is the share reached at q = 1 (labels drawn at random, rho_wp = 1 in expectation), the most independent noise can explain.  The far-pair switch rate is the main matching target: independent noise raises the switch rate at every lag, while reading neighbouring goals should act mostly on near pairs, so the far rate is the statistic least shaped by the effect being measured.  The adjacent rate is the statistic the noise concern is stated in.  The disagreement target treats every whole-proof vs one-goal disagreement as noise and overshoots the one-goal switch rates, so it is an upper bound.

### Step whole proof vs Step one goal (15,258 steps, 982 proofs)

Steps labelled by both: 15,258 (15,258 in proofs with two or more).  Clean rho_wp 0.867 [0.809, 0.928]; one goal 1.017 [0.964, 1.069]; gap 0.150 [0.084, 0.215].  Clean labels: adjacent switch 6.4%, far switch 12.8%; one goal: adjacent 14.7%, far 19.8%; step disagreement 13.4%.

| target | noise from | q | adjacent / far switch, disagreement after noise | rho_wp mean [2.5-97.5% of replicates] | rho_wp [95% CI] | share of gap [95% CI] | gap left [95% CI] |
|---|---|---|---|---|---|---|---|
| far-pair switch rate = 19.8% | all steps | 0.055 | 14.1% / 19.8%, 4.3% | 0.935 [0.893, 0.976] | 0.934 [0.903, 0.966] | 45% [30, 67] | 0.083 [0.032, 0.137] |
| far-pair switch rate = 19.8% | same proof | not reached: q = 1 gives 11.3% / 11.7%, 11.2% | | | | |
| far-pair switch rate = 19.8% | same proof, one-goal labels | not reached: q = 1 gives 17.7% / 18.1%, 18.9% | | | | |
| adjacent switch rate = 14.7% | all steps | 0.059 | 14.7% / 20.3%, 4.6% | 0.936 [0.895, 0.978] | 0.936 [0.906, 0.966] | 46% [31, 69] | 0.081 [0.030, 0.134] |
| adjacent switch rate = 14.7% | same proof | not reached: q = 1 gives 11.3% / 11.6%, 11.2% | | | | |
| adjacent switch rate = 14.7% | same proof, one-goal labels | 0.432 | 14.6% / 16.9%, 8.2% | 0.976 [0.921, 1.033] | 0.975 [0.956, 0.994] | 72% [49, 107] | 0.042 [-0.007, 0.093] |
| disagreement with clean labels = 13.4% | all steps | 0.170 | 29.0% / 33.3%, 13.4% | 0.973 [0.936, 1.010] | 0.973 [0.959, 0.986] | 71% [47, 105] | 0.044 [-0.006, 0.094] |
| disagreement with clean labels = 13.4% | same proof | not reached: q = 1 gives 11.3% / 11.7%, 11.2% | | | | |
| disagreement with clean labels = 13.4% | same proof, one-goal labels | 0.709 | 17.3% / 18.1%, 13.4% | 0.995 [0.943, 1.051] | 0.994 [0.984, 1.004] | 85% [57, 126] | 0.022 [-0.029, 0.074] |

All noise (q = 1): share 89% [58, 133].

### Claude consensus vs Step one goal (11,701 steps, 941 proofs)

Steps labelled by both: 11,701 (11,688 in proofs with two or more).  Clean rho_wp 0.878 [0.819, 0.938]; one goal 1.009 [0.945, 1.079]; gap 0.132 [0.053, 0.209].  Clean labels: adjacent switch 11.6%, far switch 18.5%; one goal: adjacent 11.7%, far 15.0%; step disagreement 13.5%.

| target | noise from | q | adjacent / far switch, disagreement after noise | rho_wp mean [2.5-97.5% of replicates] | rho_wp [95% CI] | share of gap [95% CI] | gap left [95% CI] |
|---|---|---|---|---|---|---|---|
| far-pair switch rate = 15.0% | all steps | 0.000 | 11.6% / 18.5%, 0.0% | 0.878 [0.878, 0.878] | 0.878 [0.819, 0.938] | 0% [0, 0] | 0.132 [0.053, 0.209] |
| far-pair switch rate = 15.0% | same proof | 0.000 | 11.6% / 18.5%, 0.0% | 0.878 [0.878, 0.878] | 0.878 [0.819, 0.938] | 0% [0, 0] | 0.132 [0.053, 0.209] |
| far-pair switch rate = 15.0% | same proof, one-goal labels | 0.000 | 11.6% / 18.5%, 0.0% | 0.878 [0.878, 0.878] | 0.878 [0.819, 0.938] | 0% [0, 0] | 0.132 [0.053, 0.209] |
| adjacent switch rate = 11.7% | all steps | 0.000 | 11.7% / 18.6%, 0.0% | 0.878 [0.873, 0.883] | 0.878 [0.819, 0.939] | 0% [0, 1] | 0.131 [0.053, 0.208] |
| adjacent switch rate = 11.7% | same proof | 0.008 | 11.7% / 18.5%, 0.1% | 0.880 [0.868, 0.891] | 0.879 [0.821, 0.940] | 1% [1, 3] | 0.130 [0.052, 0.206] |
| adjacent switch rate = 11.7% | same proof, one-goal labels | 0.005 | 11.7% / 18.5%, 0.1% | 0.879 [0.871, 0.889] | 0.879 [0.821, 0.940] | 1% [1, 3] | 0.130 [0.051, 0.207] |
| disagreement with clean labels = 13.5% | all steps | 0.170 | 32.6% / 37.3%, 13.5% | 0.964 [0.927, 1.002] | 0.964 [0.944, 0.983] | 66% [38, 128] | 0.045 [-0.018, 0.113] |
| disagreement with clean labels = 13.5% | same proof | 0.837 | 16.0% / 16.7%, 13.4% | 1.005 [0.930, 1.076] | 1.004 [0.998, 1.011] | 97% [57, 188] | 0.005 [-0.058, 0.075] |
| disagreement with clean labels = 13.5% | same proof, one-goal labels | 0.710 | 15.6% / 16.0%, 13.5% | 1.006 [0.942, 1.069] | 1.006 [0.991, 1.022] | 98% [61, 188] | 0.003 [-0.060, 0.073] |

All noise (q = 1): share 93% [53, 180].

### Reverse direction: one-goal labels with a second call

No step has two names-hidden one-goal judgments.  A second, independent one-goal call (the same judge with the theorem name and statement shown) exists for 4,840 of the steps (306 proofs).  The two calls disagree on 11.5% [9.7, 13.6] of steps; the whole-proof and names-hidden one-goal labels disagree on 13.4%.

- Moment correction (noise adds d = the two-call disagreement to every switch rate): one-goal rho_wp 1.017 [0.964, 1.069] becomes 1.060 [0.875, 1.316] (matched adjacent rate 16.4%, far 16.2%, both less d).  Gap to the whole-proof labels 0.150 [0.084, 0.215] before, 0.193 [0.020, 0.432] after.  The calls differ in what they show, so d overstates call-to-call noise and this is the largest correction independent noise allows; it moves the ratio away from 1, as removing independent noise always does.

| pairs | labeller | matched adjacent pairs | proofs | rho_wp [95% CI] |
|---|---|---|---|---|
| both steps have a second call | Step, whole proof | 2,265 | 284 | 0.882 [0.804, 0.967] |
| both steps have a second call | Step, one goal | 2,265 | 284 | 1.013 [0.914, 1.114] |
| both steps have a second call | Step, one goal, theorem shown | 2,265 | 284 | 1.055 [0.965, 1.150] |
| both steps have a second call | whole proof / one goal | | | 0.871 [0.781, 0.973] |
| both steps: the two one-goal calls agree | Step, whole proof | 1,770 | 259 | 0.842 [0.727, 0.978] |
| both steps: the two one-goal calls agree | Step, one goal | 1,770 | 259 | 1.006 [0.880, 1.143] |
| both steps: the two one-goal calls agree | whole proof / one goal | | | 0.837 [0.717, 0.976] |

## 2. rho_wp by lag

Lag-k pairs in place of adjacent pairs; reference: far pairs of the same proof and cell at lags 3-10 other than k (k = 1 is the headline statistic), and a fixed band of lags 11-20 (pairs up to lag 20; cells re-cut on them).  95% intervals from 2000 proof bootstrap resamples.

### Reference 3-10

| set | labeller | k=1 | k=2 | k=3 | k=4 | k=5 | k=6 | k=7 | k=8 | k=9 | k=10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| step | Step, whole proof | 0.87 [0.81, 0.93] | 0.92 [0.87, 0.96] | 0.91 [0.87, 0.95] | 0.96 [0.93, 1.00] | 0.99 [0.96, 1.01] | 1.01 [0.99, 1.03] | 1.03 [1.01, 1.06] | 1.03 [1.00, 1.06] | 1.02 [0.99, 1.05] | 1.07 [1.02, 1.12] |
| step | Step, one goal | 1.02 [0.96, 1.07] | 1.01 [0.97, 1.04] | 0.98 [0.95, 1.01] | 0.99 [0.97, 1.02] | 1.00 [0.98, 1.03] | 1.02 [1.00, 1.04] | 0.99 [0.97, 1.02] | 1.01 [0.98, 1.03] | 1.01 [0.98, 1.04] | 1.00 [0.96, 1.03] |
| common | Claude consensus | 0.88 [0.82, 0.94] | 0.96 [0.92, 1.00] | 0.96 [0.92, 1.00] | 1.00 [0.96, 1.03] | 0.99 [0.96, 1.02] | 1.01 [0.97, 1.04] | 1.03 [0.99, 1.06] | 1.01 [0.98, 1.05] | 1.02 [0.98, 1.07] | 1.03 [0.97, 1.08] |
| common | Step, whole proof | 0.85 [0.78, 0.94] | 0.87 [0.82, 0.93] | 0.92 [0.86, 0.97] | 0.98 [0.94, 1.02] | 0.98 [0.94, 1.01] | 1.00 [0.96, 1.04] | 1.03 [0.99, 1.08] | 1.04 [1.00, 1.08] | 1.05 [0.99, 1.12] | 1.07 [1.01, 1.14] |
| common | Step, one goal | 1.01 [0.95, 1.08] | 1.01 [0.96, 1.06] | 1.00 [0.95, 1.04] | 1.01 [0.97, 1.05] | 0.99 [0.96, 1.02] | 1.02 [0.98, 1.05] | 0.99 [0.96, 1.03] | 1.01 [0.97, 1.04] | 0.99 [0.94, 1.04] | 0.99 [0.93, 1.06] |
| pilot | Claude consensus | 0.90 [0.87, 0.92] | 0.97 [0.95, 0.98] | 0.97 [0.96, 0.99] | 0.98 [0.97, 1.00] | 1.00 [0.99, 1.01] | 1.01 [0.99, 1.02] | 1.01 [0.99, 1.02] | 1.01 [0.99, 1.02] | 1.02 [1.00, 1.03] | 1.02 [1.00, 1.04] |

Coverage (share of lag-k pairs with a matched reference pair): common: 45%, 69%, 72%, 87%, 89%, 90%, 91%, 93%, 94%, 90%; pilot: 45%, 68%, 71%, 86%, 89%, 90%, 92%, 93%, 94%, 91%; step: 49%, 72%, 76%, 89%, 91%, 92%, 93%, 94%, 94%, 91%

### Reference 11-20

| set | labeller | k=1 | k=2 | k=3 | k=4 | k=5 | k=6 | k=7 | k=8 | k=9 | k=10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| step | Step, whole proof | 0.86 [0.75, 0.97] | 0.91 [0.82, 1.01] | 0.89 [0.81, 0.98] | 0.89 [0.82, 0.97] | 0.97 [0.89, 1.05] | 1.00 [0.93, 1.08] | 0.99 [0.92, 1.07] | 0.99 [0.93, 1.07] | 1.01 [0.96, 1.08] | 1.03 [0.99, 1.08] |
| step | Step, one goal | 1.10 [1.00, 1.21] | 1.05 [0.98, 1.13] | 1.01 [0.95, 1.08] | 1.01 [0.96, 1.07] | 1.06 [1.01, 1.13] | 1.05 [0.99, 1.11] | 1.00 [0.95, 1.06] | 1.01 [0.97, 1.06] | 1.01 [0.97, 1.06] | 1.01 [0.97, 1.05] |
| common | Claude consensus | 0.95 [0.84, 1.06] | 1.07 [0.95, 1.19] | 1.00 [0.91, 1.11] | 1.02 [0.92, 1.13] | 1.02 [0.92, 1.14] | 1.02 [0.92, 1.12] | 1.03 [0.94, 1.13] | 1.00 [0.92, 1.08] | 1.04 [0.97, 1.11] | 1.01 [0.96, 1.06] |
| common | Step, whole proof | 0.71 [0.57, 0.85] | 0.82 [0.69, 0.96] | 0.81 [0.70, 0.93] | 0.90 [0.78, 1.03] | 0.97 [0.86, 1.10] | 0.96 [0.85, 1.09] | 0.93 [0.82, 1.05] | 0.94 [0.86, 1.04] | 0.97 [0.89, 1.08] | 0.98 [0.90, 1.05] |
| common | Step, one goal | 1.11 [0.99, 1.25] | 1.13 [1.03, 1.24] | 1.04 [0.94, 1.14] | 1.05 [0.95, 1.17] | 1.05 [0.95, 1.17] | 1.08 [0.98, 1.19] | 0.99 [0.90, 1.10] | 1.00 [0.92, 1.09] | 1.00 [0.93, 1.08] | 1.00 [0.94, 1.06] |
| pilot | Claude consensus | 0.87 [0.83, 0.91] | 0.95 [0.91, 0.98] | 0.94 [0.91, 0.98] | 0.96 [0.93, 0.99] | 0.98 [0.95, 1.01] | 0.97 [0.94, 1.00] | 0.98 [0.95, 1.01] | 0.98 [0.95, 1.01] | 0.98 [0.96, 1.01] | 0.99 [0.97, 1.01] |

Coverage (share of lag-k pairs with a matched reference pair): common: 13%, 20%, 27%, 32%, 38%, 43%, 50%, 57%, 66%, 78%; pilot: 12%, 19%, 25%, 30%, 36%, 41%, 48%, 56%, 66%, 79%; step: 17%, 26%, 33%, 38%, 43%, 48%, 54%, 61%, 70%, 82%

## 3. The matched subset (Claude consensus, whole pilot)

rho_wp uses 37,075 of 83,269 adjacent pairs (44.5%), from 6,578 of 7,781 proofs; rho_wp 0.897 [0.874, 0.919].  Means per adjacent pair with 95% proof-bootstrap intervals.

| feature | matched | unmatched | matched - unmatched |
|---|---|---|---|
| switch rate | 0.129 [0.123, 0.135] | 0.093 [0.089, 0.097] | 0.036 [0.030, 0.041] |
| labelled length of the proof | 19.319 [18.851, 19.771] | 14.678 [14.389, 14.947] | 4.642 [4.327, 4.979] |
| relative position in the proof (0 first, 1 last) | 0.474 [0.472, 0.476] | 0.437 [0.435, 0.438] | 0.037 [0.034, 0.041] |
| full-goal cosine distance | 0.156 [0.153, 0.160] | 0.083 [0.081, 0.084] | 0.074 [0.070, 0.077] |
| last-target cosine distance | 0.510 [0.501, 0.519] | 0.331 [0.326, 0.337] | 0.179 [0.170, 0.188] |
| target token Jaccard | 0.495 [0.488, 0.501] | 0.670 [0.667, 0.674] | -0.176 [-0.183, -0.169] |
| identical target | 0.191 [0.183, 0.199] | 0.322 [0.316, 0.328] | -0.131 [-0.140, -0.121] |
| structural tactic | 0.455 [0.449, 0.461] | 0.527 [0.522, 0.532] | -0.072 [-0.079, -0.064] |

Area of the pair's first step (most common areas; total variation distance between the two mixes 0.059 [0.051, 0.071]):

| area | matched | unmatched |
|---|---|---|
| 28 | 12.7% | 12.1% |
| 13 | 9.7% | 10.2% |
| 26 | 10.4% | 8.1% |
| 11 | 9.1% | 8.0% |
| 18 | 8.2% | 8.7% |
| 54 | 7.3% | 9.0% |

Coverage by decile of the pair's full-goal cosine distance (1 = most similar):

| decile | pairs | median distance | coverage | switch, matched | switch, unmatched |
|---|---|---|---|---|---|
| 1 | 8,327 | 0.000 | 29% | 5.5% | 5.8% |
| 2 | 8,327 | 0.003 | 36% | 6.8% | 6.8% |
| 3 | 8,327 | 0.012 | 33% | 9.4% | 8.1% |
| 4 | 8,327 | 0.025 | 41% | 11.0% | 9.4% |
| 5 | 8,326 | 0.041 | 41% | 11.6% | 8.7% |
| 6 | 8,327 | 0.065 | 43% | 12.6% | 10.1% |
| 7 | 8,327 | 0.100 | 47% | 14.0% | 11.0% |
| 8 | 8,327 | 0.153 | 49% | 14.6% | 11.2% |
| 9 | 8,327 | 0.244 | 55% | 16.6% | 11.7% |
| 10 | 8,327 | 0.461 | 72% | 17.7% | 15.6% |

Coverage by labelled proof length: 2-7: 21% (8,735 pairs); 8-11: 36% (23,932 pairs); 12-15: 45% (15,452 pairs); 16-23: 50% (17,745 pairs); 24+: 61% (17,405 pairs)

Run time 45 s.

# Expert step labels: calibrating the judges

301 of 303 sampled steps labelled (2 skipped, 47 marked unsure; 18.8 min, median 3.3 s per step).  Population: the consensus-labelled steps of the pilot (7,781 proofs).  95% intervals: proofs and draws resampled.

## Within-proof matched ratio (rho_wp)

| cells | judges | calibrated (difference estimator) | expert only | calibrated / judges |
|---|---|---|---|---|
| all three (headline 0.90) (not estimable) | 0.897 [0.874, 0.919] | 0.634 [0.057, 2.650] | 0.442 [0.081, 1.239] | 0.707 [0.063, 2.983] |
| cosine | 0.826 [0.804, 0.849] | 0.330 [-0.039, 0.960] | 0.429 [0.115, 1.150] | 0.399 [-0.047, 1.164] |

Not estimable: the expert sees too few far switches for a ratio (calibrated far switches 3177 [728, 5917] against the judges' 5326, all-three cells), so the interval runs through zero or past 2.

## Switches

- Adjacent switch rate: judges 0.109, calibrated 0.046 [0.014, 0.089].
- Precision of a judge switch: 0.26 [0.09, 0.43] (n = 23).
- Recall of expert switches: 0.62 [0.27, 1.00]; the expert sees a switch in 0.02 of the judges' stays (n = 52).

Share of drawn pairs the expert labels as a switch, all pairs and pairs with both answers sure:

| stratum | pairs | expert switch | both sure | expert switch |
|---|---|---|---|---|
| A1 | 23 | 0.26 | 14 | 0.07 |
| A0 | 52 | 0.02 | 51 | 0.00 |
| F1 | 23 | 0.39 | 7 | 0.14 |
| F0 | 52 | 0.06 | 45 | 0.00 |

## Step labels against the expert

| labeller | items | agreement | kappa | sure: n, agreement, kappa | unsure: n, agreement, kappa | accuracy over moves |
|---|---|---|---|---|---|---|
| consensus | 301 | 0.771 | 0.755 | 254, 0.815, 0.801 | 47, 0.532, 0.475 | 0.885 [0.832, 0.932] |
| one_goal | 301 | 0.831 | 0.819 | 254, 0.870, 0.860 | 47, 0.617, 0.579 | 0.887 [0.828, 0.934] |

## Without the steps marked unsure

Adjacent switch rate calibrated 0.008 [-0.003, 0.025].  rho_wp calibrated: all three -4.108 [-21.989, 19.509] (not estimable), cosine 0.416 [-3.207, 4.464] (not estimable).

## Area prevalence over move endpoints (top 10)

| area | judges | calibrated |
|---|---|---|
| 28 | 0.122 | 0.105 [0.064, 0.135] |
| 13 | 0.099 | 0.102 [0.089, 0.116] |
| 26 | 0.093 | 0.084 [0.072, 0.094] |
| 11 | 0.085 | 0.087 [0.076, 0.101] |
| 18 | 0.085 | 0.085 [0.077, 0.092] |
| 54 | 0.083 | 0.056 [0.012, 0.081] |
| 03 | 0.053 | 0.048 [0.038, 0.059] |
| 05 | 0.051 | 0.058 [0.045, 0.072] |
| 12 | 0.044 | 0.041 [0.034, 0.048] |
| 20 | 0.043 | 0.012 [0.000, 0.042] |

Files: summary.json, pairs.csv (every drawn pair with both labellings), items.csv, area_prevalence.csv.

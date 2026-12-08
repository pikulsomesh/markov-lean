# Case-study checks on the case judge labels

Labels from the `case-labels` data under `case-labels branch root`. Judges: Step, Nemotron, GLM (NVIDIA), Claude Haiku and Sonnet and their consensus. Projects with 30+ labelled proofs (2+ labelled steps). 2000 bootstrap resamples, seed 0. No API call.

## 1. Shuffle ratio per project and judge

| judge | project | group | proofs | median labelled length | ratio [95% CI] |
|---|---|---|---|---|---|
| Claude (consensus) | Navier-Stokes | AI | 1505 | 4 | 0.801 [0.773, 0.829] |
| Claude (consensus) | Euler | AI | 585 | 4 | 0.825 [0.783, 0.868] |
| Claude (consensus) | Carleson | human | 1562 | 6 | 0.668 [0.645, 0.691] |
| Claude (consensus) | PNT+ | human | 1311 | 7 | 0.688 [0.663, 0.713] |
| Claude (consensus) | Sphere packing | human | 495 | 5 | 0.739 [0.702, 0.776] |
| Claude (consensus) | PFR | human | 636 | 7 | 0.688 [0.660, 0.716] |
| Claude Haiku | Navier-Stokes | AI | 2098 | 5 | 0.792 [0.776, 0.809] |
| Claude Haiku | Euler | AI | 868 | 5 | 0.793 [0.767, 0.818] |
| Claude Haiku | Carleson | human | 1925 | 8 | 0.700 [0.685, 0.716] |
| Claude Haiku | PNT+ | human | 1441 | 9 | 0.737 [0.718, 0.757] |
| Claude Haiku | Sphere packing | human | 591 | 6 | 0.763 [0.734, 0.793] |
| Claude Haiku | PFR | human | 723 | 9 | 0.702 [0.678, 0.725] |
| Claude Sonnet | Navier-Stokes | AI | 2099 | 5 | 0.830 [0.812, 0.849] |
| Claude Sonnet | Euler | AI | 868 | 5 | 0.817 [0.789, 0.844] |
| Claude Sonnet | Carleson | human | 1925 | 8 | 0.697 [0.680, 0.714] |
| Claude Sonnet | PNT+ | human | 1441 | 9 | 0.734 [0.714, 0.757] |
| Claude Sonnet | Sphere packing | human | 591 | 6 | 0.754 [0.722, 0.787] |
| Claude Sonnet | PFR | human | 723 | 9 | 0.707 [0.683, 0.731] |
| GLM | Navier-Stokes | AI | 1823 | 4 | 0.802 [0.753, 0.852] |
| GLM | Euler | AI | 659 | 4 | 0.790 [0.712, 0.866] |
| GLM | Carleson | human | 140 | 5 | 0.765 [0.451, 1.073] |
| Nemotron | Navier-Stokes | AI | 2099 | 5 | 0.828 [0.810, 0.847] |
| Nemotron | Euler | AI | 868 | 5 | 0.851 [0.819, 0.882] |
| Nemotron | Carleson | human | 820 | 7 | 0.743 [0.717, 0.770] |
| Nemotron | PNT+ | human | 610 | 7 | 0.759 [0.727, 0.790] |
| Nemotron | Sphere packing | human | 246 | 5 | 0.804 [0.751, 0.859] |
| Step | Navier-Stokes | AI | 1978 | 5 | 0.751 [0.727, 0.775] |
| Step | Euler | AI | 804 | 4 | 0.769 [0.724, 0.809] |
| Step | Carleson | human | 666 | 6 | 0.666 [0.625, 0.710] |
| Step | PNT+ | human | 527 | 6 | 0.707 [0.658, 0.756] |
| Step | Sphere packing | human | 209 | 5 | 0.740 [0.675, 0.801] |
| Step | Riemann hypothesis | mixed | 1636 | 5 | 0.847 [0.818, 0.876] |

## 2. AI minus human, and with each project left out

Gap = mean of the AI projects' ratios minus mean of the human projects' (projects weighted equally); intervals resample proofs within projects. Positive means the AI-written projects switch area relatively more often (less coherent).

| judge | left out | length-adjusted | AI / human projects | gap [95% CI] |
|---|---|---|---|---|
| Claude (consensus) | none | no | 2 / 4 | +0.117 [0.089, 0.147] |
| Claude (consensus) | none | yes | 2 / 4 | +0.030 [-0.000, 0.062] |
| Claude (consensus) | Navier-Stokes | no | 1 / 4 | +0.129 [0.086, 0.175] |
| Claude (consensus) | Navier-Stokes | yes | 1 / 4 | +0.038 [-0.005, 0.086] |
| Claude (consensus) | Euler | no | 1 / 4 | +0.106 [0.074, 0.137] |
| Claude (consensus) | Euler | yes | 1 / 4 | +0.021 [-0.015, 0.057] |
| Claude (consensus) | Carleson | no | 2 / 3 | +0.108 [0.079, 0.139] |
| Claude (consensus) | Carleson | yes | 2 / 3 | +0.023 [-0.008, 0.057] |
| Claude (consensus) | PNT+ | no | 2 / 3 | +0.115 [0.086, 0.145] |
| Claude (consensus) | PNT+ | yes | 2 / 3 | +0.035 [0.006, 0.068] |
| Claude (consensus) | Sphere packing | no | 2 / 3 | +0.132 [0.104, 0.163] |
| Claude (consensus) | Sphere packing | yes | 2 / 3 | +0.031 [0.002, 0.065] |
| Claude (consensus) | PFR | no | 2 / 3 | +0.115 [0.085, 0.145] |
| Claude (consensus) | PFR | yes | 2 / 3 | +0.029 [-0.002, 0.062] |
| Claude Haiku | none | no | 2 / 4 | +0.067 [0.048, 0.085] |
| Claude Haiku | none | yes | 2 / 4 | -0.004 [-0.023, 0.016] |
| Claude Haiku | Navier-Stokes | no | 1 / 4 | +0.067 [0.040, 0.095] |
| Claude Haiku | Navier-Stokes | yes | 1 / 4 | -0.008 [-0.035, 0.019] |
| Claude Haiku | Euler | no | 1 / 4 | +0.066 [0.046, 0.087] |
| Claude Haiku | Euler | yes | 1 / 4 | +0.001 [-0.019, 0.022] |
| Claude Haiku | Carleson | no | 2 / 3 | +0.058 [0.039, 0.079] |
| Claude Haiku | Carleson | yes | 2 / 3 | -0.011 [-0.031, 0.011] |
| Claude Haiku | PNT+ | no | 2 / 3 | +0.071 [0.051, 0.090] |
| Claude Haiku | PNT+ | yes | 2 / 3 | +0.008 [-0.011, 0.029] |
| Claude Haiku | Sphere packing | no | 2 / 3 | +0.079 [0.060, 0.098] |
| Claude Haiku | Sphere packing | yes | 2 / 3 | -0.004 [-0.023, 0.016] |
| Claude Haiku | PFR | no | 2 / 3 | +0.059 [0.039, 0.079] |
| Claude Haiku | PFR | yes | 2 / 3 | -0.008 [-0.028, 0.011] |
| Claude Sonnet | none | no | 2 / 4 | +0.100 [0.079, 0.121] |
| Claude Sonnet | none | yes | 2 / 4 | +0.033 [0.013, 0.054] |
| Claude Sonnet | Navier-Stokes | no | 1 / 4 | +0.094 [0.063, 0.123] |
| Claude Sonnet | Navier-Stokes | yes | 1 / 4 | +0.027 [-0.000, 0.057] |
| Claude Sonnet | Euler | no | 1 / 4 | +0.107 [0.085, 0.129] |
| Claude Sonnet | Euler | yes | 1 / 4 | +0.039 [0.015, 0.063] |
| Claude Sonnet | Carleson | no | 2 / 3 | +0.091 [0.069, 0.114] |
| Claude Sonnet | Carleson | yes | 2 / 3 | +0.026 [0.004, 0.049] |
| Claude Sonnet | PNT+ | no | 2 / 3 | +0.104 [0.082, 0.126] |
| Claude Sonnet | PNT+ | yes | 2 / 3 | +0.043 [0.022, 0.065] |
| Claude Sonnet | Sphere packing | no | 2 / 3 | +0.110 [0.090, 0.131] |
| Claude Sonnet | Sphere packing | yes | 2 / 3 | +0.031 [0.010, 0.053] |
| Claude Sonnet | PFR | no | 2 / 3 | +0.095 [0.073, 0.117] |
| Claude Sonnet | PFR | yes | 2 / 3 | +0.033 [0.011, 0.056] |
| Nemotron | none | no | 2 / 3 | +0.071 [0.043, 0.099] |
| Nemotron | none | yes | 2 / 3 | +0.027 [-0.002, 0.057] |
| Nemotron | Navier-Stokes | no | 1 / 3 | +0.083 [0.045, 0.121] |
| Nemotron | Navier-Stokes | yes | 1 / 3 | +0.035 [-0.006, 0.074] |
| Nemotron | Euler | no | 1 / 3 | +0.060 [0.031, 0.088] |
| Nemotron | Euler | yes | 1 / 3 | +0.019 [-0.010, 0.050] |
| Nemotron | Carleson | no | 2 / 2 | +0.058 [0.024, 0.093] |
| Nemotron | Carleson | yes | 2 / 2 | +0.019 [-0.018, 0.056] |
| Nemotron | PNT+ | no | 2 / 2 | +0.066 [0.032, 0.100] |
| Nemotron | PNT+ | yes | 2 / 2 | +0.028 [-0.008, 0.063] |
| Nemotron | Sphere packing | no | 2 / 2 | +0.089 [0.062, 0.116] |
| Nemotron | Sphere packing | yes | 2 / 2 | +0.034 [0.004, 0.063] |
| Step | none | no | 2 / 3 | +0.056 [0.017, 0.095] |
| Step | none | yes | 2 / 3 | +0.019 [-0.019, 0.058] |
| Step | Navier-Stokes | no | 1 / 3 | +0.065 [0.012, 0.115] |
| Step | Navier-Stokes | yes | 1 / 3 | +0.027 [-0.025, 0.077] |
| Step | Euler | no | 1 / 3 | +0.047 [0.006, 0.086] |
| Step | Euler | yes | 1 / 3 | +0.011 [-0.029, 0.050] |
| Step | Carleson | no | 2 / 2 | +0.037 [-0.008, 0.083] |
| Step | Carleson | yes | 2 / 2 | +0.002 [-0.044, 0.049] |
| Step | PNT+ | no | 2 / 2 | +0.057 [0.010, 0.103] |
| Step | PNT+ | yes | 2 / 2 | +0.030 [-0.016, 0.075] |
| Step | Sphere packing | no | 2 / 2 | +0.073 [0.031, 0.113] |
| Step | Sphere packing | yes | 2 / 2 | +0.026 [-0.016, 0.066] |

## 3. RH: proofs the Step judge labelled against sampled proofs it did not (F7)

The judge sample (rebuilt: nested parents skipped, 20,000 steps, seed 0) has 2,319 proofs; the Step judge labelled 1,658 and 661 are missing.

| feature | labelled mean | missing mean | labelled median | missing median | standardised difference |
|---|---|---|---|---|---|
| tactics | 8.00 | 19.04 | 5.0 | 15.0 | -0.93 |
| kept_steps | 6.41 | 14.56 | 4.0 | 12.0 | -0.89 |
| state_chars | 474.13 | 779.16 | 369.1 | 629.8 | -0.64 |
| nested | 0.16 | 0.21 | 0.2 | 0.2 | -0.38 |

Step RH ratio on the labelled proofs 0.847 [0.818, 0.876]; reweighted to the whole sample's length mix 0.803 [0.772, 0.834]. Length bands of the labelled proofs {'2-3': 0.3698, '4-7': 0.3484, '8-15': 0.22, '16-31': 0.0556, '32+': 0.0061}, of the sample {'2-3': 0.3001, '4-7': 0.3109, '8-15': 0.2372, '16-31': 0.1251, '32+': 0.0267}.

Total time 36 s.

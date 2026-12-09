# AI-written against human-written exact cases, judge labels (nim/nvidia/nemotron-3.5-super-vl-120b-a12b)

`python -m markov_lean.ai_cases run --judge ...` (scripts/nim_cases.sh). Every case below is an exact extraction (same extractor on both sides); judge labels come from one pinned model on a stratified sample whose nested-parent steps were skipped before judging, so the judge rows are de-nested by construction (raw and no-nesting judge rows differ only in which premise-free steps sit between labelled ones). Premise rows are given for reference.

| case | authorship | steps | labels | proofs | labelled steps | switch rate | shuffle | ratio [95% CI] | shuffle p | rho_wp all3 [95% CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| Navier–Stokes | ai | exact | premise | 8,417 | 37,762 | 0.378 | 0.424 | 0.891 [0.885, 0.898] | 0.002 | 0.793 [0.770, 0.819] |
| Navier–Stokes | ai | exact | judge | 2,099 | 14,031 | 0.216 | 0.260 | 0.828 [0.809, 0.847] | 0.002 | 0.858 [0.818, 0.900] |
| Navier–Stokes | ai | exact, no nesting | premise | 6,768 | 25,759 | 0.470 | 0.493 | 0.954 [0.948, 0.959] | 0.002 | 0.921 [0.881, 0.963] |
| Navier–Stokes | ai | exact, no nesting | judge | 2,099 | 14,031 | 0.216 | 0.260 | 0.828 [0.810, 0.847] | 0.002 | 0.859 [0.819, 0.903] |
| Euler | ai | exact | premise | 4,105 | 18,615 | 0.456 | 0.500 | 0.912 [0.904, 0.920] | 0.002 | 0.825 [0.790, 0.865] |
| Euler | ai | exact | judge | 868 | 5,942 | 0.185 | 0.217 | 0.852 [0.820, 0.884] | 0.002 | 0.891 [0.824, 0.963] |
| Euler | ai | exact, no nesting | premise | 3,424 | 12,499 | 0.539 | 0.564 | 0.956 [0.949, 0.964] | 0.002 | 0.938 [0.883, 0.992] |
| Euler | ai | exact, no nesting | judge | 868 | 5,942 | 0.185 | 0.217 | 0.852 [0.821, 0.882] | 0.002 | 0.892 [0.828, 0.967] |
| Carleson | human | exact | premise | 1,228 | 10,443 | 0.465 | 0.522 | 0.891 [0.876, 0.905] | 0.002 | 0.884 [0.851, 0.920] |
| Carleson | human | exact | judge | 820 | 10,430 | 0.179 | 0.240 | 0.743 [0.716, 0.770] | 0.002 | 0.850 [0.816, 0.890] |
| Carleson | human | exact, no nesting | premise | 1,114 | 7,719 | 0.522 | 0.556 | 0.939 [0.924, 0.953] | 0.002 | 0.984 [0.948, 1.018] |
| Carleson | human | exact, no nesting | judge | 820 | 10,430 | 0.179 | 0.240 | 0.743 [0.714, 0.771] | 0.002 | 0.849 [0.815, 0.888] |
| PNT+ | human | exact | premise | 1,112 | 11,552 | 0.479 | 0.547 | 0.874 [0.860, 0.890] | 0.002 | 0.841 [0.814, 0.872] |
| PNT+ | human | exact | judge | 610 | 7,386 | 0.192 | 0.253 | 0.759 [0.727, 0.794] | 0.002 | 0.887 [0.838, 0.937] |
| PNT+ | human | exact, no nesting | premise | 1,009 | 7,286 | 0.561 | 0.597 | 0.940 [0.927, 0.953] | 0.002 | 0.951 [0.915, 0.987] |
| PNT+ | human | exact, no nesting | judge | 610 | 7,386 | 0.192 | 0.253 | 0.759 [0.726, 0.791] | 0.002 | 0.889 [0.842, 0.944] |
| Sphere packing | human | exact | premise | 361 | 2,145 | 0.539 | 0.579 | 0.931 [0.904, 0.957] | 0.002 | 0.902 [0.823, 1.005] |
| Sphere packing | human | exact | judge | 246 | 2,183 | 0.181 | 0.225 | 0.803 [0.746, 0.854] | 0.002 | 0.852 [0.755, 0.968] |
| Sphere packing | human | exact, no nesting | premise | 322 | 1,574 | 0.588 | 0.614 | 0.957 [0.933, 0.980] | 0.002 | 0.990 [0.900, 1.079] |
| Sphere packing | human | exact, no nesting | judge | 246 | 2,183 | 0.181 | 0.225 | 0.803 [0.749, 0.853] | 0.002 | 0.853 [0.760, 0.973] |
| strongpnt_gauss | ai | exact | premise | 524 | 4,497 | 0.370 | 0.436 | 0.849 [0.820, 0.877] | 0.002 | 0.845 [0.793, 0.901] |
| strongpnt_gauss | ai | exact | judge | 800 | 7,797 | 0.228 | 0.298 | 0.766 [0.737, 0.794] | 0.002 | 0.858 [0.796, 0.919] |
| strongpnt_gauss | ai | exact, no nesting | premise | 432 | 2,400 | 0.492 | 0.538 | 0.915 [0.889, 0.939] | 0.002 | 0.916 [0.818, 1.031] |
| strongpnt_gauss | ai | exact, no nesting | judge | 800 | 7,797 | 0.228 | 0.298 | 0.766 [0.738, 0.793] | 0.002 | 0.860 [0.797, 0.924] |
| Sphere packing (Math Inc) | ai | exact | premise | 700 | 9,660 | 0.421 | 0.510 | 0.825 [0.803, 0.846] | 0.002 | 0.843 [0.809, 0.882] |
| Sphere packing (Math Inc) | ai | exact | judge | 836 | 10,116 | 0.240 | 0.306 | 0.785 [0.760, 0.811] | 0.002 | 0.861 [0.824, 0.900] |
| Sphere packing (Math Inc) | ai | exact, no nesting | premise | 564 | 4,564 | 0.529 | 0.583 | 0.907 [0.886, 0.927] | 0.002 | 0.945 [0.877, 1.011] |
| Sphere packing (Math Inc) | ai | exact, no nesting | judge | 836 | 10,116 | 0.240 | 0.306 | 0.785 [0.759, 0.809] | 0.002 | 0.858 [0.821, 0.898] |
| rh_curves_gauss | ai | exact | premise | 41 | 764 | 0.237 | 0.363 | 0.652 [0.548, 0.773] | 0.002 | 0.781 [0.639, 1.040] |
| rh_curves_gauss | ai | exact | judge | 33 | 792 | 0.156 | 0.237 | 0.660 [0.490, 0.830] | 0.002 | 0.771 [0.616, 0.917] |
| rh_curves_gauss | ai | exact, no nesting | premise | 38 | 360 | 0.340 | 0.437 | 0.779 [0.666, 0.895] | 0.002 | 0.814 [0.648, 1.035] |
| rh_curves_gauss | ai | exact, no nesting | judge | 33 | 792 | 0.156 | 0.237 | 0.660 [0.483, 0.817] | 0.002 | 0.736 [0.585, 0.882] |
| fri_gauss | ai | exact | premise | 39 | 504 | 0.437 | 0.520 | 0.841 [0.753, 0.926] | 0.002 | 0.787 [0.692, 0.970] |
| fri_gauss | ai | exact | judge | 25 | 402 | 0.334 | 0.485 | 0.689 [0.597, 0.795] | 0.002 | 0.878 [0.703, 1.050] |
| fri_gauss | ai | exact, no nesting | premise | 29 | 215 | 0.590 | 0.644 | 0.916 [0.828, 0.993] | 0.022 | 0.858 [0.543, 1.029] |
| fri_gauss | ai | exact, no nesting | judge | 25 | 402 | 0.334 | 0.485 | 0.689 [0.590, 0.796] | 0.002 | 0.814 [0.670, 0.941] |
| kakeya_gauss | ai | exact | premise | 9 | 105 | 0.378 | 0.458 | 0.826 [0.685, 1.019] | 0.026 | 0.835 [0.651, 1.247] |
| kakeya_gauss | ai | exact | judge | 1 | 21 | 0.600 | 0.783 | 0.766 [–, –] | 0.100 | 0.800 [0.800, 0.800] |
| kakeya_gauss | ai | exact, no nesting | premise | 9 | 67 | 0.438 | 0.470 | 0.930 [0.766, 1.115] | 0.488 | 1.059 [0.000, 1.636] |
| kakeya_gauss | ai | exact, no nesting | judge | 1 | 21 | 0.600 | 0.783 | 0.766 [–, –] | 0.100 | 0.800 [0.800, 0.800] |
| erdos1196_mathinc | ai | exact | premise | 82 | 773 | 0.336 | 0.425 | 0.789 [0.716, 0.859] | 0.002 | 0.771 [0.633, 0.945] |
| erdos1196_mathinc | ai | exact | judge | 89 | 1,119 | 0.232 | 0.304 | 0.761 [0.674, 0.850] | 0.002 | 0.907 [0.804, 1.030] |
| erdos1196_mathinc | ai | exact, no nesting | premise | 67 | 363 | 0.410 | 0.446 | 0.920 [0.844, 0.991] | 0.018 | 1.034 [0.780, 1.395] |
| erdos1196_mathinc | ai | exact, no nesting | judge | 89 | 1,119 | 0.232 | 0.304 | 0.761 [0.674, 0.851] | 0.002 | 0.902 [0.790, 1.026] |
| hypergraphs_mathinc | ai | exact | premise | 91 | 943 | 0.067 | 0.082 | 0.811 [0.680, 0.922] | 0.002 | 0.785 [0.502, 1.240] |
| hypergraphs_mathinc | ai | exact | judge | 182 | 1,902 | 0.090 | 0.104 | 0.868 [0.776, 0.968] | 0.006 | 1.021 [0.835, 1.199] |
| hypergraphs_mathinc | ai | exact, no nesting | premise | 64 | 498 | 0.102 | 0.105 | 0.980 [0.864, 1.068] | 0.739 | 1.026 [0.595, 2.000] |
| hypergraphs_mathinc | ai | exact, no nesting | judge | 182 | 1,902 | 0.090 | 0.104 | 0.868 [0.774, 0.966] | 0.006 | 1.042 [0.877, 1.220] |

## AI - human on judge labels

- exact:judge (exact): AI navier_stokes, euler, strongpnt_gauss, sphere_packing_gauss, rh_curves_gauss, erdos1196_mathinc, hypergraphs_mathinc against human carleson, pnt, sphere_packing; plain AI - human ratio difference +0.013 [-0.058, +0.073]; length-adjusted AI - human ratio difference +0.021 [-0.020, +0.059]; project-permutation p = 0.208
- exact_denested:judge (exact): AI navier_stokes, euler, strongpnt_gauss, sphere_packing_gauss, rh_curves_gauss, erdos1196_mathinc, hypergraphs_mathinc against human carleson, pnt, sphere_packing; plain AI - human ratio difference +0.013 [-0.058, +0.073]; length-adjusted AI - human ratio difference +0.021 [-0.020, +0.059]; project-permutation p = 0.208

## Nesting

- Navier–Stokes: nested parents 13.3% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- Euler: nested parents 16.4% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- Carleson: nested parents 12.1% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- PNT+: nested parents 21.7% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- Sphere packing: nested parents 12.5% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- strongpnt_gauss: nested parents 23.9% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- Sphere packing (Math Inc): nested parents 30.5% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- rh_curves_gauss: nested parents 31.1% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- fri_gauss: nested parents 32.8% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- kakeya_gauss: nested parents 27.1% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- erdos1196_mathinc: nested parents 26.7% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- hypergraphs_mathinc: nested parents 20.5% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)

Bounds: AI side = one repository, one authoring system, one field (PDE); the human cases are other fields, so topic and authorship stay confounded. One judge model; the Claude case judges are a different labeller and are not mixed in.

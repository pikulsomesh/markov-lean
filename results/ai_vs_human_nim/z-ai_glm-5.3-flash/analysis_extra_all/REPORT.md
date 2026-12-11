# AI-written against human-written exact cases, judge labels (nim/z-ai/glm-5.3-flash)

`python -m markov_lean.ai_cases run --judge ...` (scripts/nim_cases.sh). Every case below is an exact extraction (same extractor on both sides); judge labels come from one pinned model on a stratified sample whose nested-parent steps were skipped before judging, so the judge rows are de-nested by construction (raw and no-nesting judge rows differ only in which premise-free steps sit between labelled ones). Premise rows are given for reference.

| case | authorship | steps | labels | proofs | labelled steps | switch rate | shuffle | ratio [95% CI] | shuffle p | rho_wp all3 [95% CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| Navier–Stokes | ai | exact | premise | 8,417 | 37,762 | 0.378 | 0.424 | 0.891 [0.885, 0.898] | 0.002 | 0.793 [0.770, 0.819] |
| Navier–Stokes | ai | exact | judge | 1,823 | 10,474 | 0.041 | 0.051 | 0.802 [0.752, 0.852] | 0.002 | 0.965 [0.850, 1.108] |
| Navier–Stokes | ai | exact, no nesting | premise | 6,768 | 25,759 | 0.470 | 0.493 | 0.954 [0.948, 0.959] | 0.002 | 0.921 [0.881, 0.963] |
| Navier–Stokes | ai | exact, no nesting | judge | 1,823 | 10,474 | 0.041 | 0.051 | 0.802 [0.748, 0.849] | 0.002 | 0.940 [0.828, 1.073] |
| Euler | ai | exact | premise | 4,105 | 18,615 | 0.456 | 0.500 | 0.912 [0.904, 0.920] | 0.002 | 0.825 [0.790, 0.865] |
| Euler | ai | exact | judge | 659 | 3,976 | 0.041 | 0.052 | 0.790 [0.714, 0.867] | 0.002 | 1.136 [0.797, 1.631] |
| Euler | ai | exact, no nesting | premise | 3,424 | 12,499 | 0.539 | 0.564 | 0.956 [0.949, 0.964] | 0.002 | 0.938 [0.883, 0.992] |
| Euler | ai | exact, no nesting | judge | 659 | 3,976 | 0.041 | 0.052 | 0.790 [0.707, 0.870] | 0.002 | 1.103 [0.796, 1.523] |
| Carleson | human | exact | premise | 1,228 | 10,443 | 0.465 | 0.522 | 0.891 [0.876, 0.905] | 0.002 | 0.884 [0.851, 0.920] |
| Carleson | human | exact | judge | 140 | 953 | 0.021 | 0.027 | 0.765 [–, –] | 0.042 | 1.143 [0.917, 2.557] |
| Carleson | human | exact, no nesting | premise | 1,114 | 7,719 | 0.522 | 0.556 | 0.939 [0.924, 0.953] | 0.002 | 0.984 [0.948, 1.018] |
| Carleson | human | exact, no nesting | judge | 140 | 953 | 0.021 | 0.027 | 0.765 [0.452, 1.073] | 0.042 | 1.270 [1.000, 3.492] |
| PNT+ | human | exact | premise | 1,112 | 11,552 | 0.479 | 0.547 | 0.874 [0.860, 0.890] | 0.002 | 0.841 [0.814, 0.872] |
| PNT+ | human | exact | judge | 6 | 29 | 0.067 | 0.091 | 0.731 [–, –] | 0.729 | 1.000 [1.000, 1.000] |
| PNT+ | human | exact, no nesting | premise | 1,009 | 7,286 | 0.561 | 0.597 | 0.940 [0.927, 0.953] | 0.002 | 0.951 [0.915, 0.987] |
| PNT+ | human | exact, no nesting | judge | 6 | 29 | 0.067 | 0.091 | 0.731 [–, –] | 0.729 | 1.000 [1.000, 1.000] |
| Sphere packing | human | exact | premise | 361 | 2,145 | 0.539 | 0.579 | 0.931 [0.904, 0.957] | 0.002 | 0.902 [0.823, 1.005] |
| Sphere packing | human | exact | judge | 1 | 4 | 0.000 | 0.000 | – [–, –] | 1.000 | – [–, –] |
| Sphere packing | human | exact, no nesting | premise | 322 | 1,574 | 0.588 | 0.614 | 0.957 [0.933, 0.980] | 0.002 | 0.990 [0.900, 1.079] |
| Sphere packing | human | exact, no nesting | judge | 1 | 4 | 0.000 | 0.000 | – [–, –] | 1.000 | – [–, –] |
| strongpnt_gauss | ai | exact | premise | 524 | 4,497 | 0.370 | 0.436 | 0.849 [0.820, 0.877] | 0.002 | 0.845 [0.793, 0.901] |
| strongpnt_gauss | ai | exact, no nesting | premise | 432 | 2,400 | 0.492 | 0.538 | 0.915 [0.889, 0.940] | 0.002 | 0.916 [0.818, 1.031] |
| Sphere packing (Math Inc) | ai | exact | premise | 700 | 9,660 | 0.421 | 0.510 | 0.825 [0.802, 0.846] | 0.002 | 0.843 [0.809, 0.882] |
| Sphere packing (Math Inc) | ai | exact | judge | 4 | 25 | 0.000 | 0.000 | – [–, –] | 1.000 | – [–, –] |
| Sphere packing (Math Inc) | ai | exact, no nesting | premise | 564 | 4,564 | 0.529 | 0.583 | 0.907 [0.887, 0.926] | 0.002 | 0.945 [0.877, 1.011] |
| Sphere packing (Math Inc) | ai | exact, no nesting | judge | 4 | 25 | 0.000 | 0.000 | – [–, –] | 1.000 | – [–, –] |
| rh_curves_gauss | ai | exact | premise | 41 | 764 | 0.237 | 0.363 | 0.652 [0.543, 0.777] | 0.002 | 0.781 [0.639, 1.040] |
| rh_curves_gauss | ai | exact | judge | 1 | 8 | 0.000 | 0.000 | – [–, –] | 1.000 | – [–, –] |
| rh_curves_gauss | ai | exact, no nesting | premise | 38 | 360 | 0.340 | 0.437 | 0.779 [0.668, 0.896] | 0.002 | 0.814 [0.648, 1.035] |
| rh_curves_gauss | ai | exact, no nesting | judge | 1 | 8 | 0.000 | 0.000 | – [–, –] | 1.000 | – [–, –] |
| fri_gauss | ai | exact | premise | 39 | 504 | 0.437 | 0.520 | 0.841 [0.742, 0.930] | 0.002 | 0.787 [0.692, 0.970] |
| fri_gauss | ai | exact, no nesting | premise | 29 | 215 | 0.590 | 0.644 | 0.916 [0.824, 0.994] | 0.022 | 0.858 [0.543, 1.029] |
| kakeya_gauss | ai | exact | premise | 9 | 105 | 0.378 | 0.458 | 0.826 [0.693, 1.014] | 0.026 | 0.835 [0.651, 1.247] |
| kakeya_gauss | ai | exact, no nesting | premise | 9 | 67 | 0.438 | 0.470 | 0.930 [0.750, 1.127] | 0.488 | 1.059 [0.000, 1.636] |
| erdos1196_mathinc | ai | exact | premise | 82 | 773 | 0.336 | 0.425 | 0.789 [0.718, 0.860] | 0.002 | 0.771 [0.633, 0.945] |
| erdos1196_mathinc | ai | exact | judge | 1 | 6 | 0.000 | 0.000 | – [–, –] | 1.000 | – [–, –] |
| erdos1196_mathinc | ai | exact, no nesting | premise | 67 | 363 | 0.410 | 0.446 | 0.920 [0.847, 0.993] | 0.018 | 1.034 [0.780, 1.395] |
| erdos1196_mathinc | ai | exact, no nesting | judge | 1 | 6 | 0.000 | 0.000 | – [–, –] | 1.000 | – [–, –] |
| hypergraphs_mathinc | ai | exact | premise | 91 | 943 | 0.067 | 0.082 | 0.811 [0.679, 0.926] | 0.002 | 0.785 [0.502, 1.240] |
| hypergraphs_mathinc | ai | exact | judge | 1 | 6 | 0.000 | 0.000 | – [–, –] | 1.000 | – [–, –] |
| hypergraphs_mathinc | ai | exact, no nesting | premise | 64 | 498 | 0.102 | 0.105 | 0.980 [0.862, 1.070] | 0.739 | 1.026 [0.595, 2.000] |
| hypergraphs_mathinc | ai | exact, no nesting | judge | 1 | 6 | 0.000 | 0.000 | – [–, –] | 1.000 | – [–, –] |

## AI - human on judge labels

- exact:judge (exact): AI navier_stokes, euler against human carleson; plain AI - human ratio difference +0.031 [-0.286, +0.341]; length-adjusted AI - human ratio difference +0.030 [-0.280, +0.341]; project-permutation p = 0.333
- exact_denested:judge (exact): AI navier_stokes, euler against human carleson; plain AI - human ratio difference +0.031 [-0.286, +0.341]; length-adjusted AI - human ratio difference +0.030 [-0.280, +0.341]; project-permutation p = 0.333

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

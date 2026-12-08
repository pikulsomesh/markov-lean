# AI-written against human-written exact cases, judge labels (nim/nvidia/nemotron-3.5-super-vl-120b-a12b)

`python -m markov_lean.ai_cases run --judge ...` (scripts/nim_cases.sh). Every case below is an exact extraction (same extractor on both sides); judge labels come from one pinned model on a stratified sample whose nested-parent steps were skipped before judging, so the judge rows are de-nested by construction (raw and no-nesting judge rows differ only in which premise-free steps sit between labelled ones). Premise rows are given for reference.

| case | authorship | steps | labels | proofs | labelled steps | switch rate | shuffle | ratio [95% CI] | shuffle p | rho_wp all3 [95% CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| Navier–Stokes | ai | exact | premise | 8,417 | 37,762 | 0.378 | 0.424 | 0.891 [0.885, 0.898] | 0.002 | 0.792 [0.768, 0.817] |
| Navier–Stokes | ai | exact | judge | 2,099 | 14,031 | 0.216 | 0.260 | 0.828 [0.809, 0.847] | 0.002 | 0.858 [0.818, 0.900] |
| Navier–Stokes | ai | exact, no nesting | premise | 6,768 | 25,759 | 0.470 | 0.493 | 0.954 [0.948, 0.959] | 0.002 | 0.924 [0.884, 0.966] |
| Navier–Stokes | ai | exact, no nesting | judge | 2,099 | 14,031 | 0.216 | 0.260 | 0.828 [0.810, 0.847] | 0.002 | 0.859 [0.819, 0.903] |
| Euler | ai | exact | premise | 4,105 | 18,615 | 0.456 | 0.500 | 0.912 [0.904, 0.920] | 0.002 | 0.826 [0.790, 0.865] |
| Euler | ai | exact | judge | 868 | 5,942 | 0.185 | 0.217 | 0.852 [0.820, 0.884] | 0.002 | 0.891 [0.824, 0.963] |
| Euler | ai | exact, no nesting | premise | 3,424 | 12,499 | 0.539 | 0.564 | 0.956 [0.949, 0.964] | 0.002 | 0.934 [0.878, 0.988] |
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

## AI - human on judge labels

- exact:judge (exact): AI navier_stokes, euler against human carleson, pnt, sphere_packing; plain AI - human ratio difference +0.071 [+0.025, +0.111]; length-adjusted AI - human ratio difference +0.028 [-0.005, +0.064]; project-permutation p = 0.2
- exact_denested:judge (exact): AI navier_stokes, euler against human carleson, pnt, sphere_packing; plain AI - human ratio difference +0.071 [+0.025, +0.111]; length-adjusted AI - human ratio difference +0.028 [-0.005, +0.064]; project-permutation p = 0.2

## Nesting

- Navier–Stokes: nested parents 13.3% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- Euler: nested parents 16.4% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- Carleson: nested parents 12.1% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- PNT+: nested parents 21.7% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- Sphere packing: nested parents 12.5% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)

Bounds: AI side = one repository, one authoring system, one field (PDE); the human cases are other fields, so topic and authorship stay confounded. One judge model; the Claude case judges are a different labeller and are not mixed in.

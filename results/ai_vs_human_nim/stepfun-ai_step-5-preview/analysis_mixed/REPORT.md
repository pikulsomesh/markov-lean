# AI-written against human-written exact cases, judge labels (nim/stepfun-ai/step-5-preview)

`python -m markov_lean.ai_cases run --judge ...` (scripts/nim_cases.sh). Every case below is an exact extraction (same extractor on both sides); judge labels come from one pinned model on a stratified sample whose nested-parent steps were skipped before judging, so the judge rows are de-nested by construction (raw and no-nesting judge rows differ only in which premise-free steps sit between labelled ones). Premise rows are given for reference.

| case | authorship | steps | labels | proofs | labelled steps | switch rate | shuffle | ratio [95% CI] | shuffle p | rho_wp all3 [95% CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| Navier–Stokes | ai | exact | premise | 8,417 | 37,762 | 0.378 | 0.424 | 0.891 [0.885, 0.898] | 0.002 | 0.792 [0.768, 0.817] |
| Navier–Stokes | ai | exact | judge | 1,978 | 12,134 | 0.126 | 0.168 | 0.751 [0.727, 0.774] | 0.002 | 0.864 [0.803, 0.930] |
| Navier–Stokes | ai | exact, no nesting | premise | 6,768 | 25,759 | 0.470 | 0.493 | 0.954 [0.948, 0.959] | 0.002 | 0.924 [0.884, 0.966] |
| Navier–Stokes | ai | exact, no nesting | judge | 1,978 | 12,134 | 0.126 | 0.168 | 0.751 [0.726, 0.776] | 0.002 | 0.863 [0.797, 0.928] |
| Euler | ai | exact | premise | 4,105 | 18,615 | 0.456 | 0.500 | 0.912 [0.904, 0.920] | 0.002 | 0.826 [0.790, 0.865] |
| Euler | ai | exact | judge | 804 | 5,064 | 0.122 | 0.159 | 0.769 [0.726, 0.809] | 0.002 | 0.773 [0.660, 0.901] |
| Euler | ai | exact, no nesting | premise | 3,424 | 12,499 | 0.539 | 0.564 | 0.956 [0.949, 0.964] | 0.002 | 0.934 [0.878, 0.988] |
| Euler | ai | exact, no nesting | judge | 804 | 5,064 | 0.122 | 0.159 | 0.769 [0.725, 0.811] | 0.002 | 0.782 [0.674, 0.895] |
| Carleson | human | exact | premise | 1,228 | 10,443 | 0.465 | 0.522 | 0.891 [0.876, 0.905] | 0.002 | 0.884 [0.851, 0.920] |
| Carleson | human | exact | judge | 666 | 6,328 | 0.095 | 0.142 | 0.666 [0.624, 0.708] | 0.002 | 0.882 [0.799, 0.965] |
| Carleson | human | exact, no nesting | premise | 1,114 | 7,719 | 0.522 | 0.556 | 0.939 [0.924, 0.953] | 0.002 | 0.984 [0.948, 1.018] |
| Carleson | human | exact, no nesting | judge | 666 | 6,328 | 0.095 | 0.142 | 0.666 [0.626, 0.710] | 0.002 | 0.887 [0.808, 0.969] |
| PNT+ | human | exact | premise | 1,112 | 11,552 | 0.479 | 0.547 | 0.874 [0.860, 0.890] | 0.002 | 0.841 [0.814, 0.872] |
| PNT+ | human | exact | judge | 527 | 4,864 | 0.115 | 0.162 | 0.707 [0.655, 0.754] | 0.002 | 0.884 [0.780, 0.990] |
| PNT+ | human | exact, no nesting | premise | 1,009 | 7,286 | 0.561 | 0.597 | 0.940 [0.927, 0.953] | 0.002 | 0.951 [0.915, 0.987] |
| PNT+ | human | exact, no nesting | judge | 527 | 4,864 | 0.115 | 0.162 | 0.707 [0.657, 0.756] | 0.002 | 0.883 [0.784, 0.983] |
| Sphere packing | human | exact | premise | 361 | 2,145 | 0.539 | 0.579 | 0.931 [0.904, 0.957] | 0.002 | 0.902 [0.823, 1.005] |
| Sphere packing | human | exact | judge | 209 | 1,426 | 0.135 | 0.183 | 0.739 [0.668, 0.803] | 0.002 | 0.872 [0.714, 1.054] |
| Sphere packing | human | exact, no nesting | premise | 322 | 1,574 | 0.588 | 0.614 | 0.957 [0.933, 0.980] | 0.002 | 0.990 [0.900, 1.079] |
| Sphere packing | human | exact, no nesting | judge | 209 | 1,426 | 0.135 | 0.183 | 0.739 [0.674, 0.802] | 0.002 | 0.885 [0.718, 1.086] |
| Riemann hyp. | mixed | exact | premise | 10,168 | 73,864 | 0.456 | 0.527 | 0.865 [0.860, 0.870] | 0.002 | 0.820 [0.807, 0.832] |
| Riemann hyp. | mixed | exact | judge | 1,636 | 10,418 | 0.128 | 0.152 | 0.846 [0.815, 0.876] | 0.002 | 0.905 [0.823, 0.983] |
| Riemann hyp. | mixed | exact, no nesting | premise | 8,960 | 48,342 | 0.556 | 0.588 | 0.947 [0.942, 0.951] | 0.002 | 0.923 [0.903, 0.941] |
| Riemann hyp. | mixed | exact, no nesting | judge | 1,636 | 10,418 | 0.128 | 0.152 | 0.846 [0.817, 0.874] | 0.002 | 0.892 [0.811, 0.974] |

## AI - human on judge labels

- exact:judge (exact): AI navier_stokes, euler against human carleson, pnt, sphere_packing; plain AI - human ratio difference +0.052 [-0.001, +0.108]; length-adjusted AI - human ratio difference +0.016 [-0.032, +0.068]; project-permutation p = 0.7
- exact_denested:judge (exact): AI navier_stokes, euler against human carleson, pnt, sphere_packing; plain AI - human ratio difference +0.052 [-0.001, +0.108]; length-adjusted AI - human ratio difference +0.016 [-0.032, +0.068]; project-permutation p = 0.7

## Mixed authorship (RH) against human and AI on judge labels

The mixed group is one project, so its bootstrap is over proofs only.
- exact:judge:mixed_vs_human: mixed rh against human carleson, pnt, sphere_packing; plain mixed - human ratio difference +0.139 [+0.086, +0.194] (mixed 0.846, human 0.707); length-adjusted mixed - human ratio difference +0.105 [+0.057, +0.155] (mixed 0.819, human 0.713)
- exact:judge:mixed_vs_ai: mixed rh against ai navier_stokes, euler; plain mixed - ai ratio difference +0.087 [+0.047, +0.126] (mixed 0.846, ai 0.760); length-adjusted mixed - ai ratio difference +0.093 [+0.053, +0.130] (mixed 0.850, ai 0.757)
- exact_denested:judge:mixed_vs_human: mixed rh against human carleson, pnt, sphere_packing; plain mixed - human ratio difference +0.139 [+0.086, +0.194] (mixed 0.846, human 0.707); length-adjusted mixed - human ratio difference +0.105 [+0.057, +0.155] (mixed 0.819, human 0.713)
- exact_denested:judge:mixed_vs_ai: mixed rh against ai navier_stokes, euler; plain mixed - ai ratio difference +0.087 [+0.047, +0.126] (mixed 0.846, ai 0.760); length-adjusted mixed - ai ratio difference +0.093 [+0.053, +0.130] (mixed 0.850, ai 0.757)

## Nesting

- Navier–Stokes: nested parents 13.3% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- Euler: nested parents 16.4% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- Carleson: nested parents 12.1% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- PNT+: nested parents 21.7% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- Sphere packing: nested parents 12.5% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)
- Riemann hyp.: nested parents 21.2% of steps; judge-labelled parents 0 (0 when the judge sample skipped them)

Bounds: AI side = one repository, one authoring system, one field (PDE); the human cases are other fields, so topic and authorship stay confounded. One judge model; the Claude case judges are a different labeller and are not mixed in.

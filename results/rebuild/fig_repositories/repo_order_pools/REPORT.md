# Research repositories against Mathlib in rho_wp, Mathlib in both step orders

repository tables read with git show from origin/mac-results (not checked out, not changed). Mathlib: `data/repro/pilot_steps.parquet` and `pilot_judge_labels.parquet`, 7578 proofs with 8 or more kept tactics and two or more consensus-labelled steps in trace order (the fixed Mathlib set); author order equals the trace in 54.2% of proofs. Nested parents dropped: 1.5% of Mathlib steps in trace order, 5.1% in author order. In author order with all steps kept, consecutive consensus-labelled steps whose first step is a nested parent switch area at rate 0.054 (3347 pairs), other consecutive pairs at 0.110. 2000 proof resamples, seed 0. Of the six repositories, missing: none (the Riemann hypothesis repository has StepFun labels only and is not part of this comparison).

## Labelling `msc2`

| table | proofs | adjacent matched | rho_wp | / Mathlib trace | / Mathlib author (extractor rule) |
|---|---|---|---|---|---|
| Mathlib, trace order (LeanDojo) | 7578 | 35635 | 0.897 [0.874, 0.921] | 1 | 1.041 [1.019, 1.065] |
| Mathlib, author order, same steps | 7578 | 38356 | 0.813 [0.791, 0.836] | 0.906 [0.885, 0.926] | 0.943 [0.928, 0.959] |
| Mathlib, author order, extractor rule | 7578 | 34737 | 0.862 [0.839, 0.885] | 0.961 [0.939, 0.981] | 1 |
| Mathlib, trace order, extractor rule's steps | 7578 | 33849 | 0.883 [0.860, 0.907] | 0.985 [0.969, 0.999] | 1.025 [1.003, 1.047] |
| PNT+ | 668 | 4791 | 0.908 [0.863, 0.955] | 1.012 [0.956, 1.069] | 1.053 [0.996, 1.116] |
| Carleson | 855 | 6071 | 0.834 [0.797, 0.873] | 0.930 [0.883, 0.980] | 0.968 [0.922, 1.020] |
| Sphere packing | 221 | 1061 | 0.935 [0.851, 1.023] | 1.042 [0.945, 1.143] | 1.085 [0.986, 1.186] |
| PFR | 352 | 2260 | 0.872 [0.830, 0.916] | 0.972 [0.921, 1.029] | 1.012 [0.958, 1.071] |
| Navier-Stokes | 529 | 1895 | 0.847 [0.772, 0.927] | 0.944 [0.857, 1.037] | 0.982 [0.891, 1.080] |
| Euler | 205 | 727 | 0.849 [0.740, 0.978] | 0.946 [0.824, 1.089] | 0.985 [0.858, 1.131] |
| Six repositories pooled | 2830 | 16805 | 0.869 [0.848, 0.891] | 0.969 [0.935, 1.007] | 1.009 [0.972, 1.047] |
| Human-written repositories pooled | 2096 | 14183 | 0.872 [0.850, 0.896] | 0.972 [0.937, 1.010] | 1.012 [0.975, 1.050] |
| AI-written repositories pooled | 734 | 2622 | 0.847 [0.788, 0.915] | 0.945 [0.872, 1.026] | 0.983 [0.909, 1.067] |

## Labelling `idioms_before`

| table | proofs | adjacent matched | rho_wp | / Mathlib trace | / Mathlib author (extractor rule) |
|---|---|---|---|---|---|
| Mathlib, trace order (LeanDojo) | 7578 | 37709 | 0.882 [0.856, 0.909] | 1 | 1.040 [1.015, 1.068] |
| Mathlib, author order, same steps | 7578 | 40667 | 0.804 [0.779, 0.829] | 0.911 [0.888, 0.934] | 0.948 [0.931, 0.964] |
| Mathlib, author order, extractor rule | 7578 | 36723 | 0.848 [0.821, 0.877] | 0.961 [0.937, 0.986] | 1 |
| Mathlib, trace order, extractor rule's steps | 7578 | 35756 | 0.877 [0.851, 0.903] | 0.994 [0.978, 1.011] | 1.034 [1.010, 1.059] |
| PNT+ | 668 | 5046 | 0.901 [0.849, 0.957] | 1.021 [0.957, 1.094] | 1.063 [0.994, 1.139] |
| Carleson | 855 | 7062 | 0.854 [0.804, 0.906] | 0.968 [0.905, 1.036] | 1.007 [0.942, 1.076] |
| Sphere packing | 221 | 1106 | 0.937 [0.848, 1.030] | 1.062 [0.959, 1.176] | 1.105 [0.997, 1.223] |
| PFR | 352 | 2281 | 0.881 [0.837, 0.926] | 0.999 [0.940, 1.059] | 1.039 [0.979, 1.102] |
| Navier-Stokes | 529 | 2028 | 0.812 [0.721, 0.913] | 0.920 [0.817, 1.038] | 0.957 [0.849, 1.082] |
| Euler | 205 | 760 | 0.896 [0.782, 1.034] | 1.016 [0.884, 1.177] | 1.057 [0.919, 1.226] |
| Six repositories pooled | 2830 | 18283 | 0.879 [0.854, 0.904] | 0.997 [0.956, 1.040] | 1.037 [0.995, 1.082] |
| Human-written repositories pooled | 2096 | 15495 | 0.884 [0.857, 0.913] | 1.002 [0.959, 1.047] | 1.043 [0.997, 1.090] |
| AI-written repositories pooled | 734 | 2788 | 0.843 [0.771, 0.922] | 0.956 [0.871, 1.052] | 0.995 [0.906, 1.094] |

## Labelling `idioms_after`

| table | proofs | adjacent matched | rho_wp | / Mathlib trace | / Mathlib author (extractor rule) |
|---|---|---|---|---|---|
| Mathlib, trace order (LeanDojo) | 7578 | 35635 | 0.886 [0.859, 0.914] | 1 | 1.034 [1.008, 1.062] |
| Mathlib, author order, same steps | 7578 | 38356 | 0.808 [0.782, 0.834] | 0.912 [0.888, 0.936] | 0.943 [0.926, 0.960] |
| Mathlib, author order, extractor rule | 7578 | 34737 | 0.857 [0.829, 0.885] | 0.967 [0.942, 0.992] | 1 |
| Mathlib, trace order, extractor rule's steps | 7578 | 33849 | 0.877 [0.850, 0.902] | 0.990 [0.972, 1.008] | 1.024 [0.999, 1.048] |
| PNT+ | 668 | 4791 | 0.914 [0.859, 0.970] | 1.031 [0.965, 1.101] | 1.066 [0.996, 1.140] |
| Carleson | 855 | 6071 | 0.839 [0.786, 0.893] | 0.947 [0.884, 1.017] | 0.979 [0.914, 1.049] |
| Sphere packing | 221 | 1061 | 0.924 [0.836, 1.018] | 1.042 [0.943, 1.153] | 1.078 [0.975, 1.190] |
| PFR | 352 | 2260 | 0.875 [0.832, 0.921] | 0.988 [0.931, 1.048] | 1.022 [0.964, 1.084] |
| Navier-Stokes | 529 | 1895 | 0.826 [0.734, 0.922] | 0.932 [0.823, 1.050] | 0.964 [0.852, 1.086] |
| Euler | 205 | 727 | 0.888 [0.767, 1.027] | 1.002 [0.864, 1.164] | 1.036 [0.893, 1.205] |
| Six repositories pooled | 2830 | 16805 | 0.878 [0.851, 0.903] | 0.991 [0.949, 1.033] | 1.024 [0.981, 1.068] |
| Human-written repositories pooled | 2096 | 14183 | 0.881 [0.854, 0.908] | 0.995 [0.952, 1.040] | 1.028 [0.983, 1.075] |
| AI-written repositories pooled | 734 | 2622 | 0.850 [0.777, 0.929] | 0.960 [0.874, 1.058] | 0.992 [0.902, 1.094] |


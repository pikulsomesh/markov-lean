# Judge-free step areas from the constants in each goal

Each step is labelled by the Mathlib home of the constants its goal mentions (definitions, structures, classes, fields, constructors and common notation), mapped to top-level MSC 2020 codes by `configs/premise_msc.yaml` plus the goal-specific overrides in `markov_lean.goal_constants`. No language model is involved. Logic, set, basic order and coercion constants (the table's glue and null folders, and Lean core) give no area.

## Coverage (LeanDojo pilot proofs)

- 128559 steps; 99.3% mention a constant we read, **93.2% get an area**.
- Mean distinct area-bearing constants per labelled step: 6.57; median top-area share 0.67; ties broken by rarity on 14.0% of steps.
- Resolution tiers (constant mentions): exact 820022, notation 456382, open 228175, field:ambiguous 194317, suffix 171470, field:suffix 160609, none 141589, ambiguous 140652, field:exact 14366, field:none 8835
- Area mix: 28 14.5%, 54 13.2%, 18 8.1%, 15 7.5%, 46 6.3%, 13 6.1%, 05 5.9%, 11 5.7%, 12 5.3%, 26 4.6%, 20 4.2%, 03 4.1%, 68 2.5%, 06 2.3%, 16 1.8%

## Agreement with the judges (pilot, steps both label)

| pair | steps | agreement [95% CI] | Cohen's kappa |
|---|---|---|---|
| constants vs consensus | 85591 | 0.644 [0.634, 0.654] | 0.617 |
| constants vs haiku | 116702 | 0.532 [0.523, 0.541] | 0.500 |
| constants vs sonnet | 116703 | 0.583 [0.574, 0.592] | 0.554 |
| haiku vs sonnet | 125469 | 0.727 [0.720, 0.734] | 0.709 |

By how clear the constant vote is (share of the step's constants in the winning area):

| top share | steps | agreement with consensus |
|---|---|---|
| [0.00, 0.50] | 17784 | 0.419 |
| [0.50, 0.75] | 29683 | 0.578 |
| [0.75, 1.00] | 38124 | 0.800 |

## Agreement with the expert labels

| stratum | n | constants (full state) | constants (target only) | consensus judge | Haiku | Sonnet |
|---|---|---|---|---|---|---|
| all | 301 | 0.653 [0.584, 0.723] (n=285) | 0.630 [0.553, 0.715] (n=181) | 0.771 [0.716, 0.825] (n=301) | 0.771 [0.716, 0.825] (n=301) | 0.771 [0.716, 0.825] (n=301) |
| sure | 254 | 0.732 [0.656, 0.804] (n=239) | 0.673 [0.578, 0.761] (n=162) | 0.815 [0.756, 0.869] (n=254) | 0.815 [0.756, 0.869] (n=254) | 0.815 [0.756, 0.869] (n=254) |
| unsure | 47 | 0.239 [0.109, 0.375] (n=46) | 0.263 [0.100, 0.471] (n=19) | 0.532 [0.388, 0.659] (n=47) | 0.532 [0.388, 0.659] (n=47) | 0.532 [0.388, 0.659] (n=47) |

## Within-proof matched ratio (pilot)

Adjacent-step switch rate over far-step switch rate at matched goal content inside one proof (`confound.matched_ratio`; the paper reports the version matched on all three similarity measures); below 1 means neighbouring steps share an area more often than content alone predicts.

| labels | proofs | ratio, all three similarity measures [95% CI] | ratio, cosine cells only | adjacent / far switch rate |
|---|---|---|---|---|
| consensus | 7781 | 0.897 [0.873, 0.922] | 0.826 [0.804, 0.848] | 0.129 / 0.144 |
| haiku | 8423 | 0.846 [0.832, 0.860] | 0.805 [0.792, 0.819] | 0.228 / 0.269 |
| sonnet | 8423 | 0.865 [0.850, 0.881] | 0.828 [0.813, 0.843] | 0.209 / 0.242 |
| constants | 7886 | 0.965 [0.936, 0.996] | 0.956 [0.927, 0.985] | 0.056 / 0.058 |
| constants on judge-labelled steps | 7312 | 0.975 [0.940, 1.011] | 0.935 [0.902, 0.970] | 0.057 / 0.059 |

Judge ratio over constant-label ratio on the same bootstrap resamples (the constant labels read one goal at a time, so their matched ratio is what goal content alone produces):

| ratio | all three measures | cosine cells only |
|---|---|---|
| consensus / constants | 0.929 [0.892, 0.967] | 0.864 [0.830, 0.898] |
| haiku / constants | 0.877 [0.848, 0.906] | 0.843 [0.815, 0.872] |
| sonnet / constants | 0.897 [0.865, 0.928] | 0.866 [0.835, 0.897] |
| consensus / constants on judge-labelled steps | 0.919 [0.881, 0.962] | 0.883 [0.845, 0.923] |

Switch rate over the within-proof shuffle: consensus 0.710 [0.699, 0.721] (7781 proofs); constants 0.522 [0.509, 0.534] (7886 proofs)

## Sensitivity to the mapping (pilot)

| variant | labelled | agreement with consensus | matched ratio, all three measures [95% CI] |
|---|---|---|---|
| main | 93.2% | 0.644 | 0.965 [0.936, 0.996] |
| no_inst | 91.9% | 0.639 | 0.968 [0.939, 0.996] |
| target | 62.5% | 0.624 | 0.968 [0.952, 0.985] |
| glue | 96.8% | 0.618 | 0.973 [0.947, 1.000] |
| first | 93.2% | 0.636 | 0.933 [0.897, 0.968] |
| idf | 93.2% | 0.645 | 0.964 [0.940, 0.992] |
| strict | 90.9% | 0.631 | 0.940 [0.910, 0.974] |
| no_overrides | 93.2% | 0.643 | 0.951 [0.926, 0.982] |
| drop:Algebra | 88.5% | 0.654 | 0.949 [0.914, 0.984] |
| drop:Analysis | 92.7% | 0.629 | 0.967 [0.942, 0.998] |
| drop:Topology | 91.1% | 0.626 | 0.969 [0.940, 1.002] |
| drop:MeasureTheory | 92.4% | 0.564 | 0.957 [0.931, 0.987] |
| drop:Order | 91.6% | 0.647 | 0.956 [0.929, 0.990] |
| drop:Data | 86.8% | 0.620 | 0.941 [0.912, 0.971] |
| drop:CategoryTheory | 92.2% | 0.619 | 0.965 [0.937, 0.995] |
| drop:RingTheory | 92.5% | 0.604 | 0.975 [0.942, 1.008] |
| drop:LinearAlgebra | 93.1% | 0.640 | 0.966 [0.939, 0.997] |
| drop:NumberTheory | 92.5% | 0.632 | 0.972 [0.945, 1.003] |
| drop:GroupTheory | 92.4% | 0.637 | 0.964 [0.936, 0.996] |
| drop:FieldTheory | 93.2% | 0.639 | 0.964 [0.936, 0.995] |
| drop:Probability | 93.2% | 0.641 | 0.964 [0.936, 0.996] |
| drop:Combinatorics | 92.3% | 0.637 | 0.964 [0.937, 0.997] |
| drop:SetTheory | 91.8% | 0.636 | 0.963 [0.935, 0.994] |
| drop:AlgebraicGeometry | 93.1% | 0.636 | 0.968 [0.940, 0.999] |
| drop:Geometry | 93.2% | 0.643 | 0.967 [0.938, 0.999] |

## Case studies (denested steps)

Shuffle ratio = switch rate / within-proof shuffle expectation (as in the case tables); rho = within-proof matched ratio.

| case | constants: all proofs, shuffle ratio | rho | judge (shuffle ratio, same proofs) | constants, same proofs | agreement |
|---|---|---|---|---|---|
| carleson | 0.652 [0.621, 0.684] (1826 proofs) | 0.980 [0.930, 1.034] | nemotron 0.743 [0.714, 0.771]; stepfun 0.666 [0.625, 0.709]; glm 0.765 [0.452, 1.066] | 0.658 [0.611, 0.703]; 0.711 [0.659, 0.761]; 0.818 [0.689, 0.937] | nemotron 0.368; stepfun 0.453; glm 0.366 |
| pnt | 0.653 [0.624, 0.683] (1387 proofs) | 1.032 [0.965, 1.103] | nemotron 0.759 [0.726, 0.792]; stepfun 0.707 [0.658, 0.759]; glm 0.750 [0.750, 0.750] | 0.662 [0.617, 0.706]; 0.715 [0.668, 0.763]; 0.356 [0.333, 0.375] | nemotron 0.281; stepfun 0.380; glm 0.276 |
| sphere_packing | 0.728 [0.678, 0.776] (539 proofs) | 0.981 [0.867, 1.100] | nemotron 0.804 [0.754, 0.858]; stepfun 0.740 [0.674, 0.803]; glm – | 0.684 [0.609, 0.756]; 0.741 [0.664, 0.820]; – | nemotron 0.232; stepfun 0.349; glm 1.000 |
| navier_stokes | 0.731 [0.722, 0.741] (17950 proofs) | 0.925 [0.897, 0.954] | nemotron 0.828 [0.810, 0.847]; stepfun 0.751 [0.726, 0.775]; glm 0.802 [0.751, 0.851] | 0.723 [0.694, 0.755]; 0.741 [0.711, 0.773]; 0.751 [0.718, 0.782] | nemotron 0.189; stepfun 0.355; glm 0.359 |
| euler | 0.760 [0.746, 0.774] (7911 proofs) | 0.947 [0.905, 0.988] | nemotron 0.851 [0.820, 0.884]; stepfun 0.769 [0.727, 0.811]; glm 0.790 [0.709, 0.864] | 0.780 [0.738, 0.822]; 0.796 [0.753, 0.837]; 0.807 [0.757, 0.854] | nemotron 0.203; stepfun 0.371; glm 0.288 |
| rh | 0.669 [0.660, 0.679] (12884 proofs) | 0.991 [0.963, 1.021] | stepfun 0.847 [0.819, 0.877] | 0.719 [0.690, 0.747] | stepfun 0.353 |

Constant-label shuffle ratio under each variant:

| case | no_inst | target | glue | first | idf | strict |
|---|---|---|---|---|---|---|
| carleson | 0.660 | 0.656 | 0.659 | 0.637 | 0.657 | 0.647 |
| pnt | 0.664 | 0.682 | 0.655 | 0.625 | 0.651 | 0.665 |
| sphere_packing | 0.712 | 0.720 | 0.723 | 0.680 | 0.722 | 0.662 |
| navier_stokes | 0.729 | 0.745 | 0.736 | 0.740 | 0.726 | 0.724 |
| euler | 0.749 | 0.757 | 0.757 | 0.750 | 0.759 | 0.758 |
| rh | 0.669 | 0.796 | 0.678 | 0.634 | 0.672 | 0.658 |

## AI-written minus human-written (constant labels)

Projects weighted equally, two-level bootstrap over projects and proofs (`ai_human.group_comparison`, the paper's test). AI: navier_stokes, euler; human: carleson, pnt, sphere_packing; mixed: rh.

| labels | AI ratio | human ratio | AI - human [95% CI] | length-adjusted AI - human [95% CI] | mixed - human |
|---|---|---|---|---|---|
| constants | 0.746 | 0.676 | +0.070 [+0.018, +0.111] | -0.004 [-0.038, +0.030] | -0.007 [-0.057, +0.030] |
| nemotron | 0.839 | 0.768 | +0.071 [+0.024, +0.112] | +0.028 [-0.007, +0.061] | – |
| constants on nemotron proofs | 0.754 | 0.670 | +0.083 [+0.023, +0.141] | +0.007 [-0.050, +0.069] | – |
| stepfun | 0.760 | 0.707 | +0.052 [-0.003, +0.108] | +0.016 [-0.033, +0.066] | +0.140 [+0.087, +0.195] |
| constants on stepfun proofs | 0.771 | 0.723 | +0.048 [-0.012, +0.104] | +0.002 [-0.054, +0.059] | -0.004 [-0.052, +0.040] |
| glm | 0.796 | 0.765 | +0.032 [-0.275, +0.343] | +0.031 [-0.281, +0.360] | – |
| constants on glm proofs | 0.781 | 0.818 | -0.038 [-0.164, +0.090] | -0.053 [-0.173, +0.068] | – |

_Run time 340 s; 2000 bootstrap resamples over proofs (500 for variants)._

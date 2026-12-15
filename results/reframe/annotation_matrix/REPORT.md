# Annotation matrix: label sets, judges, families, projects and the goal-only classifier

No API call; every number is recomputed from label tables in the repository (and, for the research
projects, from the `mac-results` branch read with `git show`).  95% intervals are percentile
bootstraps over proofs (1000 draws, seed 0; gold problems in part 3).

Command:

```
PYTHONPATH=src python -m markov_lean.annotation_matrix --out results/reframe/annotation_matrix --n-boot 1000 --seed 0
```

Contexts: **A** whole proof; **As** whole proof, steps shuffled; **B** one goal, statement shown; **C** one goal, names hidden; **D** goal with the previous and next goal, names hidden; **E** one goal with the names of the lemmas its tactic cites, names hidden.

## Main readings

- Judge choice on the pilot: rho_wp is 0.897 [0.874, 0.919] from the consensus, 0.846 [0.832, 0.860] from Haiku alone and 0.865 [0.849, 0.881] from Sonnet alone; the raw ratio is 0.710, 0.722 and 0.711.  Switch prevalence moves much more (0.359, 0.603, 0.543), because single-judge sequences are longer.
- Context, Step judge, one goal with names hidden (982 proofs): rho_wp 0.867 reading the whole proof against 1.017 reading one goal; whole-proof minus one-goal gap -0.150 [-0.218, -0.079].  Prevalence gap -0.214 [-0.245, -0.185]; step agreement 0.866 [0.852, 0.879], kappa 0.831 [0.815, 0.846].
- Context, Step judge, one goal with statement shown (269 proofs): rho_wp 0.847 reading the whole proof against 0.919 reading one goal; whole-proof minus one-goal gap -0.071 [-0.177, 0.036].  Prevalence gap -0.167 [-0.223, -0.115]; step agreement 0.899 [0.877, 0.918], kappa 0.842 [0.809, 0.871].
- Haiku, reading order and reruns (300-proof control): in order minus shuffled rho_wp -0.081 [-0.161, 0.003]; two in-order runs differ by 0.014 [-0.048, 0.079] and agree on 0.851 of steps (kappa 0.807).
- Sonnet, reading order and reruns (300-proof control): in order minus shuffled rho_wp 0.024 [-0.038, 0.085]; two in-order runs differ by -0.024 [-0.084, 0.031] and agree on 0.903 of steps (kappa 0.873).
- Expert calibration of the consensus rho_wp: 0.634 [0.011, 2.408]; not estimable, the expert sample holds too few far switches.
- Leave one family out (158 gold problems): plurality accuracy 0.896 [0.845, 0.940] with all seven judges and 0.883 to 0.902 with one family dropped; Fleiss' kappa of the errors 0.65, 0.62 to 0.70 with one family dropped.
- Leave one project out: pooled rho_wp over the 6 research projects 0.869 [0.846, 0.890], 0.855 to 0.889 with one project dropped; pooled prevalence 0.659, 0.639 to 0.700.
- Goal-only classifier against the consensus, file cross-fit (5 folds by Mathlib file): accuracy 0.743 [0.735, 0.751], macro-F1 0.445 [0.428, 0.487], ECE 0.072 [0.067, 0.078]; leave one top-level folder out: accuracy 0.578 [0.567, 0.589], macro-F1 0.271 [0.258, 0.297], ECE 0.097 [0.089, 0.105].

## 1. Label sets

Switch prevalence is the share of proofs with two or more labelled steps that change area at least
once.  Off-main share: labelled steps outside the proof's most frequent area (pooled over steps).
Raw ratio: the switch rate over the rate expected if each proof's own areas were shuffled (mean over
proofs, as in `projects_compare`; the pooled-over-moves version is in `label_sets.csv`).  rho_wp: the
within-proof matched ratio, all three similarity measures.  Each label set is measured on its own
steps, so label sets on different proof samples are not directly comparable here; part 1b compares
them on shared steps.

| label set | judge | context | proofs | steps | prevalence | off-main share | raw ratio | rho_wp |
|---|---|---|---:|---:|---|---|---|---|
| haiku/A | Haiku | A | 8,423 | 125,469 | 0.603 [0.592, 0.612] | 0.209 [0.204, 0.214] | 0.722 [0.714, 0.730] | 0.846 [0.832, 0.860] |
| sonnet/A | Sonnet | A | 8,423 | 125,470 | 0.543 [0.534, 0.554] | 0.184 [0.179, 0.189] | 0.711 [0.703, 0.720] | 0.865 [0.849, 0.881] |
| consensus/A | Claude consensus | A | 7,926 | 91,195 | 0.359 [0.349, 0.370] | 0.113 [0.109, 0.118] | 0.710 [0.699, 0.721] | 0.897 [0.874, 0.919] |
| haiku/A-rerun | Haiku | A | 300 | 5,166 | 0.733 [0.680, 0.783] | 0.277 [0.248, 0.309] | 0.735 [0.701, 0.769] | 0.836 [0.786, 0.887] |
| haiku/As | Haiku | As | 280 | 4,573 | 0.732 [0.679, 0.786] | 0.258 [0.226, 0.287] | 0.797 [0.763, 0.830] | 0.925 [0.857, 1.001] |
| sonnet/A-rerun | Sonnet | A | 300 | 5,166 | 0.683 [0.633, 0.740] | 0.256 [0.228, 0.284] | 0.693 [0.658, 0.729] | 0.935 [0.872, 1.001] |
| sonnet/As | Sonnet | As | 300 | 5,165 | 0.647 [0.597, 0.700] | 0.227 [0.199, 0.257] | 0.696 [0.658, 0.731] | 0.913 [0.847, 0.984] |
| qwen/A | Qwen 2.5 7B | A | 212 | 3,952 | 0.226 [0.175, 0.283] | 0.058 [0.039, 0.079] | 0.724 [0.639, 0.820] | 0.825 [0.700, 0.987] |
| qwen/As | Qwen 2.5 7B | As | 222 | 4,053 | 0.261 [0.207, 0.320] | 0.071 [0.051, 0.092] | 0.645 [0.576, 0.718] | 0.946 [0.797, 1.123] |
| step/A-og | Step | A | 269 | 4,240 | 0.346 [0.294, 0.401] | 0.084 [0.066, 0.103] | 0.596 [0.539, 0.656] | 0.845 [0.742, 0.954] |
| step/B | Step | B | 445 | 5,450 | 0.465 [0.420, 0.512] | 0.150 [0.129, 0.172] | 0.863 [0.833, 0.896] | 0.931 [0.860, 1.009] |
| step/A-nh | Step | A | 982 | 15,260 | 0.285 [0.257, 0.314] | 0.083 [0.072, 0.094] | 0.565 [0.532, 0.597] | 0.867 [0.811, 0.928] |
| step/C | Step | C | 1,000 | 15,967 | 0.508 [0.478, 0.540] | 0.135 [0.122, 0.148] | 0.784 [0.761, 0.808] | 0.986 [0.932, 1.039] |
| haiku/B | Haiku | B | 2,114 | 30,763 | 0.433 [0.413, 0.455] | 0.119 [0.111, 0.127] | 0.899 [0.883, 0.915] | 0.989 [0.950, 1.027] |
| haiku/B-r2 | Haiku repeat | B | 2,114 | 30,763 | 0.434 [0.413, 0.455] | 0.119 [0.110, 0.127] | 0.882 [0.865, 0.900] | 1.011 [0.970, 1.053] |
| sonnet/B | Sonnet | B | 445 | 5,456 | 0.443 [0.393, 0.488] | 0.160 [0.135, 0.185] | 0.860 [0.825, 0.897] | 0.973 [0.887, 1.067] |
| haiku/C | Haiku | C | 2,114 | 30,763 | 0.396 [0.377, 0.417] | 0.112 [0.103, 0.120] | 0.876 [0.858, 0.893] | 1.019 [0.978, 1.063] |
| haiku/C-r2 | Haiku repeat | C | 2,114 | 30,763 | 0.390 [0.371, 0.413] | 0.112 [0.103, 0.120] | 0.874 [0.857, 0.892] | 0.986 [0.947, 1.030] |
| sonnet/C | Sonnet | C | 445 | 5,456 | 0.402 [0.357, 0.447] | 0.133 [0.111, 0.156] | 0.885 [0.848, 0.918] | 1.054 [0.959, 1.159] |
| haiku/A-nobk | Haiku no bookkeeping | A | 2,000 | 30,535 | 0.590 [0.570, 0.611] | 0.216 [0.206, 0.227] | 0.738 [0.722, 0.755] | 0.860 [0.833, 0.887] |
| haiku/D | Haiku | D | 2,000 | 30,535 | 0.595 [0.572, 0.618] | 0.175 [0.165, 0.186] | 0.874 [0.860, 0.889] | 0.941 [0.913, 0.972] |
| haiku/E | Haiku | E | 2,000 | 30,535 | 0.423 [0.401, 0.445] | 0.117 [0.109, 0.127] | 0.875 [0.857, 0.894] | 1.000 [0.962, 1.040] |
| expert/B | Expert | B | 150 | 301 | n/a | n/a | n/a | n/a |
| expert/C | Expert | C | 48 | 95 | n/a | n/a | n/a | n/a |

Macro versions (switch rate and off-main share averaged over proofs instead of pooled) and the
cosine-cell rho_wp are in `label_sets.csv`.  The expert label sets cover sampled pairs of steps, not
whole proofs, so only their agreement with the judges is reported.

### Gold accuracy (statement level, 158 shared gold problems of `judge_families`)

Defined per judge, not per context: the gold problems are whole statements, so every context of
one judge carries the same number.  The consensus abstains where Haiku and Sonnet differ.

| judge | coverage | accuracy | balanced accuracy (macro) | macro-F1 |
|---|---|---|---|---|
| Haiku | 1.000 | 0.880 [0.835, 0.918] | 0.794 [0.747, 0.837] | 0.798 [0.747, 0.839] |
| Sonnet | 1.000 | 0.886 [0.835, 0.930] | 0.809 [0.758, 0.853] | 0.812 [0.764, 0.854] |
| consensus | 0.937 | 0.912 [0.867, 0.952] | 0.831 [0.784, 0.873] | 0.832 [0.783, 0.869] |
| Step | 1.000 | 0.892 [0.842, 0.930] | 0.807 [0.753, 0.851] | 0.811 [0.757, 0.850] |

### Calibrated ratio (Claude consensus only)

`calibration.expert_estimates` (difference estimator with the expert's step labels on the
sampled pairs) is defined only for the consensus, whose population the expert's sample was drawn
from.

- all three measures: judges 0.897 [0.874, 0.919], calibrated 0.634 [0.011, 2.408] (not estimable: too few far switches seen by the expert)
- cosine cells: judges 0.826 [0.804, 0.849], calibrated 0.330 [-0.037, 0.954]
- adjacent switch rate: judges 0.109, calibrated 0.046 [0.014, 0.089]

## 1b. Pairs of label sets on their shared steps

Cohen's kappa on the steps both label sets labelled (blank: fewer than 30 shared steps, or one set is built from the other).  Every pair, with
agreement, macro-F1, step and proof counts and intervals, is in `pairs.csv`.

| | haiku/A | sonnet/A | consensus/A | haiku/A-rerun | haiku/As | sonnet/A-rerun | sonnet/As | qwen/A | qwen/As | step/A-og | step/B | step/A-nh | step/C | haiku/B | haiku/B-r2 | sonnet/B | haiku/C | haiku/C-r2 | sonnet/C | haiku/A-nobk | haiku/D | haiku/E | expert/B | expert/C |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| haiku/A | 1 | 0.71 |  | 0.81 | 0.71 | 0.69 | 0.68 | 0.42 | 0.43 | 0.62 | 0.61 | 0.69 | 0.66 | 0.70 | 0.70 | 0.65 | 0.68 | 0.68 | 0.62 | 0.82 | 0.74 | 0.68 | 0.75 | 0.38 |
| sonnet/A | 0.71 | 1 |  | 0.68 | 0.67 | 0.87 | 0.84 | 0.41 | 0.45 | 0.68 | 0.68 | 0.75 | 0.72 | 0.72 | 0.72 | 0.74 | 0.71 | 0.71 | 0.71 | 0.74 | 0.74 | 0.71 | 0.75 | 0.38 |
| consensus/A |  |  | 1 | 0.89 | 0.82 | 0.93 | 0.90 | 0.49 | 0.52 | 0.78 | 0.77 | 0.85 | 0.82 | 0.82 | 0.82 | 0.83 | 0.81 | 0.81 | 0.79 | 0.90 | 0.86 | 0.81 | 0.75 | 0.38 |
| haiku/A-rerun | 0.81 | 0.68 | 0.89 | 1 | 0.71 | 0.70 | 0.69 | 0.42 | 0.43 | 0.62 | 0.59 | 0.61 | 0.59 | 0.60 | 0.60 | 0.63 | 0.58 | 0.58 | 0.60 | 0.79 | 0.68 | 0.59 |  |  |
| haiku/As | 0.71 | 0.67 | 0.82 | 0.71 | 1 | 0.67 | 0.67 | 0.41 | 0.44 | 0.63 | 0.59 | 0.60 | 0.58 | 0.62 | 0.62 | 0.63 | 0.61 | 0.61 | 0.60 | 0.70 | 0.68 | 0.61 |  |  |
| sonnet/A-rerun | 0.69 | 0.87 | 0.93 | 0.70 | 0.67 | 1 | 0.82 | 0.41 | 0.44 | 0.68 | 0.66 | 0.67 | 0.65 | 0.62 | 0.62 | 0.72 | 0.60 | 0.61 | 0.68 | 0.70 | 0.68 | 0.61 |  |  |
| sonnet/As | 0.68 | 0.84 | 0.90 | 0.69 | 0.67 | 0.82 | 1 | 0.42 | 0.45 | 0.69 | 0.68 | 0.70 | 0.67 | 0.63 | 0.63 | 0.76 | 0.62 | 0.63 | 0.71 | 0.68 | 0.69 | 0.63 |  |  |
| qwen/A | 0.42 | 0.41 | 0.49 | 0.42 | 0.41 | 0.41 | 0.42 | 1 | 0.58 | 0.48 | 0.45 | 0.45 | 0.45 | 0.47 | 0.47 | 0.43 | 0.45 | 0.45 | 0.45 | 0.42 | 0.43 | 0.45 |  |  |
| qwen/As | 0.43 | 0.45 | 0.52 | 0.43 | 0.44 | 0.44 | 0.45 | 0.58 | 1 | 0.50 | 0.46 | 0.46 | 0.45 | 0.47 | 0.47 | 0.44 | 0.45 | 0.45 | 0.45 | 0.44 | 0.45 | 0.44 |  |  |
| step/A-og | 0.62 | 0.68 | 0.78 | 0.62 | 0.63 | 0.68 | 0.69 | 0.48 | 0.50 | 1 | 0.84 | 0.88 | 0.79 | 0.74 | 0.74 | 0.74 | 0.74 | 0.73 | 0.74 | 0.60 | 0.70 | 0.73 |  |  |
| step/B | 0.61 | 0.68 | 0.77 | 0.59 | 0.59 | 0.66 | 0.68 | 0.45 | 0.46 | 0.84 | 1 | 0.82 | 0.82 | 0.68 | 0.68 | 0.72 | 0.68 | 0.68 | 0.72 | 0.59 | 0.65 | 0.67 | 0.82 | 0.69 |
| step/A-nh | 0.69 | 0.75 | 0.85 | 0.61 | 0.60 | 0.67 | 0.70 | 0.45 | 0.46 | 0.88 | 0.82 | 1 | 0.83 | 0.74 | 0.74 | 0.73 | 0.74 | 0.74 | 0.72 | 0.68 | 0.72 | 0.74 | 0.88 |  |
| step/C | 0.66 | 0.72 | 0.82 | 0.59 | 0.58 | 0.65 | 0.67 | 0.45 | 0.45 | 0.79 | 0.82 | 0.83 | 1 | 0.73 | 0.73 | 0.72 | 0.74 | 0.74 | 0.73 | 0.64 | 0.72 | 0.74 | 0.82 |  |
| haiku/B | 0.70 | 0.72 | 0.82 | 0.60 | 0.62 | 0.62 | 0.63 | 0.47 | 0.47 | 0.74 | 0.68 | 0.74 | 0.73 | 1 | 0.95 | 0.72 | 0.84 | 0.84 | 0.74 | 0.69 | 0.79 | 0.84 | 0.77 | 0.58 |
| haiku/B-r2 | 0.70 | 0.72 | 0.82 | 0.60 | 0.62 | 0.62 | 0.63 | 0.47 | 0.47 | 0.74 | 0.68 | 0.74 | 0.73 | 0.95 | 1 | 0.72 | 0.84 | 0.84 | 0.74 | 0.69 | 0.79 | 0.84 | 0.77 | 0.61 |
| sonnet/B | 0.65 | 0.74 | 0.83 | 0.63 | 0.63 | 0.72 | 0.76 | 0.43 | 0.44 | 0.74 | 0.72 | 0.73 | 0.72 | 0.72 | 0.72 | 1 | 0.71 | 0.71 | 0.85 | 0.62 | 0.70 | 0.71 | 0.82 | 0.62 |
| haiku/C | 0.68 | 0.71 | 0.81 | 0.58 | 0.61 | 0.60 | 0.62 | 0.45 | 0.45 | 0.74 | 0.68 | 0.74 | 0.74 | 0.84 | 0.84 | 0.71 | 1 | 0.95 | 0.74 | 0.67 | 0.79 | 0.90 | 0.77 | 0.68 |
| haiku/C-r2 | 0.68 | 0.71 | 0.81 | 0.58 | 0.61 | 0.61 | 0.63 | 0.45 | 0.45 | 0.73 | 0.68 | 0.74 | 0.74 | 0.84 | 0.84 | 0.71 | 0.95 | 1 | 0.74 | 0.67 | 0.79 | 0.90 | 0.77 | 0.66 |
| sonnet/C | 0.62 | 0.71 | 0.79 | 0.60 | 0.60 | 0.68 | 0.71 | 0.45 | 0.45 | 0.74 | 0.72 | 0.72 | 0.73 | 0.74 | 0.74 | 0.85 | 0.74 | 0.74 | 1 | 0.59 | 0.69 | 0.74 | 0.80 | 0.64 |
| haiku/A-nobk | 0.82 | 0.74 | 0.90 | 0.79 | 0.70 | 0.70 | 0.68 | 0.42 | 0.44 | 0.60 | 0.59 | 0.68 | 0.64 | 0.69 | 0.69 | 0.62 | 0.67 | 0.67 | 0.59 | 1 | 0.73 | 0.68 | 0.71 |  |
| haiku/D | 0.74 | 0.74 | 0.86 | 0.68 | 0.68 | 0.68 | 0.69 | 0.43 | 0.45 | 0.70 | 0.65 | 0.72 | 0.72 | 0.79 | 0.79 | 0.70 | 0.79 | 0.79 | 0.69 | 0.73 | 1 | 0.79 | 0.84 |  |
| haiku/E | 0.68 | 0.71 | 0.81 | 0.59 | 0.61 | 0.61 | 0.63 | 0.45 | 0.44 | 0.73 | 0.67 | 0.74 | 0.74 | 0.84 | 0.84 | 0.71 | 0.90 | 0.90 | 0.74 | 0.68 | 0.79 | 1 | 0.82 |  |
| expert/B | 0.75 | 0.75 | 0.75 |  |  |  |  |  |  |  | 0.82 | 0.88 | 0.82 | 0.77 | 0.77 | 0.82 | 0.77 | 0.77 | 0.80 | 0.71 | 0.84 | 0.82 | 1 | 0.71 |
| expert/C | 0.38 | 0.38 | 0.38 |  |  |  |  |  |  |  | 0.69 |  |  | 0.58 | 0.61 | 0.62 | 0.68 | 0.66 | 0.64 |  |  |  | 0.71 | 1 |

Pairs of the same judge, pairs with the consensus and pairs with the expert, with intervals.
Agreement: share of shared steps with the same code (micro).  Macro-F1: mean over MSC classes of
the per-class overlap of the two labellings (macro; its intervals are wide and lean upward because
rare classes drop out of some resamples).  The expert labelled steps where Haiku and Sonnet agree,
so Haiku, Sonnet and the consensus score the same against the expert.

| a | b | steps | proofs | agreement | kappa | macro-F1 |
|---|---|---:|---:|---|---|---|
| haiku/A | haiku/A-rerun | 5,166 | 300 | 0.851 [0.830, 0.870] | 0.807 [0.781, 0.832] | 0.660 [0.552, 0.724] |
| haiku/A | haiku/As | 4,573 | 280 | 0.777 [0.752, 0.801] | 0.708 [0.678, 0.735] | 0.542 [0.421, 0.564] |
| haiku/A | haiku/B | 30,763 | 2,114 | 0.739 [0.726, 0.752] | 0.698 [0.684, 0.713] | 0.430 [0.369, 0.446] |
| haiku/A | haiku/C | 30,763 | 2,114 | 0.725 [0.711, 0.738] | 0.682 [0.667, 0.696] | 0.410 [0.352, 0.435] |
| haiku/A | haiku/D | 30,535 | 2,000 | 0.771 [0.760, 0.782] | 0.736 [0.724, 0.748] | 0.445 [0.374, 0.465] |
| haiku/A | haiku/E | 30,535 | 2,000 | 0.727 [0.713, 0.741] | 0.684 [0.668, 0.699] | 0.409 [0.333, 0.422] |
| haiku/A | expert/B | 301 | 150 | 0.771 [0.714, 0.822] | 0.755 [0.693, 0.808] | 0.640 [0.573, 0.713] |
| haiku/A | expert/C | 95 | 48 | 0.432 [0.365, 0.500] | 0.381 [0.309, 0.446] | 0.374 [0.267, 0.428] |
| sonnet/A | sonnet/A-rerun | 5,166 | 300 | 0.903 [0.884, 0.919] | 0.873 [0.848, 0.894] | 0.809 [0.719, 0.843] |
| sonnet/A | sonnet/As | 5,165 | 300 | 0.876 [0.860, 0.891] | 0.836 [0.814, 0.854] | 0.746 [0.661, 0.789] |
| sonnet/A | sonnet/B | 5,456 | 445 | 0.808 [0.787, 0.830] | 0.745 [0.717, 0.771] | 0.636 [0.575, 0.682] |
| sonnet/A | sonnet/C | 5,456 | 445 | 0.780 [0.757, 0.805] | 0.706 [0.674, 0.737] | 0.615 [0.540, 0.651] |
| sonnet/A | expert/B | 301 | 150 | 0.771 [0.714, 0.822] | 0.755 [0.693, 0.808] | 0.640 [0.573, 0.713] |
| sonnet/A | expert/C | 95 | 48 | 0.432 [0.365, 0.500] | 0.381 [0.309, 0.446] | 0.374 [0.267, 0.428] |
| consensus/A | haiku/A-rerun | 3,928 | 296 | 0.921 [0.904, 0.935] | 0.888 [0.867, 0.907] | 0.751 [0.659, 0.811] |
| consensus/A | haiku/As | 3,495 | 276 | 0.870 [0.846, 0.893] | 0.816 [0.781, 0.847] | 0.597 [0.484, 0.668] |
| consensus/A | sonnet/A-rerun | 3,928 | 296 | 0.949 [0.938, 0.959] | 0.928 [0.912, 0.942] | 0.833 [0.718, 0.865] |
| consensus/A | sonnet/As | 3,927 | 296 | 0.931 [0.915, 0.945] | 0.902 [0.880, 0.919] | 0.793 [0.687, 0.843] |
| consensus/A | qwen/A | 2,993 | 210 | 0.617 [0.560, 0.674] | 0.487 [0.422, 0.550] | 0.211 [0.149, 0.282] |
| consensus/A | qwen/As | 3,082 | 220 | 0.650 [0.601, 0.700] | 0.516 [0.450, 0.580] | 0.256 [0.175, 0.330] |
| consensus/A | step/A-og | 3,330 | 266 | 0.859 [0.829, 0.888] | 0.778 [0.727, 0.823] | 0.528 [0.405, 0.614] |
| consensus/A | step/B | 4,216 | 441 | 0.836 [0.811, 0.858] | 0.769 [0.732, 0.799] | 0.582 [0.522, 0.633] |
| consensus/A | step/A-nh | 11,701 | 954 | 0.886 [0.873, 0.899] | 0.854 [0.837, 0.870] | 0.536 [0.450, 0.601] |
| consensus/A | step/C | 12,127 | 972 | 0.859 [0.846, 0.872] | 0.821 [0.805, 0.836] | 0.506 [0.419, 0.541] |
| consensus/A | haiku/B | 23,759 | 2,043 | 0.851 [0.841, 0.861] | 0.823 [0.812, 0.835] | 0.476 [0.414, 0.496] |
| consensus/A | haiku/B-r2 | 23,759 | 2,043 | 0.850 [0.840, 0.860] | 0.822 [0.811, 0.834] | 0.473 [0.407, 0.495] |
| consensus/A | sonnet/B | 4,218 | 441 | 0.878 [0.858, 0.896] | 0.828 [0.800, 0.853] | 0.694 [0.622, 0.727] |
| consensus/A | haiku/C | 23,759 | 2,043 | 0.840 [0.829, 0.851] | 0.811 [0.799, 0.823] | 0.493 [0.422, 0.517] |
| consensus/A | haiku/C-r2 | 23,759 | 2,043 | 0.839 [0.828, 0.850] | 0.809 [0.797, 0.822] | 0.474 [0.406, 0.492] |
| consensus/A | sonnet/C | 4,218 | 441 | 0.849 [0.826, 0.869] | 0.785 [0.753, 0.813] | 0.685 [0.598, 0.706] |
| consensus/A | haiku/A-nobk | 23,531 | 1,929 | 0.918 [0.910, 0.924] | 0.903 [0.895, 0.911] | 0.597 [0.524, 0.637] |
| consensus/A | haiku/D | 23,531 | 1,929 | 0.881 [0.872, 0.889] | 0.859 [0.849, 0.869] | 0.522 [0.429, 0.535] |
| consensus/A | haiku/E | 23,531 | 1,929 | 0.843 [0.832, 0.855] | 0.814 [0.801, 0.827] | 0.470 [0.381, 0.481] |
| consensus/A | expert/B | 301 | 150 | 0.771 [0.714, 0.822] | 0.755 [0.693, 0.808] | 0.640 [0.573, 0.713] |
| consensus/A | expert/C | 95 | 48 | 0.432 [0.365, 0.500] | 0.381 [0.309, 0.446] | 0.374 [0.267, 0.428] |
| haiku/A-rerun | haiku/As | 4,573 | 280 | 0.778 [0.754, 0.802] | 0.710 [0.681, 0.738] | 0.528 [0.435, 0.569] |
| haiku/A-rerun | haiku/B | 5,166 | 300 | 0.709 [0.676, 0.739] | 0.603 [0.559, 0.643] | 0.469 [0.371, 0.474] |
| haiku/A-rerun | haiku/C | 5,166 | 300 | 0.691 [0.655, 0.724] | 0.578 [0.532, 0.617] | 0.420 [0.324, 0.437] |
| haiku/A-rerun | haiku/D | 5,166 | 300 | 0.758 [0.729, 0.784] | 0.679 [0.645, 0.708] | 0.469 [0.388, 0.486] |
| haiku/A-rerun | haiku/E | 5,166 | 300 | 0.701 [0.664, 0.732] | 0.593 [0.549, 0.632] | 0.447 [0.348, 0.458] |
| haiku/As | haiku/B | 4,573 | 280 | 0.727 [0.696, 0.758] | 0.623 [0.580, 0.660] | 0.477 [0.373, 0.485] |
| haiku/As | haiku/C | 4,573 | 280 | 0.715 [0.683, 0.747] | 0.606 [0.563, 0.646] | 0.464 [0.356, 0.481] |
| haiku/As | haiku/D | 4,573 | 280 | 0.761 [0.736, 0.788] | 0.679 [0.649, 0.709] | 0.550 [0.443, 0.549] |
| haiku/As | haiku/E | 4,573 | 280 | 0.719 [0.686, 0.751] | 0.613 [0.569, 0.652] | 0.486 [0.380, 0.504] |
| sonnet/A-rerun | sonnet/As | 5,165 | 300 | 0.861 [0.839, 0.880] | 0.817 [0.787, 0.841] | 0.759 [0.681, 0.806] |
| sonnet/A-rerun | sonnet/B | 5,166 | 300 | 0.795 [0.769, 0.818] | 0.722 [0.688, 0.751] | 0.584 [0.495, 0.609] |
| sonnet/A-rerun | sonnet/C | 5,166 | 300 | 0.765 [0.738, 0.790] | 0.679 [0.641, 0.712] | 0.585 [0.477, 0.601] |
| sonnet/As | sonnet/B | 5,165 | 300 | 0.825 [0.802, 0.847] | 0.758 [0.729, 0.785] | 0.649 [0.537, 0.660] |
| sonnet/As | sonnet/C | 5,165 | 300 | 0.794 [0.767, 0.819] | 0.713 [0.680, 0.745] | 0.624 [0.499, 0.630] |
| qwen/A | qwen/As | 3,505 | 187 | 0.683 [0.620, 0.747] | 0.583 [0.498, 0.664] | 0.355 [0.259, 0.481] |
| step/A-og | step/B | 4,237 | 269 | 0.899 [0.877, 0.918] | 0.842 [0.809, 0.871] | 0.613 [0.522, 0.687] |
| step/A-og | step/A-nh | 4,240 | 269 | 0.923 [0.896, 0.944] | 0.879 [0.840, 0.910] | 0.723 [0.633, 0.806] |
| step/A-og | step/C | 4,240 | 269 | 0.864 [0.839, 0.887] | 0.790 [0.753, 0.823] | 0.574 [0.451, 0.601] |
| step/B | step/A-nh | 4,840 | 306 | 0.879 [0.856, 0.900] | 0.823 [0.791, 0.852] | 0.603 [0.525, 0.671] |
| step/B | step/C | 5,192 | 316 | 0.874 [0.855, 0.895] | 0.820 [0.795, 0.845] | 0.631 [0.551, 0.658] |
| step/B | expert/B | 301 | 150 | 0.831 [0.773, 0.881] | 0.819 [0.757, 0.872] | 0.701 [0.647, 0.794] |
| step/B | expert/C | 95 | 48 | 0.726 [0.635, 0.819] | 0.694 [0.596, 0.789] | 0.657 [0.488, 0.727] |
| step/A-nh | step/C | 15,258 | 982 | 0.866 [0.852, 0.879] | 0.831 [0.815, 0.846] | 0.581 [0.490, 0.603] |
| step/A-nh | expert/B | 37 | 18 | 0.919 [0.784, 1.000] | 0.885 [0.713, 1.000] | 0.685 [0.531, 1.000] |
| step/C | expert/B | 45 | 21 | 0.867 [0.750, 0.959] | 0.822 [0.645, 0.945] | 0.624 [0.456, 0.873] |
| haiku/B | haiku/C | 30,763 | 2,114 | 0.864 [0.854, 0.872] | 0.840 [0.829, 0.850] | 0.569 [0.507, 0.591] |
| haiku/B | haiku/D | 30,535 | 2,000 | 0.819 [0.808, 0.828] | 0.788 [0.776, 0.799] | 0.475 [0.414, 0.493] |
| haiku/B | haiku/E | 30,535 | 2,000 | 0.861 [0.852, 0.871] | 0.837 [0.826, 0.848] | 0.541 [0.467, 0.560] |
| haiku/B | expert/B | 301 | 150 | 0.784 [0.728, 0.836] | 0.769 [0.709, 0.823] | 0.596 [0.532, 0.690] |
| haiku/B | expert/C | 95 | 48 | 0.621 [0.511, 0.726] | 0.580 [0.458, 0.691] | 0.532 [0.389, 0.627] |
| haiku/B-r2 | haiku/C-r2 | 30,763 | 2,114 | 0.865 [0.855, 0.873] | 0.841 [0.830, 0.850] | 0.556 [0.499, 0.576] |
| haiku/B-r2 | expert/B | 301 | 150 | 0.781 [0.723, 0.833] | 0.765 [0.703, 0.821] | 0.620 [0.536, 0.695] |
| haiku/B-r2 | expert/C | 95 | 48 | 0.653 [0.547, 0.758] | 0.614 [0.493, 0.722] | 0.608 [0.439, 0.691] |
| sonnet/B | sonnet/C | 5,456 | 445 | 0.890 [0.873, 0.906] | 0.846 [0.823, 0.866] | 0.768 [0.693, 0.787] |
| sonnet/B | expert/B | 301 | 150 | 0.834 [0.783, 0.884] | 0.822 [0.768, 0.875] | 0.707 [0.618, 0.788] |
| sonnet/B | expert/C | 95 | 48 | 0.663 [0.562, 0.766] | 0.623 [0.509, 0.733] | 0.583 [0.425, 0.662] |
| haiku/C | haiku/D | 30,535 | 2,000 | 0.822 [0.813, 0.832] | 0.792 [0.782, 0.803] | 0.510 [0.454, 0.542] |
| haiku/C | haiku/E | 30,535 | 2,000 | 0.915 [0.909, 0.921] | 0.900 [0.893, 0.907] | 0.696 [0.643, 0.725] |
| haiku/C | expert/B | 301 | 150 | 0.787 [0.732, 0.842] | 0.772 [0.713, 0.829] | 0.635 [0.567, 0.716] |
| haiku/C | expert/C | 95 | 48 | 0.716 [0.611, 0.821] | 0.679 [0.562, 0.791] | 0.613 [0.445, 0.708] |
| haiku/C-r2 | expert/B | 301 | 150 | 0.784 [0.729, 0.841] | 0.769 [0.709, 0.829] | 0.605 [0.542, 0.698] |
| haiku/C-r2 | expert/C | 95 | 48 | 0.695 [0.589, 0.792] | 0.656 [0.543, 0.758] | 0.604 [0.420, 0.683] |
| sonnet/C | expert/B | 301 | 150 | 0.814 [0.762, 0.867] | 0.801 [0.743, 0.856] | 0.694 [0.602, 0.764] |
| sonnet/C | expert/C | 95 | 48 | 0.674 [0.568, 0.777] | 0.636 [0.514, 0.742] | 0.556 [0.401, 0.667] |
| haiku/A-nobk | expert/B | 75 | 36 | 0.760 [0.654, 0.857] | 0.710 [0.581, 0.821] | 0.382 [0.317, 0.654] |
| haiku/D | haiku/E | 30,535 | 2,000 | 0.823 [0.814, 0.833] | 0.793 [0.783, 0.804] | 0.498 [0.445, 0.534] |
| haiku/D | expert/B | 75 | 36 | 0.867 [0.784, 0.945] | 0.837 [0.733, 0.929] | 0.649 [0.533, 0.826] |
| haiku/E | expert/B | 75 | 36 | 0.853 [0.757, 0.934] | 0.817 [0.701, 0.915] | 0.559 [0.468, 0.777] |
| expert/B | expert/C | 93 | 48 | 0.742 [0.626, 0.848] | 0.714 [0.585, 0.830] | 0.660 [0.487, 0.745] |

### Sequence metrics on shared steps (a minus b)

Both labellings on exactly the same steps, pairs and proofs; differences with a paired proof
bootstrap.  Where a is context A and b is context B or C of the same judge, the difference is
the whole-proof minus one-goal gap; A against As is the reading-order gap; two A runs of one
judge give the run-to-run spread.  Every pair is in `pairs.csv`.

| a | b | proofs | rho_wp a | rho_wp b | rho_wp a - b | prevalence a - b | off-main a - b |
|---|---|---:|---|---|---|---|---|
| haiku/A | haiku/A-rerun | 300 | 0.850 [0.786, 0.919] | 0.836 [0.786, 0.887] | 0.014 [-0.048, 0.079] | -0.007 [-0.043, 0.037] | -0.013 [-0.029, 0.001] |
| haiku/A | haiku/As | 280 | 0.847 [0.786, 0.913] | 0.925 [0.857, 1.001] | -0.078 [-0.164, -0.002] | -0.007 [-0.061, 0.046] | -0.009 [-0.028, 0.007] |
| haiku/A | haiku/B | 2,114 | 0.855 [0.826, 0.880] | 0.989 [0.950, 1.027] | -0.135 [-0.178, -0.088] | 0.150 [0.128, 0.173] | 0.086 [0.076, 0.097] |
| haiku/A | haiku/C | 2,114 | 0.855 [0.826, 0.880] | 1.019 [0.978, 1.063] | -0.165 [-0.213, -0.116] | 0.187 [0.165, 0.210] | 0.093 [0.083, 0.104] |
| haiku/A | haiku/D | 2,000 | 0.854 [0.827, 0.882] | 0.941 [0.913, 0.972] | -0.087 [-0.127, -0.053] | 0.003 [-0.018, 0.023] | 0.030 [0.021, 0.037] |
| haiku/A | haiku/E | 2,000 | 0.854 [0.827, 0.882] | 1.000 [0.962, 1.040] | -0.146 [-0.194, -0.099] | 0.174 [0.151, 0.197] | 0.088 [0.076, 0.097] |
| haiku/A-rerun | haiku/As | 280 | 0.844 [0.787, 0.900] | 0.925 [0.857, 1.001] | -0.081 [-0.161, 0.003] | 0.000 [-0.054, 0.054] | 0.005 [-0.014, 0.024] |
| haiku/A-rerun | haiku/B | 300 | 0.836 [0.786, 0.887] | 1.005 [0.922, 1.105] | -0.169 [-0.278, -0.075] | 0.243 [0.190, 0.300] | 0.150 [0.125, 0.177] |
| haiku/A-rerun | haiku/C | 300 | 0.836 [0.786, 0.887] | 0.999 [0.915, 1.086] | -0.163 [-0.254, -0.079] | 0.310 [0.247, 0.373] | 0.158 [0.131, 0.186] |
| haiku/A-rerun | haiku/D | 300 | 0.836 [0.786, 0.887] | 0.969 [0.906, 1.038] | -0.133 [-0.209, -0.060] | 0.037 [-0.017, 0.087] | 0.063 [0.043, 0.084] |
| haiku/A-rerun | haiku/E | 300 | 0.836 [0.786, 0.887] | 0.978 [0.880, 1.078] | -0.141 [-0.246, -0.035] | 0.277 [0.217, 0.337] | 0.149 [0.121, 0.177] |
| haiku/As | haiku/B | 280 | 0.925 [0.857, 1.001] | 1.042 [0.943, 1.154] | -0.117 [-0.247, 0.009] | 0.246 [0.186, 0.314] | 0.133 [0.107, 0.160] |
| haiku/As | haiku/C | 280 | 0.925 [0.857, 1.001] | 1.022 [0.933, 1.120] | -0.097 [-0.223, 0.022] | 0.321 [0.257, 0.386] | 0.142 [0.114, 0.169] |
| haiku/As | haiku/D | 280 | 0.925 [0.857, 1.001] | 0.988 [0.921, 1.063] | -0.063 [-0.154, 0.031] | 0.043 [-0.011, 0.096] | 0.054 [0.034, 0.075] |
| haiku/As | haiku/E | 280 | 0.925 [0.857, 1.001] | 0.967 [0.873, 1.055] | -0.042 [-0.153, 0.078] | 0.279 [0.211, 0.343] | 0.133 [0.108, 0.160] |
| haiku/B | haiku/C | 2,114 | 0.989 [0.950, 1.027] | 1.019 [0.978, 1.063] | -0.030 [-0.084, 0.022] | 0.037 [0.020, 0.053] | 0.007 [0.002, 0.012] |
| haiku/B | haiku/D | 2,000 | 0.990 [0.950, 1.027] | 0.941 [0.913, 0.972] | 0.049 [0.001, 0.094] | -0.152 [-0.172, -0.131] | -0.056 [-0.063, -0.050] |
| haiku/B | haiku/E | 2,000 | 0.990 [0.950, 1.027] | 1.000 [0.962, 1.040] | -0.010 [-0.065, 0.038] | 0.019 [0.003, 0.036] | 0.001 [-0.004, 0.006] |
| haiku/B-r2 | haiku/C-r2 | 2,114 | 1.011 [0.970, 1.053] | 0.986 [0.947, 1.030] | 0.025 [-0.022, 0.073] | 0.044 [0.026, 0.061] | 0.007 [0.002, 0.012] |
| haiku/C | haiku/D | 2,000 | 1.019 [0.975, 1.062] | 0.941 [0.913, 0.972] | 0.078 [0.024, 0.130] | -0.188 [-0.207, -0.167] | -0.063 [-0.070, -0.057] |
| haiku/C | haiku/E | 2,000 | 1.019 [0.975, 1.062] | 1.000 [0.962, 1.040] | 0.019 [-0.031, 0.067] | -0.017 [-0.029, -0.005] | -0.006 [-0.009, -0.003] |
| haiku/D | haiku/E | 2,000 | 0.941 [0.913, 0.972] | 1.000 [0.962, 1.040] | -0.059 [-0.108, -0.014] | 0.171 [0.151, 0.190] | 0.058 [0.051, 0.064] |
| qwen/A | qwen/As | 187 | 0.847 [0.689, 1.077] | 0.977 [0.814, 1.173] | -0.130 [-0.373, 0.138] | -0.059 [-0.134, 0.021] | -0.019 [-0.044, 0.005] |
| sonnet/A | sonnet/A-rerun | 300 | 0.910 [0.849, 0.973] | 0.935 [0.872, 1.001] | -0.024 [-0.084, 0.031] | 0.010 [-0.020, 0.043] | -0.007 [-0.019, 0.003] |
| sonnet/A | sonnet/As | 300 | 0.909 [0.847, 0.971] | 0.913 [0.847, 0.984] | -0.004 [-0.064, 0.053] | 0.047 [0.007, 0.087] | 0.021 [0.010, 0.033] |
| sonnet/A | sonnet/B | 445 | 0.923 [0.866, 0.990] | 0.973 [0.887, 1.067] | -0.050 [-0.144, 0.048] | 0.128 [0.085, 0.169] | 0.084 [0.063, 0.104] |
| sonnet/A | sonnet/C | 445 | 0.923 [0.866, 0.990] | 1.054 [0.959, 1.159] | -0.131 [-0.237, -0.029] | 0.169 [0.121, 0.213] | 0.111 [0.088, 0.132] |
| sonnet/A-rerun | sonnet/As | 300 | 0.936 [0.874, 1.002] | 0.913 [0.847, 0.984] | 0.024 [-0.038, 0.085] | 0.037 [-0.003, 0.080] | 0.029 [0.014, 0.044] |
| sonnet/A-rerun | sonnet/B | 300 | 0.935 [0.872, 1.001] | 0.954 [0.867, 1.039] | -0.019 [-0.109, 0.064] | 0.143 [0.093, 0.190] | 0.094 [0.071, 0.117] |
| sonnet/A-rerun | sonnet/C | 300 | 0.935 [0.872, 1.001] | 1.026 [0.935, 1.126] | -0.092 [-0.194, -0.005] | 0.200 [0.147, 0.257] | 0.122 [0.098, 0.147] |
| sonnet/As | sonnet/B | 300 | 0.913 [0.847, 0.984] | 0.952 [0.866, 1.037] | -0.040 [-0.139, 0.060] | 0.107 [0.063, 0.150] | 0.065 [0.047, 0.083] |
| sonnet/As | sonnet/C | 300 | 0.913 [0.847, 0.984] | 1.027 [0.933, 1.126] | -0.114 [-0.232, -0.013] | 0.163 [0.117, 0.213] | 0.093 [0.072, 0.116] |
| sonnet/B | sonnet/C | 445 | 0.973 [0.887, 1.067] | 1.054 [0.959, 1.159] | -0.082 [-0.194, 0.033] | 0.040 [0.004, 0.074] | 0.027 [0.015, 0.039] |
| step/A-nh | step/C | 982 | 0.867 [0.811, 0.928] | 1.017 [0.964, 1.069] | -0.150 [-0.218, -0.079] | -0.214 [-0.245, -0.185] | -0.039 [-0.050, -0.029] |
| step/A-og | step/A-nh | 269 | 0.845 [0.742, 0.954] | 0.842 [0.762, 0.947] | 0.003 [-0.076, 0.078] | 0.007 [-0.030, 0.045] | -0.002 [-0.014, 0.008] |
| step/A-og | step/B | 269 | 0.847 [0.745, 0.956] | 0.919 [0.838, 1.005] | -0.071 [-0.177, 0.036] | -0.167 [-0.223, -0.115] | -0.033 [-0.047, -0.018] |
| step/A-og | step/C | 269 | 0.845 [0.742, 0.954] | 0.989 [0.890, 1.090] | -0.143 [-0.277, -0.004] | -0.208 [-0.264, -0.149] | -0.051 [-0.067, -0.033] |
| step/B | step/A-nh | 306 | 0.969 [0.878, 1.062] | 0.848 [0.762, 0.936] | 0.121 [0.011, 0.232] | 0.167 [0.118, 0.216] | 0.021 [0.002, 0.038] |
| step/B | step/C | 316 | 0.925 [0.860, 1.005] | 0.987 [0.909, 1.080] | -0.061 [-0.152, 0.025] | -0.032 [-0.066, 0.000] | -0.012 [-0.026, 0.000] |
| consensus/A | haiku/A-nobk | 1,904 | 0.870 [0.820, 0.916] | 0.866 [0.825, 0.905] | 0.004 [-0.033, 0.040] | -0.120 [-0.137, -0.101] | -0.036 [-0.041, -0.030] |
| consensus/A | haiku/A-rerun | 294 | 0.890 [0.803, 0.986] | 0.853 [0.781, 0.932] | 0.037 [-0.029, 0.100] | -0.082 [-0.119, -0.044] | -0.027 [-0.038, -0.016] |
| consensus/A | haiku/As | 274 | 0.881 [0.787, 0.984] | 0.925 [0.842, 1.010] | -0.045 [-0.130, 0.046] | -0.102 [-0.153, -0.055] | -0.036 [-0.049, -0.022] |
| consensus/A | haiku/B | 2,018 | 0.871 [0.826, 0.918] | 0.994 [0.946, 1.042] | -0.123 [-0.185, -0.063] | -0.004 [-0.026, 0.018] | 0.018 [0.009, 0.026] |
| consensus/A | haiku/B-r2 | 2,018 | 0.871 [0.826, 0.918] | 1.004 [0.958, 1.054] | -0.133 [-0.199, -0.073] | -0.002 [-0.024, 0.020] | 0.018 [0.010, 0.027] |
| consensus/A | haiku/C | 2,018 | 0.871 [0.826, 0.918] | 1.013 [0.961, 1.065] | -0.142 [-0.209, -0.075] | 0.031 [0.008, 0.053] | 0.026 [0.017, 0.035] |
| consensus/A | haiku/C-r2 | 2,018 | 0.871 [0.826, 0.918] | 0.981 [0.928, 1.034] | -0.110 [-0.173, -0.046] | 0.036 [0.014, 0.058] | 0.026 [0.017, 0.035] |
| consensus/A | haiku/D | 1,904 | 0.870 [0.820, 0.916] | 0.950 [0.912, 0.991] | -0.080 [-0.127, -0.030] | -0.131 [-0.151, -0.110] | -0.019 [-0.025, -0.013] |
| consensus/A | haiku/E | 1,904 | 0.870 [0.820, 0.916] | 0.945 [0.893, 0.993] | -0.075 [-0.139, -0.013] | 0.010 [-0.011, 0.033] | 0.021 [0.013, 0.030] |
| consensus/A | qwen/A | 209 | 0.909 [0.818, 1.009] | 0.980 [0.849, 1.171] | -0.071 [-0.277, 0.094] | 0.378 [0.297, 0.464] | 0.124 [0.093, 0.152] |
| consensus/A | qwen/As | 218 | 0.915 [0.827, 1.022] | 0.843 [0.665, 1.043] | 0.072 [-0.137, 0.265] | 0.349 [0.275, 0.422] | 0.116 [0.085, 0.152] |
| consensus/A | sonnet/A-rerun | 294 | 0.890 [0.803, 0.986] | 0.935 [0.849, 1.023] | -0.045 [-0.118, 0.021] | -0.044 [-0.071, -0.017] | -0.017 [-0.027, -0.007] |
| consensus/A | sonnet/As | 294 | 0.889 [0.802, 0.982] | 0.909 [0.835, 0.995] | -0.020 [-0.079, 0.044] | -0.031 [-0.068, 0.007] | 0.003 [-0.006, 0.012] |
| consensus/A | sonnet/B | 439 | 0.850 [0.770, 0.946] | 0.939 [0.859, 1.020] | -0.090 [-0.181, -0.008] | 0.071 [0.032, 0.109] | 0.041 [0.025, 0.057] |
| consensus/A | sonnet/C | 439 | 0.850 [0.770, 0.946] | 1.006 [0.887, 1.138] | -0.157 [-0.295, -0.020] | 0.107 [0.064, 0.150] | 0.061 [0.040, 0.080] |
| consensus/A | step/A-nh | 941 | 0.878 [0.817, 0.938] | 0.855 [0.778, 0.932] | 0.023 [-0.061, 0.099] | 0.151 [0.122, 0.180] | 0.051 [0.042, 0.062] |
| consensus/A | step/A-og | 264 | 0.860 [0.753, 0.968] | 0.816 [0.704, 0.940] | 0.044 [-0.076, 0.158] | 0.197 [0.144, 0.250] | 0.073 [0.053, 0.092] |
| consensus/A | step/B | 439 | 0.894 [0.818, 0.981] | 0.971 [0.869, 1.077] | -0.077 [-0.189, 0.037] | 0.062 [0.021, 0.107] | 0.050 [0.032, 0.066] |
| consensus/A | step/C | 959 | 0.877 [0.817, 0.935] | 1.005 [0.945, 1.070] | -0.128 [-0.199, -0.059] | -0.010 [-0.042, 0.020] | 0.023 [0.012, 0.033] |

## 2. Per-judge recompute (pilot, Mathlib proofs)

| labels | proofs | prevalence | switch rate | raw ratio | rho_wp all three | rho_wp cosine |
|---|---:|---|---|---|---|---|
| haiku/A | 8,423 | 0.603 [0.592, 0.612] | 0.197 [0.193, 0.202] | 0.722 [0.714, 0.730] | 0.846 [0.832, 0.860] | 0.805 [0.793, 0.819] |
| sonnet/A | 8,423 | 0.543 [0.534, 0.554] | 0.166 [0.162, 0.171] | 0.711 [0.703, 0.720] | 0.865 [0.849, 0.881] | 0.828 [0.812, 0.843] |
| consensus/A | 7,926 | 0.359 [0.349, 0.370] | 0.115 [0.111, 0.119] | 0.710 [0.699, 0.721] | 0.897 [0.874, 0.919] | 0.826 [0.804, 0.849] |

One judge alone labels every step it reads, so its sequences are longer and denser than the
consensus sequences (which keep only steps where both judges agree); prevalence rises with sequence
length, so the single-judge prevalence is not the consensus prevalence with noise added.

Research projects pooled (part 4 rules):

| labels | proofs | prevalence | raw ratio | rho_wp all three |
|---|---:|---|---|---|
| consensus | 2,830 | 0.659 [0.642, 0.677] | 0.658 [0.645, 0.671] | 0.869 [0.846, 0.890] |
| haiku | 2,987 | 0.864 [0.852, 0.876] | 0.649 [0.638, 0.659] | 0.812 [0.797, 0.826] |
| sonnet | 2,987 | 0.831 [0.818, 0.844] | 0.655 [0.646, 0.664] | 0.858 [0.843, 0.873] |

## 3. Leave one model family out (gold problems)

Plurality vote of the judges kept; a tie gives the gold code 1/k credit when it is among the k tied
codes (the chance a random tie-break is right).  Error agreement: Fleiss' kappa of the judges'
wrong-or-right indicators and the mean of their pairwise Cohen's kappas.

| dropped | judges | plurality accuracy | change | ties | Fleiss kappa of errors | change | mean pairwise kappa | all right |
|---|---:|---|---|---:|---|---|---|---|
| none | 7 | 0.896 [0.845, 0.940] | n/a | 0.019 | 0.65 [0.51, 0.76] | n/a | 0.67 [0.54, 0.76] | 0.747 [0.677, 0.816] |
| Claude | 5 | 0.892 [0.842, 0.937] | -0.003 [-0.022, 0.016] | 0.000 | 0.62 [0.47, 0.73] | -0.04 [-0.06, -0.01] | 0.64 [0.51, 0.74] | 0.753 [0.684, 0.817] |
| Nemotron | 6 | 0.899 [0.851, 0.943] | 0.003 [-0.009, 0.019] | 0.019 | 0.69 [0.54, 0.80] | 0.04 [0.00, 0.08] | 0.72 [0.57, 0.81] | 0.772 [0.703, 0.835] |
| GLM | 6 | 0.883 [0.832, 0.927] | -0.013 [-0.028, 0.000] | 0.025 | 0.64 [0.50, 0.74] | -0.02 [-0.03, -0.00] | 0.65 [0.52, 0.74] | 0.747 [0.677, 0.816] |
| Step | 6 | 0.892 [0.839, 0.937] | -0.003 [-0.019, 0.010] | 0.019 | 0.63 [0.49, 0.74] | -0.02 [-0.04, -0.01] | 0.65 [0.51, 0.74] | 0.747 [0.677, 0.816] |
| Mistral | 6 | 0.883 [0.832, 0.930] | -0.013 [-0.025, -0.003] | 0.013 | 0.65 [0.51, 0.75] | -0.01 [-0.02, 0.01] | 0.66 [0.53, 0.75] | 0.747 [0.677, 0.816] |
| MiniMax | 6 | 0.902 [0.854, 0.943] | 0.006 [-0.006, 0.019] | 0.019 | 0.70 [0.56, 0.80] | 0.05 [0.01, 0.09] | 0.72 [0.58, 0.81] | 0.791 [0.722, 0.848] |

## 4. Leave one project out

Rules of `projects_compare`: Claude consensus, nested parents dropped, proofs of 8 or more tactics.
project tables read with git show from origin/mac-results (not checked out, not changed)
Not available (no Claude labels or no step table): rh.

| project | proofs | prevalence | raw ratio | rho_wp all three | rho_wp cosine |
|---|---:|---|---|---|---|
| Mathlib | 7,578 | 0.363 [0.352, 0.374] | 0.713 [0.702, 0.725] | 0.897 [0.873, 0.921] | 0.838 [0.815, 0.861] |
| PNT+ | 668 | 0.711 [0.675, 0.744] | 0.650 [0.627, 0.676] | 0.908 [0.861, 0.952] | 0.876 [0.827, 0.925] |
| Carleson | 855 | 0.691 [0.661, 0.720] | 0.627 [0.604, 0.651] | 0.834 [0.798, 0.872] | 0.788 [0.751, 0.825] |
| Sphere packing | 221 | 0.674 [0.615, 0.729] | 0.714 [0.668, 0.766] | 0.935 [0.852, 1.026] | 0.872 [0.788, 0.979] |
| PFR | 352 | 0.804 [0.761, 0.847] | 0.661 [0.630, 0.691] | 0.872 [0.828, 0.913] | 0.817 [0.771, 0.864] |
| Navier-Stokes | 529 | 0.484 [0.442, 0.529] | 0.692 [0.650, 0.734] | 0.847 [0.778, 0.928] | 0.848 [0.766, 0.941] |
| Euler | 205 | 0.546 [0.473, 0.615] | 0.696 [0.635, 0.760] | 0.849 [0.738, 0.967] | 0.844 [0.708, 0.988] |

Check against `results/robustness/projects_compare/projects.csv` (8+ tactics view): the largest absolute difference in prevalence, raw ratio or rho_wp over the 7 projects is 0.0000.

Pooled: prevalence and raw ratio over the pooled proofs; rho_wp as the sum over projects of
adjacent switches over the sum of matched far switches (each project keeps its own similarity
cells).  Proofs are resampled within each project.

| pool | dropped | proofs | prevalence | raw ratio | rho_wp all three |
|---|---|---:|---|---|---|
| research projects | none | 2,830 | 0.659 [0.642, 0.677] | 0.658 [0.645, 0.671] | 0.869 [0.846, 0.890] |
| research projects | pnt | 2,162 | 0.643 [0.624, 0.663] | 0.661 [0.646, 0.677] | 0.855 [0.830, 0.879] |
| research projects | carleson | 1,975 | 0.646 [0.623, 0.666] | 0.672 [0.655, 0.688] | 0.889 [0.864, 0.915] |
| research projects | sphere_packing | 2,609 | 0.658 [0.639, 0.676] | 0.654 [0.639, 0.667] | 0.865 [0.843, 0.887] |
| research projects | pfr | 2,478 | 0.639 [0.618, 0.657] | 0.658 [0.643, 0.672] | 0.869 [0.843, 0.893] |
| research projects | navier_stokes | 2,301 | 0.700 [0.681, 0.718] | 0.653 [0.640, 0.667] | 0.871 [0.847, 0.893] |
| research projects | euler | 2,625 | 0.668 [0.650, 0.686] | 0.656 [0.642, 0.669] | 0.870 [0.846, 0.893] |
| all projects (Mathlib included) | none | 10,408 | 0.444 [0.435, 0.453] | 0.690 [0.681, 0.699] | 0.883 [0.867, 0.899] |
| all projects (Mathlib included) | pnt | 9,740 | 0.425 [0.416, 0.435] | 0.695 [0.685, 0.704] | 0.880 [0.863, 0.897] |
| all projects (Mathlib included) | carleson | 9,553 | 0.422 [0.412, 0.431] | 0.700 [0.690, 0.708] | 0.894 [0.877, 0.913] |
| all projects (Mathlib included) | sphere_packing | 10,187 | 0.439 [0.430, 0.448] | 0.689 [0.680, 0.698] | 0.882 [0.867, 0.898] |
| all projects (Mathlib included) | pfr | 10,056 | 0.431 [0.422, 0.440] | 0.692 [0.683, 0.702] | 0.885 [0.868, 0.901] |
| all projects (Mathlib included) | navier_stokes | 9,879 | 0.442 [0.432, 0.451] | 0.690 [0.681, 0.699] | 0.885 [0.868, 0.901] |
| all projects (Mathlib included) | euler | 10,203 | 0.442 [0.433, 0.450] | 0.690 [0.680, 0.699] | 0.884 [0.868, 0.900] |

## 5. Goal-only classifier

`context_free.crossfit` (linear SVM, C = 0.1, TF-IDF of the Lean tokens of the goal before the step),
trained on the Claude consensus (91,195 steps, 39 classes).  Probabilities: a
softmax of the SVM scores with a temperature per held-out fold fitted on the other folds' out-of-fold
scores.  Expected calibration error over 15 equal-width bins of the top-class probability.
Held-out groups for the folder split: each top-level Mathlib folder with at least 3% of the labelled steps, and the remaining folders together.

| held out by | accuracy | macro-F1 | ECE | mean confidence | majority class |
|---|---|---|---|---|---|
| file cross-fit (5 folds by Mathlib file) | 0.743 [0.735, 0.751] | 0.445 [0.428, 0.487] | 0.072 [0.067, 0.078] | 0.756 | 0.121 |
| leave one top-level folder out | 0.578 [0.567, 0.589] | 0.271 [0.258, 0.297] | 0.097 [0.089, 0.105] | 0.601 | 0.121 |

Accuracy per held-out folder group:

| folder | steps | file cross-fit (5 folds by Mathlib file) | leave one top-level folder out |
|---|---:|---|---|
| smaller folders | 16,509 | 0.749 | 0.521 |
| Analysis | 12,477 | 0.573 | 0.343 |
| MeasureTheory | 11,468 | 0.740 | 0.640 |
| RingTheory | 8,347 | 0.811 | 0.749 |
| Data | 7,059 | 0.706 | 0.574 |
| Algebra | 6,956 | 0.778 | 0.530 |
| Topology | 6,693 | 0.771 | 0.577 |
| NumberTheory | 6,392 | 0.681 | 0.551 |
| CategoryTheory | 5,610 | 0.983 | 0.964 |
| LinearAlgebra | 3,676 | 0.717 | 0.528 |
| GroupTheory | 3,059 | 0.836 | 0.659 |
| Combinatorics | 2,949 | 0.804 | 0.594 |

## Inputs not found or not used

- project rh: no Claude labels or step table
- Nemotron step labels (any context): not in this checkout (Nemotron appears only in the gold-set judges)
- GLM and Step reading-order control (data/repro/context_control): 12 to 22 proofs per labelling, too few for the matrix

Files: `summary.json`, `label_sets.csv`, `pairs.csv`, `gold.csv`, `families.csv`, `projects.csv`,
`projects_pooled.csv`, `judges.csv`, `classifier.csv`, `reliability.csv`, `classifier_folders.csv`,
`annotation_matrix.pdf` / `.png`.

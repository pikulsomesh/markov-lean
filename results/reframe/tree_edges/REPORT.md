# Goal-tree edge types, a relabel null and linearisations

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`. 128559 tactic steps of 8423 pilot proofs; 91050 consensus-labelled steps in 7781 proofs with two or more labelled steps. 1000 bootstrap resamples over proofs, 200 relabel permutations per grouping, 50 random topological orders, seed 0.

Command:

```
PYTHONPATH=src python -m markov_lean.tree_edges --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet --out results/reframe/tree_edges --n-boot 1000 --n-perm 200 --n-topo 50 --seed 0
```

## Headline

- Tree edges (A and B, 74470 pairs) switch area at a rate of 0.087 [0.083, 0.090]; their matched ratio against pairs 3-10 tree edges apart is 0.680 [0.653, 0.709], calibrated by the goal-only classifier 0.745 [0.700, 0.794].
- Matched ratio by edge type: A 0.688 [0.649, 0.731], B 0.673 [0.638, 0.709], C 0.909 [0.873, 0.945], D 0.978 [0.972, 0.984], E 1.008 [1.001, 1.014]; trace-adjacent pairs that are not tree edges (F) 0.984 [0.963, 1.006], with raw switch rate 0.171 against 0.087 on tree edges.
- At the same tree distance, proof and goal-similarity cell, pairs on one branch switch 0.971 [0.940, 1.003] times as often as pairs on different branches.
- Goal-preserving relabel null (labels permuted within proof, tree depth and similarity bin; 28.5% of labelled steps can move, 1.9% change label per permutation): the tree-edge ratio is 0.680 against a null mean of 0.746 (range of the middle 95% of 200 permutations [0.734, 0.758]; observed over null 0.911 [0.894, 0.930]). The trace ratio is 0.897 against 0.926 [0.914, 0.936].
- Linearisations: rho_wp is 0.897 [0.874, 0.919] on the LeanDojo trace, 0.817 [0.795, 0.839] author depth-first, 0.890 [0.869, 0.913] depth-first largest subtree first, 0.909 [0.891, 0.928] breadth-first and 0.912 [0.898, 0.923] for random topological orders (draws spread [0.901, 0.923]); the share of adjacent pairs that are tree edges is 70.5%, 71.8%, 72.1%, 41.1%, 54.7% in the same order, while the tree-edge ratio is 0.680 under every order.
- Headline coverage: of 83269 adjacent labelled trace pairs, 37075 (44.5%) enter rho_wp and 46194 (55.5% [54.9%, 56.1%]) do not. Excluded pairs switch at 0.093 [0.089, 0.097] against 0.129 [0.122, 0.135] for included pairs, and sit in shorter proofs (median 12 against 16 labelled steps).

## Reading

- Area coherence sits on the tree edges. A step and its parent goal switch area at 0.680 times the rate of matched pairs 3-10 edges apart, whether the parent made one goal or several. Siblings are much closer to the reference (0.909 [0.873, 0.945]; calibrated 1.003), and so are trace neighbours that are not tree edges (0.984 [0.963, 1.006]). At equal tree distance, pairs on one branch and pairs on different branches differ little for the judges (0.971 [0.940, 1.003]); the goal-only classifier finds same-branch pairs less coherent (1.075), so the calibrated contrast is 0.904 [0.850, 0.966].
- The goal-preserving relabel null moves few labels: holding tree depth and similarity bin fixed, 28.5% of labelled steps share a group with another step and 1.9% of labels change per permutation (with depth alone 57.3% and 5.5%). It therefore keeps much of the observed structure (null mean 0.746), and the observed tree-edge ratio 0.680 lies below all 200 permutations. Free shuffles within the proof give a null mean of 0.999.
- The trace ratio depends on how the tree is written down: from 0.817 (author depth-first) to 0.912 (random topological order), while the tree-edge ratio is the same 0.680 under every order. The share of adjacent pairs that are tree edges does not by itself set the trace ratio: breadth-first has 41.1% tree edges and 0.909, depth-first with the largest subtree first 72.1% and 0.890.
- The headline estimate uses 44.5% of the adjacent trace pairs. The excluded pairs are mostly tree edges (82.1% against 56.2%), have more similar goals (identical-target pairs are 32.2% of them, with coverage 32.3%), switch less often (0.093 against 0.129) and come from shorter proofs; across the ten largest Mathlib folders coverage ranges from 40.1% to 47.2%.

## 1. Edge types

74470 tree edges between labelled steps; 424305 reference pairs (3-10 tree edges apart); 83269 trace-adjacent labelled pairs. 7859 pairs are one edge apart in the labelled tree only through a step that no rule linked; they are in no type. Every ratio below is against the same reference pairs, matched within proof and goal-similarity cell; the last row instead compares type D with type E inside the same proof, cell and tree distance.

| type | relation | pairs | proofs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|---|
| A | continuation (parent made one goal) | 47109 | 7485 | 0.077 [0.073, 0.081] | 14633 (31.1%) | 0.688 [0.649, 0.731] | 0.913 | 0.753 [0.691, 0.825] |
| B | split (parent made several goals) | 27361 | 6274 | 0.104 [0.099, 0.110] | 11062 (40.4%) | 0.673 [0.638, 0.709] | 0.910 | 0.739 [0.679, 0.800] |
| C | siblings | 18766 | 6048 | 0.134 [0.126, 0.142] | 10093 (53.8%) | 0.909 [0.873, 0.945] | 0.906 | 1.003 [0.933, 1.076] |
| D | same branch, 2-10 edges apart | 305108 | 7456 | 0.171 [0.164, 0.181] | 280815 (92.0%) | 0.978 [0.972, 0.984] | 1.007 | 0.971 [0.961, 0.980] |
| E | different branches, 3-10 edges apart | 190386 | 5773 | 0.198 [0.186, 0.210] | 190386 (100.0%) | 1.008 [1.001, 1.014] | 0.987 | 1.021 [1.008, 1.034] |
| F | trace-adjacent, not a tree edge | 24541 | 7058 | 0.171 [0.164, 0.179] | 18102 (73.8%) | 0.984 [0.963, 1.006] | 0.986 | 0.997 [0.963, 1.033] |
| A+B | tree edges (A and B) | 74470 | 7662 | 0.087 [0.083, 0.090] | 25695 (34.5%) | 0.680 [0.653, 0.709] | 0.912 | 0.745 [0.700, 0.794] |
| D vs E | same branch against different branches, same tree distance | 233919 | 7070 | 0.182 [0.173, 0.192] | 61541 (26.3%) | 0.971 [0.940, 1.003] | 1.075 | 0.904 [0.850, 0.966] |

## 2. Goal-preserving relabel null

Labels are permuted inside each proof among labelled steps of one group; goals, tree and the proof's area counts stay fixed. 'Observed over null' divides the observed ratio by the ratio of the permutation-averaged parts, with a proof bootstrap interval.

| grouping | steps that can move | labels changed per permutation | statistic | observed [95% CI] | null mean | middle 95% of permutations | observed over null [95% CI] | permutations at or below observed |
|---|---|---|---|---|---|---|---|---|
| tree depth and similarity bin | 28.5% | 1.9% | tree edges | 0.680 [0.653, 0.709] | 0.746 | [0.734, 0.758] | 0.911 [0.894, 0.930] | 0.0% |
| tree depth and similarity bin | 28.5% | 1.9% | trace (rho_wp) | 0.897 [0.874, 0.919] | 0.926 | [0.914, 0.936] | 0.969 [0.956, 0.981] | 0.0% |
| tree depth only | 57.3% | 5.5% | tree edges | 0.680 [0.653, 0.709] | 0.793 | [0.776, 0.810] | 0.856 [0.830, 0.882] | 0.0% |
| tree depth only | 57.3% | 5.5% | trace (rho_wp) | 0.897 [0.874, 0.919] | 0.907 | [0.889, 0.923] | 0.989 [0.971, 1.008] | 12.0% |
| similarity bin only | 83.0% | 9.4% | tree edges | 0.680 [0.653, 0.709] | 0.987 | [0.958, 1.019] | 0.688 [0.663, 0.715] | 0.0% |
| similarity bin only | 83.0% | 9.4% | trace (rho_wp) | 0.897 [0.874, 0.919] | 1.001 | [0.980, 1.022] | 0.896 [0.876, 0.917] | 0.0% |
| whole proof | 100.0% | 15.2% | tree edges | 0.680 [0.653, 0.709] | 0.999 | [0.972, 1.033] | 0.680 [0.654, 0.709] | 0.0% |
| whole proof | 100.0% | 15.2% | trace (rho_wp) | 0.897 [0.874, 0.919] | 1.000 | [0.975, 1.024] | 0.896 [0.874, 0.919] | 0.0% |

## 3. Strata of the tree-edge ratio

| stratum | bin | pairs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|
| child subtree size | 1 (leaf) | 20556 | 0.098 [0.093, 0.103] | 6588 (32.0%) | 0.712 [0.660, 0.762] | 0.910 | 0.782 [0.701, 0.869] |
| child subtree size | 2-3 | 20694 | 0.083 [0.079, 0.088] | 7033 (34.0%) | 0.657 [0.616, 0.703] | 0.910 | 0.722 [0.657, 0.803] |
| child subtree size | 4-9 | 22122 | 0.080 [0.075, 0.084] | 7440 (33.6%) | 0.673 [0.628, 0.725] | 0.908 | 0.740 [0.663, 0.829] |
| child subtree size | 10 or more | 11098 | 0.087 [0.080, 0.096] | 4634 (41.8%) | 0.669 [0.599, 0.745] | 0.922 | 0.726 [0.618, 0.853] |
| proof length | tertile 1 (2-8 labelled steps, 3040 proofs) | 13890 | 0.109 [0.102, 0.117] | 2465 (17.7%) | 0.698 [0.632, 0.772] | 0.956 | 0.730 [0.643, 0.834] |
| proof length | tertile 2 (9-12 labelled steps, 2328 proofs) | 19394 | 0.075 [0.069, 0.081] | 5154 (26.6%) | 0.723 [0.661, 0.788] | 0.946 | 0.764 [0.677, 0.862] |
| proof length | tertile 3 (13-48 labelled steps, 2413 proofs) | 41186 | 0.085 [0.080, 0.090] | 18076 (43.9%) | 0.666 [0.633, 0.702] | 0.887 | 0.750 [0.691, 0.816] |

## 4. Linearisations

The tree-edge ratio does not depend on the order: 0.680 [0.653, 0.709] under every row. Random topological orders: 50 draws; their row averages the per-proof parts over draws, and the spread of single draws is [0.901, 0.923].

| order | rho_wp [95% CI] | minus trace [95% CI] | adjacent switch rate [95% CI] | adjacent pairs that are tree edges [95% CI] | classifier rho_wp | calibrated [95% CI] |
|---|---|---|---|---|---|---|
| LeanDojo trace (the paper's) | 0.897 [0.874, 0.919] | +0.000 [0.000, 0.000] | 0.1089 [0.1046, 0.1132] | 70.5% [70.1%, 71.0%] | 0.957 | 0.937 [0.899, 0.976] |
| author depth-first | 0.817 [0.795, 0.839] | -0.080 [-0.098, -0.062] | 0.1058 [0.1017, 0.1100] | 71.8% [71.4%, 72.2%] | 0.940 | 0.869 [0.835, 0.906] |
| depth-first, largest subtree first | 0.890 [0.869, 0.913] | -0.006 [-0.027, 0.014] | 0.1116 [0.1072, 0.1159] | 72.1% [71.7%, 72.5%] | 0.947 | 0.940 [0.906, 0.977] |
| breadth-first | 0.909 [0.891, 0.928] | +0.012 [-0.013, 0.035] | 0.1249 [0.1195, 0.1302] | 41.1% [40.5%, 41.8%] | 0.942 | 0.964 [0.935, 0.996] |
| random topological order | 0.912 [0.898, 0.923] | +0.015 [-0.005, 0.032] | 0.1208 [0.1158, 0.1256] | 54.7% [54.2%, 55.2%] | 0.951 | 0.958 [0.936, 0.979] |

## 5. Matched-pair coverage of the headline (trace order, lag 1)

- Adjacent consensus-labelled trace pairs: 83269.
- Enter the matched estimate (their proof-and-cell stratum also holds a pair 3-10 positions apart): 37075; excluded 46194 (55.5% [54.9%, 56.1%]).
- Raw switch rate: included 0.129 [0.122, 0.135], excluded 0.093 [0.089, 0.097], difference -0.036 [-0.041, -0.030].
- Proof length (labelled steps) of the pair's proof: included mean 19.3, median 16; excluded mean 14.7, median 12. 1203 of 7781 proofs contribute no matched pair (median length 5 against 11).
- Share that are tree edges: included 56.2%, excluded 82.1%.

By goal-similarity bin (target-token Jaccard of the two goals):

| bin | adjacent pairs | share of adjacent | coverage | switch rate | share of excluded |
|---|---|---|---|---|---|
| [0.00, 0.25) | 16811 | 20.2% | 69.4% | 0.215 | 11.1% |
| [0.25, 0.50) | 17544 | 21.1% | 51.0% | 0.111 | 18.6% |
| [0.50, 0.75) | 17187 | 20.6% | 36.7% | 0.067 | 23.6% |
| [0.75, 1.00) | 9780 | 11.7% | 31.4% | 0.043 | 14.5% |
| identical target | 21947 | 26.4% | 32.3% | 0.088 | 32.2% |

By Mathlib folder (largest ten; all in `coverage_folders.csv`):

| folder | adjacent pairs | coverage | share of included | share of excluded | switch rate included | switch rate excluded |
|---|---|---|---|---|---|---|
| Analysis | 11343 | 43.5% | 13.3% | 13.9% | 0.250 | 0.178 |
| MeasureTheory | 10607 | 46.5% | 13.3% | 12.3% | 0.203 | 0.142 |
| RingTheory | 7652 | 43.0% | 8.9% | 9.4% | 0.083 | 0.057 |
| Data | 6311 | 41.4% | 7.0% | 8.0% | 0.052 | 0.037 |
| Algebra | 6276 | 44.9% | 7.6% | 7.5% | 0.077 | 0.051 |
| Topology | 6098 | 40.1% | 6.6% | 7.9% | 0.148 | 0.085 |
| NumberTheory | 5848 | 47.2% | 7.4% | 6.7% | 0.156 | 0.141 |
| CategoryTheory | 5181 | 44.6% | 6.2% | 6.2% | 0.014 | 0.011 |
| LinearAlgebra | 3322 | 40.3% | 3.6% | 4.3% | 0.126 | 0.094 |
| GroupTheory | 2796 | 42.3% | 3.2% | 3.5% | 0.091 | 0.076 |

Run time 12.8 minutes.

## Method

``goal_tree`` rebuilds each proof's goal tree from the traced states and measures area switches on its edges.
This module reuses that tree (``goal_tree.build_tree``, ``goal_tree.LabelledTree``), its pairs
(``goal_tree.union_pairs``), its goal-similarity cells (``goal_tree.Content``, the paper's ``all three`` cells
with quantile edges fixed on the trace pairs) and its matched ratio (``goal_tree.ratio_row``), and asks five
further questions.  Areas are the two judges' consensus labels; only labelled steps enter.

1. **Edge types.**  Pairs of labelled steps of one proof, by their place in the labelled tree (each labelled
   step hangs under its nearest labelled ancestor):
   A *continuation* (a tree edge whose parent made one goal), B *split* (a tree edge whose parent made several),
   C *siblings* (two children of one labelled parent), D *same branch* (one step an ancestor of the other, two to
   ten edges apart), E *different branches* (neither an ancestor of the other, three to ten edges apart:
   cousins and aunt-niece pairs), F *trace-adjacent, not a tree edge* (consecutive labelled steps in the printed
   trace that are not a tree edge).  A to E do not overlap; F is a trace category and overlaps C to E.  For
   each type: pairs, raw switch rate, and the matched ratio against pairs 3 to 10 tree edges apart in the same
   proof and the same goal-similarity cell.  The reference set is the same for every type: every pair 3 to 10
   edges apart, whatever its relation (a pair of type D or E is used both as a pair of its type and as a
   reference pair).  The goal-only classifier (``goal_focus.classifier_labels``) gives the same ratio on the
   same pairs, and the calibrated ratio divides the two.  A last row compares D with E directly, inside the
   same proof, cell and tree distance.
2. **Goal-preserving relabel null.**  Within each proof the area labels are permuted among labelled steps
   that share a tree depth and a goal-similarity bin (the target-token Jaccard bin of the step's goal against
   its labelled parent's goal, as in the cells; the root has its own bin).  Goals, the tree, branch sizes,
   proof length and the proof's area counts stay fixed; only which step carries which area changes.  The
   tree-edge ratio (A and B against pairs 3 to 10 edges apart) and the paper's trace ratio are recomputed for
   each permutation.  Coarser variants (depth only, similarity bin only, the whole proof) show how much the
   constraint matters.
3. **Strata.**  The tree-edge ratio by the size of the child's labelled subtree and by proof length (labelled
   steps, tertiles of proofs).
4. **Linearisations.**  The paper's ``rho_wp`` (consecutive labelled steps against labelled steps 3 to 10
   positions apart, same proof and cell; cells fixed at the trace's edges) recomputed on other ways of writing
   the same tree down: the LeanDojo trace (the paper's), the author depth-first order of ``goal_tree``,
   depth-first with the largest subtree first, breadth-first, and random topological orders (each next step
   drawn uniformly from the steps whose parent is already written).  Unlinked steps hang under their trace
   predecessor, as in ``goal_tree.OrderNull``.  Tree edges do not depend on the order, so their ratio is the
   same under every linearisation.
5. **Matched-pair coverage of the headline.**  Of the trace's adjacent labelled pairs, those whose stratum
   (proof and cell) also holds a far pair enter ``rho_wp``; the rest do not.  Excluded and included pairs are
   compared by proof length, raw switch rate, goal-similarity bin and Mathlib folder.

Intervals: 95% percentile bootstrap over proofs (the same resamples for every row).

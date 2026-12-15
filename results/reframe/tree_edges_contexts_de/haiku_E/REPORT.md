# Goal-tree edge types, a relabel null and linearisations

Inputs: `Haiku labels, context E, 2,000-proof set, written under both judge names by markov_lean.tree_edges_contexts --set de`, `data/repro/pilot_steps.parquet`. 128559 tactic steps of 8423 pilot proofs; 30535 consensus-labelled steps in 2000 proofs with two or more labelled steps. 500 bootstrap resamples over proofs, 50 relabel permutations per grouping, 10 random topological orders, seed 0.

Command:

```
PYTHONPATH=src python -m markov_lean.tree_edges --labels Haiku labels, context E, 2,000-proof set, written under both judge names by markov_lean.tree_edges_contexts --set de --steps data/repro/pilot_steps.parquet --out results/reframe/tree_edges_contexts_de/haiku_E --n-boot 500 --n-perm 50 --n-topo 10 --seed 0
```

## Headline

- Tree edges (A and B, 26151 pairs) switch area at a rate of 0.140 [0.130, 0.150]; their matched ratio against pairs 3-10 tree edges apart is 0.953 [0.899, 1.011], calibrated by the goal-only classifier 0.950 [0.849, 1.055].
- Matched ratio by edge type: A 0.957 [0.889, 1.030], B 0.947 [0.869, 1.030], C 1.009 [0.910, 1.110], D 0.981 [0.972, 0.989], E 1.016 [1.004, 1.026]; trace-adjacent pairs that are not tree edges (F) 1.012 [0.978, 1.046], with raw switch rate 0.181 against 0.140 on tree edges.
- At the same tree distance, proof and goal-similarity cell, pairs on one branch switch 0.935 [0.893, 0.983] times as often as pairs on different branches.
- Goal-preserving relabel null (labels permuted within proof, tree depth and similarity bin; 27.4% of labelled steps can move, 2.4% change label per permutation): the tree-edge ratio is 0.953 against a null mean of 0.956 (range of the middle 95% of 50 permutations [0.933, 0.980]; observed over null 0.997 [0.970, 1.026]). The trace ratio is 1.002 against 0.991 [0.977, 1.004].
- Linearisations: rho_wp is 1.002 [0.960, 1.041] on the LeanDojo trace, 0.993 [0.954, 1.030] author depth-first, 0.989 [0.951, 1.025] depth-first largest subtree first, 0.989 [0.960, 1.017] breadth-first and 0.991 [0.969, 1.011] for random topological orders (draws spread [0.970, 1.015]); the share of adjacent pairs that are tree edges is 73.5%, 74.7%, 75.0%, 38.3%, 55.1% in the same order, while the tree-edge ratio is 0.953 under every order.
- Headline coverage: of 28535 adjacent labelled trace pairs, 13843 (48.5%) enter rho_wp and 14692 (51.5% [50.4%, 52.5%]) do not. Excluded pairs switch at 0.142 [0.132, 0.152] against 0.158 [0.144, 0.170] for included pairs, and sit in shorter proofs (median 15 against 20 labelled steps).

## Reading

- Area coherence sits on the tree edges. A step and its parent goal switch area at 0.953 times the rate of matched pairs 3-10 edges apart, whether the parent made one goal or several. Siblings are much closer to the reference (1.009 [0.910, 1.110]; calibrated 1.047), and so are trace neighbours that are not tree edges (1.012 [0.978, 1.046]). At equal tree distance, pairs on one branch and pairs on different branches differ little for the judges (0.935 [0.893, 0.983]); the goal-only classifier finds same-branch pairs less coherent (1.054), so the calibrated contrast is 0.887 [0.796, 0.981].
- The goal-preserving relabel null moves few labels: holding tree depth and similarity bin fixed, 27.4% of labelled steps share a group with another step and 2.4% of labels change per permutation (with depth alone 58.8% and 6.0%). It therefore keeps much of the observed structure (null mean 0.956), and the observed tree-edge ratio 0.953 lies below all 50 permutations. Free shuffles within the proof give a null mean of 0.998.
- The trace ratio depends on how the tree is written down: from 0.989 (depth-first, largest subtree first) to 1.002 (LeanDojo trace (the paper's)), while the tree-edge ratio is the same 0.953 under every order. The share of adjacent pairs that are tree edges does not by itself set the trace ratio: breadth-first has 38.3% tree edges and 0.989, depth-first with the largest subtree first 75.0% and 0.989.
- The headline estimate uses 48.5% of the adjacent trace pairs. The excluded pairs are mostly tree edges (86.2% against 60.0%), have more similar goals (identical-target pairs are 33.7% of them, with coverage 38.3%), switch less often (0.142 against 0.158) and come from shorter proofs; across the ten largest Mathlib folders coverage ranges from 40.1% to 57.0%.

## 1. Edge types

26151 tree edges between labelled steps; 183216 reference pairs (3-10 tree edges apart); 28535 trace-adjacent labelled pairs. 2384 pairs are one edge apart in the labelled tree only through a step that no rule linked; they are in no type. Every ratio below is against the same reference pairs, matched within proof and goal-similarity cell; the last row instead compares type D with type E inside the same proof, cell and tree distance.

| type | relation | pairs | proofs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|---|
| A | continuation (parent made one goal) | 17404 | 1995 | 0.138 [0.127, 0.148] | 6270 (36.0%) | 0.957 [0.889, 1.030] | 0.969 | 0.988 [0.856, 1.145] |
| B | split (parent made several goals) | 8747 | 1733 | 0.146 [0.134, 0.157] | 3983 (45.5%) | 0.947 [0.869, 1.030] | 1.044 | 0.907 [0.778, 1.058] |
| C | siblings | 5964 | 1738 | 0.159 [0.144, 0.175] | 3656 (61.3%) | 1.009 [0.910, 1.110] | 0.963 | 1.047 [0.904, 1.205] |
| D | same branch, 2-10 edges apart | 127917 | 2000 | 0.174 [0.159, 0.189] | 120146 (93.9%) | 0.981 [0.972, 0.989] | 1.008 | 0.973 [0.955, 0.991] |
| E | different branches, 3-10 edges apart | 81072 | 1715 | 0.192 [0.172, 0.214] | 81072 (100.0%) | 1.016 [1.004, 1.026] | 0.993 | 1.023 [1.000, 1.050] |
| F | trace-adjacent, not a tree edge | 7564 | 1900 | 0.181 [0.165, 0.195] | 6207 (82.1%) | 1.012 [0.978, 1.046] | 0.998 | 1.014 [0.951, 1.089] |
| A+B | tree edges (A and B) | 26151 | 1999 | 0.140 [0.130, 0.150] | 10253 (39.2%) | 0.953 [0.899, 1.011] | 1.003 | 0.950 [0.849, 1.055] |
| D vs E | same branch against different branches, same tree distance | 102144 | 1999 | 0.179 [0.163, 0.196] | 30312 (29.7%) | 0.935 [0.893, 0.983] | 1.054 | 0.887 [0.796, 0.981] |

## 2. Goal-preserving relabel null

Labels are permuted inside each proof among labelled steps of one group; goals, tree and the proof's area counts stay fixed. 'Observed over null' divides the observed ratio by the ratio of the permutation-averaged parts, with a proof bootstrap interval.

| grouping | steps that can move | labels changed per permutation | statistic | observed [95% CI] | null mean | middle 95% of permutations | observed over null [95% CI] | permutations at or below observed |
|---|---|---|---|---|---|---|---|---|
| tree depth and similarity bin | 27.4% | 2.4% | tree edges | 0.953 [0.899, 1.011] | 0.956 | [0.933, 0.980] | 0.997 [0.970, 1.026] | 38.0% |
| tree depth and similarity bin | 27.4% | 2.4% | trace (rho_wp) | 1.002 [0.960, 1.041] | 0.991 | [0.977, 1.004] | 1.011 [0.993, 1.032] | 92.0% |
| tree depth only | 58.8% | 6.0% | tree edges | 0.953 [0.899, 1.011] | 0.956 | [0.925, 0.991] | 0.997 [0.961, 1.041] | 48.0% |
| tree depth only | 58.8% | 6.0% | trace (rho_wp) | 1.002 [0.960, 1.041] | 0.981 | [0.952, 1.010] | 1.021 [0.993, 1.050] | 94.0% |
| similarity bin only | 87.0% | 11.3% | tree edges | 0.953 [0.899, 1.011] | 1.016 | [0.972, 1.060] | 0.938 [0.888, 0.989] | 0.0% |
| similarity bin only | 87.0% | 11.3% | trace (rho_wp) | 1.002 [0.960, 1.041] | 1.001 | [0.968, 1.026] | 1.002 [0.964, 1.041] | 58.0% |
| whole proof | 100.0% | 16.3% | tree edges | 0.953 [0.899, 1.011] | 0.998 | [0.957, 1.049] | 0.955 [0.899, 1.012] | 0.0% |
| whole proof | 100.0% | 16.3% | trace (rho_wp) | 1.002 [0.960, 1.041] | 1.000 | [0.971, 1.030] | 1.002 [0.960, 1.041] | 54.0% |

## 3. Strata of the tree-edge ratio

| stratum | bin | pairs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|
| child subtree size | 1 (leaf) | 6096 | 0.145 [0.134, 0.156] | 2246 (36.8%) | 0.953 [0.864, 1.047] | 0.998 | 0.955 [0.791, 1.168] |
| child subtree size | 2-3 | 6765 | 0.138 [0.125, 0.149] | 2674 (39.5%) | 0.912 [0.822, 1.009] | 0.987 | 0.924 [0.763, 1.133] |
| child subtree size | 4-9 | 8032 | 0.139 [0.128, 0.151] | 2969 (37.0%) | 1.007 [0.919, 1.089] | 0.988 | 1.019 [0.858, 1.200] |
| child subtree size | 10 or more | 5258 | 0.140 [0.123, 0.156] | 2364 (45.0%) | 0.935 [0.818, 1.062] | 1.051 | 0.890 [0.670, 1.183] |
| proof length | tertile 1 (8-10 labelled steps, 771 proofs) | 5543 | 0.130 [0.114, 0.147] | 1311 (23.7%) | 0.919 [0.801, 1.085] | 1.105 | 0.832 [0.648, 1.054] |
| proof length | tertile 2 (11-15 labelled steps, 589 proofs) | 6358 | 0.141 [0.123, 0.159] | 1974 (31.0%) | 0.911 [0.818, 1.021] | 1.059 | 0.860 [0.707, 1.025] |
| proof length | tertile 3 (16-48 labelled steps, 640 proofs) | 14250 | 0.144 [0.128, 0.158] | 6968 (48.9%) | 0.972 [0.904, 1.049] | 0.949 | 1.025 [0.875, 1.203] |

## 4. Linearisations

The tree-edge ratio does not depend on the order: 0.953 [0.899, 1.011] under every row. Random topological orders: 10 draws; their row averages the per-proof parts over draws, and the spread of single draws is [0.970, 1.015].

| order | rho_wp [95% CI] | minus trace [95% CI] | adjacent switch rate [95% CI] | adjacent pairs that are tree edges [95% CI] | classifier rho_wp | calibrated [95% CI] |
|---|---|---|---|---|---|---|
| LeanDojo trace (the paper's) | 1.002 [0.960, 1.041] | +0.000 [0.000, 0.000] | 0.1498 [0.1388, 0.1594] | 73.5% [72.9%, 74.1%] | 0.957 | 1.048 [0.976, 1.129] |
| author depth-first | 0.993 [0.954, 1.030] | -0.009 [-0.037, 0.018] | 0.1492 [0.1383, 0.1591] | 74.7% [74.1%, 75.3%] | 0.988 | 1.005 [0.936, 1.072] |
| depth-first, largest subtree first | 0.989 [0.951, 1.025] | -0.014 [-0.042, 0.016] | 0.1495 [0.1390, 0.1591] | 75.0% [74.4%, 75.6%] | 0.937 | 1.055 [0.989, 1.128] |
| breadth-first | 0.989 [0.960, 1.017] | -0.013 [-0.057, 0.031] | 0.1576 [0.1462, 0.1684] | 38.3% [37.1%, 39.5%] | 0.971 | 1.019 [0.963, 1.071] |
| random topological order | 0.991 [0.969, 1.011] | -0.011 [-0.045, 0.025] | 0.1555 [0.1445, 0.1659] | 55.1% [54.2%, 56.0%] | 0.966 | 1.026 [0.985, 1.064] |

## 5. Matched-pair coverage of the headline (trace order, lag 1)

- Adjacent consensus-labelled trace pairs: 28535.
- Enter the matched estimate (their proof-and-cell stratum also holds a pair 3-10 positions apart): 13843; excluded 14692 (51.5% [50.4%, 52.5%]).
- Raw switch rate: included 0.158 [0.144, 0.170], excluded 0.142 [0.132, 0.152], difference -0.015 [-0.026, -0.006].
- Proof length (labelled steps) of the pair's proof: included mean 23.5, median 20; excluded mean 18.5, median 15. 66 of 2000 proofs contribute no matched pair (median length 8 against 12).
- Share that are tree edges: included 60.0%, excluded 86.2%.

By goal-similarity bin (target-token Jaccard of the two goals):

| bin | adjacent pairs | share of adjacent | coverage | switch rate | share of excluded |
|---|---|---|---|---|---|
| [0.00, 0.25) | 5478 | 19.2% | 75.3% | 0.194 | 9.2% |
| [0.25, 0.50) | 5825 | 20.4% | 55.6% | 0.157 | 17.6% |
| [0.50, 0.75) | 5858 | 20.5% | 39.4% | 0.136 | 24.2% |
| [0.75, 1.00) | 3349 | 11.7% | 33.0% | 0.118 | 15.3% |
| identical target | 8025 | 28.1% | 38.3% | 0.138 | 33.7% |

By Mathlib folder (largest ten; all in `coverage_folders.csv`):

| folder | adjacent pairs | coverage | share of included | share of excluded | switch rate included | switch rate excluded |
|---|---|---|---|---|---|---|
| MeasureTheory | 7474 | 51.2% | 27.7% | 24.8% | 0.105 | 0.103 |
| RingTheory | 4311 | 46.9% | 14.6% | 15.6% | 0.130 | 0.121 |
| NumberTheory | 4047 | 50.2% | 14.7% | 13.7% | 0.178 | 0.179 |
| Data | 2374 | 48.1% | 8.2% | 8.4% | 0.194 | 0.173 |
| Analysis | 2257 | 50.8% | 8.3% | 7.6% | 0.349 | 0.290 |
| CategoryTheory | 1935 | 44.5% | 6.2% | 7.3% | 0.005 | 0.007 |
| Topology | 1907 | 40.1% | 5.5% | 7.8% | 0.173 | 0.143 |
| Algebra | 1785 | 47.7% | 6.1% | 6.4% | 0.220 | 0.168 |
| Combinatorics | 638 | 51.4% | 2.4% | 2.1% | 0.180 | 0.155 |
| AlgebraicTopology | 428 | 57.0% | 1.8% | 1.3% | 0.135 | 0.038 |

Run time 2.6 minutes.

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

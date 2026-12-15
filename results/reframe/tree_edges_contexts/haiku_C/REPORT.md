# Goal-tree edge types, a relabel null and linearisations

Inputs: `Haiku labels, context C, written under both judge names by markov_lean.tree_edges_contexts`, `data/repro/pilot_steps.parquet`. 128559 tactic steps of 8423 pilot proofs; 30763 consensus-labelled steps in 2114 proofs with two or more labelled steps. 500 bootstrap resamples over proofs, 50 relabel permutations per grouping, 10 random topological orders, seed 0.

Command:

```
PYTHONPATH=src python -m markov_lean.tree_edges --labels Haiku labels, context C, written under both judge names by markov_lean.tree_edges_contexts --steps data/repro/pilot_steps.parquet --out results/reframe/tree_edges_contexts/haiku_C --n-boot 500 --n-perm 50 --n-topo 10 --seed 0
```

## Headline

- Tree edges (A and B, 26209 pairs) switch area at a rate of 0.134 [0.124, 0.144]; their matched ratio against pairs 3-10 tree edges apart is 0.964 [0.911, 1.026], calibrated by the goal-only classifier 0.961 [0.856, 1.063].
- Matched ratio by edge type: A 0.971 [0.901, 1.052], B 0.955 [0.879, 1.037], C 1.003 [0.923, 1.078], D 0.993 [0.985, 1.002], E 1.004 [0.992, 1.014]; trace-adjacent pairs that are not tree edges (F) 1.032 [0.995, 1.070], with raw switch rate 0.174 against 0.134 on tree edges.
- At the same tree distance, proof and goal-similarity cell, pairs on one branch switch 0.981 [0.940, 1.029] times as often as pairs on different branches.
- Goal-preserving relabel null (labels permuted within proof, tree depth and similarity bin; 27.5% of labelled steps can move, 2.3% change label per permutation): the tree-edge ratio is 0.964 against a null mean of 0.961 (range of the middle 95% of 50 permutations [0.947, 0.985]; observed over null 1.003 [0.977, 1.028]). The trace ratio is 1.022 against 1.010 [0.987, 1.027].
- Linearisations: rho_wp is 1.022 [0.979, 1.068] on the LeanDojo trace, 0.996 [0.961, 1.038] author depth-first, 1.023 [0.986, 1.065] depth-first largest subtree first, 0.992 [0.965, 1.020] breadth-first and 0.991 [0.970, 1.011] for random topological orders (draws spread [0.958, 1.016]); the share of adjacent pairs that are tree edges is 73.4%, 74.6%, 74.9%, 38.4%, 55.0% in the same order, while the tree-edge ratio is 0.964 under every order.
- Headline coverage: of 28649 adjacent labelled trace pairs, 13822 (48.2%) enter rho_wp and 14827 (51.8% [50.6%, 52.9%]) do not. Excluded pairs switch at 0.134 [0.125, 0.145] against 0.151 [0.139, 0.163] for included pairs, and sit in shorter proofs (median 15 against 20 labelled steps).

## Reading

- Area coherence sits on the tree edges. A step and its parent goal switch area at 0.964 times the rate of matched pairs 3-10 edges apart, whether the parent made one goal or several. Siblings are much closer to the reference (1.003 [0.923, 1.078]; calibrated 1.025), and so are trace neighbours that are not tree edges (1.032 [0.995, 1.070]). At equal tree distance, pairs on one branch and pairs on different branches differ little for the judges (0.981 [0.940, 1.029]); the goal-only classifier finds same-branch pairs less coherent (1.042), so the calibrated contrast is 0.941 [0.849, 1.041].
- The goal-preserving relabel null moves few labels: holding tree depth and similarity bin fixed, 27.5% of labelled steps share a group with another step and 2.3% of labels change per permutation (with depth alone 58.6% and 5.8%). It therefore keeps much of the observed structure (null mean 0.961), and the observed tree-edge ratio 0.964 lies below all 50 permutations. Free shuffles within the proof give a null mean of 0.999.
- The trace ratio depends on how the tree is written down: from 0.991 (random topological order) to 1.023 (depth-first, largest subtree first), while the tree-edge ratio is the same 0.964 under every order. The share of adjacent pairs that are tree edges does not by itself set the trace ratio: breadth-first has 38.4% tree edges and 0.992, depth-first with the largest subtree first 74.9% and 1.023.
- The headline estimate uses 48.2% of the adjacent trace pairs. The excluded pairs are mostly tree edges (86.0% against 59.9%), have more similar goals (identical-target pairs are 33.8% of them, with coverage 37.9%), switch less often (0.134 against 0.151) and come from shorter proofs; across the ten largest Mathlib folders coverage ranges from 39.9% to 56.9%.

## 1. Edge types

26209 tree edges between labelled steps; 183216 reference pairs (3-10 tree edges apart); 28649 trace-adjacent labelled pairs. 2398 pairs are one edge apart in the labelled tree only through a step that no rule linked; they are in no type. Every ratio below is against the same reference pairs, matched within proof and goal-similarity cell; the last row instead compares type D with type E inside the same proof, cell and tree distance.

| type | relation | pairs | proofs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|---|
| A | continuation (parent made one goal) | 17439 | 2030 | 0.133 [0.123, 0.143] | 6256 (35.9%) | 0.971 [0.901, 1.052] | 0.973 | 0.998 [0.873, 1.130] |
| B | split (parent made several goals) | 8770 | 1756 | 0.136 [0.125, 0.148] | 3975 (45.3%) | 0.955 [0.879, 1.037] | 1.043 | 0.916 [0.782, 1.073] |
| C | siblings | 5964 | 1738 | 0.155 [0.136, 0.174] | 3653 (61.3%) | 1.003 [0.923, 1.078] | 0.978 | 1.025 [0.874, 1.209] |
| D | same branch, 2-10 edges apart | 127917 | 2000 | 0.168 [0.153, 0.183] | 120141 (93.9%) | 0.993 [0.985, 1.002] | 1.004 | 0.989 [0.968, 1.007] |
| E | different branches, 3-10 edges apart | 81072 | 1715 | 0.179 [0.160, 0.199] | 81072 (100.0%) | 1.004 [0.992, 1.014] | 0.992 | 1.012 [0.988, 1.040] |
| F | trace-adjacent, not a tree edge | 7620 | 1956 | 0.174 [0.159, 0.187] | 6205 (81.4%) | 1.032 [0.995, 1.070] | 0.992 | 1.040 [0.976, 1.106] |
| A+B | tree edges (A and B) | 26209 | 2057 | 0.134 [0.124, 0.144] | 10231 (39.0%) | 0.964 [0.911, 1.026] | 1.003 | 0.961 [0.856, 1.063] |
| D vs E | same branch against different branches, same tree distance | 102144 | 1999 | 0.173 [0.156, 0.190] | 30310 (29.7%) | 0.981 [0.940, 1.029] | 1.042 | 0.941 [0.849, 1.041] |

## 2. Goal-preserving relabel null

Labels are permuted inside each proof among labelled steps of one group; goals, tree and the proof's area counts stay fixed. 'Observed over null' divides the observed ratio by the ratio of the permutation-averaged parts, with a proof bootstrap interval.

| grouping | steps that can move | labels changed per permutation | statistic | observed [95% CI] | null mean | middle 95% of permutations | observed over null [95% CI] | permutations at or below observed |
|---|---|---|---|---|---|---|---|---|
| tree depth and similarity bin | 27.5% | 2.3% | tree edges | 0.964 [0.911, 1.026] | 0.961 | [0.947, 0.985] | 1.003 [0.977, 1.028] | 62.0% |
| tree depth and similarity bin | 27.5% | 2.3% | trace (rho_wp) | 1.022 [0.979, 1.068] | 1.010 | [0.987, 1.027] | 1.012 [0.992, 1.033] | 90.0% |
| tree depth only | 58.6% | 5.8% | tree edges | 0.964 [0.911, 1.026] | 0.966 | [0.927, 0.994] | 0.998 [0.959, 1.037] | 38.0% |
| tree depth only | 58.6% | 5.8% | trace (rho_wp) | 1.022 [0.979, 1.068] | 1.005 | [0.976, 1.035] | 1.017 [0.990, 1.047] | 84.0% |
| similarity bin only | 86.6% | 10.7% | tree edges | 0.964 [0.911, 1.026] | 1.024 | [0.978, 1.070] | 0.942 [0.891, 1.003] | 0.0% |
| similarity bin only | 86.6% | 10.7% | trace (rho_wp) | 1.022 [0.979, 1.068] | 1.013 | [0.986, 1.040] | 1.009 [0.970, 1.054] | 66.0% |
| whole proof | 100.0% | 15.5% | tree edges | 0.964 [0.911, 1.026] | 0.999 | [0.958, 1.050] | 0.966 [0.910, 1.027] | 6.0% |
| whole proof | 100.0% | 15.5% | trace (rho_wp) | 1.022 [0.979, 1.068] | 0.997 | [0.966, 1.038] | 1.025 [0.981, 1.070] | 88.0% |

## 3. Strata of the tree-edge ratio

| stratum | bin | pairs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|
| child subtree size | 1 (leaf) | 6154 | 0.143 [0.133, 0.155] | 2242 (36.4%) | 0.971 [0.868, 1.073] | 1.154 | 0.841 [0.689, 0.996] |
| child subtree size | 2-3 | 6765 | 0.134 [0.122, 0.145] | 2671 (39.5%) | 0.974 [0.895, 1.066] | 0.972 | 1.002 [0.845, 1.209] |
| child subtree size | 4-9 | 8032 | 0.124 [0.112, 0.134] | 2966 (36.9%) | 0.925 [0.825, 1.028] | 0.920 | 1.006 [0.841, 1.202] |
| child subtree size | 10 or more | 5258 | 0.138 [0.120, 0.156] | 2352 (44.7%) | 0.996 [0.871, 1.131] | 1.027 | 0.970 [0.743, 1.214] |
| proof length | tertile 1 (2-10 labelled steps, 885 proofs) | 5601 | 0.123 [0.108, 0.140] | 1312 (23.4%) | 0.877 [0.765, 1.015] | 1.168 | 0.750 [0.599, 0.937] |
| proof length | tertile 2 (11-15 labelled steps, 589 proofs) | 6358 | 0.137 [0.120, 0.157] | 1975 (31.1%) | 0.933 [0.841, 1.043] | 0.980 | 0.952 [0.806, 1.133] |
| proof length | tertile 3 (16-48 labelled steps, 640 proofs) | 14250 | 0.137 [0.121, 0.151] | 6944 (48.7%) | 0.992 [0.912, 1.079] | 0.965 | 1.028 [0.885, 1.200] |

## 4. Linearisations

The tree-edge ratio does not depend on the order: 0.964 [0.911, 1.026] under every row. Random topological orders: 10 draws; their row averages the per-proof parts over draws, and the spread of single draws is [0.958, 1.016].

| order | rho_wp [95% CI] | minus trace [95% CI] | adjacent switch rate [95% CI] | adjacent pairs that are tree edges [95% CI] | classifier rho_wp | calibrated [95% CI] |
|---|---|---|---|---|---|---|
| LeanDojo trace (the paper's) | 1.022 [0.979, 1.068] | +0.000 [0.000, 0.000] | 0.1423 [0.1330, 0.1524] | 73.4% [72.8%, 74.1%] | 0.966 | 1.059 [0.986, 1.137] |
| author depth-first | 0.996 [0.961, 1.038] | -0.026 [-0.054, 0.006] | 0.1429 [0.1336, 0.1529] | 74.6% [74.0%, 75.3%] | 1.008 | 0.988 [0.920, 1.051] |
| depth-first, largest subtree first | 1.023 [0.986, 1.065] | +0.001 [-0.032, 0.034] | 0.1428 [0.1334, 0.1531] | 74.9% [74.3%, 75.6%] | 0.986 | 1.038 [0.970, 1.110] |
| breadth-first | 0.992 [0.965, 1.020] | -0.030 [-0.075, 0.013] | 0.1510 [0.1394, 0.1617] | 38.4% [37.3%, 39.7%] | 0.969 | 1.024 [0.974, 1.082] |
| random topological order | 0.991 [0.970, 1.011] | -0.031 [-0.065, 0.006] | 0.1482 [0.1375, 0.1585] | 55.0% [54.2%, 56.1%] | 0.976 | 1.015 [0.978, 1.055] |

## 5. Matched-pair coverage of the headline (trace order, lag 1)

- Adjacent consensus-labelled trace pairs: 28649.
- Enter the matched estimate (their proof-and-cell stratum also holds a pair 3-10 positions apart): 13822; excluded 14827 (51.8% [50.6%, 52.9%]).
- Raw switch rate: included 0.151 [0.139, 0.163], excluded 0.134 [0.125, 0.145], difference -0.017 [-0.027, -0.006].
- Proof length (labelled steps) of the pair's proof: included mean 23.5, median 20; excluded mean 18.4, median 15. 181 of 2114 proofs contribute no matched pair (median length 2 against 12).
- Share that are tree edges: included 59.9%, excluded 86.0%.

By goal-similarity bin (target-token Jaccard of the two goals):

| bin | adjacent pairs | share of adjacent | coverage | switch rate | share of excluded |
|---|---|---|---|---|---|
| [0.00, 0.25) | 5510 | 19.2% | 74.8% | 0.186 | 9.4% |
| [0.25, 0.50) | 5848 | 20.4% | 55.4% | 0.149 | 17.6% |
| [0.50, 0.75) | 5878 | 20.5% | 39.2% | 0.128 | 24.1% |
| [0.75, 1.00) | 3356 | 11.7% | 32.9% | 0.124 | 15.2% |
| identical target | 8057 | 28.1% | 37.9% | 0.126 | 33.8% |

By Mathlib folder (largest ten; all in `coverage_folders.csv`):

| folder | adjacent pairs | coverage | share of included | share of excluded | switch rate included | switch rate excluded |
|---|---|---|---|---|---|---|
| MeasureTheory | 7482 | 50.9% | 27.6% | 24.8% | 0.101 | 0.095 |
| RingTheory | 4320 | 46.8% | 14.6% | 15.5% | 0.124 | 0.122 |
| NumberTheory | 4049 | 50.2% | 14.7% | 13.6% | 0.172 | 0.167 |
| Data | 2380 | 47.9% | 8.2% | 8.4% | 0.193 | 0.162 |
| Analysis | 2267 | 50.6% | 8.3% | 7.6% | 0.327 | 0.261 |
| CategoryTheory | 1941 | 44.5% | 6.2% | 7.3% | 0.010 | 0.007 |
| Topology | 1917 | 39.9% | 5.5% | 7.8% | 0.169 | 0.136 |
| Algebra | 1796 | 47.4% | 6.2% | 6.4% | 0.201 | 0.170 |
| Combinatorics | 640 | 51.2% | 2.4% | 2.1% | 0.146 | 0.151 |
| AlgebraicTopology | 429 | 56.9% | 1.8% | 1.2% | 0.131 | 0.043 |

Run time 3.6 minutes.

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

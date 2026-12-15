# Goal-tree edge types, a relabel null and linearisations

Inputs: `Haiku labels, context C, 2,000-proof set, written under both judge names by markov_lean.tree_edges_contexts --set de`, `data/repro/pilot_steps.parquet`. 128559 tactic steps of 8423 pilot proofs; 30535 consensus-labelled steps in 2000 proofs with two or more labelled steps. 500 bootstrap resamples over proofs, 50 relabel permutations per grouping, 10 random topological orders, seed 0.

Command:

```
PYTHONPATH=src python -m markov_lean.tree_edges --labels Haiku labels, context C, 2,000-proof set, written under both judge names by markov_lean.tree_edges_contexts --set de --steps data/repro/pilot_steps.parquet --out results/reframe/tree_edges_contexts_de/haiku_C --n-boot 500 --n-perm 50 --n-topo 10 --seed 0
```

## Headline

- Tree edges (A and B, 26151 pairs) switch area at a rate of 0.134 [0.124, 0.142]; their matched ratio against pairs 3-10 tree edges apart is 0.964 [0.909, 1.039], calibrated by the goal-only classifier 0.973 [0.869, 1.098].
- Matched ratio by edge type: A 0.971 [0.908, 1.052], B 0.955 [0.876, 1.049], C 1.000 [0.916, 1.071], D 0.993 [0.984, 1.003], E 1.004 [0.991, 1.015]; trace-adjacent pairs that are not tree edges (F) 1.032 [0.989, 1.067], with raw switch rate 0.174 against 0.134 on tree edges.
- At the same tree distance, proof and goal-similarity cell, pairs on one branch switch 0.979 [0.929, 1.034] times as often as pairs on different branches.
- Goal-preserving relabel null (labels permuted within proof, tree depth and similarity bin; 27.4% of labelled steps can move, 2.3% change label per permutation): the tree-edge ratio is 0.964 against a null mean of 0.966 (range of the middle 95% of 50 permutations [0.945, 0.988]; observed over null 0.998 [0.973, 1.024]). The trace ratio is 1.022 against 1.010 [0.994, 1.028].
- Linearisations: rho_wp is 1.022 [0.983, 1.066] on the LeanDojo trace, 0.996 [0.957, 1.039] author depth-first, 1.023 [0.983, 1.069] depth-first largest subtree first, 0.991 [0.962, 1.018] breadth-first and 0.991 [0.969, 1.011] for random topological orders (draws spread [0.979, 1.005]); the share of adjacent pairs that are tree edges is 73.5%, 74.7%, 75.0%, 38.3%, 55.1% in the same order, while the tree-edge ratio is 0.964 under every order.
- Headline coverage: of 28535 adjacent labelled trace pairs, 13843 (48.5%) enter rho_wp and 14692 (51.5% [50.4%, 52.5%]) do not. Excluded pairs switch at 0.134 [0.124, 0.143] against 0.151 [0.138, 0.163] for included pairs, and sit in shorter proofs (median 15 against 20 labelled steps).

## Reading

- Area coherence sits on the tree edges. A step and its parent goal switch area at 0.964 times the rate of matched pairs 3-10 edges apart, whether the parent made one goal or several. Siblings are much closer to the reference (1.000 [0.916, 1.071]; calibrated 1.085), and so are trace neighbours that are not tree edges (1.032 [0.989, 1.067]). At equal tree distance, pairs on one branch and pairs on different branches differ little for the judges (0.979 [0.929, 1.034]); the goal-only classifier finds same-branch pairs less coherent (1.074), so the calibrated contrast is 0.912 [0.820, 1.018].
- The goal-preserving relabel null moves few labels: holding tree depth and similarity bin fixed, 27.4% of labelled steps share a group with another step and 2.3% of labels change per permutation (with depth alone 58.8% and 5.8%). It therefore keeps much of the observed structure (null mean 0.966), and the observed tree-edge ratio 0.964 lies below all 50 permutations. Free shuffles within the proof give a null mean of 1.003.
- The trace ratio depends on how the tree is written down: from 0.991 (random topological order) to 1.023 (depth-first, largest subtree first), while the tree-edge ratio is the same 0.964 under every order. The share of adjacent pairs that are tree edges does not by itself set the trace ratio: breadth-first has 38.3% tree edges and 0.991, depth-first with the largest subtree first 75.0% and 1.023.
- The headline estimate uses 48.5% of the adjacent trace pairs. The excluded pairs are mostly tree edges (86.2% against 60.0%), have more similar goals (identical-target pairs are 33.7% of them, with coverage 38.3%), switch less often (0.134 against 0.151) and come from shorter proofs; across the ten largest Mathlib folders coverage ranges from 40.1% to 57.0%.

## 1. Edge types

26151 tree edges between labelled steps; 183216 reference pairs (3-10 tree edges apart); 28535 trace-adjacent labelled pairs. 2384 pairs are one edge apart in the labelled tree only through a step that no rule linked; they are in no type. Every ratio below is against the same reference pairs, matched within proof and goal-similarity cell; the last row instead compares type D with type E inside the same proof, cell and tree distance.

| type | relation | pairs | proofs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|---|
| A | continuation (parent made one goal) | 17404 | 1995 | 0.133 [0.122, 0.142] | 6270 (36.0%) | 0.971 [0.908, 1.052] | 1.005 | 0.966 [0.845, 1.145] |
| B | split (parent made several goals) | 8747 | 1733 | 0.136 [0.123, 0.148] | 3983 (45.5%) | 0.955 [0.876, 1.049] | 0.973 | 0.982 [0.821, 1.168] |
| C | siblings | 5964 | 1738 | 0.155 [0.138, 0.174] | 3656 (61.3%) | 1.000 [0.916, 1.071] | 0.922 | 1.085 [0.922, 1.265] |
| D | same branch, 2-10 edges apart | 127917 | 2000 | 0.168 [0.154, 0.183] | 120146 (93.9%) | 0.993 [0.984, 1.003] | 1.008 | 0.985 [0.967, 1.006] |
| E | different branches, 3-10 edges apart | 81072 | 1715 | 0.179 [0.160, 0.198] | 81072 (100.0%) | 1.004 [0.991, 1.015] | 0.989 | 1.014 [0.988, 1.039] |
| F | trace-adjacent, not a tree edge | 7564 | 1900 | 0.174 [0.160, 0.188] | 6207 (82.1%) | 1.032 [0.989, 1.067] | 0.975 | 1.058 [0.988, 1.127] |
| A+B | tree edges (A and B) | 26151 | 1999 | 0.134 [0.124, 0.142] | 10253 (39.2%) | 0.964 [0.909, 1.039] | 0.991 | 0.973 [0.869, 1.098] |
| D vs E | same branch against different branches, same tree distance | 102144 | 1999 | 0.173 [0.157, 0.189] | 30312 (29.7%) | 0.979 [0.929, 1.034] | 1.074 | 0.912 [0.820, 1.018] |

## 2. Goal-preserving relabel null

Labels are permuted inside each proof among labelled steps of one group; goals, tree and the proof's area counts stay fixed. 'Observed over null' divides the observed ratio by the ratio of the permutation-averaged parts, with a proof bootstrap interval.

| grouping | steps that can move | labels changed per permutation | statistic | observed [95% CI] | null mean | middle 95% of permutations | observed over null [95% CI] | permutations at or below observed |
|---|---|---|---|---|---|---|---|---|
| tree depth and similarity bin | 27.4% | 2.3% | tree edges | 0.964 [0.909, 1.039] | 0.966 | [0.945, 0.988] | 0.998 [0.973, 1.024] | 44.0% |
| tree depth and similarity bin | 27.4% | 2.3% | trace (rho_wp) | 1.022 [0.983, 1.066] | 1.010 | [0.994, 1.028] | 1.012 [0.988, 1.033] | 92.0% |
| tree depth only | 58.8% | 5.8% | tree edges | 0.964 [0.909, 1.039] | 0.972 | [0.941, 1.007] | 0.992 [0.954, 1.031] | 26.0% |
| tree depth only | 58.8% | 5.8% | trace (rho_wp) | 1.022 [0.983, 1.066] | 1.010 | [0.982, 1.036] | 1.012 [0.982, 1.042] | 76.0% |
| similarity bin only | 87.0% | 10.8% | tree edges | 0.964 [0.909, 1.039] | 1.026 | [0.981, 1.074] | 0.940 [0.891, 1.005] | 2.0% |
| similarity bin only | 87.0% | 10.8% | trace (rho_wp) | 1.022 [0.983, 1.066] | 1.014 | [0.980, 1.045] | 1.008 [0.972, 1.046] | 60.0% |
| whole proof | 100.0% | 15.6% | tree edges | 0.964 [0.909, 1.039] | 1.003 | [0.946, 1.050] | 0.961 [0.904, 1.035] | 8.0% |
| whole proof | 100.0% | 15.6% | trace (rho_wp) | 1.022 [0.983, 1.066] | 1.003 | [0.965, 1.049] | 1.019 [0.977, 1.063] | 82.0% |

## 3. Strata of the tree-edge ratio

| stratum | bin | pairs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|
| child subtree size | 1 (leaf) | 6096 | 0.143 [0.130, 0.154] | 2246 (36.8%) | 0.971 [0.875, 1.092] | 1.084 | 0.895 [0.720, 1.091] |
| child subtree size | 2-3 | 6765 | 0.134 [0.122, 0.146] | 2674 (39.5%) | 0.973 [0.906, 1.070] | 0.927 | 1.050 [0.847, 1.275] |
| child subtree size | 4-9 | 8032 | 0.124 [0.113, 0.135] | 2969 (37.0%) | 0.924 [0.838, 1.031] | 0.956 | 0.967 [0.823, 1.176] |
| child subtree size | 10 or more | 5258 | 0.138 [0.121, 0.155] | 2364 (45.0%) | 0.998 [0.869, 1.154] | 1.035 | 0.964 [0.755, 1.229] |
| proof length | tertile 1 (8-10 labelled steps, 771 proofs) | 5543 | 0.122 [0.107, 0.137] | 1311 (23.7%) | 0.876 [0.758, 0.992] | 1.146 | 0.764 [0.598, 0.952] |
| proof length | tertile 2 (11-15 labelled steps, 589 proofs) | 6358 | 0.137 [0.120, 0.152] | 1974 (31.0%) | 0.932 [0.828, 1.053] | 0.966 | 0.965 [0.809, 1.159] |
| proof length | tertile 3 (16-48 labelled steps, 640 proofs) | 14250 | 0.137 [0.121, 0.150] | 6968 (48.9%) | 0.992 [0.913, 1.083] | 0.958 | 1.036 [0.880, 1.237] |

## 4. Linearisations

The tree-edge ratio does not depend on the order: 0.964 [0.909, 1.039] under every row. Random topological orders: 10 draws; their row averages the per-proof parts over draws, and the spread of single draws is [0.979, 1.005].

| order | rho_wp [95% CI] | minus trace [95% CI] | adjacent switch rate [95% CI] | adjacent pairs that are tree edges [95% CI] | classifier rho_wp | calibrated [95% CI] |
|---|---|---|---|---|---|---|
| LeanDojo trace (the paper's) | 1.022 [0.983, 1.066] | +0.000 [0.000, 0.000] | 0.1420 [0.1316, 0.1509] | 73.5% [72.9%, 74.1%] | 0.959 | 1.066 [0.988, 1.144] |
| author depth-first | 0.996 [0.957, 1.039] | -0.026 [-0.057, 0.004] | 0.1426 [0.1323, 0.1518] | 74.7% [74.1%, 75.3%] | 0.981 | 1.016 [0.950, 1.097] |
| depth-first, largest subtree first | 1.023 [0.983, 1.069] | +0.001 [-0.031, 0.032] | 0.1426 [0.1321, 0.1514] | 75.0% [74.4%, 75.6%] | 0.958 | 1.069 [0.999, 1.151] |
| breadth-first | 0.991 [0.962, 1.018] | -0.031 [-0.073, 0.014] | 0.1508 [0.1392, 0.1617] | 38.3% [37.1%, 39.5%] | 0.968 | 1.024 [0.974, 1.078] |
| random topological order | 0.991 [0.969, 1.011] | -0.032 [-0.071, 0.004] | 0.1481 [0.1370, 0.1582] | 55.1% [54.2%, 56.0%] | 0.967 | 1.025 [0.983, 1.066] |

## 5. Matched-pair coverage of the headline (trace order, lag 1)

- Adjacent consensus-labelled trace pairs: 28535.
- Enter the matched estimate (their proof-and-cell stratum also holds a pair 3-10 positions apart): 13843; excluded 14692 (51.5% [50.4%, 52.5%]).
- Raw switch rate: included 0.151 [0.138, 0.163], excluded 0.134 [0.124, 0.143], difference -0.017 [-0.027, -0.006].
- Proof length (labelled steps) of the pair's proof: included mean 23.5, median 20; excluded mean 18.5, median 15. 66 of 2000 proofs contribute no matched pair (median length 8 against 12).
- Share that are tree edges: included 60.0%, excluded 86.2%.

By goal-similarity bin (target-token Jaccard of the two goals):

| bin | adjacent pairs | share of adjacent | coverage | switch rate | share of excluded |
|---|---|---|---|---|---|
| [0.00, 0.25) | 5478 | 19.2% | 75.3% | 0.186 | 9.2% |
| [0.25, 0.50) | 5825 | 20.4% | 55.6% | 0.148 | 17.6% |
| [0.50, 0.75) | 5858 | 20.5% | 39.4% | 0.128 | 24.2% |
| [0.75, 1.00) | 3349 | 11.7% | 33.0% | 0.123 | 15.3% |
| identical target | 8025 | 28.1% | 38.3% | 0.126 | 33.7% |

By Mathlib folder (largest ten; all in `coverage_folders.csv`):

| folder | adjacent pairs | coverage | share of included | share of excluded | switch rate included | switch rate excluded |
|---|---|---|---|---|---|---|
| MeasureTheory | 7474 | 51.2% | 27.7% | 24.8% | 0.100 | 0.095 |
| RingTheory | 4311 | 46.9% | 14.6% | 15.6% | 0.124 | 0.122 |
| NumberTheory | 4047 | 50.2% | 14.7% | 13.7% | 0.172 | 0.166 |
| Data | 2374 | 48.1% | 8.2% | 8.4% | 0.193 | 0.163 |
| Analysis | 2257 | 50.8% | 8.3% | 7.6% | 0.327 | 0.260 |
| CategoryTheory | 1935 | 44.5% | 6.2% | 7.3% | 0.010 | 0.007 |
| Topology | 1907 | 40.1% | 5.5% | 7.8% | 0.169 | 0.135 |
| Algebra | 1785 | 47.7% | 6.1% | 6.4% | 0.201 | 0.169 |
| Combinatorics | 638 | 51.4% | 2.4% | 2.1% | 0.146 | 0.152 |
| AlgebraicTopology | 428 | 57.0% | 1.8% | 1.3% | 0.131 | 0.043 |

Run time 2.2 minutes.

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

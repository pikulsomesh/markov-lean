# Goal-tree edge types, a relabel null and linearisations

Inputs: `Haiku labels, context B, written under both judge names by markov_lean.tree_edges_contexts`, `data/repro/pilot_steps.parquet`. 128559 tactic steps of 8423 pilot proofs; 30763 consensus-labelled steps in 2114 proofs with two or more labelled steps. 500 bootstrap resamples over proofs, 50 relabel permutations per grouping, 10 random topological orders, seed 0.

Command:

```
PYTHONPATH=src python -m markov_lean.tree_edges --labels Haiku labels, context B, written under both judge names by markov_lean.tree_edges_contexts --steps data/repro/pilot_steps.parquet --out results/reframe/tree_edges_contexts/haiku_B --n-boot 500 --n-perm 50 --n-topo 10 --seed 0
```

## Headline

- Tree edges (A and B, 26209 pairs) switch area at a rate of 0.142 [0.133, 0.151]; their matched ratio against pairs 3-10 tree edges apart is 0.918 [0.869, 0.970], calibrated by the goal-only classifier 0.943 [0.837, 1.048].
- Matched ratio by edge type: A 0.941 [0.875, 1.010], B 0.885 [0.811, 0.965], C 1.043 [0.946, 1.170], D 0.986 [0.977, 0.995], E 1.010 [1.000, 1.020]; trace-adjacent pairs that are not tree edges (F) 1.004 [0.963, 1.043], with raw switch rate 0.183 against 0.142 on tree edges.
- At the same tree distance, proof and goal-similarity cell, pairs on one branch switch 0.965 [0.920, 1.016] times as often as pairs on different branches.
- Goal-preserving relabel null (labels permuted within proof, tree depth and similarity bin; 27.5% of labelled steps can move, 2.5% change label per permutation): the tree-edge ratio is 0.918 against a null mean of 0.942 (range of the middle 95% of 50 permutations [0.915, 0.966]; observed over null 0.974 [0.948, 1.000]). The trace ratio is 0.989 against 0.978 [0.958, 0.996].
- Linearisations: rho_wp is 0.989 [0.951, 1.031] on the LeanDojo trace, 1.009 [0.971, 1.050] author depth-first, 1.005 [0.969, 1.048] depth-first largest subtree first, 1.000 [0.971, 1.032] breadth-first and 0.990 [0.970, 1.009] for random topological orders (draws spread [0.965, 1.004]); the share of adjacent pairs that are tree edges is 73.4%, 74.6%, 74.9%, 38.4%, 55.0% in the same order, while the tree-edge ratio is 0.918 under every order.
- Headline coverage: of 28649 adjacent labelled trace pairs, 13822 (48.2%) enter rho_wp and 14827 (51.8% [50.6%, 52.9%]) do not. Excluded pairs switch at 0.145 [0.134, 0.154] against 0.161 [0.149, 0.172] for included pairs, and sit in shorter proofs (median 15 against 20 labelled steps).

## Reading

- Area coherence sits on the tree edges. A step and its parent goal switch area at 0.918 times the rate of matched pairs 3-10 edges apart, whether the parent made one goal or several. Siblings are much closer to the reference (1.043 [0.946, 1.170]; calibrated 1.109), and so are trace neighbours that are not tree edges (1.004 [0.963, 1.043]). At equal tree distance, pairs on one branch and pairs on different branches differ little for the judges (0.965 [0.920, 1.016]); the goal-only classifier finds same-branch pairs less coherent (1.024), so the calibrated contrast is 0.942 [0.860, 1.054].
- The goal-preserving relabel null moves few labels: holding tree depth and similarity bin fixed, 27.5% of labelled steps share a group with another step and 2.5% of labels change per permutation (with depth alone 58.6% and 6.1%). It therefore keeps much of the observed structure (null mean 0.942), and the observed tree-edge ratio 0.918 lies below all 50 permutations. Free shuffles within the proof give a null mean of 0.997.
- The trace ratio depends on how the tree is written down: from 0.989 (LeanDojo trace (the paper's)) to 1.009 (author depth-first), while the tree-edge ratio is the same 0.918 under every order. The share of adjacent pairs that are tree edges does not by itself set the trace ratio: breadth-first has 38.4% tree edges and 1.000, depth-first with the largest subtree first 74.9% and 1.005.
- The headline estimate uses 48.2% of the adjacent trace pairs. The excluded pairs are mostly tree edges (86.0% against 59.9%), have more similar goals (identical-target pairs are 33.8% of them, with coverage 37.9%), switch less often (0.145 against 0.161) and come from shorter proofs; across the ten largest Mathlib folders coverage ranges from 39.9% to 56.9%.

## 1. Edge types

26209 tree edges between labelled steps; 183216 reference pairs (3-10 tree edges apart); 28649 trace-adjacent labelled pairs. 2398 pairs are one edge apart in the labelled tree only through a step that no rule linked; they are in no type. Every ratio below is against the same reference pairs, matched within proof and goal-similarity cell; the last row instead compares type D with type E inside the same proof, cell and tree distance.

| type | relation | pairs | proofs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|---|
| A | continuation (parent made one goal) | 17439 | 2030 | 0.142 [0.132, 0.151] | 6256 (35.9%) | 0.941 [0.875, 1.010] | 0.912 | 1.031 [0.881, 1.221] |
| B | split (parent made several goals) | 8770 | 1756 | 0.142 [0.130, 0.154] | 3975 (45.3%) | 0.885 [0.811, 0.965] | 1.045 | 0.847 [0.733, 0.977] |
| C | siblings | 5964 | 1738 | 0.158 [0.143, 0.175] | 3653 (61.3%) | 1.043 [0.946, 1.170] | 0.941 | 1.109 [0.952, 1.297] |
| D | same branch, 2-10 edges apart | 127917 | 2000 | 0.175 [0.161, 0.188] | 120141 (93.9%) | 0.986 [0.977, 0.995] | 1.002 | 0.984 [0.964, 1.007] |
| E | different branches, 3-10 edges apart | 81072 | 1715 | 0.191 [0.172, 0.211] | 81072 (100.0%) | 1.010 [1.000, 1.020] | 0.995 | 1.015 [0.988, 1.040] |
| F | trace-adjacent, not a tree edge | 7620 | 1956 | 0.183 [0.169, 0.197] | 6205 (81.4%) | 1.004 [0.963, 1.043] | 0.986 | 1.018 [0.949, 1.091] |
| A+B | tree edges (A and B) | 26209 | 2057 | 0.142 [0.133, 0.151] | 10231 (39.0%) | 0.918 [0.869, 0.970] | 0.973 | 0.943 [0.837, 1.048] |
| D vs E | same branch against different branches, same tree distance | 102144 | 1999 | 0.179 [0.164, 0.193] | 30310 (29.7%) | 0.965 [0.920, 1.016] | 1.024 | 0.942 [0.860, 1.054] |

## 2. Goal-preserving relabel null

Labels are permuted inside each proof among labelled steps of one group; goals, tree and the proof's area counts stay fixed. 'Observed over null' divides the observed ratio by the ratio of the permutation-averaged parts, with a proof bootstrap interval.

| grouping | steps that can move | labels changed per permutation | statistic | observed [95% CI] | null mean | middle 95% of permutations | observed over null [95% CI] | permutations at or below observed |
|---|---|---|---|---|---|---|---|---|
| tree depth and similarity bin | 27.5% | 2.5% | tree edges | 0.918 [0.869, 0.970] | 0.942 | [0.915, 0.966] | 0.974 [0.948, 1.000] | 6.0% |
| tree depth and similarity bin | 27.5% | 2.5% | trace (rho_wp) | 0.989 [0.951, 1.031] | 0.978 | [0.958, 0.996] | 1.011 [0.990, 1.033] | 88.0% |
| tree depth only | 58.6% | 6.1% | tree edges | 0.918 [0.869, 0.970] | 0.934 | [0.902, 0.968] | 0.982 [0.946, 1.022] | 20.0% |
| tree depth only | 58.6% | 6.1% | trace (rho_wp) | 0.989 [0.951, 1.031] | 0.971 | [0.944, 1.001] | 1.018 [0.991, 1.050] | 90.0% |
| similarity bin only | 86.6% | 11.4% | tree edges | 0.918 [0.869, 0.970] | 1.003 | [0.948, 1.056] | 0.915 [0.868, 0.965] | 0.0% |
| similarity bin only | 86.6% | 11.4% | trace (rho_wp) | 0.989 [0.951, 1.031] | 1.002 | [0.975, 1.028] | 0.987 [0.951, 1.026] | 20.0% |
| whole proof | 100.0% | 16.4% | tree edges | 0.918 [0.869, 0.970] | 0.997 | [0.959, 1.037] | 0.921 [0.869, 0.976] | 0.0% |
| whole proof | 100.0% | 16.4% | trace (rho_wp) | 0.989 [0.951, 1.031] | 1.004 | [0.969, 1.033] | 0.985 [0.948, 1.028] | 20.0% |

## 3. Strata of the tree-edge ratio

| stratum | bin | pairs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|
| child subtree size | 1 (leaf) | 6154 | 0.161 [0.148, 0.174] | 2242 (36.4%) | 0.977 [0.890, 1.075] | 1.043 | 0.937 [0.780, 1.095] |
| child subtree size | 2-3 | 6765 | 0.142 [0.131, 0.155] | 2671 (39.5%) | 0.950 [0.865, 1.046] | 0.971 | 0.978 [0.808, 1.166] |
| child subtree size | 4-9 | 8032 | 0.130 [0.119, 0.140] | 2966 (36.9%) | 0.865 [0.783, 0.956] | 0.986 | 0.878 [0.741, 1.044] |
| child subtree size | 10 or more | 5258 | 0.139 [0.122, 0.155] | 2352 (44.7%) | 0.886 [0.777, 1.017] | 0.887 | 1.000 [0.763, 1.359] |
| proof length | tertile 1 (2-10 labelled steps, 885 proofs) | 5601 | 0.143 [0.129, 0.161] | 1312 (23.4%) | 0.921 [0.826, 1.028] | 1.014 | 0.908 [0.733, 1.127] |
| proof length | tertile 2 (11-15 labelled steps, 589 proofs) | 6358 | 0.138 [0.123, 0.155] | 1975 (31.1%) | 0.888 [0.790, 1.010] | 1.050 | 0.846 [0.696, 1.017] |
| proof length | tertile 3 (16-48 labelled steps, 640 proofs) | 14250 | 0.143 [0.129, 0.157] | 6944 (48.7%) | 0.925 [0.860, 0.995] | 0.930 | 0.995 [0.842, 1.158] |

## 4. Linearisations

The tree-edge ratio does not depend on the order: 0.918 [0.869, 0.970] under every row. Random topological orders: 10 draws; their row averages the per-proof parts over draws, and the spread of single draws is [0.965, 1.004].

| order | rho_wp [95% CI] | minus trace [95% CI] | adjacent switch rate [95% CI] | adjacent pairs that are tree edges [95% CI] | classifier rho_wp | calibrated [95% CI] |
|---|---|---|---|---|---|---|
| LeanDojo trace (the paper's) | 0.989 [0.951, 1.031] | +0.000 [0.000, 0.000] | 0.1526 [0.1432, 0.1619] | 73.4% [72.8%, 74.1%] | 0.960 | 1.030 [0.965, 1.117] |
| author depth-first | 1.009 [0.971, 1.050] | +0.020 [-0.011, 0.049] | 0.1533 [0.1436, 0.1631] | 74.6% [74.0%, 75.3%] | 0.971 | 1.038 [0.969, 1.113] |
| depth-first, largest subtree first | 1.005 [0.969, 1.048] | +0.016 [-0.019, 0.054] | 0.1532 [0.1435, 0.1630] | 74.9% [74.3%, 75.6%] | 0.948 | 1.060 [0.990, 1.142] |
| breadth-first | 1.000 [0.971, 1.032] | +0.011 [-0.034, 0.049] | 0.1597 [0.1493, 0.1694] | 38.4% [37.3%, 39.7%] | 0.972 | 1.029 [0.978, 1.081] |
| random topological order | 0.990 [0.970, 1.009] | +0.001 [-0.035, 0.033] | 0.1586 [0.1492, 0.1683] | 55.0% [54.2%, 56.1%] | 0.972 | 1.018 [0.979, 1.055] |

## 5. Matched-pair coverage of the headline (trace order, lag 1)

- Adjacent consensus-labelled trace pairs: 28649.
- Enter the matched estimate (their proof-and-cell stratum also holds a pair 3-10 positions apart): 13822; excluded 14827 (51.8% [50.6%, 52.9%]).
- Raw switch rate: included 0.161 [0.149, 0.172], excluded 0.145 [0.134, 0.154], difference -0.015 [-0.026, -0.005].
- Proof length (labelled steps) of the pair's proof: included mean 23.5, median 20; excluded mean 18.4, median 15. 181 of 2114 proofs contribute no matched pair (median length 2 against 12).
- Share that are tree edges: included 59.9%, excluded 86.0%.

By goal-similarity bin (target-token Jaccard of the two goals):

| bin | adjacent pairs | share of adjacent | coverage | switch rate | share of excluded |
|---|---|---|---|---|---|
| [0.00, 0.25) | 5510 | 19.2% | 74.8% | 0.202 | 9.4% |
| [0.25, 0.50) | 5848 | 20.4% | 55.4% | 0.160 | 17.6% |
| [0.50, 0.75) | 5878 | 20.5% | 39.2% | 0.138 | 24.1% |
| [0.75, 1.00) | 3356 | 11.7% | 32.9% | 0.120 | 15.2% |
| identical target | 8057 | 28.1% | 37.9% | 0.138 | 33.8% |

By Mathlib folder (largest ten; all in `coverage_folders.csv`):

| folder | adjacent pairs | coverage | share of included | share of excluded | switch rate included | switch rate excluded |
|---|---|---|---|---|---|---|
| MeasureTheory | 7482 | 50.9% | 27.6% | 24.8% | 0.138 | 0.120 |
| RingTheory | 4320 | 46.8% | 14.6% | 15.5% | 0.123 | 0.109 |
| NumberTheory | 4049 | 50.2% | 14.7% | 13.6% | 0.167 | 0.186 |
| Data | 2380 | 47.9% | 8.2% | 8.4% | 0.183 | 0.164 |
| Analysis | 2267 | 50.6% | 8.3% | 7.6% | 0.323 | 0.269 |
| CategoryTheory | 1941 | 44.5% | 6.2% | 7.3% | 0.009 | 0.015 |
| Topology | 1917 | 39.9% | 5.5% | 7.8% | 0.153 | 0.145 |
| Algebra | 1796 | 47.4% | 6.2% | 6.4% | 0.206 | 0.172 |
| Combinatorics | 640 | 51.2% | 2.4% | 2.1% | 0.143 | 0.144 |
| AlgebraicTopology | 429 | 56.9% | 1.8% | 1.2% | 0.213 | 0.059 |

Run time 1.5 minutes.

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

# Goal-tree edge types, a relabel null and linearisations

Inputs: `Haiku labels, context A, 2,000-proof set, written under both judge names by markov_lean.tree_edges_contexts --set de`, `data/repro/pilot_steps.parquet`. 128559 tactic steps of 8423 pilot proofs; 30535 consensus-labelled steps in 2000 proofs with two or more labelled steps. 500 bootstrap resamples over proofs, 50 relabel permutations per grouping, 10 random topological orders, seed 0.

Command:

```
PYTHONPATH=src python -m markov_lean.tree_edges --labels Haiku labels, context A, 2,000-proof set, written under both judge names by markov_lean.tree_edges_contexts --set de --steps data/repro/pilot_steps.parquet --out results/reframe/tree_edges_contexts_de/haiku_A --n-boot 500 --n-perm 50 --n-topo 10 --seed 0
```

## Headline

- Tree edges (A and B, 26151 pairs) switch area at a rate of 0.177 [0.169, 0.186]; their matched ratio against pairs 3-10 tree edges apart is 0.694 [0.661, 0.729], calibrated by the goal-only classifier 0.728 [0.660, 0.803].
- Matched ratio by edge type: A 0.738 [0.695, 0.788], B 0.632 [0.581, 0.690], C 0.816 [0.759, 0.876], D 0.981 [0.974, 0.988], E 1.006 [0.998, 1.014]; trace-adjacent pairs that are not tree edges (F) 0.942 [0.915, 0.971], with raw switch rate 0.261 against 0.177 on tree edges.
- At the same tree distance, proof and goal-similarity cell, pairs on one branch switch 0.999 [0.964, 1.037] times as often as pairs on different branches.
- Goal-preserving relabel null (labels permuted within proof, tree depth and similarity bin; 27.4% of labelled steps can move, 3.3% change label per permutation): the tree-edge ratio is 0.694 against a null mean of 0.754 (range of the middle 95% of 50 permutations [0.739, 0.770]; observed over null 0.920 [0.897, 0.944]). The trace ratio is 0.849 against 0.883 [0.868, 0.900].
- Linearisations: rho_wp is 0.849 [0.822, 0.879] on the LeanDojo trace, 0.799 [0.775, 0.827] author depth-first, 0.834 [0.807, 0.864] depth-first largest subtree first, 0.902 [0.880, 0.925] breadth-first and 0.900 [0.885, 0.917] for random topological orders (draws spread [0.887, 0.916]); the share of adjacent pairs that are tree edges is 73.5%, 74.7%, 75.0%, 38.3%, 55.1% in the same order, while the tree-edge ratio is 0.694 under every order.
- Headline coverage: of 28535 adjacent labelled trace pairs, 13843 (48.5%) enter rho_wp and 14692 (51.5% [50.4%, 52.5%]) do not. Excluded pairs switch at 0.179 [0.169, 0.190] against 0.222 [0.208, 0.236] for included pairs, and sit in shorter proofs (median 15 against 20 labelled steps).

## Reading

- Area coherence sits on the tree edges. A step and its parent goal switch area at 0.694 times the rate of matched pairs 3-10 edges apart, whether the parent made one goal or several. Siblings are much closer to the reference (0.816 [0.759, 0.876]; calibrated 0.848), and so are trace neighbours that are not tree edges (0.942 [0.915, 0.971]). At equal tree distance, pairs on one branch and pairs on different branches differ little for the judges (0.999 [0.964, 1.037]); the goal-only classifier finds same-branch pairs less coherent (1.042), so the calibrated contrast is 0.959 [0.886, 1.040].
- The goal-preserving relabel null moves few labels: holding tree depth and similarity bin fixed, 27.4% of labelled steps share a group with another step and 3.3% of labels change per permutation (with depth alone 58.8% and 9.5%). It therefore keeps much of the observed structure (null mean 0.754), and the observed tree-edge ratio 0.694 lies below all 50 permutations. Free shuffles within the proof give a null mean of 0.999.
- The trace ratio depends on how the tree is written down: from 0.799 (author depth-first) to 0.902 (breadth-first), while the tree-edge ratio is the same 0.694 under every order. The share of adjacent pairs that are tree edges does not by itself set the trace ratio: breadth-first has 38.3% tree edges and 0.902, depth-first with the largest subtree first 75.0% and 0.834.
- The headline estimate uses 48.5% of the adjacent trace pairs. The excluded pairs are mostly tree edges (86.2% against 60.0%), have more similar goals (identical-target pairs are 33.7% of them, with coverage 38.3%), switch less often (0.179 against 0.222) and come from shorter proofs; across the ten largest Mathlib folders coverage ranges from 40.1% to 57.0%.

## 1. Edge types

26151 tree edges between labelled steps; 183216 reference pairs (3-10 tree edges apart); 28535 trace-adjacent labelled pairs. 2384 pairs are one edge apart in the labelled tree only through a step that no rule linked; they are in no type. Every ratio below is against the same reference pairs, matched within proof and goal-similarity cell; the last row instead compares type D with type E inside the same proof, cell and tree distance.

| type | relation | pairs | proofs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|---|
| A | continuation (parent made one goal) | 17404 | 1995 | 0.176 [0.166, 0.185] | 6270 (36.0%) | 0.738 [0.695, 0.788] | 0.925 | 0.798 [0.690, 0.915] |
| B | split (parent made several goals) | 8747 | 1733 | 0.179 [0.168, 0.191] | 3983 (45.5%) | 0.632 [0.581, 0.690] | 0.988 | 0.639 [0.563, 0.730] |
| C | siblings | 5964 | 1738 | 0.199 [0.182, 0.216] | 3656 (61.3%) | 0.816 [0.759, 0.876] | 0.963 | 0.848 [0.764, 0.963] |
| D | same branch, 2-10 edges apart | 127917 | 2000 | 0.313 [0.297, 0.330] | 120146 (93.9%) | 0.981 [0.974, 0.988] | 1.010 | 0.971 [0.956, 0.987] |
| E | different branches, 3-10 edges apart | 81072 | 1715 | 0.338 [0.313, 0.364] | 81072 (100.0%) | 1.006 [0.998, 1.014] | 0.984 | 1.023 [1.003, 1.043] |
| F | trace-adjacent, not a tree edge | 7564 | 1900 | 0.261 [0.245, 0.277] | 6207 (82.1%) | 0.942 [0.915, 0.971] | 0.935 | 1.007 [0.949, 1.065] |
| A+B | tree edges (A and B) | 26151 | 1999 | 0.177 [0.169, 0.186] | 10253 (39.2%) | 0.694 [0.661, 0.729] | 0.954 | 0.728 [0.660, 0.803] |
| D vs E | same branch against different branches, same tree distance | 102144 | 1999 | 0.330 [0.312, 0.348] | 30312 (29.7%) | 0.999 [0.964, 1.037] | 1.042 | 0.959 [0.886, 1.040] |

## 2. Goal-preserving relabel null

Labels are permuted inside each proof among labelled steps of one group; goals, tree and the proof's area counts stay fixed. 'Observed over null' divides the observed ratio by the ratio of the permutation-averaged parts, with a proof bootstrap interval.

| grouping | steps that can move | labels changed per permutation | statistic | observed [95% CI] | null mean | middle 95% of permutations | observed over null [95% CI] | permutations at or below observed |
|---|---|---|---|---|---|---|---|---|
| tree depth and similarity bin | 27.4% | 3.3% | tree edges | 0.694 [0.661, 0.729] | 0.754 | [0.739, 0.770] | 0.920 [0.897, 0.944] | 0.0% |
| tree depth and similarity bin | 27.4% | 3.3% | trace (rho_wp) | 0.849 [0.822, 0.879] | 0.883 | [0.868, 0.900] | 0.962 [0.945, 0.978] | 0.0% |
| tree depth only | 58.8% | 9.5% | tree edges | 0.694 [0.661, 0.729] | 0.793 | [0.771, 0.815] | 0.875 [0.847, 0.911] | 0.0% |
| tree depth only | 58.8% | 9.5% | trace (rho_wp) | 0.849 [0.822, 0.879] | 0.887 | [0.865, 0.911] | 0.957 [0.936, 0.982] | 0.0% |
| similarity bin only | 87.0% | 18.9% | tree edges | 0.694 [0.661, 0.729] | 0.978 | [0.946, 1.011] | 0.709 [0.677, 0.742] | 0.0% |
| similarity bin only | 87.0% | 18.9% | trace (rho_wp) | 0.849 [0.822, 0.879] | 0.992 | [0.968, 1.018] | 0.856 [0.830, 0.884] | 0.0% |
| whole proof | 100.0% | 27.5% | tree edges | 0.694 [0.661, 0.729] | 0.999 | [0.971, 1.025] | 0.694 [0.661, 0.732] | 0.0% |
| whole proof | 100.0% | 27.5% | trace (rho_wp) | 0.849 [0.822, 0.879] | 1.001 | [0.967, 1.026] | 0.848 [0.821, 0.877] | 0.0% |

## 3. Strata of the tree-edge ratio

| stratum | bin | pairs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|
| child subtree size | 1 (leaf) | 6096 | 0.167 [0.156, 0.179] | 2246 (36.8%) | 0.672 [0.609, 0.736] | 0.947 | 0.709 [0.588, 0.839] |
| child subtree size | 2-3 | 6765 | 0.180 [0.167, 0.192] | 2674 (39.5%) | 0.722 [0.651, 0.786] | 0.943 | 0.766 [0.663, 0.878] |
| child subtree size | 4-9 | 8032 | 0.178 [0.168, 0.190] | 2969 (37.0%) | 0.678 [0.620, 0.756] | 0.907 | 0.748 [0.630, 0.897] |
| child subtree size | 10 or more | 5258 | 0.183 [0.169, 0.201] | 2364 (45.0%) | 0.701 [0.636, 0.769] | 1.042 | 0.673 [0.539, 0.819] |
| proof length | tertile 1 (8-10 labelled steps, 771 proofs) | 5543 | 0.176 [0.159, 0.193] | 1311 (23.7%) | 0.694 [0.610, 0.781] | 1.013 | 0.685 [0.567, 0.826] |
| proof length | tertile 2 (11-15 labelled steps, 589 proofs) | 6358 | 0.171 [0.155, 0.188] | 1974 (31.0%) | 0.722 [0.654, 0.806] | 0.986 | 0.731 [0.607, 0.871] |
| proof length | tertile 3 (16-48 labelled steps, 640 proofs) | 14250 | 0.180 [0.166, 0.194] | 6968 (48.9%) | 0.687 [0.641, 0.733] | 0.927 | 0.741 [0.644, 0.851] |

## 4. Linearisations

The tree-edge ratio does not depend on the order: 0.694 [0.661, 0.729] under every row. Random topological orders: 10 draws; their row averages the per-proof parts over draws, and the spread of single draws is [0.887, 0.916].

| order | rho_wp [95% CI] | minus trace [95% CI] | adjacent switch rate [95% CI] | adjacent pairs that are tree edges [95% CI] | classifier rho_wp | calibrated [95% CI] |
|---|---|---|---|---|---|---|
| LeanDojo trace (the paper's) | 0.849 [0.822, 0.879] | +0.000 [0.000, 0.000] | 0.1996 [0.1901, 0.2102] | 73.5% [72.9%, 74.1%] | 0.921 | 0.922 [0.865, 0.986] |
| author depth-first | 0.799 [0.775, 0.827] | -0.050 [-0.070, -0.031] | 0.1945 [0.1852, 0.2045] | 74.7% [74.1%, 75.3%] | 0.912 | 0.876 [0.816, 0.937] |
| depth-first, largest subtree first | 0.834 [0.807, 0.864] | -0.015 [-0.034, 0.002] | 0.2017 [0.1922, 0.2120] | 75.0% [74.4%, 75.6%] | 0.923 | 0.903 [0.847, 0.963] |
| breadth-first | 0.902 [0.880, 0.925] | +0.053 [0.020, 0.083] | 0.2344 [0.2221, 0.2473] | 38.3% [37.1%, 39.5%] | 0.942 | 0.957 [0.912, 1.003] |
| random topological order | 0.900 [0.885, 0.917] | +0.051 [0.027, 0.073] | 0.2249 [0.2131, 0.2361] | 55.1% [54.2%, 56.0%] | 0.955 | 0.943 [0.911, 0.978] |

## 5. Matched-pair coverage of the headline (trace order, lag 1)

- Adjacent consensus-labelled trace pairs: 28535.
- Enter the matched estimate (their proof-and-cell stratum also holds a pair 3-10 positions apart): 13843; excluded 14692 (51.5% [50.4%, 52.5%]).
- Raw switch rate: included 0.222 [0.208, 0.236], excluded 0.179 [0.169, 0.190], difference -0.043 [-0.056, -0.032].
- Proof length (labelled steps) of the pair's proof: included mean 23.5, median 20; excluded mean 18.5, median 15. 66 of 2000 proofs contribute no matched pair (median length 8 against 12).
- Share that are tree edges: included 60.0%, excluded 86.2%.

By goal-similarity bin (target-token Jaccard of the two goals):

| bin | adjacent pairs | share of adjacent | coverage | switch rate | share of excluded |
|---|---|---|---|---|---|
| [0.00, 0.25) | 5478 | 19.2% | 75.3% | 0.301 | 9.2% |
| [0.25, 0.50) | 5825 | 20.4% | 55.6% | 0.200 | 17.6% |
| [0.50, 0.75) | 5858 | 20.5% | 39.4% | 0.161 | 24.2% |
| [0.75, 1.00) | 3349 | 11.7% | 33.0% | 0.140 | 15.3% |
| identical target | 8025 | 28.1% | 38.3% | 0.183 | 33.7% |

By Mathlib folder (largest ten; all in `coverage_folders.csv`):

| folder | adjacent pairs | coverage | share of included | share of excluded | switch rate included | switch rate excluded |
|---|---|---|---|---|---|---|
| MeasureTheory | 7474 | 51.2% | 27.7% | 24.8% | 0.269 | 0.216 |
| RingTheory | 4311 | 46.9% | 14.6% | 15.6% | 0.149 | 0.121 |
| NumberTheory | 4047 | 50.2% | 14.7% | 13.7% | 0.238 | 0.221 |
| Data | 2374 | 48.1% | 8.2% | 8.4% | 0.197 | 0.166 |
| Analysis | 2257 | 50.8% | 8.3% | 7.6% | 0.366 | 0.297 |
| CategoryTheory | 1935 | 44.5% | 6.2% | 7.3% | 0.057 | 0.044 |
| Topology | 1907 | 40.1% | 5.5% | 7.8% | 0.237 | 0.180 |
| Algebra | 1785 | 47.7% | 6.1% | 6.4% | 0.160 | 0.124 |
| Combinatorics | 638 | 51.4% | 2.4% | 2.1% | 0.223 | 0.181 |
| AlgebraicTopology | 428 | 57.0% | 1.8% | 1.3% | 0.299 | 0.125 |

Run time 1.9 minutes.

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

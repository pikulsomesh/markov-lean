# Goal-tree edge types, a relabel null and linearisations

Inputs: `Haiku labels, context A, written under both judge names by markov_lean.tree_edges_contexts`, `data/repro/pilot_steps.parquet`. 128559 tactic steps of 8423 pilot proofs; 33234 consensus-labelled steps in 2114 proofs with two or more labelled steps. 500 bootstrap resamples over proofs, 50 relabel permutations per grouping, 10 random topological orders, seed 0.

Command:

```
PYTHONPATH=src python -m markov_lean.tree_edges --labels Haiku labels, context A, written under both judge names by markov_lean.tree_edges_contexts --steps data/repro/pilot_steps.parquet --out results/reframe/tree_edges_contexts/haiku_A --n-boot 500 --n-perm 50 --n-topo 10 --seed 0
```

## Headline

- Tree edges (A and B, 28429 pairs) switch area at a rate of 0.177 [0.167, 0.185]; their matched ratio against pairs 3-10 tree edges apart is 0.682 [0.651, 0.715], calibrated by the goal-only classifier 0.749 [0.683, 0.816].
- Matched ratio by edge type: A 0.729 [0.690, 0.768], B 0.617 [0.570, 0.671], C 0.807 [0.747, 0.861], D 0.982 [0.974, 0.989], E 1.005 [0.996, 1.014]; trace-adjacent pairs that are not tree edges (F) 0.941 [0.917, 0.969], with raw switch rate 0.262 against 0.177 on tree edges.
- At the same tree distance, proof and goal-similarity cell, pairs on one branch switch 1.000 [0.963, 1.037] times as often as pairs on different branches.
- Goal-preserving relabel null (labels permuted within proof, tree depth and similarity bin; 27.9% of labelled steps can move, 3.4% change label per permutation): the tree-edge ratio is 0.682 against a null mean of 0.745 (range of the middle 95% of 50 permutations [0.730, 0.761]; observed over null 0.915 [0.893, 0.936]). The trace ratio is 0.845 against 0.876 [0.865, 0.892].
- Linearisations: rho_wp is 0.845 [0.820, 0.869] on the LeanDojo trace, 0.795 [0.771, 0.819] author depth-first, 0.834 [0.808, 0.857] depth-first largest subtree first, 0.907 [0.885, 0.926] breadth-first and 0.902 [0.884, 0.916] for random topological orders (draws spread [0.887, 0.917]); the share of adjacent pairs that are tree edges is 73.1%, 74.4%, 74.7%, 37.5%, 54.4% in the same order, while the tree-edge ratio is 0.682 under every order.
- Headline coverage: of 31120 adjacent labelled trace pairs, 15348 (49.3%) enter rho_wp and 15772 (50.7% [49.6%, 51.7%]) do not. Excluded pairs switch at 0.179 [0.169, 0.189] against 0.222 [0.209, 0.235] for included pairs, and sit in shorter proofs (median 15 against 21 labelled steps).

## Reading

- Area coherence sits on the tree edges. A step and its parent goal switch area at 0.682 times the rate of matched pairs 3-10 edges apart, whether the parent made one goal or several. Siblings are much closer to the reference (0.807 [0.747, 0.861]; calibrated 0.850), and so are trace neighbours that are not tree edges (0.941 [0.917, 0.969]). At equal tree distance, pairs on one branch and pairs on different branches differ little for the judges (1.000 [0.963, 1.037]); the goal-only classifier finds same-branch pairs less coherent (1.061), so the calibrated contrast is 0.943 [0.867, 1.012].
- The goal-preserving relabel null moves few labels: holding tree depth and similarity bin fixed, 27.9% of labelled steps share a group with another step and 3.4% of labels change per permutation (with depth alone 59.6% and 9.7%). It therefore keeps much of the observed structure (null mean 0.745), and the observed tree-edge ratio 0.682 lies below all 50 permutations. Free shuffles within the proof give a null mean of 0.999.
- The trace ratio depends on how the tree is written down: from 0.795 (author depth-first) to 0.907 (breadth-first), while the tree-edge ratio is the same 0.682 under every order. The share of adjacent pairs that are tree edges does not by itself set the trace ratio: breadth-first has 37.5% tree edges and 0.907, depth-first with the largest subtree first 74.7% and 0.834.
- The headline estimate uses 49.3% of the adjacent trace pairs. The excluded pairs are mostly tree edges (86.4% against 59.5%), have more similar goals (identical-target pairs are 34.2% of them, with coverage 38.6%), switch less often (0.179 against 0.222) and come from shorter proofs; across the ten largest Mathlib folders coverage ranges from 41.0% to 52.6%.

## 1. Edge types

28429 tree edges between labelled steps; 206216 reference pairs (3-10 tree edges apart); 31120 trace-adjacent labelled pairs. 2691 pairs are one edge apart in the labelled tree only through a step that no rule linked; they are in no type. Every ratio below is against the same reference pairs, matched within proof and goal-similarity cell; the last row instead compares type D with type E inside the same proof, cell and tree distance.

| type | relation | pairs | proofs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|---|
| A | continuation (parent made one goal) | 18890 | 2109 | 0.176 [0.166, 0.185] | 6941 (36.7%) | 0.729 [0.690, 0.768] | 0.889 | 0.821 [0.726, 0.915] |
| B | split (parent made several goals) | 9539 | 1836 | 0.178 [0.166, 0.190] | 4434 (46.5%) | 0.617 [0.570, 0.671] | 0.938 | 0.657 [0.582, 0.750] |
| C | siblings | 6556 | 1842 | 0.200 [0.184, 0.214] | 4070 (62.1%) | 0.807 [0.747, 0.861] | 0.950 | 0.850 [0.768, 0.956] |
| D | same branch, 2-10 edges apart | 142705 | 2114 | 0.316 [0.298, 0.332] | 134429 (94.2%) | 0.982 [0.974, 0.989] | 1.005 | 0.977 [0.962, 0.990] |
| E | different branches, 3-10 edges apart | 91717 | 1818 | 0.338 [0.315, 0.360] | 91717 (100.0%) | 1.005 [0.996, 1.014] | 0.990 | 1.016 [0.999, 1.036] |
| F | trace-adjacent, not a tree edge | 8356 | 2010 | 0.262 [0.246, 0.278] | 6915 (82.8%) | 0.941 [0.917, 0.969] | 0.959 | 0.981 [0.927, 1.038] |
| A+B | tree edges (A and B) | 28429 | 2113 | 0.177 [0.167, 0.185] | 11375 (40.0%) | 0.682 [0.651, 0.715] | 0.911 | 0.749 [0.683, 0.816] |
| D vs E | same branch against different branches, same tree distance | 114499 | 2113 | 0.332 [0.313, 0.350] | 35263 (30.8%) | 1.000 [0.963, 1.037] | 1.061 | 0.943 [0.867, 1.012] |

## 2. Goal-preserving relabel null

Labels are permuted inside each proof among labelled steps of one group; goals, tree and the proof's area counts stay fixed. 'Observed over null' divides the observed ratio by the ratio of the permutation-averaged parts, with a proof bootstrap interval.

| grouping | steps that can move | labels changed per permutation | statistic | observed [95% CI] | null mean | middle 95% of permutations | observed over null [95% CI] | permutations at or below observed |
|---|---|---|---|---|---|---|---|---|
| tree depth and similarity bin | 27.9% | 3.4% | tree edges | 0.682 [0.651, 0.715] | 0.745 | [0.730, 0.761] | 0.915 [0.893, 0.936] | 0.0% |
| tree depth and similarity bin | 27.9% | 3.4% | trace (rho_wp) | 0.845 [0.820, 0.869] | 0.876 | [0.865, 0.892] | 0.964 [0.947, 0.982] | 0.0% |
| tree depth only | 59.6% | 9.7% | tree edges | 0.682 [0.651, 0.715] | 0.796 | [0.774, 0.820] | 0.856 [0.827, 0.885] | 0.0% |
| tree depth only | 59.6% | 9.7% | trace (rho_wp) | 0.845 [0.820, 0.869] | 0.887 | [0.869, 0.903] | 0.953 [0.929, 0.976] | 0.0% |
| similarity bin only | 87.5% | 19.2% | tree edges | 0.682 [0.651, 0.715] | 0.978 | [0.944, 1.003] | 0.698 [0.667, 0.728] | 0.0% |
| similarity bin only | 87.5% | 19.2% | trace (rho_wp) | 0.845 [0.820, 0.869] | 0.994 | [0.975, 1.015] | 0.850 [0.826, 0.874] | 0.0% |
| whole proof | 100.0% | 27.7% | tree edges | 0.682 [0.651, 0.715] | 0.999 | [0.967, 1.030] | 0.683 [0.652, 0.714] | 0.0% |
| whole proof | 100.0% | 27.7% | trace (rho_wp) | 0.845 [0.820, 0.869] | 1.000 | [0.979, 1.020] | 0.845 [0.820, 0.870] | 0.0% |

## 3. Strata of the tree-edge ratio

| stratum | bin | pairs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | calibrated [95% CI] |
|---|---|---|---|---|---|---|---|
| child subtree size | 1 (leaf) | 6590 | 0.164 [0.153, 0.177] | 2499 (37.9%) | 0.646 [0.590, 0.726] | 0.873 | 0.741 [0.627, 0.871] |
| child subtree size | 2-3 | 7299 | 0.180 [0.168, 0.192] | 2948 (40.4%) | 0.706 [0.650, 0.773] | 0.956 | 0.739 [0.643, 0.840] |
| child subtree size | 4-9 | 8631 | 0.177 [0.166, 0.188] | 3232 (37.4%) | 0.678 [0.618, 0.728] | 0.903 | 0.751 [0.646, 0.865] |
| child subtree size | 10 or more | 5909 | 0.185 [0.168, 0.201] | 2696 (45.6%) | 0.693 [0.626, 0.763] | 0.905 | 0.766 [0.620, 0.940] |
| proof length | tertile 1 (8-10 labelled steps, 789 proofs) | 5675 | 0.177 [0.162, 0.192] | 1352 (23.8%) | 0.699 [0.615, 0.801] | 0.983 | 0.711 [0.598, 0.875] |
| proof length | tertile 2 (11-16 labelled steps, 687 proofs) | 7653 | 0.170 [0.157, 0.184] | 2431 (31.8%) | 0.700 [0.632, 0.765] | 0.955 | 0.733 [0.635, 0.867] |
| proof length | tertile 3 (17-48 labelled steps, 638 proofs) | 15101 | 0.180 [0.167, 0.192] | 7592 (50.3%) | 0.674 [0.635, 0.716] | 0.880 | 0.766 [0.678, 0.874] |

## 4. Linearisations

The tree-edge ratio does not depend on the order: 0.682 [0.651, 0.715] under every row. Random topological orders: 10 draws; their row averages the per-proof parts over draws, and the spread of single draws is [0.887, 0.917].

| order | rho_wp [95% CI] | minus trace [95% CI] | adjacent switch rate [95% CI] | adjacent pairs that are tree edges [95% CI] | classifier rho_wp | calibrated [95% CI] |
|---|---|---|---|---|---|---|
| LeanDojo trace (the paper's) | 0.845 [0.820, 0.869] | +0.000 [0.000, 0.000] | 0.2002 [0.1898, 0.2102] | 73.1% [72.5%, 73.8%] | 0.912 | 0.926 [0.870, 0.988] |
| author depth-first | 0.795 [0.771, 0.819] | -0.050 [-0.069, -0.032] | 0.1949 [0.1852, 0.2044] | 74.4% [73.8%, 75.1%] | 0.915 | 0.869 [0.814, 0.927] |
| depth-first, largest subtree first | 0.834 [0.808, 0.857] | -0.011 [-0.029, 0.007] | 0.2021 [0.1918, 0.2126] | 74.7% [74.1%, 75.4%] | 0.920 | 0.906 [0.846, 0.961] |
| breadth-first | 0.907 [0.885, 0.926] | +0.062 [0.033, 0.093] | 0.2365 [0.2240, 0.2476] | 37.5% [36.5%, 38.8%] | 0.952 | 0.953 [0.906, 0.996] |
| random topological order | 0.902 [0.884, 0.916] | +0.057 [0.035, 0.079] | 0.2269 [0.2152, 0.2381] | 54.4% [53.6%, 55.4%] | 0.950 | 0.949 [0.920, 0.978] |

## 5. Matched-pair coverage of the headline (trace order, lag 1)

- Adjacent consensus-labelled trace pairs: 31120.
- Enter the matched estimate (their proof-and-cell stratum also holds a pair 3-10 positions apart): 15348; excluded 15772 (50.7% [49.6%, 51.7%]).
- Raw switch rate: included 0.222 [0.209, 0.235], excluded 0.179 [0.169, 0.189], difference -0.044 [-0.055, -0.032].
- Proof length (labelled steps) of the pair's proof: included mean 24.5, median 21; excluded mean 19.1, median 15. 66 of 2114 proofs contribute no matched pair (median length 8 against 12).
- Share that are tree edges: included 59.5%, excluded 86.4%.

By goal-similarity bin (target-token Jaccard of the two goals):

| bin | adjacent pairs | share of adjacent | coverage | switch rate | share of excluded |
|---|---|---|---|---|---|
| [0.00, 0.25) | 6015 | 19.3% | 76.0% | 0.304 | 9.1% |
| [0.25, 0.50) | 6373 | 20.5% | 56.9% | 0.201 | 17.4% |
| [0.50, 0.75) | 6323 | 20.3% | 40.4% | 0.160 | 23.9% |
| [0.75, 1.00) | 3632 | 11.7% | 33.3% | 0.137 | 15.4% |
| identical target | 8777 | 28.2% | 38.6% | 0.184 | 34.2% |

By Mathlib folder (largest ten; all in `coverage_folders.csv`):

| folder | adjacent pairs | coverage | share of included | share of excluded | switch rate included | switch rate excluded |
|---|---|---|---|---|---|---|
| MeasureTheory | 7691 | 51.3% | 25.7% | 23.7% | 0.275 | 0.219 |
| RingTheory | 4551 | 47.3% | 14.0% | 15.2% | 0.151 | 0.123 |
| NumberTheory | 4101 | 50.2% | 13.4% | 12.9% | 0.237 | 0.223 |
| Data | 2471 | 47.6% | 7.7% | 8.2% | 0.190 | 0.168 |
| Analysis | 2452 | 51.5% | 8.2% | 7.5% | 0.376 | 0.288 |
| Topology | 2121 | 41.0% | 5.7% | 7.9% | 0.260 | 0.184 |
| CategoryTheory | 2039 | 45.7% | 6.1% | 7.0% | 0.056 | 0.040 |
| Algebra | 2030 | 50.2% | 6.6% | 6.4% | 0.176 | 0.144 |
| Combinatorics | 670 | 51.3% | 2.2% | 2.1% | 0.233 | 0.187 |
| LinearAlgebra | 494 | 52.6% | 1.7% | 1.5% | 0.135 | 0.128 |

Run time 4.9 minutes.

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

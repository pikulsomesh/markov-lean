# Area switches along the goal tree, and a sibling-order null

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`. 128559 tactic steps of 8423 pilot proofs; 91050 consensus-labelled steps in 7781 proofs with two or more labelled steps. 2000 bootstrap resamples over proofs, 200 random sibling orders, seed 0.

## Headline

- Goal links: 84.9% of steps after the first link exactly to the step that created their goal, 4.5% to a step that added the hypothesis they prove, 1.8% by target only; 8.7% stay unlinked (goals made inside terms).
- 74470 tree edges between labelled steps (47109 continuations, 27361 split edges); 70.5% of the paper's trace moves are tree edges and they carry 53.7% of its switches.
- Switch rate on tree edges 0.087 [0.083, 0.090]; continuation 0.077, split 0.104, siblings 0.134; trace moves that are not tree edges 0.171.
- rho_tree (tree edges against pairs 3-10 edges apart, matched within proof and goal similarity) 0.680 [0.652, 0.709]; continuation 0.688 [0.647, 0.733], split 0.673 [0.636, 0.711], siblings 0.909 [0.874, 0.945].
- Calibrated by the goal-only classifier: tree edges 0.745 [0.698, 0.795], siblings 1.003 [0.933, 1.079]; the paper's trace moves 0.897 [0.874, 0.919] (calibrated 0.937), of which tree edges 0.760 [0.724, 0.798] and other moves 0.996 [0.970, 1.022].
- Proofs with an area change on some tree edge 32.8% [31.8%, 33.8%] against 35.9% [34.9%, 37.0%] with a switch between consecutive trace steps.
- Sibling-order null (200 random orders; 82.1% of proofs have sibling subtrees that hold labelled steps and can be reordered): rho_wp author order 0.817 against 0.863 for random sibling orders, difference -0.047 [-0.058, -0.034] (ratio 0.946 [0.933, 0.960]); in the affected proofs -0.048 [-0.060, -0.036]. Consecutive-step switch rate 0.1058 against 0.1086, difference -0.0029 [-0.0036, -0.0021].
- Calibrated by the goal-only classifier under the same orders: author 0.869 [0.834, 0.905], random sibling order 0.914 [0.884, 0.946], difference -0.045 [-0.064, -0.025]; classifier rho_wp author 0.940 against 0.944.
- The trace order (LeanDojo's) gives rho_wp 0.897; it equals the author depth-first order in 53.4% of proofs; trace minus author +0.080 [0.062, 0.098].

## Goal links

| rule | steps | share |
|---|---|---|
| exact | 101995 | 84.9% |
| shown | 4 | 0.0% |
| hypothesis | 5449 | 4.5% |
| target | 2221 | 1.8% |
| none | 10467 | 8.7% |

Distance in the trace from parent to child (linked steps): 1 step 87396, 2-3 steps 7543, more than 3 14730. Steps that create several goals: 11700. Goals that show a metavariable: 0.3%.

Labelled tree: {'labelled_steps': 91050, 'proofs': 7781, 'contracted_edges': 82329, 'real_edges': 74470, 'continuation_edges': 47109, 'split_edges': 27361, 'edges_skipping_unlabelled_steps': 7674}

## Switch rates and matched ratios by relation

| relation | far pairs | pairs | switch rate [95% CI] | matched coverage | rho [CI] | classifier rho | calibrated [CI] |
|---|---|---|---|---|---|---|---|
| tree edges | tree distance 3-10 | 74470 | 0.087 [0.083, 0.090] | 34.5% | 0.680 [0.652, 0.709] | 0.912 | 0.745 [0.698, 0.795] |
| continuation edges (parent made one goal) | tree distance 3-10 | 47109 | 0.077 [0.073, 0.080] | 31.1% | 0.688 [0.647, 0.733] | 0.913 | 0.753 [0.687, 0.826] |
| split edges (parent made several goals) | tree distance 3-10 | 27361 | 0.104 [0.099, 0.110] | 40.4% | 0.673 [0.636, 0.711] | 0.910 | 0.739 [0.678, 0.802] |
| siblings (first steps of two child subtrees) | tree distance 3-10 | 18766 | 0.134 [0.126, 0.143] | 53.8% | 0.909 [0.874, 0.945] | 0.906 | 1.003 [0.933, 1.079] |
| two edges along one branch | tree distance 3-10 | 71189 | 0.138 [0.132, 0.143] | 65.9% | 0.890 [0.873, 0.910] | 0.988 | 0.901 [0.876, 0.930] |
| trace moves (the paper's pairs) | trace lag 3-10 | 83269 | 0.109 [0.105, 0.113] | 44.5% | 0.897 [0.874, 0.919] | 0.957 | 0.937 [0.899, 0.976] |
| trace moves that are tree edges | trace lag 3-10 | 58728 | 0.083 [0.079, 0.087] | 35.4% | 0.760 [0.724, 0.798] | 0.925 | 0.822 [0.763, 0.886] |
| trace moves that are not tree edges | trace lag 3-10 | 24541 | 0.171 [0.164, 0.179] | 66.2% | 0.996 [0.970, 1.022] | 0.979 | 1.017 [0.972, 1.059] |
| tree edges at any trace distance | trace lag 3-10 | 74470 | 0.087 [0.083, 0.090] | 38.2% | 0.714 [0.688, 0.743] | 0.903 | 0.791 [0.745, 0.837] |
| tree edges, proofs with every goal linked | tree distance 3-10 | 36058 | 0.080 [0.075, 0.084] | 29.7% | 0.696 [0.648, 0.743] | 0.877 | 0.794 [0.718, 0.880] |

## Prevalence

- Some tree edge changes area: 32.8% [31.8%, 33.8%] of proofs.
- Some pair of consecutive trace steps changes area: 35.9% [34.9%, 37.0%].
- Difference -3.1% [-3.5%, -2.7%]; tree only 0.0%, trace only 3.1%.

## Sibling-order null

16337 nodes with two or more children; 127 kept in their order because a goal shows a metavariable. 6391 of 7781 proofs (82.1%) have a reorderable group whose subtrees hold labelled steps in two or more children. Random orders: 200. Monte Carlo spread of the judges' rho_wp over random orders [0.852, 0.876]; share of random orders with rho_wp at most the author order's 0.0%.

| proofs | labels | order | rho_wp [CI] | minus null [CI] | ratio to null [CI] | switch rate | minus null [CI] |
|---|---|---|---|---|---|---|---|
| all | judges | author | 0.817 [0.795, 0.839] | -0.047 [-0.058, -0.034] | 0.946 [0.933, 0.960] | 0.1058 | -0.0029 [-0.0036, -0.0021] |
| all | judges | dfs_trace_children | 0.896 [0.872, 0.919] | +0.032 [0.017, 0.047] | 1.038 [1.020, 1.054] | 0.1090 | +0.0004 [-0.0004, 0.0011] |
| all | judges | trace | 0.897 [0.874, 0.919] | +0.033 [0.016, 0.050] | 1.039 [1.019, 1.058] | 0.1089 | +0.0003 [-0.0006, 0.0011] |
| all | judges | random sibling order (mean) | 0.863 [0.845, 0.883] | | | 0.1086 | |
| all | classifier | author | 0.940 [0.911, 0.970] | -0.004 [-0.021, 0.011] | 0.995 [0.978, 1.012] | 0.0662 | +0.0004 [-0.0002, 0.0009] |
| all | classifier | dfs_trace_children | 0.951 [0.923, 0.982] | +0.007 [-0.011, 0.024] | 1.007 [0.988, 1.026] | 0.0650 | -0.0009 [-0.0015, -0.0003] |
| all | classifier | trace | 0.957 [0.927, 0.989] | +0.012 [-0.008, 0.033] | 1.013 [0.992, 1.035] | 0.0659 | +0.0001 [-0.0006, 0.0008] |
| all | classifier | random sibling order (mean) | 0.944 [0.920, 0.971] | | | 0.0658 | |
| affected | judges | author | 0.815 [0.792, 0.838] | -0.048 [-0.060, -0.036] | 0.944 [0.930, 0.959] | 0.1083 | -0.0032 [-0.0040, -0.0024] |
| affected | judges | dfs_trace_children | 0.897 [0.873, 0.921] | +0.034 [0.018, 0.049] | 1.039 [1.021, 1.057] | 0.1119 | +0.0004 [-0.0004, 0.0012] |
| affected | judges | trace | 0.898 [0.874, 0.921] | +0.035 [0.017, 0.052] | 1.040 [1.020, 1.060] | 0.1118 | +0.0003 [-0.0007, 0.0012] |
| affected | judges | random sibling order (mean) | 0.863 [0.844, 0.883] | | | 0.1115 | |
| affected | classifier | author | 0.939 [0.909, 0.970] | -0.005 [-0.022, 0.012] | 0.995 [0.977, 1.013] | 0.0666 | +0.0004 [-0.0002, 0.0010] |
| affected | classifier | dfs_trace_children | 0.951 [0.921, 0.984] | +0.007 [-0.012, 0.026] | 1.008 [0.987, 1.028] | 0.0652 | -0.0010 [-0.0017, -0.0004] |
| affected | classifier | trace | 0.956 [0.926, 0.990] | +0.013 [-0.009, 0.035] | 1.014 [0.991, 1.037] | 0.0663 | +0.0001 [-0.0006, 0.0009] |
| affected | classifier | random sibling order (mean) | 0.943 [0.918, 0.971] | | | 0.0661 | |

Calibrated (judges' rho_wp over the classifier's, same order):

| proofs | order | calibrated [CI] | minus null [CI] |
|---|---|---|---|
| all | author | 0.869 [0.834, 0.905] | -0.045 [-0.064, -0.025] |
| all | dfs_trace_children | 0.942 [0.903, 0.981] | +0.027 [0.004, 0.051] |
| all | trace | 0.937 [0.899, 0.976] | +0.023 [-0.004, 0.050] |
| all | random sibling order (mean) | 0.914 [0.884, 0.946] | |
| affected | author | 0.868 [0.832, 0.906] | -0.047 [-0.067, -0.026] |
| affected | dfs_trace_children | 0.943 [0.903, 0.985] | +0.029 [0.004, 0.053] |
| affected | trace | 0.939 [0.901, 0.978] | +0.024 [-0.005, 0.052] |
| affected | random sibling order (mean) | 0.915 [0.882, 0.947] | |

Author depth-first order equals the trace in 53.4% of proofs.

## Method

The paper's statistics read a proof as the sequence of its traced tactic steps.  Lean does not build a proof
as a sequence: a tactic acts on one goal and leaves zero, one or several new goals, so the proof is a *goal
tree*, and the traced sequence is one way of writing that tree down.  This module rebuilds the tree from the
traced states, measures area switches on its edges, and asks whether the order in which the steps are written
carries area information beyond the tree itself.

**Goal tree.**  Each traced step ``t`` acts on the first goal block of its ``state_before`` (its *goal*).  A
step *creates* the goal blocks of its ``state_after`` that were not waiting, unchanged, in its ``state_before``.
The *parent* of step ``t`` is the step that created its goal.  Links are made by four rules, tried in order:

1. ``exact``: the goal block, character for character, is one that an earlier step created (the latest such
   step whose copy is not yet used by another step; failing that, the latest);
2. ``shown``: the goal block appears in an earlier step's ``state_after`` without having been created there
   (a goal that waited while a sibling was closed);
3. ``hypothesis``: the goal's target equals the type of a hypothesis that an earlier step added (``have h : P
   := by ...``: LeanDojo lists the nested ``by`` block after the enclosing block, and its first goal is ``P``);
4. ``target``: the goal's target, without its hypotheses, equals a goal target an earlier step left.

Steps that no rule links (goals made inside terms, such as ``(by positivity)`` or ``<;>`` children) have no
parent edge.  For the order null only, each is hung under the step just before it in the trace, so that every
tree is connected; those fallback edges never enter an edge statistic.

**Edges and pairs.**  Areas are the two judges' consensus labels, as in the paper.  A *tree edge* joins a
labelled step to its nearest labelled ancestor (most parents are labelled; about 48 steps a proof were sent to
the judges).  Edges are split by the parent's number of children: a *continuation* (the parent created one
goal) or a *split child* (the parent created several).  Two further kinds of pair are reported: *siblings*
(labelled steps whose nearest labelled ancestors coincide and that sit on different children of a split, first
steps of consecutive child subtrees) and the paper's *trace moves* (consecutive labelled steps of the trace),
split into those that are tree edges and those that are not.

**Matched ratio on the tree.**  ``rho_tree`` is the paper's within-proof matched ratio with tree distance in
place of trace distance: the switch rate on tree edges over the switch rate of pairs of the same proof that are
3 to 10 edges apart in the tree, compared inside the same proof and the same goal-similarity cell (the paper's
``all three`` cells: TF-IDF cosine distance of the full state and of the target, token Jaccard of the targets),
``confound.matched_ratio``.  A variant keeps the paper's far pairs (3 to 10 labelled positions apart in the
trace).  The goal-only classifier (a linear classifier that reads one goal, cross-fitted by file) gives the same
ratio on the same pairs; the *calibrated* ratio divides the two.  Intervals: 95% percentile bootstrap over
proofs.

**Prevalence on the tree.**  The share of proofs with at least one switch on a tree edge (an area change along
some root-to-leaf path), next to the paper's share of proofs with a switch between consecutive trace steps.

**Sibling-order null.**  Fix each tree and its labels and change only the order of sibling subtrees.  A
*linearisation* writes the tree depth first: a step, then the subtrees of its children one after another.  The
*author order* takes children in trace order; the null draws the children of every node in a uniformly random
order, keeping fixed any group of siblings in which a goal shows a metavariable (``?``), since reordering those
can change how Lean elaborates them.  For each order the statistics are recomputed exactly as in the paper on
that sequence: the switch rate of consecutive labelled steps and ``rho_wp`` (content cells held at the edges
from the trace's own pairs).  The effect is author minus null mean (and the ratio), with a proof bootstrap
interval; the Monte Carlo spread of the null is reported too.  The trace itself is not a depth-first order
(LeanDojo lists an enclosing ``by`` block before the blocks nested in it), so the trace's own numbers are
reported next to the author-order depth-first numbers.

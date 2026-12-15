# Trace no-order range with the error settings pinned by non-tree-edge pairs

A sensitivity analysis: the drawn replicates of the calibrated no-order simulation (`tree_no_order`), kept or weighted by how well their trace-adjacent pairs that are not tree edges (F) match the observed ratio on those pairs. No API call; existing labels only.

Command: `PYTHONPATH=src python -m markov_lean.trace_pinned --tree results/reframe/tree_no_order --out results/reframe/trace_pinned --extra-reps 2000 --seed 1 --jobs 4`

Drawn replicates: 9000 (6000 added here). Correlation of the F ratio with the trace ratio over drawn replicates: 0.981; with the tree-edge ratio: 0.926.

Observed (consensus labels): trace rho_wp (adjacent against 3 to 10 positions apart) 0.897 [0.874, 0.919]; tree edges (A and B) 0.680 [0.653, 0.709]; siblings (C) 0.909 [0.873, 0.945]; trace-adjacent, not a tree edge (F) 0.984 [0.963, 1.006]

Unpinned (all drawn replicates, three labellers pooled): trace 0.800 to 0.978 (2.5% to 97.5%), median 0.898; strongest setting mean 0.772.

## Pinned ranges (three labellers pooled)

| rule | kept / effective n | trace 2.5% to 97.5% (median) | share at or below observed trace | tree edges 2.5% to 97.5% | siblings 2.5% to 97.5% | eps 95% | pi 95% | early + late shift, 97.5% |
|---|---|---|---|---|---|---|---|---|
| band | 1399 / 1399 | 0.936 to 0.993 (0.960) | 0.000 | 0.938 to 0.997 | 0.953 to 1.017 | 0.068 to 0.182 | 0.002 to 0.127 | 0.049 |
| wide | 3084 / 3084 | 0.910 to 0.988 (0.942) | 0.001 | 0.926 to 0.992 | 0.950 to 1.016 | 0.068 to 0.182 | 0.002 to 0.134 | 0.077 |
| weighted | weights / 1307 | 0.933 to 0.992 (0.964) | 0.000 | 0.938 to 0.997 | 0.953 to 1.018 | 0.067 to 0.182 | 0.001 to 0.125 | 0.048 |

## By labeller (rule band)

| labeller | kept | trace 2.5% to 97.5% (median) | lowest kept trace | tree edges 2.5% to 97.5% |
|---|---|---|---|---|
| sampled | 389 | 0.935 to 0.994 (0.963) | 0.916 | 0.942 to 0.998 |
| argmax | 280 | 0.932 to 0.986 (0.958) | 0.922 | 0.931 to 0.988 |
| target | 730 | 0.938 to 0.994 (0.960) | 0.928 | 0.949 to 0.997 |

Share of the observed trace gap below 1 that the band-pinned no-order mean accounts for: 0.37.

## Reading

- In the simulation the F ratio and the trace ratio move together (correlation above), so the observed F ratio near 1 limits how much error and shift the labels can carry.
- Assumes F pairs carry no order beyond label errors. A real order effect that lowered F would mean less error and a no-order range closer to 1; only a process that raised F would make this range too narrow.
- Errors and shifts are laid along the printed trace, as in no_order_null and tree_no_order. Error runs that follow the goal tree (carry-forward from a goal to the goals it produces) would lower tree edges and the trace without lowering F, so this pinning does not cover them; error_persistence measures that kind of persistence elsewhere (error_persistence), not here.
- gap_share_band: share of the observed trace gap below 1 that the band-pinned no-order mean accounts for.

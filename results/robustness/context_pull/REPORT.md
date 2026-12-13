# Context pull: the same goal target in proofs of different areas

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`, `results/goal-constants/pilot_labels.parquet`. 125,470 judged steps of 8,423 proofs. 2000 bootstrap resamples, seed 0. No API call.

Pull = within a target, the share of an area among labels of proofs whose context is that area, minus its share among proofs whose context is another area, averaged over the areas present and then over targets (each target weighs the same). A labeller that answers from the target alone has pull 0. All numbers are percentage points, with 95% intervals from resampling targets. Definitions are in the module docstring (`src/markov_lean/context_pull.py`).

## Shared targets

- Targets of 16+ characters on judged steps that occur in 2+ proofs: 1,595 (5,803 steps, 1,622 proofs).
- With two or more different contexts among their proofs: file area 107 targets (417 steps); other steps' consensus area 238 (1,042); proof-level label 70 (379).
- Target-proof graph: 630 connected components; the largest holds 23 targets.

## Context: Mathlib file area (judge-free)

| labeller | targets | steps | pull [CI] | own share [CI] | other share [CI] | agreement, different contexts [CI] | pull CI by components |
|---|---|---|---|---|---|---|---|
| Haiku | 107 | 417 | 20.9 [14.5, 28.0] | 42.7 [37.2, 48.2] | 22.7 [17.8, 27.6] | 53.8 [44.8, 63.3] | [12.1, 30.1] |
| Sonnet | 107 | 417 | 18.4 [11.9, 24.9] | 43.4 [37.7, 48.9] | 25.3 [20.5, 30.0] | 63.9 [54.9, 73.2] | [11.1, 27.2] |
| consensus (both agree) | 67 | 257 | 21.0 [11.6, 30.5] | 51.6 [44.7, 58.2] | 31.0 [24.9, 37.0] | 69.9 [58.8, 80.9] | [10.3, 34.9] |
| goal-only classifier | 107 | 417 | 18.0 [10.9, 25.2] | 46.2 [41.0, 51.5] | 27.5 [22.4, 32.7] | 55.5 [46.3, 64.8] | [9.1, 29.5] |
| goal-constants (judge-free) | 91 | 372 | 27.0 [18.9, 35.6] | 49.0 [42.4, 55.7] | 21.6 [16.7, 26.9] | 59.5 [49.9, 69.3] | [17.1, 40.9] |
| goal-constants, target only (check: 0 by design) | 52 | 255 | 0.0 [0.0, 0.0] | 27.9 [20.9, 35.5] | 26.8 [19.7, 34.3] | 100.0 [100.0, 100.0] | [0.0, 0.0] |

Paired differences in pull (same targets, same resamples):

| comparison | targets | pull a [CI] | pull b [CI] | a minus b [CI] |
|---|---|---|---|---|
| Haiku minus goal-only classifier | 107 | 20.9 [14.5, 28.0] | 18.0 [10.9, 25.2] | 2.9 [-5.9, 12.3] |
| Sonnet minus goal-only classifier | 107 | 18.4 [11.9, 24.9] | 18.0 [10.9, 25.2] | 0.4 [-7.7, 8.7] |
| consensus (both agree) minus goal-only classifier | 67 | 21.0 [11.6, 30.5] | 23.6 [13.9, 33.4] | -2.6 [-13.0, 8.1] |
| Haiku minus goal-constants (judge-free) | 91 | 19.9 [13.1, 27.4] | 27.0 [18.9, 35.6] | -7.1 [-18.3, 4.2] |
| Sonnet minus goal-constants (judge-free) | 91 | 16.6 [10.1, 23.5] | 27.0 [18.9, 35.6] | -10.3 [-20.5, -0.5] |
| goal-only classifier minus goal-constants (judge-free) | 91 | 20.3 [12.9, 27.4] | 27.0 [18.9, 35.6] | -6.7 [-14.4, 0.8] |
| Haiku minus Sonnet | 107 | 20.9 [14.5, 28.0] | 18.4 [11.9, 24.9] | 2.6 [-3.2, 8.1] |

## Context: other steps' consensus area

| labeller | targets | steps | pull [CI] | own share [CI] | other share [CI] | agreement, different contexts [CI] | pull CI by components |
|---|---|---|---|---|---|---|---|
| Haiku | 238 | 1042 | 30.5 [24.2, 36.5] | 55.4 [51.5, 59.3] | 24.5 [21.5, 27.8] | 44.3 [38.5, 49.9] | [21.4, 39.7] |
| Sonnet | 238 | 1042 | 19.1 [13.9, 24.6] | 50.8 [47.1, 54.4] | 30.4 [27.0, 33.8] | 63.4 [57.5, 69.2] | [11.5, 26.9] |
| consensus (both agree) | 122 | 595 | 26.9 [18.6, 34.9] | 59.7 [54.9, 64.6] | 30.9 [26.7, 35.3] | 62.3 [54.4, 70.5] | [16.4, 37.8] |
| goal-only classifier | 238 | 1042 | 3.7 [-2.1, 9.6] | 42.7 [39.2, 46.6] | 37.5 [33.7, 41.4] | 61.5 [55.7, 67.4] | [-8.2, 13.6] |
| goal-constants (judge-free) | 227 | 1013 | 11.1 [7.1, 14.9] | 35.6 [31.8, 39.5] | 22.8 [19.8, 26.2] | 70.6 [65.0, 76.3] | [6.3, 17.1] |
| goal-constants, target only (check: 0 by design) | 157 | 794 | 0.0 [0.0, 0.0] | 31.7 [27.8, 35.8] | 29.9 [26.1, 33.8] | 100.0 [99.9, 100.0] | [0.0, 0.0] |

Paired differences in pull (same targets, same resamples):

| comparison | targets | pull a [CI] | pull b [CI] | a minus b [CI] |
|---|---|---|---|---|
| Haiku minus goal-only classifier | 238 | 30.5 [24.2, 36.5] | 3.7 [-2.1, 9.6] | 26.8 [18.1, 35.5] |
| Sonnet minus goal-only classifier | 238 | 19.1 [13.9, 24.6] | 3.7 [-2.1, 9.6] | 15.5 [8.2, 22.7] |
| consensus (both agree) minus goal-only classifier | 122 | 26.9 [18.6, 34.9] | 10.5 [2.7, 18.8] | 16.4 [5.7, 26.7] |
| Haiku minus goal-constants (judge-free) | 227 | 28.2 [21.8, 34.3] | 11.1 [7.1, 14.9] | 17.1 [10.7, 23.5] |
| Sonnet minus goal-constants (judge-free) | 227 | 18.2 [12.9, 23.6] | 11.1 [7.1, 14.9] | 7.1 [1.2, 13.3] |
| goal-only classifier minus goal-constants (judge-free) | 227 | 2.7 [-3.2, 8.6] | 11.1 [7.1, 14.9] | -8.3 [-14.8, -1.8] |
| Haiku minus Sonnet | 238 | 30.5 [24.2, 36.5] | 19.1 [13.9, 24.6] | 11.3 [4.1, 17.9] |

## Context: proof-level consensus label

| labeller | targets | steps | pull [CI] | own share [CI] | other share [CI] | agreement, different contexts [CI] | pull CI by components |
|---|---|---|---|---|---|---|---|
| Haiku | 70 | 379 | 34.7 [23.8, 45.1] | 56.2 [48.9, 63.3] | 19.5 [13.9, 25.3] | 42.5 [31.4, 54.3] | [20.5, 48.4] |
| Sonnet | 70 | 379 | 34.8 [23.6, 45.5] | 58.2 [51.0, 64.9] | 21.4 [15.5, 27.6] | 48.9 [38.4, 60.9] | [21.8, 47.3] |
| consensus (both agree) | 55 | 260 | 43.4 [30.8, 55.3] | 65.2 [57.0, 72.9] | 19.3 [13.1, 25.8] | 49.2 [36.2, 63.0] | [27.1, 58.0] |
| goal-only classifier | 70 | 379 | 21.1 [8.6, 33.5] | 48.3 [41.0, 56.2] | 23.4 [16.5, 31.0] | 44.5 [33.8, 55.7] | [5.3, 37.6] |
| goal-constants (judge-free) | 62 | 357 | 31.2 [20.6, 42.0] | 52.5 [43.9, 61.5] | 16.3 [11.0, 21.7] | 46.9 [35.0, 58.4] | [16.6, 47.0] |
| goal-constants, target only (check: 0 by design) | 38 | 262 | 0.0 [0.0, 0.0] | 29.4 [20.1, 39.7] | 23.3 [15.6, 30.8] | 100.0 [100.0, 100.0] | [0.0, 0.0] |

Paired differences in pull (same targets, same resamples):

| comparison | targets | pull a [CI] | pull b [CI] | a minus b [CI] |
|---|---|---|---|---|
| Haiku minus goal-only classifier | 70 | 34.7 [23.8, 45.1] | 21.1 [8.6, 33.5] | 13.6 [-1.2, 29.1] |
| Sonnet minus goal-only classifier | 70 | 34.8 [23.6, 45.5] | 21.1 [8.6, 33.5] | 13.7 [-0.9, 28.1] |
| consensus (both agree) minus goal-only classifier | 55 | 43.4 [30.8, 55.3] | 22.4 [8.7, 36.6] | 21.0 [4.2, 37.9] |
| Haiku minus goal-constants (judge-free) | 62 | 33.5 [22.0, 45.1] | 31.2 [20.6, 42.0] | 2.3 [-10.9, 14.7] |
| Sonnet minus goal-constants (judge-free) | 62 | 33.2 [21.3, 44.7] | 31.2 [20.6, 42.0] | 2.0 [-11.3, 15.2] |
| goal-only classifier minus goal-constants (judge-free) | 62 | 24.6 [12.4, 36.5] | 31.2 [20.6, 42.0] | -6.6 [-20.3, 5.9] |
| Haiku minus Sonnet | 70 | 34.7 [23.8, 45.1] | 34.8 [23.6, 45.5] | -0.1 [-7.5, 7.5] |

## Where the pull toward the other steps' area comes from

The targets with two or more other-steps contexts, split by whether the proofs' Mathlib file areas differ too (the goal content visibly differs) or not (same file area, or a file area for only one proof: the judges read proofs of one library area differently).

| labeller | subset | targets | pull [CI] | minus goal-only classifier [CI] |
|---|---|---|---|---|
| Haiku | file areas differ too | 43 | 41.1 [26.9, 55.5] | 0.2 [-21.0, 20.3] |
| Sonnet | file areas differ too | 43 | 44.2 [30.5, 57.2] | 3.3 [-16.3, 21.3] |
| consensus (both agree) | file areas differ too | 31 | 51.9 [34.2, 69.0] | 3.2 [-19.7, 25.4] |
| goal-only classifier | file areas differ too | 43 | 40.9 [24.2, 57.0] |  |
| goal-constants (judge-free) | file areas differ too | 37 | 34.0 [20.1, 48.5] |  |
| goal-constants, target only (check: 0 by design) | file areas differ too | 23 | 0.0 [0.0, 0.0] |  |
| Haiku | file areas do not differ | 195 | 28.1 [21.6, 34.6] | 32.7 [23.2, 42.2] |
| Sonnet | file areas do not differ | 195 | 13.6 [8.0, 19.2] | 18.2 [10.4, 25.9] |
| consensus (both agree) | file areas do not differ | 91 | 18.4 [9.9, 26.7] | 20.9 [9.7, 33.3] |
| goal-only classifier | file areas do not differ | 195 | -4.5 [-10.4, 1.4] |  |
| goal-constants (judge-free) | file areas do not differ | 190 | 6.6 [3.2, 10.2] |  |
| goal-constants, target only (check: 0 by design) | file areas do not differ | 134 | 0.0 [0.0, 0.1] |  |

## Agreement on the same target: proofs in the same context against different contexts

Targets that have both kinds of pair (file-area context). Agreement is the chance that a label drawn from one proof's cell equals one drawn from the other's.

| labeller | targets | same context minus different contexts [CI] |
|---|---|---|
| Haiku | 27 | 39.6 [19.3, 59.7] |
| Sonnet | 27 | 27.1 [8.3, 44.1] |
| consensus (both agree) | 16 | 40.2 [14.3, 66.7] |
| goal-only classifier | 27 | 26.2 [10.5, 43.7] |
| goal-constants (judge-free) | 24 | 30.5 [12.3, 49.7] |
| goal-constants, target only (check: 0 by design) | 17 | 0.0 [0.0, 0.0] |

## Sensitivity

### Targets of 40+ characters

Shared: 684 targets (2,441 steps); with two or more file-area contexts 21, with two or more rest contexts 94.

| labeller | context | targets | pull [CI] |
|---|---|---|---|
| Haiku | file | 21 | 10.7 [-2.3, 27.1] |
| Sonnet | file | 21 | 19.5 [5.5, 36.8] |
| consensus (both agree) | file | 15 | 13.3 [0.0, 33.3] |
| goal-only classifier | file | 21 | 13.1 [1.2, 27.3] |
| goal-constants (judge-free) | file | 20 | 5.0 [0.0, 16.7] |
| goal-constants, target only (check: 0 by design) | file | 15 | 0.0 [0.0, 0.0] |
| Haiku | rest | 94 | 21.7 [12.1, 31.6] |
| Sonnet | rest | 94 | 19.9 [10.9, 29.2] |
| consensus (both agree) | rest | 41 | 20.6 [7.4, 34.3] |
| goal-only classifier | rest | 94 | -4.5 [-13.2, 4.1] |
| goal-constants (judge-free) | rest | 93 | 4.4 [-0.4, 9.6] |
| goal-constants, target only (check: 0 by design) | rest | 71 | 0.0 [0.0, 0.1] |

### Identical whole goal (hypotheses and target)

Shared: 141 targets (285 steps); with two or more file-area contexts 1, with two or more rest contexts 3.

| labeller | context | targets | pull [CI] |
|---|---|---|---|
| Haiku | file | 1 | -50.0 [-50.0, -50.0] |
| Sonnet | file | 1 | -50.0 [-50.0, -50.0] |
| consensus (both agree) | file | 1 | -50.0 [-50.0, -50.0] |
| goal-only classifier | file | 1 | 0.0 [0.0, 0.0] |
| Haiku | rest | 3 | 50.0 [0.0, 100.0] |
| Sonnet | rest | 3 | 33.3 [0.0, 100.0] |
| consensus (both agree) | rest | 2 | 50.0 [0.0, 100.0] |
| goal-only classifier | rest | 3 | 0.0 [0.0, 0.0] |
| goal-constants (judge-free) | rest | 2 | 0.0 [0.0, 0.0] |
| goal-constants, target only (check: 0 by design) | rest | 2 | 0.0 [0.0, 0.0] |


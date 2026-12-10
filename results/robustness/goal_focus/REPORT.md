# Area switches within one goal and where the goal in focus changes

Inputs: `data/repro/pilot_judge_labels.parquet`, `data/repro/pilot_steps.parquet`. 128559 tactic steps of 8423 pilot proofs; 91195 consensus-labelled steps; 83269 moves in 7781 proofs with two or more labelled steps. 2000 bootstrap resamples over proofs, seed 0.

## Headline

- 38.8% of moves change the goal in focus and 61.2% transform the same goal.
- Focus changes carry 53.3% [52.2%, 54.5%] of all area switches: their switch rate is 0.150 [0.144, 0.157] against 0.083 [0.079, 0.087] for same-goal moves (1.81 times).
- Proofs with at least one switch: 35.9% overall; with a same-goal switch 26.3%, with a focus-change switch 28.5%.
- Within-proof matched ratio (all three measures): same goal 0.761 [0.720, 0.804], focus change 0.968 [0.944, 0.994] (all moves 0.897).
- Calibrated by the goal-only classifier on the same pairs: same goal 0.840 [0.773, 0.912], focus change 0.986 [0.945, 1.026].
- Detour share: same goal 67.3% [65.9%, 68.6%], focus change 52.9% [51.6%, 54.2%] (all 59.6%).
- Several open goals in the state before a step: 0.85% of steps (the paper's 0.85% holds); but that state is the focused view: 29.8% of steps close every goal they show and 9.5% leave several goals.

## Open goals in the pretty-printed states

- Steps whose state before lists several goals: 0.85% (0.84% of consensus-labelled steps; turnstile-line and goal-block counts agree on 100.0% of states); 8.9% of proofs have such a step.
- States after a step: no goals 29.8%, several goals 9.5%, more goals than before 9.1%.
- Distribution of goals before (5 = five or more): {'1': 127471, '2': 764, '3': 171, '4': 93, '5': 60}; after: {'0': 38348, '1': 78041, '2': 10238, '3': 1243, '4': 504, '5': 185}.

The state before a tactic is the focused view (only the goals of the current bullet or nested block), so the small share of several-goal states does not mean that proofs rarely hold several goals.

## Transitions between consecutive tactic steps

| transition | steps |
|---|---|
| same | 77447 |
| split | 11647 |
| close | 30227 |
| jump | 815 |

## All moves

| kind | moves | share of moves | switch rate [95% CI] | share of switches [CI] | proofs with such a switch [CI] | detour share [CI] | rho_wp all three [CI] | rho_wp cosine [CI] | classifier rho_wp all three | calibrated all three [CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| all moves | 83269 | 100.0% | 0.109 [0.105, 0.113] | 100.0% [100.0%, 100.0%] | 35.9% [34.9%, 37.0%] | 59.6% [58.6%, 60.6%] | 0.897 [0.874, 0.919] | 0.826 [0.804, 0.849] | 0.957 | 0.937 [0.899, 0.976] |
| same goal | 50992 | 61.2% | 0.083 [0.079, 0.087] | 46.7% [45.5%, 47.8%] | 26.3% [25.4%, 27.3%] | 67.3% [65.9%, 68.6%] | 0.761 [0.720, 0.804] | 0.660 [0.625, 0.695] | 0.905 | 0.840 [0.773, 0.912] |
| focus change (any) | 32277 | 38.8% | 0.150 [0.144, 0.157] | 53.3% [52.2%, 54.5%] | 28.5% [27.5%, 29.4%] | 52.9% [51.6%, 54.2%] | 0.968 [0.944, 0.994] | 0.931 [0.905, 0.956] | 0.981 | 0.986 [0.945, 1.026] |
| focus: split | 8336 | 10.0% | 0.087 [0.080, 0.093] | 8.0% [7.5%, 8.5%] | 8.2% [7.6%, 8.8%] | 75.2% [72.2%, 78.2%] | 0.830 [0.764, 0.902] | 0.756 [0.693, 0.823] | 1.007 | 0.823 [0.733, 0.923] |
| focus: goal closed | 23361 | 28.1% | 0.173 [0.166, 0.180] | 44.5% [43.5%, 45.5%] | 26.6% [25.7%, 27.5%] | 48.5% [46.9%, 50.1%] | 0.996 [0.970, 1.023] | 0.967 [0.940, 0.993] | 0.974 | 1.022 [0.975, 1.067] |
| focus: other goal | 580 | 0.7% | 0.136 [0.109, 0.165] | 0.9% [0.7%, 1.1%] | 1.0% [0.8%, 1.2%] | 74.7% [64.7%, 84.1%] | 0.771 [0.592, 0.977] | 0.783 [0.611, 0.988] | 1.074 | 0.718 [0.507, 0.985] |

## Moves between consecutive tactic steps only

| kind | moves | share of moves | switch rate [95% CI] | share of switches [CI] | proofs with such a switch [CI] | detour share [CI] | rho_wp all three [CI] | rho_wp cosine [CI] | classifier rho_wp all three | calibrated all three [CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| all moves | 72128 | 100.0% | 0.079 [0.076, 0.083] | 100.0% [100.0%, 100.0%] | 29.0% [28.0%, 30.0%] | 61.5% [60.3%, 62.6%] | 0.820 [0.792, 0.848] | 0.727 [0.701, 0.753] | 0.944 | 0.869 [0.825, 0.915] |
| same goal | 47183 | 65.4% | 0.063 [0.060, 0.067] | 52.3% [50.9%, 53.7%] | 21.1% [20.2%, 22.0%] | 68.0% [66.3%, 69.5%] | 0.659 [0.615, 0.706] | 0.546 [0.510, 0.583] | 0.895 | 0.736 [0.665, 0.812] |
| focus change (any) | 24945 | 34.6% | 0.110 [0.104, 0.115] | 47.7% [46.3%, 49.1%] | 20.1% [19.2%, 20.9%] | 54.3% [52.5%, 56.0%] | 0.927 [0.895, 0.959] | 0.872 [0.841, 0.904] | 0.972 | 0.953 [0.903, 1.005] |
| focus: split | 7070 | 9.8% | 0.054 [0.048, 0.060] | 6.6% [6.0%, 7.3%] | 4.5% [4.1%, 5.0%] | 82.4% [78.4%, 86.0%] | 0.726 [0.646, 0.811] | 0.605 [0.533, 0.677] | 1.002 | 0.725 [0.624, 0.840] |
| focus: goal closed | 17433 | 24.2% | 0.133 [0.127, 0.141] | 40.6% [39.3%, 41.9%] | 18.5% [17.7%, 19.4%] | 49.4% [47.5%, 51.3%] | 0.967 [0.934, 1.002] | 0.933 [0.899, 0.969] | 0.966 | 1.002 [0.945, 1.059] |
| focus: other goal | 442 | 0.6% | 0.070 [0.047, 0.095] | 0.5% [0.4%, 0.7%] | 0.4% [0.3%, 0.5%] | 77.4% [60.0%, 91.3%] | 0.572 [0.349, 0.830] | 0.465 [0.278, 0.677] | 0.958 | 0.597 [0.344, 0.949] |

Gapped moves (labelled steps not consecutive in the proof): 13.4% of moves.

## Most frequent tactics at the first step of each kind of move

- close: exact (7670, switch 0.17), simp (3617, switch 0.14), rw (2889, switch 0.17), simpa (1271, switch 0.20), apply (862, switch 0.20), rwa (738, switch 0.18), refine (477, switch 0.24), rfl (470, switch 0.09)
- jump: swap (125, switch 0.09), rw (78, switch 0.19), simp (59, switch 0.12), have (55, switch 0.22), apply (29, switch 0.14), intro (29, switch 0.07), refine (27, switch 0.26), rotate_left (25, switch 0.00)
- same: rw (10180, switch 0.07), have (8238, switch 0.12), refine (4318, switch 0.11), intro (3642, switch 0.05), simp (3081, switch 0.07), obtain (2455, switch 0.11), apply (2371, switch 0.10), let (1687, switch 0.09)
- split: refine (1359, switch 0.12), by_cases (1061, switch 0.03), rw (883, switch 0.15), constructor (877, switch 0.03), apply (673, switch 0.09), rcases (667, switch 0.08), induction' (368, switch 0.02), cases' (338, switch 0.04)

## Rule

for consecutive tactic steps ``t`` and ``t + 1`` of one proof, with ``nb`` and ``na`` the
goals shown before and after ``t`` and ``g`` the first goal before ``t + 1``:

* ``close``: ``t`` leaves no goal (``na = 0``) or fewer goals than it found (``na < nb``): the goal in focus was
  closed and ``t + 1`` works on another goal;
* ``split``: ``t`` leaves more goals than it found (``na > nb``: ``constructor``, ``refine`` with several holes,
  ``cases``, ``induction``, ``by_cases``, ``have`` without a proof, a rewrite that adds a side condition) and
  ``t + 1`` works on one of them;
* ``same``: ``na = nb`` and ``g`` is the first goal after ``t`` (same block, or the same target with hypotheses
  that an untraced step changed): ``t + 1`` keeps transforming the goal ``t`` produced;
* ``jump``: ``na = nb`` and ``g`` is not the first goal after ``t``: a nested ``by`` block starts (``have h : P :=
  by ...``), or ``swap``, ``case`` or ``pick_goal`` moves to another goal.

A move between labelled steps ``i < j`` spans the transitions ``i .. j - 1`` (13% of moves skip steps where the
judges disagree).  It is a **same-goal move** when every transition is ``same``, and a **focus change**
otherwise; its focus-change kind is ``close`` if any transition closes a goal, else ``jump`` if any jumps, else
``split``.

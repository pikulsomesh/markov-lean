# Ingest goal-pass

Source: `branch expert-labels-goal 258617f1e945155957fbd106235829c502eeed4f; labels /tmp/tmp.KrvAUWIWlm/gp/data/expert/goal_only/labels.csv`. Lands in: app:expert (second pass), Sec. data first expert check, intro 'upper bound' sentence.

95 macros: 15 moved, 0 newly filled, 0 now missing, 13 new names, 0 dropped names, 67 unchanged.

## Changed

| macro | old | new | old value still typed in |
|---|---|---|---|
| `\resGoalRhoAllCalFirst` | +0.63 | n.e. |  |
| `\resGoalRhoAllCalFirstLo` | +0.06 | n.e. |  |
| `\resGoalRhoAllCalFirstHi` | +2.65 | n.e. |  |
| `\resGoalRhoAllCalMixed` | +0.65 | n.e. |  |
| `\resGoalRhoAllCalMixedLo` | -3.49 | n.e. |  |
| `\resGoalRhoAllCalMixedHi` | +7.99 | n.e. |  |
| `\resGoalRhoCosCalMixed` | +0.16 | n.e. |  |
| `\resGoalRhoCosCalMixedLo` | -1.00 | n.e. |  |
| `\resGoalRhoCosCalMixedHi` | +1.91 | n.e. |  |
| `\resGoalRhoAllCalMixedSure` | +223.89 | n.e. |  |
| `\resGoalRhoAllCalMixedSureLo` | -32.82 | n.e. |  |
| `\resGoalRhoAllCalMixedSureHi` | +33.77 | n.e. |  |
| `\resGoalRhoCosCalMixedSure` | -74.56 | n.e. |  |
| `\resGoalRhoCosCalMixedSureLo` | -18.03 | n.e. |  |
| `\resGoalRhoCosCalMixedSureHi` | +17.46 | n.e. |  |

## New macro names

| macro | value | note |
|---|---|---|
| `\resGoalMinutesFirstToLast` | 5.0 | minutes from first to last answer |
| `\resGoalNGoalOneGoal` | 95 | goal_vs_one_goal: steps |
| `\resGoalAgreeGoalOneGoal` | 72.6 | goal_vs_one_goal: agreement (%) |
| `\resGoalKappaGoalOneGoal` | 0.694 | goal_vs_one_goal: kappa |
| `\resGoalNFirstOneGoal` | 94 | first_vs_one_goal: steps |
| `\resGoalAgreeFirstOneGoal` | 76.6 | first_vs_one_goal: agreement (%) |
| `\resGoalKappaFirstOneGoal` | 0.743 | first_vs_one_goal: kappa |
| `\resGoalNOneGoalJudges` | 96 | one_goal_vs_consensus: steps |
| `\resGoalAgreeOneGoalJudges` | 56.2 | one_goal_vs_consensus: agreement (%) |
| `\resGoalKappaOneGoalJudges` | 0.527 | one_goal_vs_consensus: kappa |
| `\resGoalNSureGoalOneGoal` | 54 | sure_goal_vs_one_goal: steps |
| `\resGoalAgreeSureGoalOneGoal` | 83.3 | sure_goal_vs_one_goal: agreement (%) |
| `\resGoalKappaSureGoalOneGoal` | 0.808 | sure_goal_vs_one_goal: kappa |

## Current values typed as literals (swap in the macro)

| macro | value | typed at |
|---|---|---|
| `\resGoalKappaGoalFirst` | 0.714 | sections/appendix.tex:134 |
| `\resGoalKappaSureGoalFirst` | 0.977 | sections/confound.tex:32, sections/experiments.tex:61 |
| `\resGoalAgreeGoalOneGoal` | 72.6 | sections/suggest_appendix.tex:46 |
| `\resGoalKappaOneGoalJudges` | 0.527 | sections/dynamics_appendix.tex:95, sections/experiments.tex:130 |
| `\resGoalSwitchCalFirst` | +0.046 [+0.014, +0.089] | sections/experiments.tex:28, sections/expert_appendix.tex:20 |
| `\resGoalSwitchJudge` | 0.109 [0.105, 0.113] | sections/experiments.tex:29, sections/expert_appendix.tex:20 |
| `\resGoalPrecisionFirst` | 26 [9, 43] | sections/experiments.tex:27, sections/expert_appendix.tex:18 |

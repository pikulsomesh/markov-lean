# Ingest goal-pass

Source: `branch expert-labels-goal 258617f1e945155957fbd106235829c502eeed4f; labels /tmp/tmp.KrvAUWIWlm/gp/data/expert/goal_only/labels.csv`. Lands in: app:expert (second pass), Sec. data first expert check, intro 'upper bound' sentence.

82 macros: 0 moved, 0 newly filled, 0 now missing, 82 new names, 0 dropped names, 0 unchanged.

## New macro names

| macro | value | note |
|---|---|---|
| `\resGoalItems` | 96 | steps in the goal-only pass |
| `\resGoalLabelled` | 95 | steps labelled |
| `\resGoalCantTell` | 1 | steps marked can't tell |
| `\resGoalUnsure` | 22 | steps marked unsure |
| `\resGoalMedianSec` | 0.9 | median seconds a step, goal-only pass |
| `\resGoalMedianSecFirst` | 3.3 | same steps, first pass |
| `\resGoalNGoalFirst` | 93 | goal_vs_first: steps |
| `\resGoalAgreeGoalFirst` | 74.2 | goal_vs_first: agreement (%) |
| `\resGoalKappaGoalFirst` | 0.714 | goal_vs_first: kappa |
| `\resGoalNGoalJudges` | 95 | goal_vs_consensus: steps |
| `\resGoalAgreeGoalJudges` | 43.2 | goal_vs_consensus: agreement (%) |
| `\resGoalKappaGoalJudges` | 0.381 | goal_vs_consensus: kappa |
| `\resGoalNFirstJudges` | 94 | first_vs_consensus: steps |
| `\resGoalAgreeFirstJudges` | 52.1 | first_vs_consensus: agreement (%) |
| `\resGoalKappaFirstJudges` | 0.484 | first_vs_consensus: kappa |
| `\resGoalNSureGoalFirst` | 52 | sure_goal_vs_first: steps |
| `\resGoalAgreeSureGoalFirst` | 98.1 | sure_goal_vs_first: agreement (%) |
| `\resGoalKappaSureGoalFirst` | 0.977 | sure_goal_vs_first: kappa |
| `\resGoalNSureGoalJudges` | 54 | sure_goal_vs_consensus: steps |
| `\resGoalAgreeSureGoalJudges` | 53.7 | sure_goal_vs_consensus: agreement (%) |
| `\resGoalKappaSureGoalJudges` | 0.488 | sure_goal_vs_consensus: kappa |
| `\resGoalASwFirstPassPairs` | 23 | A1 first_pass pairs |
| `\resGoalASwFirstPassSwitchShare` | 26 | A1 first_pass switch_share (%) |
| `\resGoalASwFirstPassSurePairs` | 14 | A1 first_pass sure_pairs |
| `\resGoalASwFirstPassSureSwitches` | 1 | A1 first_pass sure_switches |
| `\resGoalASwGoalOnlyPairs` | 23 | A1 goal_only pairs |
| `\resGoalASwGoalOnlySwitchShare` | 9 | A1 goal_only switch_share (%) |
| `\resGoalASwGoalOnlySurePairs` | 19 | A1 goal_only sure_pairs |
| `\resGoalASwGoalOnlySureSwitches` | 1 | A1 goal_only sure_switches |
| `\resGoalFSwFirstPassPairs` | 23 | F1 first_pass pairs |
| `\resGoalFSwFirstPassSwitchShare` | 39 | F1 first_pass switch_share (%) |
| `\resGoalFSwFirstPassSurePairs` | 7 | F1 first_pass sure_pairs |
| `\resGoalFSwFirstPassSureSwitches` | 1 | F1 first_pass sure_switches |
| `\resGoalFSwGoalOnlyPairs` | 24 | F1 goal_only pairs |
| `\resGoalFSwGoalOnlySwitchShare` | 8 | F1 goal_only switch_share (%) |
| `\resGoalFSwGoalOnlySurePairs` | 15 | F1 goal_only sure_pairs |
| `\resGoalFSwGoalOnlySureSwitches` | 0 | F1 goal_only sure_switches |
| `\resGoalSwitchCalFirst` | +0.046 | estimates_first_pass: calibrated adjacent switch rate |
| `\resGoalSwitchCalFirstLo` | +0.014 | estimates_first_pass: calibrated adjacent switch rate (95% CI low) |
| `\resGoalSwitchCalFirstHi` | +0.089 | estimates_first_pass: calibrated adjacent switch rate (95% CI high) |
| `\resGoalSwitchJudge` | 0.109 | judges' adjacent switch rate |
| `\resGoalSwitchJudgeLo` | 0.105 | judges' adjacent switch rate (95% CI low) |
| `\resGoalSwitchJudgeHi` | 0.113 | judges' adjacent switch rate (95% CI high) |
| `\resGoalRhoAllCalFirst` | +0.63 | estimates_first_pass: rho_wp all3 calibrated |
| `\resGoalRhoAllCalFirstLo` | +0.06 | estimates_first_pass: rho_wp all3 calibrated (95% CI low) |
| `\resGoalRhoAllCalFirstHi` | +2.65 | estimates_first_pass: rho_wp all3 calibrated (95% CI high) |
| `\resGoalRhoAllEstimableFirst` | no | estimates_first_pass: rho_wp all3 estimable |
| `\resGoalRhoCosCalFirst` | +0.33 | estimates_first_pass: rho_wp head calibrated |
| `\resGoalRhoCosCalFirstLo` | -0.04 | estimates_first_pass: rho_wp head calibrated (95% CI low) |
| `\resGoalRhoCosCalFirstHi` | +0.96 | estimates_first_pass: rho_wp head calibrated (95% CI high) |
| `\resGoalRhoCosEstimableFirst` | yes | estimates_first_pass: rho_wp head estimable |
| `\resGoalPrecisionFirst` | 26 | estimates_first_pass: share of judge switches confirmed (%) |
| `\resGoalPrecisionFirstLo` | 9 | estimates_first_pass: share of judge switches confirmed (%) (95% CI low) |
| `\resGoalPrecisionFirstHi` | 43 | estimates_first_pass: share of judge switches confirmed (%) (95% CI high) |
| `\resGoalSwitchCalMixed` | +0.027 | estimates_goal_on_switch_pairs: calibrated adjacent switch rate |
| `\resGoalSwitchCalMixedLo` | +0.000 | estimates_goal_on_switch_pairs: calibrated adjacent switch rate (95% CI low) |
| `\resGoalSwitchCalMixedHi` | +0.069 | estimates_goal_on_switch_pairs: calibrated adjacent switch rate (95% CI high) |
| `\resGoalRhoAllCalMixed` | +0.65 | estimates_goal_on_switch_pairs: rho_wp all3 calibrated |
| `\resGoalRhoAllCalMixedLo` | -3.49 | estimates_goal_on_switch_pairs: rho_wp all3 calibrated (95% CI low) |
| `\resGoalRhoAllCalMixedHi` | +7.99 | estimates_goal_on_switch_pairs: rho_wp all3 calibrated (95% CI high) |
| `\resGoalRhoAllEstimableMixed` | no | estimates_goal_on_switch_pairs: rho_wp all3 estimable |
| `\resGoalRhoCosCalMixed` | +0.16 | estimates_goal_on_switch_pairs: rho_wp head calibrated |
| `\resGoalRhoCosCalMixedLo` | -1.00 | estimates_goal_on_switch_pairs: rho_wp head calibrated (95% CI low) |
| `\resGoalRhoCosCalMixedHi` | +1.91 | estimates_goal_on_switch_pairs: rho_wp head calibrated (95% CI high) |
| `\resGoalRhoCosEstimableMixed` | no | estimates_goal_on_switch_pairs: rho_wp head estimable |
| `\resGoalPrecisionMixed` | 9 | estimates_goal_on_switch_pairs: share of judge switches confirmed (%) |
| `\resGoalPrecisionMixedLo` | 0 | estimates_goal_on_switch_pairs: share of judge switches confirmed (%) (95% CI low) |
| `\resGoalPrecisionMixedHi` | 22 | estimates_goal_on_switch_pairs: share of judge switches confirmed (%) (95% CI high) |
| `\resGoalSwitchCalMixedSure` | +0.006 | estimates_goal_on_switch_pairs_without_unsure: calibrated adjacent switch rate |
| `\resGoalSwitchCalMixedSureLo` | -0.003 | estimates_goal_on_switch_pairs_without_unsure: calibrated adjacent switch rate (95% CI low) |
| `\resGoalSwitchCalMixedSureHi` | +0.019 | estimates_goal_on_switch_pairs_without_unsure: calibrated adjacent switch rate (95% CI high) |
| `\resGoalRhoAllCalMixedSure` | +223.89 | estimates_goal_on_switch_pairs_without_unsure: rho_wp all3 calibrated |
| `\resGoalRhoAllCalMixedSureLo` | -32.82 | estimates_goal_on_switch_pairs_without_unsure: rho_wp all3 calibrated (95% CI low) |
| `\resGoalRhoAllCalMixedSureHi` | +33.77 | estimates_goal_on_switch_pairs_without_unsure: rho_wp all3 calibrated (95% CI high) |
| `\resGoalRhoAllEstimableMixedSure` | no | estimates_goal_on_switch_pairs_without_unsure: rho_wp all3 estimable |
| `\resGoalRhoCosCalMixedSure` | -74.56 | estimates_goal_on_switch_pairs_without_unsure: rho_wp head calibrated |
| `\resGoalRhoCosCalMixedSureLo` | -18.03 | estimates_goal_on_switch_pairs_without_unsure: rho_wp head calibrated (95% CI low) |
| `\resGoalRhoCosCalMixedSureHi` | +17.46 | estimates_goal_on_switch_pairs_without_unsure: rho_wp head calibrated (95% CI high) |
| `\resGoalRhoCosEstimableMixedSure` | no | estimates_goal_on_switch_pairs_without_unsure: rho_wp head estimable |
| `\resGoalPrecisionMixedSure` | 5 | estimates_goal_on_switch_pairs_without_unsure: share of judge switches confirmed (%) |
| `\resGoalPrecisionMixedSureLo` | 0 | estimates_goal_on_switch_pairs_without_unsure: share of judge switches confirmed (%) (95% CI low) |
| `\resGoalPrecisionMixedSureHi` | 16 | estimates_goal_on_switch_pairs_without_unsure: share of judge switches confirmed (%) (95% CI high) |

## Current values typed as literals (swap in the macro)

| macro | value | typed at |
|---|---|---|
| `\resGoalKappaGoalFirst` | 0.714 | sections/appendix.tex:134 |
| `\resGoalKappaSureGoalFirst` | 0.977 | sections/confound.tex:32, sections/experiments.tex:61 |
| `\resGoalSwitchCalFirst` | +0.046 [+0.014, +0.089] | sections/experiments.tex:28, sections/expert_appendix.tex:20 |
| `\resGoalSwitchJudge` | 0.109 [0.105, 0.113] | sections/experiments.tex:29, sections/expert_appendix.tex:20 |
| `\resGoalPrecisionFirst` | 26 [9, 43] | sections/experiments.tex:27, sections/expert_appendix.tex:18 |

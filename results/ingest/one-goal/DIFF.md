# Ingest one-goal

Source: `branch one-goal-labels 165b6b50ca8c6fe45b9a3604f95e486f0e835f55; labels /tmp/tmp.VRorw3LggC/og/results/one_goal/stepfun-ai_step-5-preview/labels.parquet`. Lands in: app:expert (the one-goal judge paragraph), Sec. coherence-def / experiments.tex (coherence that reading neighbouring goals produces), confound.tex (calibration against goal-only labellers).

86 macros: 0 moved, 0 newly filled, 0 now missing, 86 new names, 0 dropped names, 0 unchanged.

## New macro names

| macro | value | note |
|---|---|---|
| `\resOGModel` | stepfun-ai/step-5-preview | one-goal judge model |
| `\resOGProofs` | 300 | proofs in the context-control sample |
| `\resOGSteps` | 4,237 | all_common: steps labelled in every condition |
| `\resOGProofsUsed` | 269 | all_common: proofs |
| `\resOGRhoAllBatched` | 0.860 | all_common: rho_wp all3 of batched |
| `\resOGRhoAllBatchedLo` | 0.754 | all_common: rho_wp all3 of batched (95% CI low) |
| `\resOGRhoAllBatchedHi` | 0.978 | all_common: rho_wp all3 of batched (95% CI high) |
| `\resOGRhoAllOneGoal` | 0.945 | all_common: rho_wp all3 of one_goal |
| `\resOGRhoAllOneGoalLo` | 0.864 | all_common: rho_wp all3 of one_goal (95% CI low) |
| `\resOGRhoAllOneGoalHi` | 1.038 | all_common: rho_wp all3 of one_goal (95% CI high) |
| `\resOGRhoAllOneGoalBare` | \tbd | all_common: rho_wp all3 of one_goal_bare |
| `\resOGRhoAllOneGoalBareLo` | \tbd | all_common: rho_wp all3 of one_goal_bare (95% CI low) |
| `\resOGRhoAllOneGoalBareHi` | \tbd | all_common: rho_wp all3 of one_goal_bare (95% CI high) |
| `\resOGRatioAllBatchedOverOneGoal` | 0.910 | all_common: batched/one_goal all3 (below 1: coherence that reading neighbours adds) |
| `\resOGRatioAllBatchedOverOneGoalLo` | 0.784 | all_common: batched/one_goal all3 (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGRatioAllBatchedOverOneGoalHi` | 1.040 | all_common: batched/one_goal all3 (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGRatioAllBatchedOverOneGoalBare` | \tbd | all_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) |
| `\resOGRatioAllBatchedOverOneGoalBareLo` | \tbd | all_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGRatioAllBatchedOverOneGoalBareHi` | \tbd | all_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGRhoCosBatched` | 0.761 | all_common: rho_wp head of batched |
| `\resOGRhoCosBatchedLo` | 0.658 | all_common: rho_wp head of batched (95% CI low) |
| `\resOGRhoCosBatchedHi` | 0.874 | all_common: rho_wp head of batched (95% CI high) |
| `\resOGRhoCosOneGoal` | 0.851 | all_common: rho_wp head of one_goal |
| `\resOGRhoCosOneGoalLo` | 0.776 | all_common: rho_wp head of one_goal (95% CI low) |
| `\resOGRhoCosOneGoalHi` | 0.931 | all_common: rho_wp head of one_goal (95% CI high) |
| `\resOGRhoCosOneGoalBare` | \tbd | all_common: rho_wp head of one_goal_bare |
| `\resOGRhoCosOneGoalBareLo` | \tbd | all_common: rho_wp head of one_goal_bare (95% CI low) |
| `\resOGRhoCosOneGoalBareHi` | \tbd | all_common: rho_wp head of one_goal_bare (95% CI high) |
| `\resOGRatioCosBatchedOverOneGoal` | 0.894 | all_common: batched/one_goal head (below 1: coherence that reading neighbours adds) |
| `\resOGRatioCosBatchedOverOneGoalLo` | 0.769 | all_common: batched/one_goal head (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGRatioCosBatchedOverOneGoalHi` | 1.040 | all_common: batched/one_goal head (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGRatioCosBatchedOverOneGoalBare` | \tbd | all_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) |
| `\resOGRatioCosBatchedOverOneGoalBareLo` | \tbd | all_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGRatioCosBatchedOverOneGoalBareHi` | \tbd | all_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGAgreeBatchedVsOneGoal` | 89.9 | all_common: step agreement batched vs one_goal (%) |
| `\resOGKappaBatchedVsOneGoal` | 0.842 | all_common: Cohen's kappa batched vs one_goal |
| `\resOGStepsCons` | 3,329 | claude_consensus_common: steps labelled in every condition |
| `\resOGProofsUsedCons` | 264 | claude_consensus_common: proofs |
| `\resOGRhoAllBatchedCons` | 0.842 | claude_consensus_common: rho_wp all3 of batched |
| `\resOGRhoAllBatchedConsLo` | 0.720 | claude_consensus_common: rho_wp all3 of batched (95% CI low) |
| `\resOGRhoAllBatchedConsHi` | 0.978 | claude_consensus_common: rho_wp all3 of batched (95% CI high) |
| `\resOGRhoAllOneGoalCons` | 0.997 | claude_consensus_common: rho_wp all3 of one_goal |
| `\resOGRhoAllOneGoalConsLo` | 0.896 | claude_consensus_common: rho_wp all3 of one_goal (95% CI low) |
| `\resOGRhoAllOneGoalConsHi` | 1.103 | claude_consensus_common: rho_wp all3 of one_goal (95% CI high) |
| `\resOGRhoAllOneGoalBareCons` | \tbd | claude_consensus_common: rho_wp all3 of one_goal_bare |
| `\resOGRhoAllOneGoalBareConsLo` | \tbd | claude_consensus_common: rho_wp all3 of one_goal_bare (95% CI low) |
| `\resOGRhoAllOneGoalBareConsHi` | \tbd | claude_consensus_common: rho_wp all3 of one_goal_bare (95% CI high) |
| `\resOGRhoAllConsensusCons` | 0.915 | claude_consensus_common: rho_wp all3 of consensus |
| `\resOGRhoAllConsensusConsLo` | 0.794 | claude_consensus_common: rho_wp all3 of consensus (95% CI low) |
| `\resOGRhoAllConsensusConsHi` | 1.042 | claude_consensus_common: rho_wp all3 of consensus (95% CI high) |
| `\resOGRatioAllBatchedOverOneGoalCons` | 0.844 | claude_consensus_common: batched/one_goal all3 (below 1: coherence that reading neighbours adds) |
| `\resOGRatioAllBatchedOverOneGoalConsLo` | 0.730 | claude_consensus_common: batched/one_goal all3 (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGRatioAllBatchedOverOneGoalConsHi` | 0.973 | claude_consensus_common: batched/one_goal all3 (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGRatioAllConsensusOverOneGoalCons` | 0.918 | claude_consensus_common: consensus/one_goal all3 (below 1: coherence that reading neighbours adds) |
| `\resOGRatioAllConsensusOverOneGoalConsLo` | 0.783 | claude_consensus_common: consensus/one_goal all3 (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGRatioAllConsensusOverOneGoalConsHi` | 1.068 | claude_consensus_common: consensus/one_goal all3 (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGRatioAllBatchedOverOneGoalBareCons` | \tbd | claude_consensus_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) |
| `\resOGRatioAllBatchedOverOneGoalBareConsLo` | \tbd | claude_consensus_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGRatioAllBatchedOverOneGoalBareConsHi` | \tbd | claude_consensus_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGRhoCosBatchedCons` | 0.792 | claude_consensus_common: rho_wp head of batched |
| `\resOGRhoCosBatchedConsLo` | 0.665 | claude_consensus_common: rho_wp head of batched (95% CI low) |
| `\resOGRhoCosBatchedConsHi` | 0.928 | claude_consensus_common: rho_wp head of batched (95% CI high) |
| `\resOGRhoCosOneGoalCons` | 0.875 | claude_consensus_common: rho_wp head of one_goal |
| `\resOGRhoCosOneGoalConsLo` | 0.783 | claude_consensus_common: rho_wp head of one_goal (95% CI low) |
| `\resOGRhoCosOneGoalConsHi` | 0.972 | claude_consensus_common: rho_wp head of one_goal (95% CI high) |
| `\resOGRhoCosOneGoalBareCons` | \tbd | claude_consensus_common: rho_wp head of one_goal_bare |
| `\resOGRhoCosOneGoalBareConsLo` | \tbd | claude_consensus_common: rho_wp head of one_goal_bare (95% CI low) |
| `\resOGRhoCosOneGoalBareConsHi` | \tbd | claude_consensus_common: rho_wp head of one_goal_bare (95% CI high) |
| `\resOGRhoCosConsensusCons` | 0.871 | claude_consensus_common: rho_wp head of consensus |
| `\resOGRhoCosConsensusConsLo` | 0.752 | claude_consensus_common: rho_wp head of consensus (95% CI low) |
| `\resOGRhoCosConsensusConsHi` | 0.992 | claude_consensus_common: rho_wp head of consensus (95% CI high) |
| `\resOGRatioCosBatchedOverOneGoalCons` | 0.906 | claude_consensus_common: batched/one_goal head (below 1: coherence that reading neighbours adds) |
| `\resOGRatioCosBatchedOverOneGoalConsLo` | 0.764 | claude_consensus_common: batched/one_goal head (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGRatioCosBatchedOverOneGoalConsHi` | 1.080 | claude_consensus_common: batched/one_goal head (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGRatioCosConsensusOverOneGoalCons` | 0.996 | claude_consensus_common: consensus/one_goal head (below 1: coherence that reading neighbours adds) |
| `\resOGRatioCosConsensusOverOneGoalConsLo` | 0.849 | claude_consensus_common: consensus/one_goal head (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGRatioCosConsensusOverOneGoalConsHi` | 1.165 | claude_consensus_common: consensus/one_goal head (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGRatioCosBatchedOverOneGoalBareCons` | \tbd | claude_consensus_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) |
| `\resOGRatioCosBatchedOverOneGoalBareConsLo` | \tbd | claude_consensus_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGRatioCosBatchedOverOneGoalBareConsHi` | \tbd | claude_consensus_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGAgreeBatchedVsOneGoalCons` | 92.6 | claude_consensus_common: step agreement batched vs one_goal (%) |
| `\resOGKappaBatchedVsOneGoalCons` | 0.877 | claude_consensus_common: Cohen's kappa batched vs one_goal |
| `\resOGAgreeConsensusVsOneGoalCons` | \tbd | claude_consensus_common: step agreement consensus vs one_goal (%) |
| `\resOGKappaConsensusVsOneGoalCons` | \tbd | claude_consensus_common: Cohen's kappa consensus vs one_goal |
| `\resOGAgreeBatchedVsConsensusCons` | 85.9 | claude_consensus_common: step agreement batched vs consensus (%) |
| `\resOGKappaBatchedVsConsensusCons` | 0.777 | claude_consensus_common: Cohen's kappa batched vs consensus |

## Current values typed as literals (swap in the macro)

| macro | value | typed at |
|---|---|---|
| `\resOGProofsUsed` | 269 | sections/dynamics_appendix.tex:9 |
| `\resOGRhoAllOneGoal` | 0.945 [0.864, 1.038] | sections/appendix.tex:143 |
| `\resOGRatioCosBatchedOverOneGoal` | 0.894 [0.769, 1.040] | sections/review_checks.tex:110 |
| `\resOGKappaBatchedVsOneGoal` | 0.842 | sections/dynamics_appendix.tex:56, sections/review_checks.tex:89 |
| `\resOGRhoAllBatchedCons` | 0.842 [0.720, 0.978] | sections/dynamics_appendix.tex:56, sections/review_checks.tex:89 |
| `\resOGRhoAllOneGoalCons` | 0.997 [0.896, 1.103] | sections/review_checks.tex:122 |
| `\resOGRatioAllBatchedOverOneGoalCons` | 0.844 [0.730, 0.973] | sections/review_checks.tex:94 |
| `\resOGRatioAllConsensusOverOneGoalCons` | 0.918 [0.783, 1.068] | sections/review_checks.tex:62 |
| `\resOGRhoCosBatchedCons` | 0.792 [0.665, 0.928] | sections/appendix.tex:142, sections/review_checks.tex:111 |
| `\resOGRhoCosConsensusCons` | 0.871 [0.752, 0.992] | sections/review_checks.tex:108 |
| `\resOGRatioCosBatchedOverOneGoalCons` | 0.906 [0.764, 1.080] | sections/review_checks.tex:91 |

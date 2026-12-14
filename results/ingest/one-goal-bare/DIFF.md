# Ingest one-goal-bare

Source: `branch one-goal-bare-labels f5c21a578582d270e2c7e2d6e4135c5cd4c1f351; labels /tmp/tmp.atjNeX7BRm/ogb/results/one_goal/stepfun-ai_step-5-preview_goal/labels.parquet`. Lands in: app:one-goal (review_checks.tex: the larger relabel with theorem names hidden), experiments.tex and discussion.tex (the order-effect sentences that point to it).

62 macros: 0 moved, 0 newly filled, 0 now missing, 62 new names, 0 dropped names, 0 unchanged.

## New macro names

| macro | value | note |
|---|---|---|
| `\resOGBModel` | stepfun-ai/step-5-preview | one-goal judge model |
| `\resOGBProofs` | 1,000 | proofs in the context-control sample |
| `\resOGBSteps` | 15,205 | all_common: steps labelled in every condition |
| `\resOGBProofsUsed` | 980 | all_common: proofs |
| `\resOGBRhoAllBatched` | 0.865 | all_common: rho_wp all3 of batched |
| `\resOGBRhoAllBatchedLo` | 0.805 | all_common: rho_wp all3 of batched (95% CI low) |
| `\resOGBRhoAllBatchedHi` | 0.928 | all_common: rho_wp all3 of batched (95% CI high) |
| `\resOGBRhoAllOneGoalBare` | 1.019 | all_common: rho_wp all3 of one_goal_bare |
| `\resOGBRhoAllOneGoalBareLo` | 0.964 | all_common: rho_wp all3 of one_goal_bare (95% CI low) |
| `\resOGBRhoAllOneGoalBareHi` | 1.076 | all_common: rho_wp all3 of one_goal_bare (95% CI high) |
| `\resOGBRatioAllBatchedOverOneGoalBare` | 0.849 | all_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) |
| `\resOGBRatioAllBatchedOverOneGoalBareLo` | 0.790 | all_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGBRatioAllBatchedOverOneGoalBareHi` | 0.912 | all_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGBRhoCosBatched` | 0.745 | all_common: rho_wp head of batched |
| `\resOGBRhoCosBatchedLo` | 0.688 | all_common: rho_wp head of batched (95% CI low) |
| `\resOGBRhoCosBatchedHi` | 0.804 | all_common: rho_wp head of batched (95% CI high) |
| `\resOGBRhoCosOneGoalBare` | 0.914 | all_common: rho_wp head of one_goal_bare |
| `\resOGBRhoCosOneGoalBareLo` | 0.866 | all_common: rho_wp head of one_goal_bare (95% CI low) |
| `\resOGBRhoCosOneGoalBareHi` | 0.965 | all_common: rho_wp head of one_goal_bare (95% CI high) |
| `\resOGBRatioCosBatchedOverOneGoalBare` | 0.814 | all_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) |
| `\resOGBRatioCosBatchedOverOneGoalBareLo` | 0.749 | all_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGBRatioCosBatchedOverOneGoalBareHi` | 0.883 | all_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGBAgreeBatchedVsOneGoalBare` | 86.6 | all_common: step agreement batched vs one_goal_bare (%) |
| `\resOGBKappaBatchedVsOneGoalBare` | 0.831 | all_common: Cohen's kappa batched vs one_goal_bare |
| `\resOGBStepsCons` | 11,667 | claude_consensus_common: steps labelled in every condition |
| `\resOGBProofsUsedCons` | 939 | claude_consensus_common: proofs |
| `\resOGBRhoAllBatchedCons` | 0.846 | claude_consensus_common: rho_wp all3 of batched |
| `\resOGBRhoAllBatchedConsLo` | 0.767 | claude_consensus_common: rho_wp all3 of batched (95% CI low) |
| `\resOGBRhoAllBatchedConsHi` | 0.932 | claude_consensus_common: rho_wp all3 of batched (95% CI high) |
| `\resOGBRhoAllOneGoalBareCons` | 1.006 | claude_consensus_common: rho_wp all3 of one_goal_bare |
| `\resOGBRhoAllOneGoalBareConsLo` | 0.938 | claude_consensus_common: rho_wp all3 of one_goal_bare (95% CI low) |
| `\resOGBRhoAllOneGoalBareConsHi` | 1.077 | claude_consensus_common: rho_wp all3 of one_goal_bare (95% CI high) |
| `\resOGBRhoAllConsensusCons` | 0.882 | claude_consensus_common: rho_wp all3 of consensus |
| `\resOGBRhoAllConsensusConsLo` | 0.820 | claude_consensus_common: rho_wp all3 of consensus (95% CI low) |
| `\resOGBRhoAllConsensusConsHi` | 0.943 | claude_consensus_common: rho_wp all3 of consensus (95% CI high) |
| `\resOGBRatioAllBatchedOverOneGoalBareCons` | 0.841 | claude_consensus_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) |
| `\resOGBRatioAllBatchedOverOneGoalBareConsLo` | 0.767 | claude_consensus_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGBRatioAllBatchedOverOneGoalBareConsHi` | 0.920 | claude_consensus_common: batched/one_goal_bare all3 (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGBRatioAllConsensusOverOneGoalBareCons` | 0.876 | claude_consensus_common: consensus/one_goal_bare all3 (below 1: coherence that reading neighbours adds) |
| `\resOGBRatioAllConsensusOverOneGoalBareConsLo` | 0.812 | claude_consensus_common: consensus/one_goal_bare all3 (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGBRatioAllConsensusOverOneGoalBareConsHi` | 0.949 | claude_consensus_common: consensus/one_goal_bare all3 (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGBRhoCosBatchedCons` | 0.717 | claude_consensus_common: rho_wp head of batched |
| `\resOGBRhoCosBatchedConsLo` | 0.641 | claude_consensus_common: rho_wp head of batched (95% CI low) |
| `\resOGBRhoCosBatchedConsHi` | 0.798 | claude_consensus_common: rho_wp head of batched (95% CI high) |
| `\resOGBRhoCosOneGoalBareCons` | 0.891 | claude_consensus_common: rho_wp head of one_goal_bare |
| `\resOGBRhoCosOneGoalBareConsLo` | 0.827 | claude_consensus_common: rho_wp head of one_goal_bare (95% CI low) |
| `\resOGBRhoCosOneGoalBareConsHi` | 0.957 | claude_consensus_common: rho_wp head of one_goal_bare (95% CI high) |
| `\resOGBRhoCosConsensusCons` | 0.808 | claude_consensus_common: rho_wp head of consensus |
| `\resOGBRhoCosConsensusConsLo` | 0.750 | claude_consensus_common: rho_wp head of consensus (95% CI low) |
| `\resOGBRhoCosConsensusConsHi` | 0.872 | claude_consensus_common: rho_wp head of consensus (95% CI high) |
| `\resOGBRatioCosBatchedOverOneGoalBareCons` | 0.805 | claude_consensus_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) |
| `\resOGBRatioCosBatchedOverOneGoalBareConsLo` | 0.724 | claude_consensus_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGBRatioCosBatchedOverOneGoalBareConsHi` | 0.889 | claude_consensus_common: batched/one_goal_bare head (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGBRatioCosConsensusOverOneGoalBareCons` | 0.908 | claude_consensus_common: consensus/one_goal_bare head (below 1: coherence that reading neighbours adds) |
| `\resOGBRatioCosConsensusOverOneGoalBareConsLo` | 0.834 | claude_consensus_common: consensus/one_goal_bare head (below 1: coherence that reading neighbours adds) (95% CI low) |
| `\resOGBRatioCosConsensusOverOneGoalBareConsHi` | 0.991 | claude_consensus_common: consensus/one_goal_bare head (below 1: coherence that reading neighbours adds) (95% CI high) |
| `\resOGBAgreeBatchedVsOneGoalBareCons` | 90.2 | claude_consensus_common: step agreement batched vs one_goal_bare (%) |
| `\resOGBKappaBatchedVsOneGoalBareCons` | 0.873 | claude_consensus_common: Cohen's kappa batched vs one_goal_bare |
| `\resOGBAgreeConsensusVsOneGoalBareCons` | \tbd | claude_consensus_common: step agreement consensus vs one_goal_bare (%) |
| `\resOGBKappaConsensusVsOneGoalBareCons` | \tbd | claude_consensus_common: Cohen's kappa consensus vs one_goal_bare |
| `\resOGBAgreeBatchedVsConsensusCons` | 88.7 | claude_consensus_common: step agreement batched vs consensus (%) |
| `\resOGBKappaBatchedVsConsensusCons` | 0.855 | claude_consensus_common: Cohen's kappa batched vs consensus |

## Current values typed as literals (swap in the macro)

| macro | value | typed at |
|---|---|---|
| `\resOGBRatioAllBatchedOverOneGoalBare` | 0.849 [0.790, 0.912] | sections/review_checks.tex:65, sections/review_checks.tex:91 |
| `\resOGBRhoCosBatched` | 0.745 [0.688, 0.804] | sections/review_checks.tex:71, sections/review_checks.tex:95 |
| `\resOGBRhoCosOneGoalBare` | 0.914 [0.866, 0.965] | sections/review_checks.tex:92 |
| `\resOGBRatioCosBatchedOverOneGoalBare` | 0.814 [0.749, 0.883] | sections/suggest_appendix.tex:38 |
| `\resOGBRhoAllConsensusCons` | 0.882 [0.820, 0.943] | sections/review_checks.tex:214 |
| `\resOGBKappaBatchedVsOneGoalBareCons` | 0.873 | sections/review_checks.tex:104 |
| `\resOGBKappaBatchedVsConsensusCons` | 0.855 | sections/dynamics_appendix.tex:64 |

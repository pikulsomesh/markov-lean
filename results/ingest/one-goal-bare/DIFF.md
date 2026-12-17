# Ingest one-goal-bare

Source: `results/calibration/one_goal/nvidia_nemotron-3.5-super-vl-120b-a12b_goal`. Lands in: app:one-goal (review_checks.tex: the larger relabel with theorem names hidden), experiments.tex and discussion.tex (the order-effect sentences that point to it).

62 macros: 59 moved, 0 newly filled, 0 now missing, 0 new names, 0 dropped names, 3 unchanged.

## Changed

| macro | old | new | old value still typed in |
|---|---|---|---|
| `\resOGBModel` | stepfun-ai/step-5-preview | nvidia/nemotron-3.5-super-vl-120b-a12b |  |
| `\resOGBSteps` | 15,258 | 15,969 |  |
| `\resOGBProofsUsed` | 982 | 1,000 | sections/main_full_appendix.tex:36 |
| `\resOGBRhoAllBatched` | 0.867 | 0.899 | sections/main_full_appendix.tex:271, sections/review_checks.tex:166 |
| `\resOGBRhoAllBatchedLo` | 0.809 | 0.856 |  |
| `\resOGBRhoAllBatchedHi` | 0.928 | 0.942 |  |
| `\resOGBRhoAllOneGoalBare` | 1.017 | 1.015 | sections/experiments.tex:140 |
| `\resOGBRhoAllOneGoalBareLo` | 0.964 | 0.972 |  |
| `\resOGBRhoAllOneGoalBareHi` | 1.069 | 1.064 |  |
| `\resOGBRatioAllBatchedOverOneGoalBare` | 0.853 | 0.886 | sections/appendix.tex:220, sections/main_full_appendix.tex:69, sections/main_full_appendix.tex:400 |
| `\resOGBRatioAllBatchedOverOneGoalBareLo` | 0.793 | 0.828 |  |
| `\resOGBRatioAllBatchedOverOneGoalBareHi` | 0.915 | 0.941 |  |
| `\resOGBRhoCosBatched` | 0.745 | 0.869 | sections/abstract.tex:35, sections/appendix.tex:46, sections/confound.tex:93, sections/experiments.tex:123, sections/experiments.tex:206, sections/main_full_appendix.tex:52 |
| `\resOGBRhoCosBatchedLo` | 0.688 | 0.831 |  |
| `\resOGBRhoCosBatchedHi` | 0.806 | 0.909 |  |
| `\resOGBRhoCosOneGoalBare` | 0.910 | 0.966 |  |
| `\resOGBRhoCosOneGoalBareLo` | 0.865 | 0.920 |  |
| `\resOGBRhoCosOneGoalBareHi` | 0.958 | 1.016 |  |
| `\resOGBRatioCosBatchedOverOneGoalBare` | 0.819 | 0.900 | sections/dynamics_appendix.tex:92, sections/dynamics_appendix.tex:157 |
| `\resOGBRatioCosBatchedOverOneGoalBareLo` | 0.753 | 0.843 |  |
| `\resOGBRatioCosBatchedOverOneGoalBareHi` | 0.887 | 0.957 |  |
| `\resOGBAgreeBatchedVsOneGoalBare` | 86.6 | 75.2 |  |
| `\resOGBKappaBatchedVsOneGoalBare` | 0.831 | 0.693 | sections/main_full_appendix.tex:370 |
| `\resOGBStepsCons` | 11,701 | 12,127 |  |
| `\resOGBProofsUsedCons` | 941 | 959 |  |
| `\resOGBRhoAllBatchedCons` | 0.855 | 0.920 | sections/dynamics_appendix.tex:92, sections/main_full_appendix.tex:232, sections/main_full_appendix.tex:294, sections/main_full_appendix.tex:423, sections/projects_like_appendix.tex:42 |
| `\resOGBRhoAllBatchedConsLo` | 0.778 | 0.869 |  |
| `\resOGBRhoAllBatchedConsHi` | 0.936 | 0.975 |  |
| `\resOGBRhoAllOneGoalBareCons` | 1.009 | 1.042 |  |
| `\resOGBRhoAllOneGoalBareConsLo` | 0.945 | 0.973 |  |
| `\resOGBRhoAllOneGoalBareConsHi` | 1.079 | 1.113 |  |
| `\resOGBRhoAllConsensusCons` | 0.878 | 0.877 | sections/review_checks.tex:87 |
| `\resOGBRhoAllConsensusConsLo` | 0.819 | 0.821 |  |
| `\resOGBRhoAllConsensusConsHi` | 0.938 | 0.935 |  |
| `\resOGBRatioAllBatchedOverOneGoalBareCons` | 0.847 | 0.883 | sections/experiments.tex:305, sections/review_checks.tex:301 |
| `\resOGBRatioAllBatchedOverOneGoalBareConsLo` | 0.770 | 0.816 |  |
| `\resOGBRatioAllBatchedOverOneGoalBareConsHi` | 0.928 | 0.955 |  |
| `\resOGBRatioAllConsensusOverOneGoalBareCons` | 0.870 | 0.842 |  |
| `\resOGBRatioAllConsensusOverOneGoalBareConsLo` | 0.801 | 0.775 |  |
| `\resOGBRatioAllConsensusOverOneGoalBareConsHi` | 0.944 | 0.916 |  |
| `\resOGBRhoCosBatchedCons` | 0.727 | 0.895 |  |
| `\resOGBRhoCosBatchedConsLo` | 0.656 | 0.836 |  |
| `\resOGBRhoCosBatchedConsHi` | 0.804 | 0.960 |  |
| `\resOGBRhoCosOneGoalBareCons` | 0.895 | 1.011 | sections/method.tex:33 |
| `\resOGBRhoCosOneGoalBareConsLo` | 0.836 | 0.950 |  |
| `\resOGBRhoCosOneGoalBareConsHi` | 0.960 | 1.080 |  |
| `\resOGBRhoCosConsensusCons` | 0.811 | 0.812 | sections/judges_ai_human.tex:63, sections/main_full_appendix.tex:271 |
| `\resOGBRhoCosConsensusConsLo` | 0.751 | 0.756 |  |
| `\resOGBRhoCosConsensusConsHi` | 0.872 | 0.874 |  |
| `\resOGBRatioCosBatchedOverOneGoalBareCons` | 0.812 | 0.886 |  |
| `\resOGBRatioCosBatchedOverOneGoalBareConsLo` | 0.730 | 0.821 |  |
| `\resOGBRatioCosBatchedOverOneGoalBareConsHi` | 0.895 | 0.953 |  |
| `\resOGBRatioCosConsensusOverOneGoalBareCons` | 0.906 | 0.804 | sections/appendix.tex:220, sections/main_full_appendix.tex:400, sections/review_checks.tex:94 |
| `\resOGBRatioCosConsensusOverOneGoalBareConsLo` | 0.831 | 0.738 |  |
| `\resOGBRatioCosConsensusOverOneGoalBareConsHi` | 0.985 | 0.873 |  |
| `\resOGBAgreeBatchedVsOneGoalBareCons` | 90.2 | 80.5 | sections/main_full_appendix.tex:123 |
| `\resOGBKappaBatchedVsOneGoalBareCons` | 0.872 | 0.753 | sections/appendix.tex:205, sections/experiments.tex:86, sections/experiments.tex:305, sections/review_checks.tex:126 |
| `\resOGBAgreeBatchedVsConsensusCons` | 88.6 | 80.1 | sections/judges_ai_human.tex:36 |
| `\resOGBKappaBatchedVsConsensusCons` | 0.854 | 0.750 | sections/appendix.tex:389, sections/appendix.tex:411, sections/appendix.tex:412, sections/main_full_appendix.tex:257 |

## Current values typed as literals (swap in the macro)

| macro | value | typed at |
|---|---|---|
| `\resOGBModel` | nvidia/nemotron-3.5-super-vl-120b-a12b | sections/appendix.tex:178 |
| `\resOGBRhoAllBatched` | 0.899 [0.856, 0.942] | sections/review_checks.tex:104 |
| `\resOGBRhoAllOneGoalBare` | 1.015 [0.972, 1.064] | sections/main_full_appendix.tex:355 |
| `\resOGBRatioAllBatchedOverOneGoalBare` | 0.886 [0.828, 0.941] | sections/dynamics_appendix.tex:74, sections/experiments.tex:140 |
| `\resOGBRhoCosBatched` | 0.869 [0.831, 0.909] | sections/appendix.tex:415, sections/main_full_appendix.tex:370, sections/projects_like_appendix.tex:41 |
| `\resOGBKappaBatchedVsOneGoalBare` | 0.693 | sections/appendix.tex:256 |
| `\resOGBRatioAllConsensusOverOneGoalBareCons` | 0.842 [0.775, 0.916] | sections/dynamics_appendix.tex:92, sections/review_checks.tex:92 |
| `\resOGBRhoCosBatchedCons` | 0.895 [0.836, 0.960] | sections/method.tex:33 |
| `\resOGBRhoCosOneGoalBareCons` | 1.011 [0.950, 1.080] | sections/abstract.tex:35, sections/appendix.tex:46, sections/confound.tex:93, sections/experiments.tex:123, sections/experiments.tex:206, sections/main_full_appendix.tex:52 |
| `\resOGBRatioCosBatchedOverOneGoalBareCons` | 0.886 [0.821, 0.953] | sections/dynamics_appendix.tex:74, sections/experiments.tex:140 |
| `\resOGBRatioCosConsensusOverOneGoalBareCons` | 0.804 [0.738, 0.873] | sections/main_full_appendix.tex:325 |
| `\resOGBKappaBatchedVsOneGoalBareCons` | 0.753 | sections/appendix.tex:261, sections/main_full_appendix.tex:323 |
| `\resOGBAgreeBatchedVsConsensusCons` | 80.1 | sections/experiments.tex:39 |

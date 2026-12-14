# One goal per call: stepfun-ai/step-5-preview

Context-control sample (1000 proofs).  rho_wp on the same steps, pairs and cells for each labelling; 95% paired proof bootstrap.  Below 1 for batched / one-goal: coherence that only reading neighbouring goals produces.

## Steps labelled in every condition (15,258 steps, 982 proofs)

| labelling | rho_wp all three | rho_wp cosine |
|---|---|---|
| batched | 0.867 [0.809, 0.928] | 0.745 [0.688, 0.806] |
| one_goal_bare | 1.017 [0.964, 1.069] | 0.910 [0.865, 0.958] |

| ratio | all three | cosine |
|---|---|---|
| batched/one_goal_bare | 0.853 [0.793, 0.915] | 0.819 [0.753, 0.887] |

| step agreement | n | agreement | kappa |
|---|---|---|---|
| batched vs one_goal_bare | 15258 | 0.866 | 0.831 |

## Same, and labelled by the Claude consensus (11,701 steps, 941 proofs)

| labelling | rho_wp all three | rho_wp cosine |
|---|---|---|
| batched | 0.855 [0.778, 0.936] | 0.727 [0.656, 0.804] |
| one_goal_bare | 1.009 [0.945, 1.079] | 0.895 [0.836, 0.960] |
| consensus | 0.878 [0.819, 0.938] | 0.811 [0.751, 0.872] |

| ratio | all three | cosine |
|---|---|---|
| batched/one_goal_bare | 0.847 [0.770, 0.928] | 0.812 [0.730, 0.895] |
| consensus/one_goal_bare | 0.870 [0.801, 0.944] | 0.906 [0.831, 0.985] |

| step agreement | n | agreement | kappa |
|---|---|---|---|
| batched vs one_goal_bare | 11701 | 0.902 | 0.872 |
| batched vs consensus | 11701 | 0.886 | 0.854 |
| one_goal_bare vs consensus | 11701 | 0.865 | 0.828 |

# One goal per call: stepfun-ai/step-5-preview

Context-control sample (1000 proofs).  rho_wp on the same steps, pairs and cells for each labelling; 95% paired proof bootstrap.  Below 1 for batched / one-goal: coherence that only reading neighbouring goals produces.

## Steps labelled in every condition (15,205 steps, 980 proofs)

| labelling | rho_wp all three | rho_wp cosine |
|---|---|---|
| batched | 0.865 [0.805, 0.928] | 0.745 [0.688, 0.804] |
| one_goal_bare | 1.019 [0.964, 1.076] | 0.914 [0.866, 0.965] |

| ratio | all three | cosine |
|---|---|---|
| batched/one_goal_bare | 0.849 [0.790, 0.912] | 0.814 [0.749, 0.883] |

| step agreement | n | agreement | kappa |
|---|---|---|---|
| batched vs one_goal_bare | 15205 | 0.866 | 0.831 |

## Same, and labelled by the Claude consensus (11,667 steps, 939 proofs)

| labelling | rho_wp all three | rho_wp cosine |
|---|---|---|
| batched | 0.846 [0.767, 0.932] | 0.717 [0.641, 0.798] |
| one_goal_bare | 1.006 [0.938, 1.077] | 0.891 [0.827, 0.957] |
| consensus | 0.882 [0.820, 0.943] | 0.808 [0.750, 0.872] |

| ratio | all three | cosine |
|---|---|---|
| batched/one_goal_bare | 0.841 [0.767, 0.920] | 0.805 [0.724, 0.889] |
| consensus/one_goal_bare | 0.876 [0.812, 0.949] | 0.908 [0.834, 0.991] |

| step agreement | n | agreement | kappa |
|---|---|---|---|
| batched vs one_goal_bare | 11667 | 0.902 | 0.873 |
| batched vs consensus | 11667 | 0.887 | 0.855 |
| one_goal_bare vs consensus | 11667 | 0.866 | 0.828 |

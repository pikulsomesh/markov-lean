# One goal per call: nvidia/nemotron-3.5-super-vl-120b-a12b

Context-control sample (1000 proofs).  rho_wp on the same steps, pairs and cells for each labelling; 95% paired proof bootstrap.  Below 1 for batched / one-goal: coherence that only reading neighbouring goals produces.

## Steps labelled in every condition (15,969 steps, 1000 proofs)

| labelling | rho_wp all three | rho_wp cosine |
|---|---|---|
| batched | 0.899 [0.856, 0.942] | 0.869 [0.831, 0.909] |
| one_goal_bare | 1.015 [0.972, 1.064] | 0.966 [0.920, 1.016] |

| ratio | all three | cosine |
|---|---|---|
| batched/one_goal_bare | 0.886 [0.828, 0.941] | 0.900 [0.843, 0.957] |

| step agreement | n | agreement | kappa |
|---|---|---|---|
| batched vs one_goal_bare | 15969 | 0.752 | 0.693 |

## Same, and labelled by the Claude consensus (12,127 steps, 959 proofs)

| labelling | rho_wp all three | rho_wp cosine |
|---|---|---|
| batched | 0.920 [0.869, 0.975] | 0.895 [0.836, 0.960] |
| one_goal_bare | 1.042 [0.973, 1.113] | 1.011 [0.950, 1.080] |
| consensus | 0.877 [0.821, 0.935] | 0.812 [0.756, 0.874] |

| ratio | all three | cosine |
|---|---|---|
| batched/one_goal_bare | 0.883 [0.816, 0.955] | 0.886 [0.821, 0.953] |
| consensus/one_goal_bare | 0.842 [0.775, 0.916] | 0.804 [0.738, 0.873] |

| step agreement | n | agreement | kappa |
|---|---|---|---|
| batched vs one_goal_bare | 12127 | 0.805 | 0.753 |
| batched vs consensus | 12127 | 0.801 | 0.750 |
| one_goal_bare vs consensus | 12127 | 0.810 | 0.758 |

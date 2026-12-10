# One goal per call: stepfun-ai/step-5-preview

Context-control sample (300 proofs).  rho_wp on the same steps, pairs and cells for each labelling; 95% paired proof bootstrap.  Below 1 for batched / one-goal: coherence that only reading neighbouring goals produces.

## Steps labelled in every condition (4,237 steps, 269 proofs)

| labelling | rho_wp all three | rho_wp cosine |
|---|---|---|
| batched | 0.860 [0.754, 0.978] | 0.761 [0.658, 0.874] |
| one_goal | 0.945 [0.864, 1.038] | 0.851 [0.776, 0.931] |

| ratio | all three | cosine |
|---|---|---|
| batched/one_goal | 0.910 [0.784, 1.040] | 0.894 [0.769, 1.040] |

| step agreement | n | agreement | kappa |
|---|---|---|---|
| batched vs one_goal | 4237 | 0.899 | 0.842 |

## Same, and labelled by the Claude consensus (3,329 steps, 264 proofs)

| labelling | rho_wp all three | rho_wp cosine |
|---|---|---|
| batched | 0.842 [0.720, 0.978] | 0.792 [0.665, 0.928] |
| one_goal | 0.997 [0.896, 1.103] | 0.875 [0.783, 0.972] |
| consensus | 0.915 [0.794, 1.042] | 0.871 [0.752, 0.992] |

| ratio | all three | cosine |
|---|---|---|
| batched/one_goal | 0.844 [0.730, 0.973] | 0.906 [0.764, 1.080] |
| consensus/one_goal | 0.918 [0.783, 1.068] | 0.996 [0.849, 1.165] |

| step agreement | n | agreement | kappa |
|---|---|---|---|
| batched vs one_goal | 3329 | 0.926 | 0.877 |
| batched vs consensus | 3329 | 0.859 | 0.777 |
| one_goal vs consensus | 3329 | 0.857 | 0.775 |

# Prevalence and matched ratio under coarser area groups

Inputs: `data/pilot3/judge_labels.parquet`, `data/pilot3/sample_steps.parquet`: 128559 steps of 8423 proofs. Headline specification (consensus, all3 cells, far lags 3-10), 2000 proof-bootstrap resamples, seed 0. No API call.

| grouping | merged | proofs (2+ steps) | change group | matched ratio [95% CI] | adjacent pairs matched | proofs with a matched pair |
|---|---|---|---|---|---|---|
| msc2 | before | 7781 | 35.9% | 0.897 [0.874, 0.919] | 37075 of 83269 (44.5%) | 6578 |
| coarse6 | before | 8185 | 23.5% | 0.902 [0.870, 0.933] | 44849 of 97173 (46.2%) | 7333 |
| coarse6 | headline_steps | 7781 | 22.6% | 0.896 [0.864, 0.928] | 37075 of 83269 (44.5%) | 6578 |
| two_cluster | before | 8361 | 12.1% | 0.874 [0.832, 0.917] | 51705 of 108460 (47.7%) | 7847 |
| two_cluster | headline_steps | 7781 | 11.1% | 0.872 [0.827, 0.920] | 37075 of 83269 (44.5%) | 6578 |
| api_idioms | before | 7913 | 30.6% | 0.880 [0.853, 0.906] | 39639 of 87759 (45.2%) | 6827 |
| api_idioms | headline_steps | 7781 | 30.3% | 0.882 [0.856, 0.909] | 37075 of 83269 (44.5%) | 6578 |

msc2/before is the headline (two-digit codes); it should reproduce 0.897 [0.874, 0.919] and 35.9%.
coarse6: six groups of Table 5; two_cluster: analysis {26, 28, 30, 40, 46, 54, 60} against all other codes.
api_idioms: {26, 28, 54} and {12, 13, 16} merged (Mathlib API layering), other codes unchanged.
before: codes merged before the consensus; headline_steps: consensus on two-digit codes, then merged.

## Switches inside the API-idiom groups

Of the 9069 switches between consecutive labelled steps of the headline's two-digit consensus (the pairs behind the prevalence), these lie inside one merged group and disappear after merging:

| group | codes | switches | share of all adjacent switches |
|---|---|---|---|
| api_analysis | 26, 28, 54 | 2060 | 22.7% |
| api_algebra | 12, 13, 16 | 136 | 1.5% |
| both | | 2196 | 24.2% |

Reading: on the headline steps, merging the two API-idiom groups lowers the share of proofs that change area from 35.9% to 30.3% (coarse6: 22.6%), and the matched ratio moves from 0.897 to 0.882 [0.856, 0.909] (coarse6: 0.896).

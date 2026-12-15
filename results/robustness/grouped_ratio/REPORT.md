# Prevalence and matched ratio under coarser area groups

Inputs: `data/pilot3/judge_labels.parquet`, `data/pilot3/sample_steps.parquet`: 128559 steps of 8423 proofs. Headline specification (consensus, all3 cells, far lags 3-10), 2000 proof-bootstrap resamples, seed 0. No API call.

| grouping | merged | proofs (2+ steps) | change group | matched ratio [95% CI] | adjacent pairs matched | proofs with a matched pair |
|---|---|---|---|---|---|---|
| msc2 | before | 7781 | 35.9% | 0.897 [0.874, 0.919] | 37075 of 83269 (44.5%) | 6578 |
| coarse6 | before | 8185 | 23.5% | 0.902 [0.870, 0.933] | 44849 of 97173 (46.2%) | 7333 |
| coarse6 | headline_steps | 7781 | 22.6% | 0.896 [0.864, 0.928] | 37075 of 83269 (44.5%) | 6578 |
| two_cluster | before | 8361 | 12.1% | 0.874 [0.832, 0.917] | 51705 of 108460 (47.7%) | 7847 |
| two_cluster | headline_steps | 7781 | 11.1% | 0.872 [0.827, 0.920] | 37075 of 83269 (44.5%) | 6578 |

msc2/before is the headline (two-digit codes); it should reproduce 0.897 [0.874, 0.919] and 35.9%.
coarse6: six groups of Table 5; two_cluster: analysis {26, 28, 30, 40, 46, 54, 60} against all other codes.
before: codes merged before the consensus; headline_steps: consensus on two-digit codes, then merged.

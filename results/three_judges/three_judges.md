# Three-judge agreement

Judges: `claude-haiku-5-5`, `claude-sonnet-5-5`, `nim/z-ai/glm-5.3-flash`.

NIM label sets found: nim/nvidia/nemotron-3.5-super-vl-120b-a12b, nim/stepfun-ai/step-5-preview, nim/z-ai/glm-5.3-flash; using `nim/z-ai/glm-5.3-flash`.

Judges: `claude-haiku-5-5`, `claude-sonnet-5-5`, `nim/z-ai/glm-5.3-flash`. Intervals: 95% bootstrap over proofs (2000 resamples, seed 0).

## Step labels

Items labelled by every judge: 1365 (96 proofs).

Fleiss' kappa (3 judges): **0.724** [0.653, 0.784]; all judges agree on 0.639 [0.552, 0.720] of items.

| pair | items | Cohen's kappa [95% CI] | raw agreement [95% CI] | kappa on the pair's full overlap (items) |
|---|---|---|---|---|
| claude-haiku-5-5 vs claude-sonnet-5-5 | 1365 | 0.754 [0.688, 0.811] | 0.771 [0.711, 0.828] | 0.709 (125469) |
| claude-haiku-5-5 vs nim/z-ai/glm-5.3-flash | 1365 | 0.681 [0.591, 0.760] | 0.703 [0.620, 0.780] | 0.681 (1365) |
| claude-sonnet-5-5 vs nim/z-ai/glm-5.3-flash | 1365 | 0.737 [0.646, 0.815] | 0.755 [0.670, 0.831] | 0.737 (1365) |

## Proof labels

Items labelled by every judge: 96 (96 proofs).

Fleiss' kappa (3 judges): **0.815** [0.748, 0.873]; all judges agree on 0.740 [0.646, 0.823] of items.

| pair | items | Cohen's kappa [95% CI] | raw agreement [95% CI] | kappa on the pair's full overlap (items) |
|---|---|---|---|---|
| claude-haiku-5-5 vs claude-sonnet-5-5 | 96 | 0.834 [0.756, 0.908] | 0.844 [0.771, 0.917] | 0.808 (8423) |
| claude-haiku-5-5 vs nim/z-ai/glm-5.3-flash | 96 | 0.789 [0.703, 0.867] | 0.802 [0.719, 0.875] | 0.789 (96) |
| claude-sonnet-5-5 vs nim/z-ai/glm-5.3-flash | 96 | 0.822 [0.734, 0.898] | 0.833 [0.750, 0.906] | 0.822 (96) |


NIM judge against the Claude consensus (steps where Haiku and Sonnet agree): kappa **0.814** [0.716, 0.895], raw agreement 0.828, 1053 steps in 95 proofs.

## Gold-set accuracy (strict problems)

| judge | labelled | accuracy [95% CI] | macro-F1 | majority baseline |
|---|---|---|---|---|
| claude-haiku-5-5 | 892 | 88.8% [86.1, 91.4] | 0.781 | 40.8% |
| claude-sonnet-5-5 | 892 | 87.5% [84.6, 90.5] | 0.749 | 40.8% |
| nim/minimaxai/minimax-m3.1-flash | 176 | 73.3% [66.5, 79.5] | 0.690 | 14.2% |
| nim/mistralai/mistral-large-4-1t-a52b | 160 | 89.4% [84.4, 93.8] | 0.818 | 15.6% |
| nim/nvidia/nemotron-3.5-super-vl-120b-a12b | 176 | 78.4% [72.2, 84.1] | 0.709 | 14.2% |
| nim/stepfun-ai/step-5-preview | 176 | 83.0% [77.3, 88.1] | 0.788 | 14.2% |
| nim/z-ai/glm-5.3-flash | 176 | 83.5% [77.8, 88.7] | 0.795 | 14.2% |

## Third-judge check

Status: **pass** (gold accuracy and consensus kappa). Rule: gold accuracy within 5 points of the best Claude judge and step kappa with the Claude consensus at least 0.6.
NIM gold accuracy 83.5%, best Claude 83.0%, kappa vs consensus 0.814 (gold on the same 176 problems).

## Every NIM judge (venue: most-judges rule)

A NIM judge counts in the venue call when it passes both measures; the Claude consensus counts as one judge.

| NIM judge | gold problems | gold accuracy | best Claude, same problems | gap | kappa vs consensus | counts |
|---|---|---|---|---|---|---|
| minimax-m3.1-flash | 176 | 73.3% | 83.0% | 0.097 | – | no (fail) |
| mistral-large-4-1t-a52b | 160 | 89.4% | 87.5% | -0.019 | – | no (pass) |
| nemotron-3.5-super-vl-120b-a12b | 176 | 78.4% | 83.0% | 0.045 | 0.671 | yes |
| step-5-preview | 176 | 83.0% | 83.0% | 0.000 | 0.847 | yes |
| glm-5.3-flash | 176 | 83.5% | 83.0% | -0.006 | 0.814 | yes |

# Exact upper bounds on the share of search problems an area prior changes

Upper end of the two-sided Clopper-Pearson 95% interval on the share of problems where the prior and the language model alone disagree (scipy.stats.beta.ppf(0.975, k + 1, n - k)).

## miniF2F (4-bit DeepSeek-Prover-V1.5-RL, 64 expansions, one seed)

244 problems, 32 fail to elaborate.

| prior | discordant | bound over all | bound over elaborating |
|---|---|---|---|
| Markov state model (MSM) prior | 2 (2 only prior, 0 only LM) | 2.9% of 244 | 3.4% of 212 |
| judge-area classifier prior | 1 (1 only prior, 0 only LM) | 2.3% of 244 | 2.6% of 212 |
| random scores | 1 (1 only prior, 0 only LM) | 2.3% of 244 | 2.6% of 212 |

## Research lemmas (Claude Haiku 5.5 proposing tactics)

| prior | discordant | bound over all | bound where order can matter |
|---|---|---|---|
| judge-area classifier prior | 1 | 0.5% of 1032 | 1.4% of 402 |

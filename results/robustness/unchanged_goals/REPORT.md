# Judge switches between equal goals

No API call; reads the saved pilot (``data/repro``). Terms:

- An *adjacent pair* is two labelled steps of one proof with no labelled step between them, as in the
  paper's within-proof matched ratio (Equation ``eq:within-proof``); a *far pair* is 3 to 10 labelled
  positions apart. A pair *switches* when its two steps carry different areas.
- *Same state*: the two goal states (hypotheses and targets) are identical strings.
- *Same target*: the targets (the statements after the turnstiles) are identical, as in the ``identical
  target`` bin of the matched ratio's cells; the hypotheses may differ (``have``, ``obtain`` and similar
  add hypotheses without touching the target).
- *Consecutive*: the two labelled steps are also consecutive tactics (no unlabelled tactic between them).

Three ways to count switches between equal goals as noise, each applied to the consensus labels and to each
Claude judge alone, all with the headline's cells (``all3``), far lags 3-10 and a bootstrap over proofs:

1. *zero*: a pair whose two goals are equal never switches (adjacent and far pairs alike);
2. *drop*: pairs whose two goals are equal leave the statistic (adjacent and far alike);
3. *subtract*: the switch rate between equal goals is taken as a noise rate ``c`` present on every pair, and
   removed from both sides, ``(sum A - c N) / (sum F - c N)``. This is Proposition ``prop:noise``'s
   correction with the noise rate measured on equal goals, and it assumes the noise is the same on every pair.

Inputs: `data/repro/pilot_steps.parquet`, `data/repro/pilot_judge_labels.parquet`: 128559 steps of 8423 proofs; 1000 bootstrap resamples over proofs, seed 0

## Switch rates

| source | pairs | group | pairs_n | share_of_pairs | switch_rate | lo | hi |
|---|---|---|---|---|---|---|---|
| consensus | adjacent labelled steps | goal changed (target differs) | 61322 | 0.736 | 0.116 | 0.112 | 0.121 |
| consensus | adjacent labelled steps | same target, hypotheses differ | 21829 | 0.262 | 0.088 | 0.082 | 0.094 |
| consensus | adjacent labelled steps | same target (any hypotheses) | 21947 | 0.264 | 0.088 | 0.082 | 0.093 |
| consensus | adjacent labelled steps | same state (identical goal) | 118 | 0.001 | 0.034 | 0.008 | 0.069 |
| consensus | adjacent labelled steps | all | 83269 | 1.000 | 0.109 | 0.105 | 0.113 |
| consensus | consecutive tactics | goal changed (target differs) | 51918 | 0.720 | 0.082 | 0.078 | 0.085 |
| consensus | consecutive tactics | same target, hypotheses differ | 20097 | 0.279 | 0.074 | 0.069 | 0.080 |
| consensus | consecutive tactics | same target (any hypotheses) | 20210 | 0.280 | 0.074 | 0.069 | 0.079 |
| consensus | consecutive tactics | same state (identical goal) | 113 | 0.002 | 0.035 | 0.008 | 0.073 |
| consensus | consecutive tactics | all | 72128 | 1.000 | 0.079 | 0.076 | 0.083 |
| consensus | adjacent labelled steps | share of switches on same target | 9069 | nan | 0.212 | 0.202 | 0.222 |
| haiku | adjacent labelled steps | goal changed (target differs) | 85016 | 0.726 | 0.210 | 0.204 | 0.215 |
| haiku | adjacent labelled steps | same target, hypotheses differ | 31855 | 0.272 | 0.193 | 0.187 | 0.200 |
| haiku | adjacent labelled steps | same target (any hypotheses) | 32030 | 0.274 | 0.193 | 0.186 | 0.199 |
| haiku | adjacent labelled steps | same state (identical goal) | 175 | 0.001 | 0.120 | 0.073 | 0.176 |
| haiku | adjacent labelled steps | all | 117046 | 1.000 | 0.205 | 0.200 | 0.210 |
| haiku | consecutive tactics | goal changed (target differs) | 82772 | 0.725 | 0.208 | 0.202 | 0.213 |
| haiku | consecutive tactics | same target, hypotheses differ | 31276 | 0.274 | 0.191 | 0.185 | 0.198 |
| haiku | consecutive tactics | same target (any hypotheses) | 31451 | 0.275 | 0.191 | 0.185 | 0.197 |
| haiku | consecutive tactics | same state (identical goal) | 175 | 0.002 | 0.120 | 0.073 | 0.176 |
| haiku | consecutive tactics | all | 114223 | 1.000 | 0.203 | 0.198 | 0.208 |
| haiku | adjacent labelled steps | share of switches on same target | 23999 | nan | 0.257 | 0.250 | 0.264 |
| sonnet | adjacent labelled steps | goal changed (target differs) | 85017 | 0.726 | 0.185 | 0.180 | 0.191 |
| sonnet | adjacent labelled steps | same target, hypotheses differ | 31855 | 0.272 | 0.165 | 0.159 | 0.172 |
| sonnet | adjacent labelled steps | same target (any hypotheses) | 32030 | 0.274 | 0.165 | 0.158 | 0.171 |
| sonnet | adjacent labelled steps | same state (identical goal) | 175 | 0.001 | 0.057 | 0.027 | 0.098 |
| sonnet | adjacent labelled steps | all | 117047 | 1.000 | 0.180 | 0.175 | 0.185 |
| sonnet | consecutive tactics | goal changed (target differs) | 82773 | 0.725 | 0.183 | 0.178 | 0.188 |
| sonnet | consecutive tactics | same target, hypotheses differ | 31276 | 0.274 | 0.163 | 0.157 | 0.170 |
| sonnet | consecutive tactics | same target (any hypotheses) | 31451 | 0.275 | 0.163 | 0.157 | 0.170 |
| sonnet | consecutive tactics | same state (identical goal) | 175 | 0.002 | 0.057 | 0.027 | 0.098 |
| sonnet | consecutive tactics | all | 114224 | 1.000 | 0.177 | 0.173 | 0.182 |
| sonnet | adjacent labelled steps | share of switches on same target | 21048 | nan | 0.251 | 0.243 | 0.259 |

## Within-proof matched ratio with switches between equal goals counted as noise

| source | treatment | definition | ratio | lo | hi | adjacent_rate | far_rate | noise_rate_c | n_adjacent_matched |
|---|---|---|---|---|---|---|---|---|---|
| consensus | as labelled (paper) |  | 0.897 | 0.874 | 0.919 | 0.129 | 0.144 |  | 37075 |
| consensus | zero: equal goals never switch | same_target | 0.894 | 0.872 | 0.916 | 0.113 | 0.127 |  | 37075 |
| consensus | drop pairs with equal goals | same_target | 0.894 | 0.872 | 0.916 | 0.140 | 0.156 |  | 29996 |
| consensus | subtract noise rate c from every pair | same_target | 0.734 | 0.679 | 0.789 | 0.129 | 0.144 | 0.088 | 37075 |
| consensus | zero: equal goals never switch | same_state | 0.897 | 0.874 | 0.919 | 0.129 | 0.144 |  | 37075 |
| consensus | drop pairs with equal goals | same_state | 0.896 | 0.874 | 0.918 | 0.129 | 0.144 |  | 37034 |
| consensus | subtract noise rate c from every pair | same_state | 0.865 | 0.783 | 0.907 | 0.129 | 0.144 | 0.034 | 37075 |
| consensus | only pairs with the same target | same_target | 0.912 | 0.818 | 1.014 | 0.082 | 0.089 |  | 7079 |
| haiku | as labelled (paper) |  | 0.846 | 0.832 | 0.860 | 0.228 | 0.269 |  | 57031 |
| haiku | zero: equal goals never switch | same_target | 0.853 | 0.839 | 0.866 | 0.187 | 0.220 |  | 57031 |
| haiku | drop pairs with equal goals | same_target | 0.853 | 0.839 | 0.866 | 0.237 | 0.278 |  | 45079 |
| haiku | subtract noise rate c from every pair | same_target | 0.460 | 0.403 | 0.508 | 0.228 | 0.269 | 0.193 | 57031 |
| haiku | zero: equal goals never switch | same_state | 0.847 | 0.833 | 0.860 | 0.228 | 0.269 |  | 57031 |
| haiku | drop pairs with equal goals | same_state | 0.845 | 0.831 | 0.859 | 0.228 | 0.270 |  | 56954 |
| haiku | subtract noise rate c from every pair | same_state | 0.723 | 0.566 | 0.793 | 0.228 | 0.269 | 0.120 | 57031 |
| haiku | only pairs with the same target | same_target | 0.818 | 0.778 | 0.859 | 0.194 | 0.237 |  | 11952 |
| sonnet | as labelled (paper) |  | 0.865 | 0.849 | 0.881 | 0.209 | 0.242 |  | 57031 |
| sonnet | zero: equal goals never switch | same_target | 0.870 | 0.856 | 0.886 | 0.174 | 0.200 |  | 57031 |
| sonnet | drop pairs with equal goals | same_target | 0.870 | 0.856 | 0.886 | 0.220 | 0.253 |  | 45079 |
| sonnet | subtract noise rate c from every pair | same_target | 0.577 | 0.532 | 0.623 | 0.209 | 0.242 | 0.165 | 57031 |
| sonnet | zero: equal goals never switch | same_state | 0.866 | 0.850 | 0.882 | 0.209 | 0.242 |  | 57031 |
| sonnet | drop pairs with equal goals | same_state | 0.865 | 0.850 | 0.881 | 0.209 | 0.242 |  | 56954 |
| sonnet | subtract noise rate c from every pair | same_state | 0.824 | 0.768 | 0.855 | 0.209 | 0.242 | 0.057 | 57031 |
| sonnet | only pairs with the same target | same_target | 0.842 | 0.792 | 0.898 | 0.168 | 0.200 |  | 11952 |

## Reproduce

```
PYTHONPATH=src python -m markov_lean.unchanged_goals
```

# Could area switches be judge confusion?

Data: the Mathlib sample, 125,469 steps that both Claude judges labelled in 8,423 proofs, 27.3% of them disagreements; 83,269 moves between consecutive consensus steps, 9,069 of them switches (3,662 lasting moves, 5,407 detours). Third judges and gold-set labels from the `mac-results` branch. No API call. Intervals are 95% percentile bootstraps over proofs (1000 resamples) unless marked Wilson (a score interval for a proportion, used for single-judge rows).

Terms. A *consensus* step is one where Claude Haiku 5.5 and Claude Sonnet 5.5 give the same two-digit code of the Mathematics Subject Classification (MSC 2020). A *move* joins two consecutive consensus steps of a proof; a *switch* is a move whose two areas differ, a *stay* one whose areas are equal. A *detour* is a switch after which the proof comes back to the area it left; a *lasting move* is a switch after which it never does. The *confusability* of an area pair {A, B} is the number of steps one judge labels A and the other B, divided by the number of steps either judge labels A or B. A *third judge* is a model from another family (Nemotron 3.5 Super, Step 5 preview, GLM 5.3 Flash) that labelled the same steps of a subsample of proofs; it *replicates* a switch when it gives both Claude areas at the two steps.

## Bottom line

1. **Bound from a third model family.** On 125 proofs labelled by other families, a third judge replicates 20.2% [12.4, 28.8] of 312 judge-switch pairs (in 51 proofs) and keeps both areas of 80.1% [74.9, 85.2] of stays. Their ratio, 25% [15, 36], is a lower bound on the share of switches that are not specific to the Claude judges, if a Claude-made switch is never replicated by an unrelated judge. So **at most about 75% (upper end 85%) of individual step-level switches could be Claude confusion.** The ratio is similar at matched Claude confidence (15% vs 59% below 0.6; 27% vs 83% at 0.6 to 0.7), so it is not only that switches sit on hard steps.
2. **But any second judge reproduces step-level switches this poorly, Claude included.** Inside the Claude family, Sonnet gives both of Haiku's areas at 19% to 26% of Haiku's own switches against 73% to 78% of Haiku's stays, a ratio of 0.26 to 0.35, about the cross-family ratio of consensus switches. Third judges reproduce Haiku's own (single-judge) switches at a ratio of 0.09 to 0.17; requiring both Claude judges to agree lifts it to 0.25. The ratio does not follow how sticky a third judge is: they change code between consecutive steps 2.4% to 13.2% of the time (Claude judges 14.9% to 20.8%), yet their ratios are all between 0.22 and 0.28. So the missing three quarters is not a private Claude confusion; it is that the exact step and the exact pair of codes at a field boundary are not well defined for any judge.
3. **What does replicate.** When a third judge switches on a consensus move, Claude switches there too in 50.5% [37.2, 64.3] of cases, against a base rate of 9.3%. At the proof level, when a third judge sees a proof change area, the Claude consensus agrees in 68% [51, 80] (Nemotron 3.5 Super, 37 proofs), 89% [67, 97] (Step 5 (preview), 18 proofs), 100% [72, 100] (GLM 5.3 Flash, 10 proofs) (Wilson). Lasting moves replicate better than detours: 25.5% against 16.0%, difference +9.5 points [-3.8, 18.9]; the least reproducible kind is the destination of a one-step excursion A, B, A (45% agreement on B).
4. **Confusability does not mark the unreliable switches.** Switches are concentrated on confusable pairs (18.0% [16.5, 19.4] of switches on the ten most confusable pairs of common areas, against 6.3% under independent draws; Spearman of switch rate with confusability 0.64 [0.565, 0.656] over the 138 pairs with 20+ disagreements), but this is also what real moves between neighbouring fields would give. Two facts argue against confusion as the cause. The most confused pairs barely switch: the five most confusable pairs hold 20.1% of disagreements but 2.7% of switches, near the independent 2.5%, because a one-sided code preference (Haiku saying logic where Sonnet says computer science) drops steps from the consensus rather than creating switches. And a third judge replicates switches on the ten most confusable pairs as often as on other pairs (21.1% of 57 vs 20.0% of 255; split at the median confusability, 16.0% against 23.1%, intervals overlapping; few proofs).
5. **Switches sit in ambiguous stretches, not next to one confused step.** 34.3% [33.2, 35.4] of switches have a dropped disagreement step inside them against 8.7% [8.5, 9.0] of stays (the paper's 34.3% and 8.7%), and the excess disagreement around switches over stays, 10 to 14 points, is the same five labelled steps away as one step away. Lasting moves do not have cleaner surroundings than detours: +4.4 points [3.5, 5.4] more disagreement within three steps.

**What this means for a mathematician.** A switch has two parts: that the proof moves from one field to another, and the exact tactic step and pair of codes at which it does. The first part is fairly robust: when a judge from another model family sees a proof change field, the Claude judges see it too in most proofs, and its switches fall on Claude switches five times more often than chance (the reverse, a third judge seeing a proof switch that Claude sees, holds in under half the proofs, partly because the other judges change codes far less often). The second part is not: about three quarters of individual step-level switches are not reproduced by a second judge, and this is as true of Sonnet checking Haiku as of an unrelated model. The noise is not concentrated on the code pairs the judges confuse most; it sits on steps whose goal belongs to two fields at once (the judges' own confidence is lower there). For the paper this argues for leading with proof-level statements (a proof leaves its starting area; lasting moves; how far it goes) and presenting step-level counts and pair tables as what the judges see, with this replication rate beside them. Whether the unreproduced switches are judge error or goals no single code fits cannot be told from judges alone; an expert relabel of switch steps would (speculative).

## 1. Confusion structure

Haiku by Sonnet on the steps where they disagree (the 15 largest cells; the first column is Haiku's code):

| Haiku | Sonnet | steps | share of all disagreements |
|---|---|---|---|
| 03 Logic | 05 Combinatorics | 1,441 | 4.2% |
| 03 Logic | 68 Computer science | 1,335 | 3.9% |
| 13 Commutative algebra | 12 Fields, polynomials | 1,101 | 3.2% |
| 03 Logic | 06 Order, lattices | 938 | 2.7% |
| 16 Associative rings | 15 Linear algebra | 902 | 2.6% |
| 03 Logic | 11 Number theory | 712 | 2.1% |
| 03 Logic | 54 General topology | 647 | 1.9% |
| 28 Measure, integration | 26 Real functions | 605 | 1.8% |
| 68 Computer science | 05 Combinatorics | 584 | 1.7% |
| 16 Associative rings | 13 Commutative algebra | 560 | 1.6% |
| 03 Logic | 28 Measure, integration | 548 | 1.6% |
| 03 Logic | 18 Category theory | 540 | 1.6% |
| 26 Real functions | 28 Measure, integration | 492 | 1.4% |
| 46 Functional analysis | 26 Real functions | 489 | 1.4% |
| 12 Fields, polynomials | 13 Commutative algebra | 418 | 1.2% |

The 15 cells hold 33.0% of 34,274 disagreements. Haiku uses 03 (mathematical logic) as a fallback: 03 is on the Haiku side of 7 of the 15 cells and on the Sonnet side of 0. Of the 75 area pairs with 100+ disagreements, 62 lean significantly one way (binomial test, Benjamini-Hochberg q < 0.05), meaning one judge systematically prefers one code. Such one-sided preferences remove steps from the consensus but cannot create a consensus switch, which needs both judges to change code together.

Most confusable pairs of common areas (each area 300+ consensus steps, pair 20+ disagreements):

| pair | confusability | disagreements | consensus switches | lasting | detours | detour share |
|---|---|---|---|---|---|---|
| 15 Linear algebra / 16 Associative rings | 0.099 | 921 | 20 | 10 | 10 | 50.0% |
| 12 Fields, polynomials / 13 Commutative algebra | 0.076 | 1,519 | 113 | 47 | 66 | 58.4% |
| 03 Logic / 68 Computer science | 0.072 | 1,378 | 14 | 8 | 6 | 42.9% |
| 03 Logic / 05 Combinatorics | 0.069 | 1,527 | 82 | 46 | 36 | 43.9% |
| 05 Combinatorics / 68 Computer science | 0.064 | 922 | 8 | 4 | 4 | 50.0% |
| 30 Complex functions / 33 Special functions | 0.055 | 208 | 40 | 17 | 23 | 57.5% |
| 03 Logic / 06 Order, lattices | 0.052 | 1,002 | 91 | 52 | 39 | 42.9% |
| 26 Real functions / 46 Functional analysis | 0.046 | 899 | 323 | 113 | 210 | 65.0% |
| 13 Commutative algebra / 16 Associative rings | 0.045 | 766 | 3 | 1 | 2 | 66.7% |
| 26 Real functions / 28 Measure, integration | 0.039 | 1,097 | 888 | 273 | 615 | 69.3% |
| 11 Number theory / 12 Fields, polynomials | 0.037 | 695 | 304 | 109 | 195 | 64.1% |
| 28 Measure, integration / 60 Probability | 0.036 | 567 | 313 | 117 | 196 | 62.6% |
| 03 Logic / 54 General topology | 0.034 | 861 | 144 | 75 | 69 | 47.9% |
| 03 Logic / 11 Number theory | 0.032 | 824 | 70 | 36 | 34 | 48.6% |
| 26 Real functions / 54 General topology | 0.030 | 756 | 551 | 186 | 365 | 66.2% |

Gold set (problem statements of known area, strict labels only, one label per problem). Accuracy with Wilson intervals:

| judge | problems | accuracy [95% CI] |
|---|---|---|
| Mistral Large 4 | 159 | 89.3% [83.5, 93.2] |
| Claude Haiku 5.5 | 546 | 88.8% [85.9, 91.2] |
| Claude Sonnet 5.5 | 546 | 87.5% [84.5, 90.1] |
| GLM 5.3 Flash | 176 | 83.5% [77.3, 88.3] |
| Step 5 (preview) | 176 | 83.0% [76.7, 87.8] |
| Nemotron 3.5 Super | 176 | 78.4% [71.8, 83.8] |
| MiniMax M3.1 Flash | 176 | 73.3% [66.3, 79.3] |

Most frequent gold-set errors, summed over the seven judges:

| gold | predicted | errors over all judges |
|---|---|---|
| 15 Linear algebra | 12 Fields, polynomials | 24 |
| 20 Group theory | 11 Number theory | 22 |
| 40 Sequences, series | 54 General topology | 20 |
| 30 Complex functions | 26 Real functions | 19 |
| 03 Logic | 05 Combinatorics | 17 |
| 15 Linear algebra | 11 Number theory | 16 |
| 30 Complex functions | 40 Sequences, series | 15 |
| 15 Linear algebra | 16 Associative rings | 13 |
| 15 Linear algebra | 46 Functional analysis | 12 |
| 26 Real functions | 40 Sequences, series | 12 |

The gold set holds competition and textbook problems (number theory, algebra, combinatorics, real functions, topology), with no measure theory (28), functional analysis (46) or probability (60). It shows the elementary codes every judge mixes (linear algebra with fields and polynomials, group theory with number theory, sequences with topology, complex with real functions) but cannot test the analysis pairs where most Mathlib switches sit; those rest on sections 2 and 3. Per-judge cells are in `gold_confusions.csv`.

## 2. Switch pairs against confusable pairs

23 common areas (300+ consensus steps), 253 pairs, 8,803 of the 9,069 consensus switches.

| quantity | value [95% CI] |
|---|---|
| Spearman, switch rate vs confusability, 138 pairs with 20+ disagreements | 0.64 [0.565, 0.656] |
| Spearman, same, all 253 pairs (many tied at zero) | 0.88 [0.840, 0.875] |
| Spearman, raw switch count vs raw disagreement count | 0.88 [0.850, 0.882] |
| share of switches on the 10 most confusable pairs | 18.0% [16.5, 19.4] |
| share of lasting moves on them | 16.1% [15.0, 17.3] |
| share of detours on them | 19.2% [17.3, 21.1] |
| share of disagreements on them | 32.9% |
| share expected if switch endpoints were independent draws by area frequency | 6.3% |
| detour share of switches on them / on the other pairs | 63.9% / 58.9% |

The ten pairs: 15 Linear algebra / 16 Associative rings, 12 Fields, polynomials / 13 Commutative algebra, 03 Logic / 68 Computer science, 03 Logic / 05 Combinatorics, 05 Combinatorics / 68 Computer science, 30 Complex functions / 33 Special functions, 03 Logic / 06 Order, lattices, 26 Real functions / 46 Functional analysis, 13 Commutative algebra / 16 Associative rings, 26 Real functions / 28 Measure, integration.

A mixture bound, and why it fails. If confusion-made switches spread over pairs like disagreements do, and real switches were at least as concentrated on the top pairs as independent draws, the confusion share of switches would be at most (switch share - independent share) / (disagreement share - independent share). The bound depends on how many pairs one takes:

| top-k confusable pairs | disagreement share | switch share | independent share | bound, switches [95% CI] | lasting | detours |
|---|---|---|---|---|---|---|
| 5 | 20.1% | 2.7% | 2.5% | 1% [-2, 5] | 4% | -1% |
| 10 | 32.9% | 18.0% | 6.3% | 44% [38, 49] | 37% | 49% |
| 20 | 48.7% | 35.7% | 11.9% | 65% [60, 70] | 57% | 70% |

The swing from about 1% (top 5) to about 65% (top 20) shows that its premise is false: the most confused pairs (linear algebra / associative rings, logic / computer science, logic / combinatorics) are not where switches are. Disagreement between two judges measures one-sided code preference, not the joint flips that a spurious consensus switch needs. The bound is reported for completeness and not used.

## 3. Cross-family check

Third judges labelled the steps of 125 of the same proofs (3,353 judge-move pairs, 312 at Claude switches). Columns: 'switches', the third judge's two labels differ; 'both areas', it gives exactly the Claude source and destination; 'within 2 steps', it gives the source area at one of the move's source step or the two consensus steps before it, and the destination area at the destination step or one of the two after (a timing-tolerant replication); 'source' and 'destination', per-step agreement. Pooled rows resample proofs; per-judge rows use Wilson intervals, which ignore the clustering of switches in proofs and are too narrow.

| judge | Claude move | n | third judge switches | both areas | within 2 steps | source | destination |
|---|---|---|---|---|---|---|---|
| all third judges | stay | 3041 | 3.1% [1.9, 4.7] | 80.1% [74.9, 85.2] | 81.7% | 81.4% | 81.1% |
| all third judges | switch | 312 | 30.8% [20.8, 42.8] | 20.2% [12.4, 28.8] | 23.1% | 56.4% | 54.8% |
| all third judges | lasting move | 137 | 38.0% [28.8, 47.2] | 25.5% [17.6, 33.8] | 26.3% | 54.0% | 58.4% |
| all third judges | detour | 175 | 25.1% [13.7, 41.4] | 16.0% [7.5, 27.7] | 20.6% | 58.3% | 52.0% |
| all third judges | detour, immediate return | 86 | 22.1% [11.9, 35.1] | 14.0% [6.0, 24.0] | 19.8% | 62.8% | 45.3% |
| all third judges | detour, later return | 89 | 28.1% [11.9, 50.0] | 18.0% [5.3, 34.6] | 21.3% | 53.9% | 58.4% |
| all third judges | switch, confidence < 0.6 | 203 | 27.1% [17.4, 40.5] | 15.3% [8.8, 22.9] | 19.2% | 51.7% | 50.2% |
| all third judges | switch, confidence 0.6 to 0.7 | 99 | 36.4% [21.9, 58.3] | 27.3% [14.5, 46.3] | 28.3% | 66.7% | 59.6% |
| all third judges | switch, confidence >= 0.7 | 10 (small) | 50.0% [0.0, 84.2] | 50.0% [0.0, 84.2] | 50.0% | 50.0% | 100.0% |
| all third judges | stay, confidence < 0.6 | 771 | 5.6% [2.8, 9.4] | 58.6% [49.5, 68.2] | 60.7% | 61.0% | 60.2% |
| all third judges | stay, confidence 0.6 to 0.7 | 1000 | 3.1% [1.6, 5.2] | 82.7% [75.0, 88.8] | 84.4% | 83.8% | 83.6% |
| all third judges | stay, confidence >= 0.7 | 1270 | 1.6% [0.5, 3.1] | 91.1% [85.3, 95.9] | 92.4% | 91.8% | 91.8% |
| all third judges | switch, 10 most confusable pairs | 57 | 28.1% [4.8, 62.1] | 21.1% [0.0, 50.0] | 24.6% | 63.2% | 57.9% |
| all third judges | switch, other pairs | 255 | 31.4% [21.1, 43.6] | 20.0% [12.3, 28.9] | 22.7% | 54.9% | 54.1% |
| all third judges | switch, confusability above median | 156 | 23.1% [10.5, 40.6] | 16.0% [6.4, 29.7] | 17.9% | 56.4% | 53.8% |
| all third judges | switch, confusability below median | 117 | 35.0% [20.8, 52.9] | 23.1% [12.4, 35.6] | 28.2% | 54.7% | 54.7% |
| Nemotron 3.5 Super | stay | 1196 | 7.0% [5.7, 8.6] | 69.2% [66.6, 71.8] | 73.0% | 71.9% | 71.5% |
| Nemotron 3.5 Super | switch | 155 | 34.2% [27.2, 42.0] | 18.7% [13.4, 25.6] | 23.2% | 54.8% | 52.9% |
| Nemotron 3.5 Super | lasting move | 63 | 41.3% [30.0, 53.6] | 22.2% [13.7, 33.9] | 23.8% | 50.8% | 57.1% |
| Nemotron 3.5 Super | detour | 92 | 29.3% [21.0, 39.3] | 16.3% [10.1, 25.2] | 22.8% | 57.6% | 50.0% |
| Nemotron 3.5 Super | detour, immediate return | 40 | 25.0% [14.2, 40.2] | 15.0% [7.1, 29.1] | 22.5% | 67.5% | 40.0% |
| Nemotron 3.5 Super | detour, later return | 52 | 32.7% [21.5, 46.2] | 17.3% [9.4, 29.7] | 23.1% | 50.0% | 57.7% |
| Step 5 (preview) | stay | 959 | 1.0% [0.6, 1.9] | 89.2% [87.0, 91.0] | 89.7% | 89.8% | 89.5% |
| Step 5 (preview) | switch | 85 | 29.4% [20.8, 39.8] | 20.0% [12.9, 29.7] | 21.2% | 52.9% | 56.5% |
| Step 5 (preview) | lasting move | 42 | 35.7% [23.0, 50.8] | 26.2% [15.3, 41.1] | 26.2% | 47.6% | 61.9% |
| Step 5 (preview) | detour | 43 | 23.3% [13.2, 37.7] | 14.0% [6.6, 27.3] | 16.3% | 58.1% | 51.2% |
| Step 5 (preview) | detour, immediate return | 24 (small) | 20.8% [9.2, 40.5] | 8.3% [2.3, 25.8] | 12.5% | 58.3% | 41.7% |
| Step 5 (preview) | detour, later return | 19 (small) | 26.3% [11.8, 48.8] | 21.1% [8.5, 43.3] | 21.1% | 57.9% | 63.2% |
| GLM 5.3 Flash | stay | 886 | 0.0% [0.0, 0.4] | 85.0% [82.5, 87.2] | 85.0% | 85.0% | 85.0% |
| GLM 5.3 Flash | switch | 72 | 25.0% [16.4, 36.1] | 23.6% [15.3, 34.6] | 25.0% | 63.9% | 56.9% |
| GLM 5.3 Flash | lasting move | 32 | 34.4% [20.4, 51.7] | 31.2% [18.0, 48.6] | 31.2% | 68.8% | 56.2% |
| GLM 5.3 Flash | detour | 40 | 17.5% [8.7, 32.0] | 17.5% [8.7, 32.0] | 20.0% | 60.0% | 57.5% |
| GLM 5.3 Flash | detour, immediate return | 22 (small) | 18.2% [7.3, 38.5] | 18.2% [7.3, 38.5] | 22.7% | 59.1% | 59.1% |
| GLM 5.3 Flash | detour, later return | 18 (small) | 16.7% [5.8, 39.2] | 16.7% [5.8, 39.2] | 16.7% | 61.1% | 55.6% |

Confidence is the smaller of the two steps' mean Claude confidence. 'Confusable' uses the pair confusability of section 2.

Replication relative to stays (a lower bound on the share not specific to Claude):

| switches | n | ratio [95% CI] |
|---|---|---|
| all | 312 | 25% [15, 36] |
| all, within 2 steps | 312 | 28% [17, 40] |
| lasting moves | 137 | 32% [22, 42] |
| detours | 175 | 20% [9, 34] |
| both steps confidence 0.7+ | 10 (small) | 62% [0, 106] |

The bound assumes an invented switch never gets both areas from the third judge. If the third judge shares the difficulty (the goal mixes two fields for any reader), the ratio is the share of switches not specific to Claude, not of switches that are unambiguous.

Switch propensity on the same steps (share of consecutive labelled steps whose code changes):

| third judge | proofs | steps | third judge | Haiku | Sonnet | replication ratio (switches / stays) |
|---|---|---|---|---|---|---|
| Nemotron 3.5 Super | 128 | 2,008 | 13.2% | 20.8% | 19.8% | 0.27 |
| Step 5 (preview) | 108 | 1,557 | 4.7% | 18.6% | 17.0% | 0.22 |
| GLM 5.3 Flash | 96 | 1,365 | 2.4% | 17.2% | 14.9% | 0.28 |

Within-family reference: at Haiku's own switches (raw consecutive steps), the share where Sonnet, or the third judge, gives both of Haiku's areas (Wilson):

| proofs of | Haiku switches | Sonnet gives both | at Haiku stays | ratio | third judge gives both | at Haiku stays | ratio |
|---|---|---|---|---|---|---|---|
| Nemotron 3.5 Super | 391 | 25.8% [21.7, 30.4] | 73.2% | 0.35 | 10.0% [7.4, 13.3] | 57.2% | 0.17 |
| Step 5 (preview) | 269 | 19.3% [15.1, 24.5] | 74.3% | 0.26 | 6.7% [4.3, 10.3] | 74.6% | 0.09 |
| GLM 5.3 Flash | 218 | 22.0% [17.0, 28.0] | 77.7% | 0.28 | 6.4% [3.9, 10.5] | 75.5% | 0.09 |

Proof level, on consensus steps the third judge also labelled ('switching' = 2+ areas; Wilson):

| third judge | proofs | Claude switching | third switching | same verdict | third switches, given Claude does | Claude switches, given third does |
|---|---|---|---|---|---|---|
| Nemotron 3.5 Super | 125 | 40.8% | 29.6% | 69.6% | 49.0% [35.9, 62.3] | 67.6% [51.5, 80.4] (n=37) |
| Step 5 (preview) | 105 | 34.3% | 17.1% | 79.0% | 44.4% [29.5, 60.4] | 88.9% [67.2, 96.9] (n=18) |
| GLM 5.3 Flash | 93 | 29.0% | 10.8% | 81.7% | 37.0% [21.5, 55.8] | 100.0% [72.2, 100.0] (n=10) |

Of the 190 third-judge switches on consensus moves, 50.5% [37.2, 64.3] are Claude switches too (base rate 9.3%).

Most frequent Claude switch pairs in this sample (judge-switch pairs; few proofs each, so read as anecdote):

| pair | n | proofs | both areas | third judge switches |
|---|---|---|---|---|
| 26 Real functions / 28 Measure, integration | 39 | 8 | 30.8% | 41.0% |
| 28 Measure, integration / 54 General topology | 32 | 5 | 25.0% | 34.4% |
| 05 Combinatorics / 26 Real functions | 22 | 1 | 0.0% | 0.0% |
| 28 Measure, integration / 60 Probability | 18 | 1 | 0.0% | 5.6% |
| 12 Fields, polynomials / 13 Commutative algebra | 15 | 1 | 0.0% | 0.0% |
| 03 Logic / 54 General topology | 14 | 3 | 0.0% | 7.1% |
| 05 Combinatorics / 51 Geometry | 12 | 1 | 33.3% | 50.0% |
| 11 Number theory / 20 Group theory | 12 | 2 | 16.7% | 16.7% |
| 28 Measure, integration / 46 Functional analysis | 11 | 2 | 54.5% | 63.6% |
| 15 Linear algebra / 49 Optimization | 9 | 1 | 33.3% | 66.7% |
| 15 Linear algebra / 46 Functional analysis | 7 | 2 | 14.3% | 28.6% |
| 03 Logic / 26 Real functions | 6 | 3 | 33.3% | 66.7% |

## 4. Where disagreement sits

A move's gap is the run of labelled steps between its two consensus steps; every step in it is a disagreement. 'Near' is the disagreement rate over the three labelled steps before the source step and the three after the destination step.

| move | moves | gap holds a disagreement [95% CI] | disagreement near the move [95% CI] |
|---|---|---|---|
| stay | 74,200 | 8.7% [8.5, 9.0] | 13.6% [13.2, 14.0] |
| switch | 9,069 | 34.3% [33.2, 35.4] | 25.7% [24.9, 26.4] |
| detour | 5,407 | 31.3% [30.0, 32.5] | 24.1% [23.2, 24.9] |
| lasting move | 3,662 | 38.7% [37.2, 40.4] | 28.5% [27.6, 29.3] |
| detour, immediate return | 2,339 | 30.7% [28.7, 32.5] | 25.4% [24.2, 26.5] |

Lasting moves minus detours: gap +7.5 points [5.5, 9.5], near +4.4 points [3.5, 5.4].

Disagreement rate by labelled position (before k: the k-th labelled step before the source step; after k: after the destination step):

| move | before 5 | before 4 | before 3 | before 2 | before 1 | after 1 | after 2 | after 3 | after 4 | after 5 |
|---|---|---|---|---|---|---|---|---|---|---|
| stay | 16.1% | 15.7% | 14.9% | 13.8% | 11.6% | 11.9% | 14.3% | 15.5% | 16.2% | 16.8% |
| switch | 28.1% | 27.0% | 27.2% | 27.8% | 24.5% | 23.4% | 25.6% | 26.0% | 26.5% | 27.7% |
| detour | 27.0% | 26.1% | 26.2% | 26.5% | 23.3% | 21.7% | 23.7% | 23.7% | 24.5% | 25.3% |
| lasting move | 29.5% | 28.1% | 28.6% | 29.7% | 26.2% | 26.5% | 29.8% | 32.1% | 32.4% | 35.7% |
| detour, immediate return | 29.4% | 26.5% | 25.4% | 26.1% | 23.3% | 28.0% | 24.4% | 24.9% | 24.6% | 26.3% |

Every profile dips next to the move because the anchors are agreed steps and neighbouring steps resemble each other. Against that, switches carry a near-constant excess over stays at every distance: they happen inside stretches of the proof that the judges find ambiguous, not beside a single confused step. Lasting moves are followed by the most disagreement (rising to the fifth step after), consistent with the proof working on goals that are less typical of any one field after it leaves for good (speculative).

Mean judge confidence (average of the two judges, 0 to 1) at the two ends of a move:

| move | n | source | destination [95% CI] |
|---|---|---|---|
| stay | 74,200 | 0.682 | 0.682 [0.679, 0.685] |
| switch | 9,069 | 0.605 | 0.586 [0.583, 0.588] |
| lasting move | 3,662 | 0.592 | 0.588 [0.585, 0.592] |
| detour | 5,407 | 0.614 | 0.584 [0.581, 0.587] |

Within the same destination area, confidence at a switch's destination minus that at a stay's: -0.088 [-0.090, -0.085]. The judges know these steps are harder.

## 5. Hard areas

Areas with 200+ consensus steps, hardest first. Specific agreement is 2 x (steps both label A) / (steps Haiku labels A + steps Sonnet labels A): 1 means the judges never split on A. Destination rate is consensus switches into A per consensus step in A; leave rate is the share of moves from A that switch.

| area | consensus steps | specific agreement | confidence (Haiku / Sonnet) | most confused with (share of its disagreements) | destination rate | leave rate |
|---|---|---|---|---|---|---|
| 03 Logic | 4,909 | 0.50 | 0.46 / 0.60 | 05 Combinatorics (16%) | 10.4% | 9.0% |
| 16 Associative rings | 1,420 | 0.53 | 0.58 / 0.58 | 15 Linear algebra (37%) | 5.6% | 6.6% |
| 33 Special functions | 312 | 0.56 | 0.60 / 0.59 | 30 Complex functions (43%) | 21.2% | 31.8% |
| 40 Sequences, series | 724 | 0.57 | 0.57 / 0.60 | 26 Real functions (35%) | 33.6% | 37.2% |
| 52 Convex geometry | 489 | 0.63 | 0.62 / 0.65 | 26 Real functions (21%) | 15.1% | 22.4% |
| 46 Functional analysis | 2,951 | 0.65 | 0.63 / 0.61 | 26 Real functions (28%) | 13.6% | 17.6% |
| 06 Order, lattices | 2,828 | 0.65 | 0.58 / 0.60 | 03 Logic (33%) | 12.9% | 11.6% |
| 30 Complex functions | 1,564 | 0.66 | 0.62 / 0.62 | 26 Real functions (26%) | 17.6% | 21.2% |
| 15 Linear algebra | 3,096 | 0.66 | 0.66 / 0.68 | 16 Associative rings (29%) | 12.0% | 12.3% |
| 05 Combinatorics | 4,664 | 0.67 | 0.64 / 0.65 | 03 Logic (33%) | 7.4% | 8.4% |
| 12 Fields, polynomials | 3,990 | 0.68 | 0.65 / 0.70 | 13 Commutative algebra (41%) | 10.4% | 11.9% |
| 60 Probability | 946 | 0.70 | 0.69 / 0.68 | 28 Measure, integration (69%) | 19.5% | 31.0% |
| 68 Computer science | 3,326 | 0.71 | 0.58 / 0.60 | 03 Logic (51%) | 0.8% | 1.4% |
| 51 Geometry | 1,569 | 0.72 | 0.64 / 0.67 | 46 Functional analysis (21%) | 6.1% | 9.0% |
| 26 Real functions | 8,424 | 0.74 | 0.58 / 0.61 | 28 Measure, integration (18%) | 19.8% | 17.6% |
| 54 General topology | 7,497 | 0.79 | 0.64 / 0.66 | 03 Logic (21%) | 14.8% | 15.9% |
| 11 Number theory | 7,799 | 0.79 | 0.66 / 0.68 | 03 Logic (20%) | 9.6% | 9.3% |
| 13 Commutative algebra | 9,034 | 0.79 | 0.63 / 0.70 | 12 Fields, polynomials (32%) | 3.4% | 4.3% |
| 14 Algebraic geometry | 1,024 | 0.80 | 0.67 / 0.76 | 13 Commutative algebra (34%) | 8.2% | 11.0% |
| 20 Group theory | 3,891 | 0.82 | 0.64 / 0.71 | 05 Combinatorics (23%) | 7.4% | 7.8% |
| 28 Measure, integration | 11,001 | 0.86 | 0.66 / 0.75 | 26 Real functions (30%) | 10.5% | 13.0% |
| 17 Nonassociative rings | 1,324 | 0.87 | 0.58 / 0.75 | 15 Linear algebra (52%) | 1.4% | 2.5% |
| 18 Category theory | 7,693 | 0.91 | 0.60 / 0.79 | 03 Logic (37%) | 1.6% | 2.3% |

Across 23 areas, Spearman of specific agreement with destination rate -0.47 [-0.558, -0.391], with leave rate -0.45 [-0.505, -0.341]; consensus confidence with destination rate -0.19. The harder an area is to label, the more often proofs switch into and out of it. The hardest areas are of two kinds: fallback codes (03 logic, 16 associative rings) that one judge uses for generic goals and that are switch destinations at or below the typical rate, and small analysis areas that border a large one (33 special functions, 40 sequences and series, 52 convex geometry, 46 functional analysis, all most confused with 26 real functions or 30 complex functions) that are frequent destinations. The second kind is where switch counts are least trustworthy. The easiest are 18 category theory, 17 nonassociative rings and 28 measure and integration, the first two also the least likely to be left.

## Command

The third-judge and gold-set labels live on the `mac-results` branch; copy them into the working tree (not committed) first, for example `git show origin/mac-results:results/pilot3/judge/nim/<judge>/labels.parquet > results/pilot3/judge/nim/<judge>/labels.parquet` for each of the three judges, and the same for `results/gold/api/labels.parquet` and the five `results/gold/nim/<provider>/<model>/labels.parquet` files (Mistral Large 4 from `mistralai/mistral-large-4-1t-a52b`). Then:

```
python -m markov_lean.judge_switch --labels data/pilot3/judge_labels.parquet --third results/pilot3/judge/nim --gold data/gold/msc_gold.csv --gold-labels results/gold --out results/robustness/judge_switch
```

Total time 11 s.

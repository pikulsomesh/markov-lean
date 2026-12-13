# Subject or notation at switches between analysis areas

Made by `python -m markov_lean.subject_notation` from the pilot steps and the two-judge consensus labels; no language model is called. A *move* is a pair of consecutive consensus-labelled steps; an *analysis move* has both labels in MSC 26, 28, 30, 40, 46, 54, 60; a *switch* changes the label. For each goal (the target of the first goal), the vocabulary families (filter, measure, norm or metric, topology), the number systems and the object area (the goal-constants area once vocabulary and number-system constants are taken out) are read from the Mathlib constants it mentions; two goals are about the same objects when their identifier sets (locals and constants, vocabulary and number systems left out) have Jaccard similarity of at least 0.5. Classes: *subject* (number systems differ, or both object areas exist and differ), *notation* (otherwise, vocabulary families differ over the same objects), *no_change* (same vocabulary, same objects), *new_goal* (different objects with no difference in number system or object area). Intervals: 95% bootstrap over proofs.

Analysis moves: 24441 (2507 switches, 2852 proofs); analysis switches are 43.8% of all 5729 consensus switches.

## Class shares (target of the main goal)

| class | share of analysis switches | share of analysis stays | difference | switch rate given class |
|---|---|---|---|---|
| subject | 24.4% [22.3%, 26.6%] | 11.8% [11.2%, 12.5%] | 12.5% [10.5%, 14.8%] | 19.1% [17.3%, 20.8%] |
| notation | 10.3% [8.9%, 11.7%] | 7.0% [6.6%, 7.4%] | 3.3% [1.8%, 4.7%] | 14.4% [12.4%, 16.3%] |
| new_goal | 22.1% [20.1%, 24.1%] | 15.1% [14.4%, 15.8%] | 7.1% [5.0%, 9.1%] | 14.4% [12.8%, 15.8%] |
| no_change | 43.2% [41.0%, 45.5%] | 66.1% [65.3%, 66.9%] | -22.9% [-25.2%, -20.4%] | 7.0% [6.4%, 7.6%] |

Single tags:

| tag | share of switches | share of stays | lift |
|---|---|---|---|
| subject, object area changed | 3.8% [2.9%, 4.8%] | 1.7% [1.5%, 1.9%] | 2.20 [1.69, 2.83] |
| subject, number system only | 20.6% [18.6%, 22.6%] | 10.1% [9.5%, 10.7%] | 2.04 [1.83, 2.26] |
| no_change, same text | 26.9% [25.0%, 28.8%] | 29.9% [29.0%, 30.8%] | 0.90 [0.84, 0.97] |
| same_text | 27.2% [25.3%, 29.2%] | 30.1% [29.2%, 31.0%] | 0.90 [0.84, 0.97] |
| family_changed | 39.5% [37.1%, 41.8%] | 16.1% [15.4%, 16.8%] | 2.46 [2.28, 2.63] |
| carrier_changed | 21.4% [19.4%, 23.5%] | 10.4% [9.8%, 11.1%] | 2.05 [1.84, 2.28] |
| family_changed:filter | 10.8% [9.3%, 12.2%] | 5.7% [5.3%, 6.2%] | 1.88 [1.62, 2.18] |
| family_changed:measure | 20.1% [18.0%, 22.4%] | 5.4% [4.9%, 5.8%] | 3.76 [3.28, 4.29] |
| family_changed:norm | 11.7% [10.1%, 13.4%] | 3.7% [3.3%, 4.1%] | 3.16 [2.69, 3.69] |
| family_changed:topology | 8.1% [6.9%, 9.3%] | 3.7% [3.4%, 4.1%] | 2.18 [1.83, 2.58] |

Moves with an unchanged target: the main goal's hypotheses changed in 98.8% of the switches and 97.9% of the stays; most common first tactics at such switches: `have` 364, `obtain` 69, `rcases` 58, `let` 46, `rw` 36.

## Robustness

| scope | moves | switches | subject | notation | new_goal | no_change |
|---|---|---|---|---|---|---|
| analysis/target | 24441 | 2507 | 24.4% [22.3%, 26.6%] | 10.3% [8.9%, 11.7%] | 22.1% [20.1%, 24.1%] | 43.2% [41.0%, 45.5%] |
| analysis/goal | 24441 | 2507 | 9.7% [8.2%, 11.1%] | 9.7% [8.4%, 11.0%] | 1.7% [1.2%, 2.4%] | 78.9% [77.0%, 80.9%] |
| broad/target | 24942 | 2668 | 24.4% [22.2%, 26.5%] | 9.9% [8.6%, 11.6%] | 22.3% [20.3%, 24.0%] | 43.4% [41.2%, 45.3%] |
| analysis/target, same objects at 0.3 | 24441 | 2507 | 24.4% [22.1%, 26.5%] | 15.8% [14.0%, 17.5%] | 13.6% [11.9%, 15.3%] | 46.2% [44.1%, 48.6%] |
| analysis/target, same objects at 0.7 | 24441 | 2507 | 24.4% [22.1%, 26.5%] | 3.0% [2.3%, 3.7%] | 34.8% [32.5%, 37.1%] | 37.9% [35.9%, 40.1%] |
| analysis/target, extended reals count as ℝ | 24441 | 2507 | 20.8% [18.8%, 22.8%] | 10.4% [8.9%, 11.7%] | 24.9% [22.8%, 27.0%] | 43.9% [41.9%, 46.4%] |
| analysis/target, number systems ignored | 24441 | 2507 | 3.8% [2.9%, 4.7%] | 11.2% [9.5%, 12.6%] | 39.1% [36.7%, 41.5%] | 45.9% [43.7%, 48.3%] |

`analysis/goal` reads the whole main goal (hypotheses and target); `broad/target` adds MSC 31-49; the next two rows move the same-objects threshold; the last two treat ℝ≥0, ℝ≥0∞ and EReal as ℝ, or drop number systems from the subject axis.

## By area pair (analysis/target, pairs with 30+ switches)

| pair | switches | subject | notation | new_goal | no_change |
|---|---|---|---|---|---|
| 26 & 28 | 591 | 29% [24%, 33%] | 12% [9%, 15%] | 27% [22%, 32%] | 33% [29%, 38%] |
| 28 & 54 | 419 | 17% [13%, 21%] | 13% [10%, 17%] | 23% [19%, 28%] | 47% [42%, 52%] |
| 26 & 54 | 336 | 24% [20%, 29%] | 8% [5%, 12%] | 23% [18%, 28%] | 45% [39%, 50%] |
| 26 & 46 | 227 | 29% [22%, 37%] | 3% [1%, 5%] | 16% [11%, 21%] | 52% [44%, 59%] |
| 28 & 60 | 203 | 15% [8%, 22%] | 13% [8%, 18%] | 21% [15%, 27%] | 52% [44%, 59%] |
| 46 & 54 | 144 | 12% [6%, 18%] | 9% [4%, 14%] | 22% [15%, 29%] | 57% [49%, 65%] |
| 26 & 30 | 134 | 49% [40%, 58%] | 5% [2%, 9%] | 10% [5%, 16%] | 35% [26%, 44%] |
| 26 & 40 | 105 | 35% [24%, 47%] | 2% [0%, 5%] | 27% [17%, 38%] | 36% [24%, 47%] |
| 28 & 46 | 67 | 6% [1%, 12%] | 18% [10%, 26%] | 19% [11%, 30%] | 57% [45%, 68%] |
| 28 & 40 | 58 | 22% [10%, 37%] | 19% [10%, 31%] | 16% [4%, 27%] | 43% [29%, 57%] |
| 30 & 54 | 56 | 14% [6%, 24%] | 9% [2%, 20%] | 25% [11%, 41%] | 52% [34%, 66%] |
| 26 & 60 | 40 | 28% [13%, 44%] | 28% [9%, 45%] | 18% [7%, 32%] | 28% [12%, 42%] |
| 28 & 30 | 32 | 38% [24%, 50%] | 31% [15%, 50%] | 9% [0%, 20%] | 22% [10%, 33%] |
| 30 & 40 | 30 | 27% [14%, 41%] | 3% [0%, 12%] | 17% [6%, 32%] | 53% [34%, 69%] |

## Within-proof matched ratio with switches carried as stays

Consensus switch rate per move: 7.94%.

| labels | moves carried | switch rate per move | ratio, all three measures [95% CI] | over consensus |
|---|---|---|---|---|
| consensus | 0 | – | 0.897 [0.873, 0.923] | – |
| carry notation-only | 258 | 7.71% | 0.880 [0.858, 0.904] | 0.981 [0.974, 0.989] |
| carry notation-only and no visible change | 1341 | 6.62% | 0.852 [0.831, 0.877] | 0.951 [0.935, 0.965] |
| carry all but subject changes | 1896 | 6.13% | 0.801 [0.778, 0.826] | 0.893 [0.876, 0.911] |
| carry all analysis switches | 2507 | 5.70% | 0.733 [0.710, 0.757] | 0.817 [0.797, 0.838] |
| random control: 258 analysis switches drawn at random, mean of 20 draws | 258 | – | 0.874 (range 0.869 to 0.881) | 0.975 |

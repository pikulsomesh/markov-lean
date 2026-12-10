# Calibrating the judges: expert step labels and a one-goal judge

Both mock reviews asked the same two things of the within-proof matched ratio (`rho_wp`, 0.90 with all three
content cells, `confound.py`): are the judges' step labels right, and does a judge's coherence come from reading
the neighbouring goals?  Two measurements answer them.

## 1. Expert step labels

**Sample** (`python -m markov_lean.expert_labels sample`, committed in `data/expert/`).  The population is every
pair of consensus-labelled steps that enters `rho_wp`: the 83,269 adjacent pairs and the 160,164 far pairs (lag
3 to 10) that share a proof and a content cell with an adjacent pair.  152 pairs are drawn with replacement in
four strata, with more draws where the variance is (pairs the judges call a stay):

| stratum | what | population | draws | rule |
|---|---|---|---|---|
| A1 | adjacent, judges switch | 9,069 | 24 | uniform |
| A0 | adjacent, judges stay | 74,200 | 52 | uniform |
| F1 | far, judges switch | 29,426 | 24 | proportional to the pair's weight in `rho_wp` |
| F0 | far, judges stay | 130,738 | 52 | the same |

That gives 303 distinct steps.  `design.csv` holds every draw with its probability `p`, the judges' labels and
its weights in the ratio; `population.json` and `population_by_proof.parquet` hold the judges' totals over the
whole population, overall and per proof.

**Labelling** (`scripts/expert_labels.sh` on the Mac).  A page on the Mac (`127.0.0.1:8765`, nothing leaves the
machine) shows one step at a time in random order, never two steps of one proof within six items of each other:
the theorem name, its statement, the tactic and the goal before it, truncated as the judges see them.  It shows
no judge label, no file path and no neighbouring step, which is what the one-goal judge sees too.  The expert
picks one MSC 2020 top-level class (type two digits or a word, arrow keys, Enter), may mark an answer unsure or
skip a step, and can go back.  Every answer is written at once to `data/expert/labels.csv`.
`scripts/expert_labels.sh push` puts that file on the `expert-labels` branch from a fresh clone in `/tmp`.

**Analysis** (`python -m markov_lean.calibration expert`, `results/calibration/expert/`).  Each number the paper
takes from the judges is a population total of a pair-level variable `f` (the consensus switch, weighted by `m`
or `v` for `rho_wp`'s numerator and denominator).  With the expert's switch `g`, the difference
(prediction-powered) estimator is the judges' total plus a correction from the sample,

    T = sum over the population of w f  +  sum_h (1/n_h) sum_{i in S_h} w_i (g_i - f_i) / p_i

(Angelopoulos et al. 2023, Egami et al. 2023), so the judges' labels carry the precision and the expert's carry
the bias correction.  Pairs with a skipped step are dropped within their stratum.  95% intervals resample proofs
for the first term (as the headline interval does) and the draws within each stratum for the second.  The
report gives `rho_wp` by the judges, calibrated, and by the expert alone; the calibrated / judges ratio; the
adjacent switch rate with the judges' switch precision and recall; step agreement, kappa and accuracy over moves
of the consensus (and of the one-goal judge when its labels are there); area prevalence; and the same without
steps marked unsure, with agreement on sure and unsure answers reported apart.  A ratio is marked not
estimable when the lower end of the calibrated count of far switches (its denominator) is under a quarter of
the judges' count: the interval then runs through zero or far past 1.  The labels of Dec 8, 2026 are in
`results/calibration/expert/labels.csv` (`--labels results/calibration/expert/labels.csv`).  Haiku and Sonnet agree on every sampled step, since the population is where they agree,
so the consensus speaks for both; steps where they disagree (29%) are outside this calibration.

How precise it can be depends on how the expert disagrees.  On simulated answers: if the expert matches the
judges, the calibrated ratio equals theirs; if the expert relabels whole proofs (15% of proofs) and 3% of single
steps, the calibrated `rho_wp` (all three cells) interval is about ±0.13; if 7% of single steps are relabelled independently, each
such step adds switches the judges do not see and the interval widens to roughly 0.6 to 1.8.

### Goal-only second pass

The first pass showed the theorem name and statement with every step. Its labels nearly always give both
steps of a pair one area, and its median time was about 3 seconds a step, which fits labelling from the
statement rather than from the goal. The second pass shows the 96 distinct steps of the 48 sampled pairs
where the judges switch area (strata `A1` and `F1`) with only the tactic and the goal before the step, in a
new random order with new item ids (`g001`...), so the two passes stay separate
(`python -m markov_lean.expert_labels sample-goal` writes `data/expert/goal_only/items.json`). With no
statement to fall back on, a goal that is only bookkeeping and shows no area is marked "Can't tell".

On the Mac:

    scripts/expert_labels.sh goal          # the page; saves to data/expert/goal_only/labels.csv
    scripts/expert_labels.sh goal-status
    scripts/expert_labels.sh goal-push     # to the expert-labels-goal branch

Scoring (`python -m markov_lean.goal_pass`, writes `results/calibration/goal_only/`): agreement of the two
passes with each other and with the judges, the share of the judges' switches confirmed in each pass, and a
sensitivity estimate of the switch rate and `rho_wp` that takes the `A1`/`F1` corrections from the
goal-only labels and the `A0`/`F0` corrections from the first pass. With `--one-goal <labels.parquet>` it also compares both passes with the one-goal judge. A ratio is shown as not estimable when the expert confirms too few far switches for one.

## 2. One goal per call

`scripts/one_goal_judge.sh submit` (`one_goal.py`).  The Step judge on NVIDIA's free API (it passed the gold
gate at 83.0%) labels the context controls' 300 proofs twice with prompt v1: **batched**, each proof in one
request as every production judge reads it, and **one goal**, each shown step in a request of its own with the
theorem name, statement, tactic and goal before, numbered step 1, the goal after hidden.  It also labels the
expert's 303 steps one goal at a time, first, so they can be scored against the expert.  About 5,800 requests,
roughly three hours at 35 a minute, $0.  The script waits for any other judge job on the Mac before sending, then
runs under the memory guard's lock; it resumes where it stopped.  `push` puts the run on the `one-goal-labels`
branch.

`python -m markov_lean.calibration one-goal --labels results/one_goal/<model>/labels.parquet` gives `rho_wp` for
each labelling on the same steps, pairs and cells with a paired proof bootstrap: batched / one-goal (below 1:
coherence that only reading neighbours produces), and Claude consensus / one-goal on the steps the consensus
also labels, the analogue of the classifier-calibrated 0.94.

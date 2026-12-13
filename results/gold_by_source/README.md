# Judge accuracy on gold, by where the gold label came from

`REPORT.md` holds every number; `paper/appendix_drafts/gold_by_source.tex` is the draft appendix and
`paper/figures/gold_by_source.pdf` its figure. Rerun from the committed table (no API call):

    python -m markov_lean.gold_by_source run

`predictions.csv` (one row per judge and gold statement; `stratum` = name / book / tags from
`data/gold/msc_gold.csv`'s `source_label`) was built with

    python -m markov_lean.gold_by_source build \
        --problem-table results/gold_by_area/predictions_problem.csv \
        --claude-labels <branch mac-results>:results/gold/api/labels.parquet

from the strict-statement table of PR 146 (`results/gold_by_area/predictions_problem.csv`, commit 035bd6d; ten
judges) and, for the family statements, the two Claude judges' proof-level labels on branch `mac-results`.

The gold set here is the corrected one: ProofNet's 13 Herstein chapter 4 exercises are ring theory and are family
13/16 (they were strict 15 when PR 146's table was built), so 533 statements are strict and 359 family. `build`
drops their strict rows from the PR 146 table and scores them as family for the Claude judges.

Other gold accuracies that the correction changes, rerun here from saved labels:

* `judge_accuracy/`: the headline Claude accuracies (the paper's `\resGoldAcc*` macros) and Nemotron 120B, from
  `markov-lean judge-accuracy --labels <mac-results>:results/gold/api/labels.parquet
  <mac-results>:results/gold/nim/nemotron-3.5-super/labels.parquet --out results/gold_by_source/judge_accuracy`.
  With the old gold it reproduces `results/gold/accuracy` on `mac-results` exactly.
* `same_set.csv`: every judge on the 176-problem judge sample (171 still strict) and on the problems all judges
  labelled, from `python -m markov_lean.gold_by_source same-set --labels <mac-results>:results/gold/api_same176.parquet
  <mac-results>:results/gold/nim/*/labels.parquet`.
* `judge_accuracy_test/`: the local judge, prompt v1 and v2, on the test half (`--eval-split test`); the 8 Herstein
  rows in the test half leave strict scoring, so it has 253 strict problems instead of 261. The dev/test split
  itself does not move (`gold.SPLIT_STRATUM_AS_FIXED`).

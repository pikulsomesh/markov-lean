# Claude judge accuracy on the gold set before the Herstein chapter 4 correction

The same two Claude judges' proof-level labels as `../judge_accuracy/`, scored against the gold table as it was
before commit 41f22e5: the 13 ProofNet Herstein chapter 4 exercises are strict MSC 15 there (546 strict, 346 family)
instead of family 13/16 (533 strict, 359 family). No API call. Command:

    git show deaf402:data/gold/msc_gold.csv > /tmp/gold_orig.csv
    git show origin/mac-results:results/gold/api/labels.parquet > /tmp/labels.parquet
    python -m markov_lean.judge_accuracy --gold /tmp/gold_orig.csv --labels /tmp/labels.parquet \
        --judges claude-haiku-5-5 claude-sonnet-5-5 --out results/gold_by_source/judge_accuracy_original_labels \
        --no-figures

It reproduces `results/gold/accuracy/judge_accuracy.md` on branch `mac-results` for both judges. Neither judge
answered 15 on any of the 13 exercises, so each judge has the same number of correct strict statements under both
gold tables (Haiku 485, Sonnet 478); only the denominator changes, 546 against 533.

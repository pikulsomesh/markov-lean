# Context-free controls for area coherence (`markov_lean.context_free`)

The API judges label each proof in one request and are told to give bookkeeping goals "the area
of the surrounding argument". Their consensus step labels switch area 0.115 times per move against
0.162 for a within-proof shuffle (ratio 0.71). The objection: the runs could come from the judge
reading the whole proof, not from the goals. These controls need no API call and no judge at
prediction time. The paid control (shuffled step order, hidden positions; `docs/context_control.md`)
is still the direct test; these bound the question from the goal side.

## Controls

1. **Context-free classifier.** `LinearSVC` (C = 0.1) on TF-IDF over the Lean identifier tokens
   of `featurize.lean_tokens` predicts a step's area from that step's goal state alone: the whole
   `state_before` (`full`) or the text after its last `⊢` (`target`). Predictions are
   cross-fitted with 5-fold `GroupKFold` over Mathlib files (TF-IDF vocabulary and IDF fitted on
   the training folds), so no step is labelled by a model that saw its file or proof. Targets:
   the judges' consensus labels (`judge`); the MSC area of the theorem's Mathlib file
   (`file`, via `configs/premise_msc.yaml` with glue folders, no judge involved); and two
   negative controls, the head tactic (`tactic`, 15 classes plus `other`, observed exactly and
   flickery) and file areas permuted among files (`file_perm`). The switch test runs on the
   consensus-labelled steps (`matched`, same lengths and gaps as the judges' sequences), on every
   judged step and on every step. C was picked on the first outer fold (accuracy was flat between
   0.05 and 0.3).
2. **Attenuation.** Synthetic sequences with the judges' lengths and per-proof area mix, each step
   keeping the previous area with probability `stay`, go through the classifier's confusion matrix
   (independent errors). The curve true ratio -> observed ratio de-attenuates the classifier's
   ratio. The tactic control, whose truth is known, measures how far real errors are from
   independent. The same machinery checks whether premise-label noise explains why premise labels
   sit near ratio 1.
3. **Do judge switches track the goals?** For consecutive consensus-labelled steps: cosine distance
   of the two states' TF-IDF vectors (full and target), Jaccard distance of their identifier sets,
   whether the tactics in between cite a namespace absent from the first state, new namespaces in
   the second state, and a change in the number of goals. AUROC for switch vs non-switch, pooled
   and within proof, with bootstrap CIs over proofs.
4. **Smoothing.** The share `s` of steps whose label must be replaced by its window majority
   (window 3, 5 or 7) for the classifier's sequences to reach the judges' ratio.
5. **Order vs content.** For every pair of consensus-labelled steps of one proof up to 10 labelled
   positions apart: does the pair get the same area? Adjacent pairs (lag 1) are compared with far
   pairs (lag 3 or more) after reweighting the far pairs to the adjacent pairs' distribution of
   content distance (quantile cells of full-state x target cosine distance; 10 x 5 and 20 x 10).
   A labeller that reads one goal at a time keeps only the excess that the cells fail to capture,
   which the context-free classifiers measure; a labeller that smooths along the order it reads
   keeps more. `ratio without the excess` is the judges' ratio if adjacent pairs agreed only as
   often as far pairs at the same content distance, an upper bound on what removing all order
   effects could do.

All intervals are 95% percentile bootstraps over proofs (2,000 resamples; 1,000 for AUROC within
proof, 200 for pooled AUROC). Everything is seeded (`--seed 0`).

## Commands

From the repository root:

```
python -m markov_lean.context_free \
    --labels data/pilot3/judge_labels.parquet \
    --steps data/pilot3/sample_steps.parquet \
    --premise results/premise-switches/all_proofs/labels.parquet \
    --out results/review2/context_free \
    --figures paper/figures
python -m pytest tests/test_context_free.py -q
```

Those are the defaults, so `python -m markov_lean.context_free` alone does the same. It takes
8 to 13 minutes on 4 cores. `--premise ''` skips the premise comparison, `--figures ''` the
paper copy of the figure, `--save-predictions` writes the per-step out-of-fold predictions
(`predictions.parquet`, several MB, not for the repository).

## Outputs (`--out`)

| file | what it holds |
|---|---|
| `summary.json` | settings, classifier scores, every switch test with CIs, paired differences, attenuation, pair AUROCs, smoothing |
| `REPORT.md` | the same, readable |
| `attenuation_curve.csv` | stay, true ratio, ratio after classifier noise (full and target views) |
| `pairs_auroc.csv` | AUROC per goal-change measure, subset and label |
| `smoothing_curve.csv` | ratio and agreement with judges by window and `s` |
| `order_content_curve.csv` | agreement by content-distance decile, adjacent vs far pairs, per labeller |
| `context_free.pdf` / `.png` | (a) ratios with CIs against 1; (b) goal change at judge switch and non-switch moves; (c) agreement vs pair distance, adjacent vs far pairs |

`paper/figures/context_free.pdf` is the same figure at text width (6.75 in).

## What it showed (pilot3, seed 0)

See `REPORT.md` in the output folder for every number. In short: a context-free classifier's
sequences are as coherent as the judges' (ratio about 0.67 to 0.69 on the judges' steps), but so
are a classifier trained on the next tactic (0.69, true tactic ratio 0.98) and one trained on
file areas permuted among files (0.68). Consecutive goal states share most of their text, so any
per-step text classifier makes runs; control 1 cannot tell area coherence from text persistence.
Controls 3 and 5 are the informative ones: judge switches line up with larger goal changes, and
most of the judges' extra agreement between adjacent steps is explained by content distance.

## Caveats

- Consecutive goal states share most of their text (hypotheses carry over), so any per-step text
  classifier inherits coherence from overlap. The tactic and permuted-file controls measure that
  inheritance; read the area classifier's ratio against them, not against 1.
- The classifier trained on judge labels learns the judges' labelling function, including their
  "surrounding argument" convention, but applies it to one goal at a time; the full state still
  holds the proof's hypotheses, which is why the target-only and file-area variants are reported.
- De-attenuation assumes independent errors along a proof; correlated errors make it an
  over-correction (a lower bound on the true ratio).

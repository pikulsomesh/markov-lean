# Area coherence at fixed goal similarity (review 3, item 1)

**Verdict: coherence survives once goal similarity is held fixed, but it is about half as large as the headline.**
Adjacent steps switch area less often than equally similar far steps (lag 3-10) of the same proof:
within-proof matched ratio 0.83 [0.80, 0.85] in the headline cosine cells and 0.90 [0.87, 0.92] with goal-target
Jaccard, full-state cosine and target cosine all matched at once. Against a goal-only classifier on the same pairs,
the calibrated ratio is 0.94 [0.90, 0.98]: about 6-10% fewer switches than goal similarity predicts, against 22% in
the headline 0.78. The review's 1.07 for the least similar moves compared them with the whole proof's shuffle
expectation; matched within proof that bin gives 0.94 [0.92, 0.97]. Premise-folder labels (no judge) show no
order effect at fixed similarity (1.00 on the pilot proofs, 1.01 on all LeanDojo), so there is no judge-free
replication.
A logit with proof fixed effects and similarity splines agrees: switch probability at lag 1 is 0.83 [0.81, 0.86]
of that at lag 5-10.

Full numbers: `REPORT.md`. Machine-readable: `summary.json`.

## Inputs

- `data/pilot3/judge_labels.parquet`, `data/pilot3/sample_steps.parquet` (Haiku and Sonnet step labels, consensus)
- `results/premise-switches/all_proofs/labels.parquet` (premise-folder labels)
- `data/leandojo` (all LeanDojo proofs, for the premise replication)

All paths under `/mnt/project-files`. No API calls; nothing ran on the Mac.

## Command

```
python -m markov_lean.confound --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet \
  --premise results/premise-switches/all_proofs/labels.parquet --leandojo data/leandojo \
  --out results/review3/confound --figures paper/figures --n-boot 2000 --n-perm 2000 --n-boot-reg 200
```

About 6 minutes on 4 vCPU plus the regression bootstrap. The regression was added after an interrupted run with
`--regression-only` (same data, same seed). `--redraw` redraws the figure from `summary.json`.

## Files

| file | what it holds |
|---|---|
| `REPORT.md` | all tables: Jaccard bins, matched ratios per label set and cell definition, permutation nulls, calibration, regression, folders |
| `summary.json` | everything in the report, with intervals |
| `bins.csv`, `matched.csv`, `regression.csv` | the main tables as CSV |
| `permutation_null_consensus.npy` | the 2,000 stratified permutation ratios for the consensus labels |
| `confound.pdf`, `confound.png` | the figure (also `paper/figures/confound.pdf`) |
| `confound_gray.png`, `confound_deutan.png` | grayscale and deuteranopia previews |

## Method in one paragraph

Pairs of labelled steps of one proof up to 10 positions apart. Each adjacent pair (lag 1) is compared only with far
pairs (lag 3-10) of the same proof in the same similarity cell. The within-proof ratio is the sum of adjacent
switches over the sum, across strata (proof x cell), of adjacent pairs times the far switch share there. A labeller
that sees one goal at a time gives about 1 by construction. Tests: exact Mantel-Haenszel statistic and a Monte Carlo
null that shuffles the adjacent tag within strata. Intervals: 2,000 bootstrap resamples over proofs, seed 0. Pooled
matching across proofs (the paper's Eq. content-matched) reproduces 0.78 but is not calibrated: the goal-only
classifier gives 1.09 under it.

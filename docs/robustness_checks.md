# Robustness and reviewer checks on the existing labels

Four scripts re-analyse labels that already exist. None of them calls an API or downloads anything, and each one runs in minutes on a 4-vCPU cloud machine. The outputs are in `results/robustness/<name>/`: a `REPORT.md`, a `summary.json`, and one CSV per table.

| script | output | what it answers | inputs |
|---|---|---|---|
| `python -m markov_lean.headline_checks` | `results/robustness/headline/` | is the within-proof matched ratio (0.90) an artefact of one analysis choice, one cluster of proofs or one code granularity? | `data/pilot3/{judge_labels,sample_steps}.parquet` |
| `python -m markov_lean.reviewer_checks` | `results/robustness/reviewer/` | reviewer-bank questions A1-A2, B1-B4, C7, D5, D9 and twelve-question #5 (prevalence, clustered intervals, a judge-free label, dropped steps, matched vs dropped pairs, cut and sampled steps) | the pilot files and `data/leandojo/` |
| `python -m markov_lean.case_checks --root <case-labels>` | `results/robustness/case/` | case-study ratios per judge, AI minus human with each project left out, and RH analysed vs missing proofs | branch `case-labels` (data only) |
| `python -m markov_lean.judge_checks` | `results/robustness/judge/` | every judge on the gold set before selection (C3-C5), and the shuffled-order control in the headline metric (D3) | `results/gold/` and `results/context_control/claude/` from branch `mac-results`, plus the pilot files |
| `python -m markov_lean.area_dynamics` | `results/robustness/area_dynamics/` | how proofs move: detours that return against lasting moves, dwell and return hazards, whether a first-order area chain fits (Chapman-Kolmogorov), direction of moves between area pairs, tactics at switches, and offline next-area prediction (grouped by Mathlib file) | `data/pilot3/{judge_labels,sample_steps}.parquet` |

Commands used for the committed outputs (2,000 bootstrap resamples, 1,000 per specification, seed 0):

```bash
python -m markov_lean.headline_checks --labels data/pilot3/judge_labels.parquet \
    --steps data/pilot3/sample_steps.parquet --out results/robustness/headline --n-boot 2000 --n-boot-specs 1000 --n-shuffle 200
python -m markov_lean.reviewer_checks --labels data/pilot3/judge_labels.parquet \
    --steps data/pilot3/sample_steps.parquet --leandojo data/leandojo --out results/robustness/reviewer
python -m markov_lean.case_checks --root <checkout of case-labels> --out results/robustness/case
python -m markov_lean.judge_checks --gold-labels results/gold --gold data/gold/msc_gold.csv \
    --control results/context_control/claude/labels.parquet --out results/robustness/judge
python -m markov_lean.area_dynamics --labels data/pilot3/judge_labels.parquet \
    --steps data/pilot3/sample_steps.parquet --out results/robustness/area_dynamics
```

## Summary

rho_wp is the within-proof matched ratio of the paper: the switch rate of adjacent labelled steps over that of far steps (3-10 labelled positions apart) in the same proof and the same content cell (all3: full-state distance x target distance x Jaccard). Below 1 means proofs change area less often than content alone predicts. Intervals are 95% bootstrap intervals.

| check | estimate [95% CI] | reading |
|---|---|---|
| Headline rho_wp (consensus, all3) | 0.897 [0.874, 0.919] | |
| Mantel-Haenszel odds ratio of a switch, adjacent vs far | 0.789 [0.745, 0.836] | same direction |
| 5,760 specifications (labels x codes x cells x lags x step filters) | median 0.849; 2.5-97.5% of specs 0.770-0.918 | 99.8% of specs below 1; 89.7% have an interval below 1; none above |
| Resampling Mathlib files / 30 top-level folders | 0.897 [0.873, 0.920] / [0.861, 0.929] | clustering widens little |
| Calibrated (judges / goal-only classifier), files resampled | 0.937 [0.899, 0.980] | |
| Calibrated against a judge-free label (where the goal's constants are declared) | 0.933 [0.872, 0.997] | |
| Adjacent = consecutive tactics only | 0.820 [0.792, 0.848] | stronger: consensus adjacency bridges dropped disagreement steps, which sit at switches |
| Symmetric 5% trim of the most and least coherent proofs | 0.936 [0.921, 0.953] | the effect is carried by a minority of proofs (987 fewer adjacent switches, 804 more, 4,787 equal) |
| Lag profile, lag 1 to 7 vs lags 8-10 | 0.889 rising to 0.983 | decays with distance |
| Codes merged into 2-32 random groups | median 0.90 at every k | not tied to the MSC granularity |
| Shuffled reading order, consensus (300 proofs) | shuffled minus ordered -0.028 [-0.068, 0.013] | coherence is in the steps; Haiku alone +0.090 [0.011, 0.175] |
| Prevalence: proofs with 8+ tactics that change area | 0.359, files resampled [0.341, 0.378] | 0.306 if the new area must last 2+ steps; 0.226 on six coarse groups |
| Prevalence over all 40,045 multi-step training proofs | 0.164 [0.151, 0.175] extrapolated; 0.078 lower bound | short proofs are unlabelled |

The case-study and judge tables (AI minus human per judge, each project left out; RH analysed vs missing; every judge's gold accuracy, per-class recall and kappa with each Claude judge) are in `results/robustness/case/REPORT.md` and `results/robustness/judge/REPORT.md`.

## Notes

- `reviewer_checks` section 3 builds a deterministic, content-only area label: every identifier in the goal (not names bound in its context) is placed in a Mathlib file through the LeanDojo theorem index (`premise_areas.Resolver`, plus the namespace a type or definition names), and the step takes the most common MSC code. It covers 86% of steps and agrees with the consensus on 61% of the steps both label (kappa 0.58). Its own matched ratio is near 1 (0.96), so the matching removes the coherence that goal content alone makes.
- The influence rows that drop only the most or only the least coherent proofs select on the outcome and move the ratio by construction; the symmetric trim is the one to quote.
- Area-pair p-values in `headline/area_pairs.csv` use a normal approximation on the bootstrap scale (a percentile p-value floors at 1/n_boot, which Holm then inflates).
- `case_checks` rebuilds the RH judge sample exactly as the NIM judges drew it (`ollama_judge.plan_sample`, nested parents skipped, 20,000 steps, seed 0): 2,319 proofs, 1,658 labelled by Step. The missing proofs are longer (median 15 tactics vs 5); reweighting the RH ratio to the sample's length mix moves it from 0.847 to 0.803.
- GLM labelled one human project (Carleson, 140 proofs), so it has no AI minus human gap.

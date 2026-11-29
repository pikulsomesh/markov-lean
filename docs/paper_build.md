# Building the paper from results

`markov-lean paper` turns whatever result folders exist into the paper's figures, tables and headline numbers, and keeps the synthetic preview for everything that has not run yet. It makes no API calls and launches nothing, so run it after every run that lands, then rebuild the PDF.

```bash
markov-lean paper                        # reads results/, writes paper/figures/
markov-lean paper --dry-run              # says what would be real; writes nothing
make -C paper                            # rebuild main.pdf
```

It prints one line per item: `real` (drawn from a run now), `preview` (still the synthetic preview or a red dash) or `earlier` (a real figure from an earlier build that this run could not redraw; delete it to go back to the preview).

## What it reads

Every input is optional. A `--<name> PATH` flag picks a folder instead of searching `--results`.

| input | written by | used for |
|---|---|---|
| `--pilot` | `markov-lean pilot` (real data); the labelled `results/*/pilot_report.json` with the highest number wins | data counts, NMI/ARI of the macrostates and the folder baseline, gate 1, judge kappa, `judge_confusion`, `area_flow`, `area_chord`, `area_network` |
| `--synthetic` | `markov-lean pilot` with `data.source: synthetic` | the synthetic rows of tables 1 and 2 |
| `--full` | `markov-lean full` | LeanDojo counts of the full fit (replacing the pilot's), Workbook and PutnamBench counts from `project/summary.parquet` |
| `--msm` | `<full>/msm`, else `<pilot>/msm` | `implied_timescales`, `transition_matrix`, `chapman_kolmogorov`, lag, m, slowest timescale |
| `--search` | `markov-lean search-eval` (`results/search_eval`) | table 3, `search_ablation`, seeds, per-benchmark gain of `--main-condition` over `--baseline` (default `lm`), with its paired interval and the random-scores control at the same weight; `--main-condition auto` (the default) takes `full`, else the `area_l<lambda>` run nearest 0.3 (the Mac run) |
| `<search>/report` | `markov-lean search-report --runs <search>` | its `.tex` tables and `fig_*.pdf` figures, copied as `search_<name>` |
| `--robustness` | `markov-lean robustness` (`<pilot>/robustness`) | table 2: every grouping of `baselines.csv` (macrostates, Mathlib folder and namespace at 1 and 2 levels, k-means on goal states and on microstate centers, microstates, the judges' proof label, random) with NMI, AMI, ARI and their intervals, all on the same steps, and the row-shuffle and proof-swap nulls of `robustness.json`; the judge ceiling; its figures are copied as `robustness_<name>.pdf` |
| `--significance` | `markov-lean significance` (`<pilot>/significance`) | table 2: the within-proof shuffle null, and the intervals of the macrostate and folder rows when there is no robustness run |
| `--bridges` | `markov-lean bridges` (`results/bridges`) | `bridges.pdf`, copied as is |
| `--switches` | `markov-lean switches` (`<pilot>/switches`, else `results/switches`, else `<full>/switches`; the pilot's comes first because it has judge labels as well as macrostates) | the judge and macrostate rows of the switching table (rebuilt from `switches.json`; an older run with only `table_switches.tex` is copied as it is), `switches.pdf` (copied, or redrawn when there is a premise run), and the `\resSwitch...` numbers from `switches.json["headline"]` |
| `--premise` | `markov-lean premise-labels` (`results/premise-switches/proofs_8plus/switches/train`, else `.../all_proofs/switches/train`) | the premise MSC rows of the switching table and figure (the `premise` source only), the `\resSwitchPremise...` numbers, and the label coverage from the run's `coverage.json`. With a premise run the switching table is rebuilt from both runs' `switches.json` and the figure is redrawn; a source with no run stays red dashes |
| `--accuracy` | `markov-lean judge-accuracy --out` (`<pilot>/judge_accuracy`, else `results/judge_accuracy`, needing `judge_accuracy.json`) | the `\resGold...` numbers: gold-set sizes and each API judge's strict and family accuracy |

`area_flow` uses the judges' MSC codes once labels exist and the macrostates before that (`--flow-areas` fixes one). Flows count only steps `t` and `t + 1` of the same proof. The same flows are also drawn as `area_chord` (a directed chord diagram: the 8 busiest areas get their own arc and the rest are pooled as Other) and `area_network` (the 8 busiest areas on a circle, with the 16 largest directed flows as arrows). Arrows in `area_network` carry the transition probability P(next area = target | leaving the source), as a number and in their width and opacity; the chord's ribbons get more opaque as they grow, and ticks around its ring mark 1% of move ends. Figure 3 shows `area_network` and the appendix shows `area_chord`; swap a name in `sections/experiments.tex` or `sections/appendix.tex` to show another.

## What it writes

Everything goes to `paper/figures/`:

| file | read by |
|---|---|
| `<figure>.pdf` | `\maybefigure{<figure>}` |
| `table_data.tex`, `table_areas.tex`, `table_search.tex`, `table_switches.tex` | `\resultstable{<name>}` inside each table environment (the caption and label stay in the section file) |
| `results_macros.tex` | `paper/results.tex`, input by `main.tex` after `macros.tex` |
| `bridges.pdf`, `robustness_<name>.pdf`, `search_<name>.tex` / `.pdf` | nothing yet; there for the text to pick up |

`paper/figures/preview/` holds the preview of each table and of the macros (red dashes only; in table 2 a plain dash marks a cell no run fills, such as AMI under a null). The command rewrites them on every run so they match the code; `--redraw-previews` also redraws the preview figures with `scripts/preview_figures.py`. A table or macros file with no real number is not written, and an old generated one is removed, so the PDF never shows stale numbers as real.

## Numbers the text can use

Each is a macro that prints a red dash until its run is in. The full list, with where each comes from, is at the top of `paper/figures/preview/results_macros.tex`.

| macro | value |
|---|---|
| `\resNumProofs`, `\resNumSteps` | LeanDojo proofs and steps the model was fit on |
| `\resNumMicrostates`, `\resLag`, `\resNumMacrostates`, `\resChecksFailed` | the model |
| `\resSlowestTimescale` | slowest implied timescale, in proof steps |
| `\resMacroNMI`, `\resMacroARI`, `\resFolderNMI`, `\resFolderARI`, `\resRandomNMI`, `\resRandomARI` | table 2 |
| `\resMacroAMI`, `\resMacroNMILo`, `\resMacroNMIHi`, `\resFolderAMI`, `\resNamespaceNMI`, `\resNamespaceAMI`, `\resKmeansNMI`, `\resKmeansAMI` | table 2's AMI, the macrostates' NMI interval, and the namespace and k-means baselines |
| `\resNullRowNMI`, `\resNullRowP`, `\resNullProofNMI`, `\resNullProofP`, `\resNullWithinNMI`, `\resNullWithinP` | mean NMI of the macrostates under each null and the observed NMI's p-value |
| `\resGateOne` | `passed` or `failed` |
| `\resJudgeKappa`, `\resJudgeAgreement` (%), `\resJudgeCeilingNMI`, `\resNumLabelledSteps` | the judges |
| `\resSyntheticNMI` | macrostates against the planted areas |
| `\resFlowsShown`, `\resFlowCoverage` (%) | the flow figure's caption |
| `\resChordAreas`, `\resChordCoverage` (%) | the chord figure's caption |
| `\resNetAreas`, `\resNetFlows`, `\resNetCoverage` (%) | the network figure's caption (the one the paper shows) |
| `\resSearchSeeds` | seeds per problem |
| `\resSearchBase<B>`, `\resSearchArea<B>`, `\resSearchGain<B>` | pass@1 (%) with the LM prior, with the area prior, and the difference in points, for `<B>` = `MiniF`, `Putnam` (any other benchmark that runs gets its own, named from it) |

| `\resSwitch<S>Proofs`, `\resSwitch<S>Has` (%), `\resSwitch<S>HasLo`, `\resSwitch<S>HasHi` | proofs with two or more labelled steps; share of them with at least one switch and its 95% interval, for `<S>` = `Judge` (judge MSC codes), `Macro` (macrostates) or `Premise` (premise-folder MSC codes) |
| `\resSwitch<S>Rate`, `\resSwitch<S>Dwell`, `\resSwitch<S>OffMode` (%) | switches per move, mean dwell in steps, share of steps off the proof's main area |
| `\resSwitch<S>RateShuffle`, `\resSwitch<S>RateShuffleP` | switches per move under the within-proof shuffle, and the two-sided p |
| `\resSwitch<S>HasMarkov` (%), `\resSwitch<S>HasMarkovP`, `\resSwitch<S>HasPooled` (%), `\resSwitch<S>HasPooledP` | share of proofs with a switch under the Markov and folder-pool nulls, and the p of the observed share |
| `\resSwitch<S>OffModeNoise` (%), `\resSwitch<S>OffModeNoiseP` | share off the main area under the noise floor (judge and premise labels, or any source run with `--noise-rate`) |
| `\resSwitchPremiseCoverage` (%), `\resSwitchPremiseMinSteps` | share of all LeanDojo steps with a premise label (`coverage.json`); the tactic-step cut of the premise run (`inputs.min_switch_steps`, else a `proofs_<k>plus` folder name) |
| `\resGoldProblems`, `\resGoldStrict`, `\resGoldFamily` | gold-set problems scored, those with one known MSC class, and those with a known group of classes |
| `\resGoldAcc<J>` (%), `\resGoldAcc<J>Lo`, `\resGoldAcc<J>Hi`, `\resGoldFamAcc<J>` (%) | strict accuracy with its 95% interval over problems, and family accuracy, for `<J>` = `Haiku` or `Sonnet` (matched by that word in the judge's name) |
| `\resGoldMajority` (%) | accuracy of always answering the largest strict class |

Use a macro followed by `{}` when a word comes next (`\resSearchSeeds{} seeds`), so TeX keeps the space.

# Paper figures (Dec 2026 redesign)

`src/markov_lean/paper_figures.py` draws the paper's main figures and two appendix figures from files, in the
shared style (`markov_lean.style`: atlas palette, Liberation Sans/Helvetica/Arial, ICML print size, bold A–D
letters, a second cue beside every colour). Each figure also writes the numbers it draws as `<name>.json`, and
`--checks DIR` writes grayscale and deuteranopia previews there.

## What goes where

| Figure | Place | Question it answers | Replaces |
|---|---|---|---|
| `fig_area_moves` | Main, Figure 1 | What is an area switch, how often does it happen against chance, and where do steps go? (A) three proofs, titled by what they prove, as strips of steps coloured by area, a black bar at each switch; (B) switches per move against the within-proof shuffle by proof length, overall ratio with 95% CI; (C) transition heatmap of the eight largest areas, stay share on the diagonal; (D) translucent network of the ten strongest links, edge width = moves both ways, nodes ordered to avoid crossings, with a width key | `area_flow`, `area_chord`, `area_network` |
| `fig_coherence` | Main | Does the shortfall survive matching on goal similarity? (A) raw vs matched ratio by goal-target Jaccard bin; (B) raw → matched → calibrated, then labellers that see no proof context; (C) sensitivity of the matched ratio | the paper loop's `confound` figure (its per-folder panel moves to the appendix) |
| `fig_projects` | Main | Does it hold in research projects, under every judge, and for every kind of author? (A) switch ratio against the shuffle per project and judge; (B) within-proof matched ratio; (C) switch ratio by proof length for human-written, AI-written and mixed (RH) proofs, all judges pooled, 95% bootstrap intervals | `three_judges`, `case_studies`, `ai_human` |
| `fig_area_matrix` | Appendix | Every area-to-area count behind Figure 1C–D (log scale, counts in cells) | the full-matrix part of `area_flow` |
| `fig_coherence_folders` | Appendix | The matched ratio per Mathlib folder, Holm-corrected | panel C of the old `confound` figure |
| `fig_project_gaps` | Appendix (or one sentence in the text) | Length-adjusted ratio differences AI − human (every judge), RH − human and RH − AI (Step), 95% intervals, no margin | the old `fig_projects` panel C |

Recommended for the text or the appendix (the paper loop decides): the permutation-null histogram (one p-value in the text), dwell-time panels of
`switches`, judge confusion matrices, the coherence-check and bridge-lemma figures (appendix, already restyled
by the paper loop).

## Commands

From main (reads `data/repro/pilot_judge_labels.parquet`, `pilot_steps.parquet` and the confound summary; a `--pilot` folder with `judge_labels.parquet` and `sample_steps.parquet` works too):

```bash
python -m markov_lean.paper_figures area_moves area_matrix coherence \
  --pilot data/repro --confound results/review3/confound/summary.json --out paper/figures
```

Projects (from main alone; the per-proof tables are copied from `mac-results` into `data/repro/projects_fig`,
and the judges' analysis folders are in `results/ingest/ai-cases/analyses`):

```bash
python -m markov_lean.paper_figures projects --out paper/figures \
  --claude-cases data/repro/projects_fig/cases --claude-ai-human data/repro/projects_fig/ai_human.json \
  --judge-run Nemotron=results/ingest/ai-cases/analyses/nvidia_nemotron-3.5-super-vl-120b-a12b \
  --judge-run Step=results/ingest/ai-cases/analyses/stepfun-ai_step-5-preview
```

(The same figures from a `mac-results` checkout: `--claude-cases $R/cases --claude-ai-human $R/ai_human/ai_human.json
--judge-run Nemotron=$R/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b --judge-run
Step=$R/ai_vs_human_nim/stepfun-ai_step-5-preview` with `R` its `results/`; checked identical Dec 21.)

`--judge-run NAME=DIR` reads `DIR/analysis` and `DIR/analysis_mixed` (RH) for panels A–B and the gaps, and the
per-proof `DIR/work_mixed/<case>/proofs_judge.csv` (else `work/`, else `data/repro/projects_fig/ai_vs_human_nim/<DIR name>/`) for panel C; the Claude runs give panel C
`results/cases/<case>/switches/proofs.csv` (judge rows). GLM has no analysis yet and is left out. `--judge-report NAME=REPORT.md` draws
a preview from a report alone. The Claude case runs have no within-proof matched ratio, so panel B shows the NIM
judges only.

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
| `fig_projects` | Main | Does it hold in research projects, under every judge, and do AI-written proofs differ? (A) switch ratio per project and judge; (B) within-proof matched ratio; (C) length-adjusted AI − human and RH contrasts with 95% intervals | `three_judges`, `case_studies`, `ai_human` |
| `fig_area_matrix` | Appendix | Every area-to-area count behind Figure 1C–D (log scale, counts in cells) | the full-matrix part of `area_flow` |
| `fig_coherence_folders` | Appendix | The matched ratio per Mathlib folder, Holm-corrected | panel C of the old `confound` figure |

Recommended for the text or the appendix (the paper loop decides): the permutation-null histogram (one p-value in the text), dwell-time panels of
`switches`, judge confusion matrices, the coherence-check and bridge-lemma figures (appendix, already restyled
by the paper loop).

## Commands

Cloud or Mac (needs `data/pilot3/judge_labels.parquet`, `sample_steps.parquet` and the confound summary):

```bash
python -m markov_lean.paper_figures area_moves area_matrix coherence \
  --pilot data/pilot3 --confound results/review3/confound/summary.json --out paper/figures
```

Mac only (the per-project runs live there; `fig_projects.pdf` stays untracked like the other Mac figures):

```bash
python -m markov_lean.paper_figures projects --out paper/figures \
  --claude-cases results/cases --claude-ai-human results/ai_human/ai_human.json \
  --judge-run Nemotron=results/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b \
  --judge-run Step=results/ai_vs_human_nim/<step slug>
```

`--judge-run NAME=DIR` reads `DIR/analysis` and `DIR/analysis_mixed` (RH). `--judge-report NAME=REPORT.md` draws
a preview from a report alone. The Claude case runs have no within-proof matched ratio, so panel B shows the NIM
judges only.

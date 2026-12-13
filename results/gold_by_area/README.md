# Judge accuracy against gold, by area

`REPORT.md` holds every number; `paper/appendix_drafts/gold_by_area.tex` is the draft appendix and
`paper/figures/gold_by_area.pdf` its figure. Rerun from the committed tables (no API call):

    python -m markov_lean.gold_by_area run

The two tables were built with `python -m markov_lean.gold_by_area build` from:

- statement labels: `results/judge_families/analysis/predictions_{all_strict,shared}.csv` (main) and the
  `gold_strict`, `gold_strict_rest` folders of branch `claude/judge-families-results` (dc7b8cf);
- step labels: `results/calibration/expert/items.csv` and `results/calibration/goal_only/items.csv` (main), the
  `expert` folder of `claude/judge-families-results` (dc7b8cf), and `results/one_goal` of branches
  `one-goal-labels` (165b6b5) and `one-goal-bare-labels` (4eab663, names-hidden run still in progress: 32 expert steps).

Rebuild with the names-hidden labels once that run finishes:

    python -m markov_lean.gold_by_area build --nim-dirs <jf>/gold_strict <jf>/gold_strict_rest \
        --expert-nim-dirs <jf>/expert --one-goal-dirs <one-goal>/results/one_goal <bare>/results/one_goal
    python -m markov_lean.gold_by_area run

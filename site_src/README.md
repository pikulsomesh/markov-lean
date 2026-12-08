# Paper website

Static site for GitHub Pages, built into `docs/` (Pages serves `main` / `docs`; `docs/.nojekyll` makes it serve the HTML as is).

```
python site_src/build_data.py --labels <folder with the case-labels export>   # writes docs/data/*.json
python site_src/build_pages.py                                                 # writes docs/*.html, docs/cases/, docs/assets/
```

- `build_data.py` reads Mathlib judge labels (`data/pilot3/`), case judge labels (`results/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/<case>~exact_denested/`, and `results/pfr/api/` for PFR), goal text (`data/cases/nim/*_steps.parquet`), `site_src/quoted.yaml` (numbers that exist only in Mac result files, each with its source) and the paper's results macros. `--files` points at the folder holding `data/` and `results/` when they are not in the repo.
- Pages are fragments in `site_src/pages/`; case pages come from `site_src/cases.yaml` and `case_template.html`. Shared charts are in `assets/site.js` (d3 v7, vendored, ISC license), styles in `assets/style.css` (atlas palette).
- Identifying links (author, repo, PDF) live only in `site_src/site.yaml`; set `anonymous: true` for a double-blind build.
- Case-study walkthroughs: `case.js` shows `docs/data/walkthroughs/<case>.json` when present.

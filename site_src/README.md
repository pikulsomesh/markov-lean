# Paper website

Static site for GitHub Pages, built into `docs/` (Pages serves `main` / `docs`; `docs/.nojekyll` makes it serve the HTML as is).

```
python site_src/build_data.py --labels <folder with the case-labels export>   # writes docs/data/*.json
python site_src/build_pages.py                                                 # writes docs/*.html, docs/cases/, docs/assets/
```

- `build_data.py` reads Mathlib judge labels (`data/pilot3/`), case judge labels (`results/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/<case>~exact_denested/`, and `results/pfr/api/` for PFR), goal text (`data/cases/nim/*_steps.parquet`), `site_src/quoted.yaml` (numbers that exist only in Mac result files, each with its source) and the paper's results macros. `--files` points at the folder holding `data/` and `results/` when they are not in the repo.
- Pages are fragments in `site_src/pages/`; case pages come from `site_src/cases.yaml` and `case_template.html`. Shared charts are in `assets/site.js` (d3 v7, vendored, ISC license), styles in `assets/style.css` (atlas palette).
- Identifying links (author, repo, PDF) live only in `site_src/site.yaml`.
- Anonymous copy for a review mirror: `python site_src/build_pages.py --anonymous --out /tmp/site-anon` writes the whole site (pages, assets, data) with no author, no BibTeX, no repository or pikulsomesh links, `noindex` on every page, "Anonymous authors · Under double-blind review" in the footer and the AI-use line in the plural ("the authors", from `anon_ai_use`). Set `anon_repo` in site.yaml to show an "Anonymized code" button. Page text that differs between the two builds sits in `<!--named-->…<!--/named-->` and `<!--anon-->…<!--/anon-->` blocks. Check before uploading: `grep -rliE "pikulsomesh|somesh|mohapatra|markov-lean" /tmp/site-anon` should print nothing.
- Case-study walkthroughs: `case.js` shows `docs/data/walkthroughs/<case>.json` when present.

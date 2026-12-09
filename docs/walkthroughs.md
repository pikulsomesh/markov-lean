# Case-study walkthroughs

`python -m markov_lean.walkthroughs` picks five proofs from each case study by a fixed rule, lines up every
judge's area label for each step, and writes them out for the website and the paper.

```
python -m markov_lean.walkthroughs export \
  --bundle /path/to/case_labels \
  --site docs/data/walkthroughs \
  --tex paper-out/ \
  --notes configs/walkthroughs/annotations.yaml
```

`--bundle` is the unpacked `case-labels` branch (the judges' `labels.parquet` files and the steps tables).
Steps that are not in the bundle come from `results/cases/<case>/csv/steps_full-*.csv`. Only label files in
folders named `ai`, `human`, `mixed` or `api` are read; the `work*/` folders hold derived tables. A run takes
about 30 seconds and makes no API calls.

## Judges

Step, Nemotron, GLM, Claude Haiku and Claude Sonnet, plus "Claude", the steps where Haiku and Sonnet agree.
The walkthroughs use Step where it labelled the case (every case but PFR) and the Claude consensus for PFR.
A judge that labelled fewer than 50 proofs of a case (GLM's partial human-side run) gets
`{"proofs": n, "too_few": true}` in `stats` and is not described.

## Selection rule

Fixed in `walkthroughs.Rule` and repeated in each file's `selection_rule`. A proof's length is its number of
labelled steps and its switch rate is switches per move between consecutive labelled steps. The pool is the
proofs of 4 to 60 labelled steps (at most 100 steps in all) that every judge covering the case labelled (a
judge covers a case when it labelled at least half of the main judge's proofs), falling back to two judges,
then one, when fewer than 30 qualify. From the pool, in order:

| role | rule |
|---|---|
| `typical` | 6 to 20 labelled steps, switch rate nearest the case median (0 in six of the seven cases) |
| `typical_switching` | the same among proofs with a switch, against the median of switching proofs |
| `long_coherent` | at least max(12, 90th percentile) labelled steps; fewest switches, then longest |
| `frequent_switcher` | 10 to 40 labelled steps, highest switch rate |
| `back_and_forth` | 8 to 40 labelled steps, most immediate returns (A to B, then straight back to A) |

Each proof is used once; remaining ties go to the smallest SHA-1 of the proof id.

## JSON schema (`case-walkthrough/v1`)

`index.json`:

```
{schema, cases: [{case, title, long_title, authorship, primary_judge, judges, ratio, ratio_ci,
                  proofs, file, walkthroughs: [{role, proof_id, theorem}]}]}
```

`<case>.json`:

| field | meaning |
|---|---|
| `case`, `title`, `long_title` | key (`rh`, `navier_stokes`, `euler`, `sphere_packing`, `pnt`, `carleson`, `pfr`) and names |
| `authorship` | `ai`, `human` or `mixed` |
| `repo`, `rev` | the formalization's repository and pinned commit |
| `judges` | judges with step labels in this file; `stat_judges` adds `Claude` |
| `primary_judge` | the judge the selection and the switch marks use |
| `pool`, `pool_size` | which proofs the selection drew from |
| `case_summary` | a short description of the project and its switches (plain text, `code` in backticks) |
| `selection_rule` | the rule above in prose |
| `stats[judge]` | `proofs`, `labelled_steps`, `switch_rate`, `shuffle`, `ratio`, `ratio_ci` (95% bootstrap over proofs, 2000 resamples, seed 0), `median_proof_switch_rate`, `median_length`, `share_with_switch`, `return_share`, `return_share_shuffled`, `top_pairs` (`[{areas: [a, b], count, share}]`, unordered pairs at switches) |
| `areas`, `area_titles` | short and full MSC 2020 names for every code in the file |
| `walkthroughs` | five proofs, below |

A walkthrough:

| field | meaning |
|---|---|
| `role`, `role_label` | one of the five roles |
| `proof_id`, `theorem`, `file_path`, `url` | the proof and a link to its file at the pinned commit |
| `statement`, `goal` | the first step's goal state (cut at 4000 characters) and its target |
| `n_steps`, `n_labelled`, `n_switches`, `n_returns` | counts for the primary judge |
| `switch_rate`, `shuffle_rate`, `case_median_switch_rate` | this proof's rates and the case median |
| `areas_visited` | the primary judge's areas, sorted |
| `mean_agreement` | mean share of judges that gave the plurality label |
| `summary` | two or three sentences on what the proof does and where it switches |
| `steps` | one row per extracted step |

A step: `step`, `tactic` (cut at 2000 characters, `tactic_truncated`), `goal` (target, 800), `state` (full
goal state, 4000, `state_truncated`), `nested_parent` (the parent of a nested tactic block; the judges skipped
these, so `labels` is empty), `labels` (`{judge: code}`), `primary_area`, `area` (plurality, ties to the primary
judge), `agreement`, `n_judges`, `switch` (the primary judge's area differs from its previous labelled step),
`switch_from`, `agreed_switch` (the plurality area also changes, with more than half the judges behind it) and `note` (the annotation at a switch, or
null).

Codes are two-digit MSC 2020 strings (`"11"`, `"00"`). Missing values are `null`, never NaN.

## Annotations

`configs/walkthroughs/annotations.yaml` holds the plain-language notes, keyed by case, then proof id, with
`summary` and `steps: {step: text}` for the switch steps, and `_case` for the project description. They were
drafted from each step's tactic and goal states and are for the author to check and edit. A note whose proof is
no longer selected is ignored; a selected proof without one is listed when the export runs.

## Paper output

With `--tex DIR` the export also writes `appendix_case_studies.tex` (one section, a subsection per case; each
subsection walks through the typical switching proof and lists all five chosen proofs in a table, and
`--full-tex` walks through all five instead),
`main_case_studies.tex` (a main-text paragraph that points to it), `case_stats.csv` (every judge's ratio and
interval per case) and `walkthrough_steps.csv` (every shown step with every judge's label, ready for a strip
figure). The LaTeX needs `booktabs`, `longtable` and the paper's `\msc` macro, cites the paper's `eq:shuffle-main`, and builds with pdflatex. Step tables are longtables, so a long proof breaks across pages with its header repeated.

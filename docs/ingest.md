# Ingest: incoming results to paper numbers

`scripts/ingest.sh` turns a result that lands on a branch into the paper's numbers the same day. For each
result it fetches the branch, runs the analysis that already exists for it (unchanged), and writes:

- `paper/numbers/<result>.tex`: one `\newcommand` per number, `\tbd` where the input has none yet;
  `paper/numbers/all.tex` inputs whichever of these files exist;
- `results/ingest/<result>/numbers.json`: the raw values behind each macro;
- `results/ingest/<result>/DIFF.md`: which macros moved, which were filled, and every place in
  `paper/sections` that still types the old value as a literal (`file:line`), so the text can be swapped to the
  macro or reworded;
- `results/ingest/SUMMARY.md`: one line per result.

It is free: no API call, no key, nothing sent anywhere. Simulated inputs (a `SIMULATED` marker beside them) never
reach `paper/numbers`; their `.tex` goes to `results/ingest/<result>/` instead.

## The results and where they land

| result | arrives on | analysis run | macros | lands in the paper |
|---|---|---|---|---|
| one-goal judge (Step, one goal per request, ~5,800 requests) | branch `one-goal-labels` (Mac: `scripts/one_goal_judge.sh push`) | `calibration one-goal`, then `calibration expert --one-goal` | `\resOG...` and the `\resExp...OneGoal` agreement macros | expert appendix (one-goal paragraph), coherence paragraph in experiments (batched over one-goal ratio: coherence that reading neighbouring steps adds), confound section |
| goal-only expert pass (96 steps) | branch `expert-labels-goal` (Mac: `scripts/expert_labels.sh goal-push`) | `goal_pass` | `\resGoal...` | expert appendix (second pass), data section's expert check, the introduction's upper-bound sentence |
| Math Inc AI-written projects, three NVIDIA judges | `claude/math-inc-results` (GitHub runners, draft PR 109), `analysis_extra*` folders | none (the runners already ran `ai_cases`) | `\resAC<Judge>Extra...`, `\resAC<Judge>ExtraAll...` | projects section (AI vs human paragraph), third-judge appendix, `fig:project-gaps`, case studies appendix table, discussion (one system, one field) |
| existing AI vs human analyses (Nemotron, Step; GLM when its retry finishes) | `mac-results`, `case-labels` | none | `\resAC<Judge>...`, `\resAC<Judge>Mixed...` | same as above |
| first expert pass (already merged) | `results/calibration/expert` on main | none | `\resExp...` | data section's expert check (experiments), expert appendix, discussion |

Macro names are letters only. Each CI is three macros: `\X`, `\XLo`, `\XHi`. Shares are percentages without the
`\%` sign. A calibrated ratio that the analysis flags as not estimable (a near-zero denominator) is `n.e.` in all three macros; `numbers.json` keeps the raw value. Signed differences carry their sign (`\ensuremath{+0.031}`). Judge names: `Nem`, `Step`, `GLM`,
`MiniMax`, `Mistral`, `Claude`; case names are the case slug in CamelCase without digits (`NavierStokes`,
`SpherePacking`). `results/ingest/<result>/DIFF.md` lists every macro with a one-line note on what it is.

Judge-free step labels from goal constants (a sibling thread) are not wired in yet: their output format is not
settled. When it is, add an extractor to `src/markov_lean/ingest.py` (one function returning `Macros`) and a
`do_<name>` in `scripts/ingest.sh`.

## Commands

```bash
scripts/ingest.sh one-goal            # from branch one-goal-labels (or: scripts/ingest.sh one-goal DIR)
scripts/ingest.sh goal-pass           # from branch expert-labels-goal (or: scripts/ingest.sh goal-pass labels.csv)
scripts/ingest.sh ai-cases            # case-labels, mac-results, claude/math-inc-results (later refs win)
scripts/ingest.sh expert              # first expert pass as committed
scripts/ingest.sh all                 # every result whose branch or tag exists, then SUMMARY.md
scripts/ingest.sh test                # the whole chain on simulated inputs in a scratch worktree (about 40 s)
NO_TEX=1 scripts/ingest.sh all        # reports only; paper/numbers untouched
```

Settings: `PY` (Python, default `.venv/bin/python`), `BOOT` (bootstrap draws), `NO_TEX=1`, `PAPER`, `KEEP_TMP=1`.
When neither `data/pilot3` nor `results/pilot3/judge` is present, the pilot steps and Claude labels are read
from `mac-results` (never committed).

The result branches were deleted on 2026-12-22. The script reads a branch while it exists on GitHub and otherwise its
tag `archive/<branch, slashes as dashes>` (`scripts/archived_ref.sh`). `expert-labels-goal` has no tag: its labels are
`results/calibration/goal_only/labels.csv` on main, which `goal-pass` then reads.

The workflow `docs/archive/workflows/ingest.yml` runs the same command on GitHub when the Mac pushes
`one-goal-labels` or `expert-labels-goal` (only once this file is on main, since those branches start from
main), and by hand (`result`: one-goal, goal-pass, ai-cases or all). It pushes branch `ingest/<result>` and opens
a pull request with the diff report in the run summary. Math Inc results are committed by another workflow's
token, which starts no workflow, so ingest them by hand or from a cloud session.

## Runbook for December 9

On the Mac, one at a time:

1. When the one-goal judge has finished (`scripts/one_goal_judge.sh status`): `scripts/one_goal_judge.sh push`.
2. `git pull`, then `scripts/expert_labels.sh goal`, label the 96 steps, Ctrl-C, then
   `scripts/expert_labels.sh goal-push`.
3. Only after both: the GLM human retry, `NIM_MODEL=z-ai/glm-5.3-flash NOW=1 WORKERS=32 bash scripts/nim_cases.sh run`,
   and push its results to `mac-results` with `scripts/push_branch.sh`.

In the cloud or on GitHub, as each lands:

1. one-goal pushed: `scripts/ingest.sh one-goal` (or the workflow). Moves `\resOG...` and the one-goal rows of
   `\resExp...`.
2. goal-only pass pushed: `scripts/ingest.sh goal-pass`. Fills `\resGoal...`.
3. Math Inc analysis committed to PR 109: `scripts/ingest.sh ai-cases`. Fills `\resAC<Judge>Extra...`.
4. GLM pushed to `mac-results`: `scripts/ingest.sh ai-cases` again. Adds `\resACGLM...`.
5. `scripts/ingest.sh summary`, then the paper text: swap each literal listed under "typed as literals" in
   `DIFF.md` for its macro, and reword any sentence whose number moved enough to change what it says.

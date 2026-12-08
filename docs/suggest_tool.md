# The next-area tool: running it today, and what a user study would look like

## What it is

`markov_lean.suggest_tool` reads the goal states of a Lean proof in progress and returns: the area (two-digit
MSC 2020 code) of each goal, the proof's home area and whether the current step looks like a detour, the chance
that the next step changes area, and the three most likely next areas with lemmas that Mathlib proofs cited right
after the same move and Mathlib theorems that made it for good. It is a small model (a TF-IDF area tagger and the
home-and-excursion model, pooled), fitted on the Claude-consensus Mathlib labels. No server, no API call.

Held-out numbers are in `results/robustness/suggest_eval/REPORT.md` (`python -m markov_lean.suggest_eval`).
In short: with judged areas the next-area ranking is far ahead of a Markov chain (top-3 87% vs 60%), but with areas
tagged from goal text alone, as a user would run it, top-3 is 50%; detours are hard to call (AUROC 0.62); and goals
alone do not tell a stuck search branch from a live one (AUROC about 0.6, worse with area features), so the tool
shows no stall score.

## Running it today

1. In the browser: the site's "Try it" page (`site_src/pages/suggest.html`, model in
   `site_src/assets/suggest_model.json`). Copy goal states from the Lean infoview, one after another, separated by
   lines of `---`, and press Suggest. Nothing leaves the page.
2. From a shell, on a file of goal states:

   ```
   python -m markov_lean.suggest_tool suggest --goals goals.txt
   ```

3. Refit the model (about 15 minutes on a laptop, needs the Mathlib labels and, for lemmas, the premise table and
   LeanDojo corpus):

   ```
   python -m markov_lean.suggest_tool fit --labels data/pilot3/judge_labels.parquet \
       --steps data/pilot3/sample_steps.parquet --premise results/premise-switches/all_proofs/labels.parquet \
       --corpus data/leandojo/leandojo_{train,val,test}.parquet \
       --eval-summary results/robustness/suggest_eval/summary.json
   ```

A natural next step, not built here, is an editor hook: a Lean `#suggest_area` command or a VS Code code action
that sends the current goal history to the same JSON model, so no copying is needed.

## A follow-up user study (sketch)

- **Who:** 12 to 20 people who write Lean for research (Mathlib contributors, project authors), each on a lemma
  of their own choosing that they have not yet proved.
- **Design:** within-subject, two sessions of 45 minutes on two comparable lemmas, order and condition
  counterbalanced: (a) the tool's panel next to the infoview; (b) the same panel showing a plain text search over
  Mathlib on the current goal (a fair control for "a list of lemmas appears").
- **Measures:** whether the lemma is closed and time to close it; the number of tactic attempts Lean rejects
  between successful steps (a stall measure that the search-tree analysis found predictive); how often a suggested
  area or lemma is opened and how often it ends up in the proof; a short questionnaire after each session (did it
  change what you tried, was it distracting). Log goal histories so the offline metrics can be recomputed on
  research-scale proofs, including failed attempts, which our data lack.
- **Analysis:** paired differences between conditions with bootstrap intervals over participants and lemmas;
  report effect sizes, not pass/fail. With 12 to 20 people this is a usability study, not a test of a
  productivity effect.

# Thursday drop-in: three judges, AI vs human, venue call

Three analyses that read whatever is on disk and write paper tables, figures and the Dec 8 venue call.
All three are free: no API call, nothing submitted. Tested on synthetic data and the case folders
(`tests/test_three_judges.py`, `tests/test_ai_human.py`, `tests/test_venue.py`).

| step | module | reads | writes |
|---|---|---|---|
| three-judge agreement | `python -m markov_lean.three_judges` | `results/pilot3/judge/labels.parquet` (Haiku, Sonnet), `results/pilot3/judge/nim/<model>/labels.parquet`, gold labels in `results/gold/api` and `results/gold/nim` | `results/three_judges/`, `paper/figures/table_three_judges.tex`, `three_judges.pdf` |
| AI-written vs human-written | `python -m markov_lean.ai_human` | `results/cases/<case>/switches/proofs.csv` (judge labels), `free_labels.parquet` (exact premise labels), `results/cases/source/<case>/proofs_premise.csv` (source proxy), `results/pfr` | `results/ai_human/`, `paper/figures/table_ai_human.tex`, `ai_human.pdf` |
| venue call | `python -m markov_lean.venue` | the two above, `results/cases/*/switches/switches.json`, `results/mac_overnight_b64/minif2f/classifier_l0.3` | `results/venue/venue.md`, `venue.json` |

`bash scripts/thursday.sh` runs all three and then `make -C paper`. Each step skips itself when its inputs
are missing, so run it again whenever more results land. Until the real tables exist the paper shows the
synthetic previews in `paper/figures/preview/` with a red "synthetic preview" note.

## Commands on the Mac (Thursday)

```bash
cd ~/markov-lean
scripts/mac_queue.sh --status            # note the stage; the pull rule needs the queue stopped
scripts/mac_queue.sh --stop              # wait until --status says "not running"
git pull
scripts/mac_queue.sh                     # resumes the queue where it stopped
```

**1. Gold-set check of the NIM judges** (free NIM API, public data; one model per folder, run one at a time):

```bash
export NVIDIA_API_KEY=nvapi-...          # already in your shell profile
markov-lean nim-judge models --grep nemotron
markov-lean nim-judge label --steps results/gold/steps_strict25.parquet --all --stratify-by none \
  --model <id> --out results/gold/nim/<id>
```

Repeat for a second candidate (Mistral Large 4). `three_judges` picks the NIM model with the best gold
accuracy (or `NIM_MODEL=<id>`).

**1b. Optional, free: judge-context control with the chosen NIM judge** (reviewers' "the judge copies its
neighbours" worry; `docs/context_control.md`). The Qwen and Claude controls' 300 proofs, steps in order and
shuffled: 600 requests, about 15 to 25 minutes, $0. Not a venue criterion; skip it if time is short.

```bash
export NIM_MODEL=<id>                                # the model the gold-set check picked
scripts/nim_context_control.sh                       # estimate: requests, hours at 40/min; no key, no network
scripts/nim_context_control.sh submit                # label both conditions (resumable; prints what it sends)
scripts/nim_context_control.sh compare               # results/context_control/nim/<id, / as _>/REPORT.md
```

`submit` runs under the memory guard behind the running queue stage, as `thursday.sh` does; `NOW=1` runs it
at once instead (it only waits on the network, well under 1 GB). Send Claude
`results/context_control/nim/<id, / as _>/REPORT.md` with the other reports.

**1c. Optional, free: the NIM judge on the AI-vs-human exact cases** (`results/review3/ai_vs_human/REPORT.md`,
part d). The same pinned model labels a de-nested stratified sample of about 20,000 steps of the AI-written
Navier–Stokes + Euler extractions and a sample of the same size from the human exact cases on disk
(`results/cases/{carleson,pnt,sphere_packing,pfr}`, `case_study convert` folders; missing ones are skipped with
a message), then `ai_cases run --denest --rho` puts judge labels on both sides (same extractor, same judge) and
writes `REPORT.md`. Steps flagged `nested_parent` (the extractor's parent of a nested tactic block, which repeats
its child) are left out of the requests. AI side: 2,994 requests, about 86 minutes at 35/min (75 at 40/min);
human side about 1,500 to 2,000 more (the estimate prints the exact number); $0. Not a venue criterion by itself.

```bash
export NIM_MODEL=<id>                    # the model the gold-set check picked
scripts/nim_cases.sh                     # estimate: builds the two steps tables, requests and minutes; no key, no network
scripts/nim_cases.sh submit              # label the AI sample, then the human one (resumable; prints what it sends)
scripts/nim_cases.sh report              # ai_cases run --judge ... --denest --rho -> results/ai_vs_human_nim/<id, / as _>/analysis/REPORT.md
scripts/nim_cases.sh --status            # how much of each sample is answered
```

`submit` and `report` run under the memory guard behind the running queue stage, as `thursday.sh` does;
`NOW=1` runs them at once instead (`submit` only waits on the network; `report` takes about 20 minutes on 4
cores with `--rho`). `SAMPLE_STEPS` changes the per-side size, `HUMAN_CASES` / `AI_CASES` the cases. Send
Claude `results/ai_vs_human_nim/<id, / as _>/analysis/REPORT.md` with the other reports. The labels live
outside `results/cases` and `results/pilot3/judge/nim`, so neither `ai_human` nor `three_judges` picks them up.

**2. Label the pilot sample with the chosen NIM judge** (the third judge for the agreement table):

```bash
markov-lean nim-judge label --run results/pilot3 --model <id> --sample-steps 2000
```

**3. Run the analyses** (free, under the memory guard behind the running queue stage; `NOW=1` runs at once):

```bash
bash scripts/thursday.sh --status        # which inputs are on disk
bash scripts/thursday.sh                 # three_judges, ai_human, venue, make -C paper
```

Send Claude `results/venue/venue.md`, `results/ai_human/ai_human.md` and `results/three_judges/three_judges.md`.
Run it again after the case judges and `after_case_judges.sh` (judge labels for RH, Navier–Stokes and Euler
switch the AI-vs-human comparison to judge labels) and after the classifier search stage finishes.

## What the outputs mean

**Three judges.** Pairwise Cohen's kappa and Fleiss' kappa at step and proof level with proof-level
bootstrap CIs; gold-set accuracy per judge on the strict problems with problem-level CIs; the NIM judge's
kappa against the steps where both Claude judges agree. The third-judge check (`configs/venue.yaml`,
`third_judge`) says whether the NIM judge is close enough to be reported as a third judge.

**AI vs human.** One row per project and label source: switch rate, its within-proof shuffle expectation
(exact), their ratio (below 1 = ordered) with a proof-level bootstrap CI. Groups (from
`configs/ai_human.yaml`): AI-written Navier–Stokes, Euler and Math Inc's sphere packing; human-written PFR,
sphere packing, PNT+, Carleson, FLT regular, sphere eversion and LeanAPAP; the Riemann hypothesis project
(mixed authorship) is reported on its own. The AI − human comparison bootstraps projects within groups and
then proofs within projects, reweights both groups to one proof-length mix, and tests with an exact
project-label permutation (smallest attainable p with 3 vs 7 projects: 1/120). The verdict reads judge
labels when every group has them, else exact premise labels, else the source proxy (marked provisional).

## Venue thresholds (written Dec 1 before any of these results; approved by the author as written, Dec 1)

Two of the three must pass for ICML main track; otherwise the ICLR workshop analysis paper. They are fixed in
`configs/venue.yaml` (`status: approved`) and must not change once results arrive.

| criterion | passes when | file |
|---|---|---|
| case judges | at least 2 of sphere packing, PNT+, Carleson have judge-label ratio ≤ 0.90 with the switch rate below its shuffle at one-sided p < 0.05 | `results/cases/<case>/switches/switches.json` |
| AI vs human | the length-adjusted AI − human ratio difference has a 95% CI excluding 0, or its 90% CI lies inside ±0.05 (equivalence: a positive result either way); judge labels are the final source | `results/ai_human/ai_human.json` |
| classifier search | the classifier-prior search solves more of the 244 miniF2F problems than the plain LM at the same budget: positive paired difference and Holm-adjusted McNemar p < 0.05 | `results/mac_overnight_b64/minif2f/` |
| third judge (reported, not counted) | NIM gold accuracy within 5 points of the best Claude judge and kappa ≥ 0.60 against the Claude consensus | `results/three_judges/three_judges.json` |

### Most judges (the author, Dec 4)

The case-judge and AI-vs-human criteria now run once per qualifying judge (`judges` in `configs/venue.yaml`;
the thresholds above are unchanged). The Claude judges (Haiku and Sonnet, their consensus) count as one
judge; each NIM judge that clears the third-judge bar with both measures counts as one more. A criterion
passes when more than half of the judges taking part pass it, and a tie fails. A NIM judge with no labels
for a criterion sits it out. The bar's gold half compares the NIM judge with the Claude judges on the same
gold problems (`third_judge.gold_comparison: matched`), because the NIM runs label the balanced 176 problems
and the Claude judges all 892. The rule was chosen after Nemotron's case and AI-vs-human results were on
disk and after the classifier search failed; the venue report says so.

| judge | case judges read | AI vs human read |
|---|---|---|
| Claude | `results/cases/<case>/switches/switches.json` | `results/ai_human/ai_human.json` (premise labels count as provisional until judge labels exist) |
| each NIM model | `results/ai_vs_human_nim/<id, / as _>/work/<case>/report.json` | `results/ai_vs_human_nim/<id, / as _>/analysis/ai_cases.json` (`exact:judge`) |

`three_judges.json` lists the check for every NIM model (`judge_checks`); `venue.md` lists who counted.

### More NIM judges (`scripts/nim_new_judges.sh`)

One command, under the memory guard, resumable: for each model in `MODELS` (GLM 5.3 Flash, MiniMax M3.1
Flash, Step 5 preview, then Mistral Large 4) it checks the model is served, labels the gold set and runs
the gold gate (`python -m markov_lean.three_judges --gate <id>`); only models that pass go on to the pilot
sample (up to `PASSES` passes, default 3, each retrying server errors), `nim_cases.sh submit` + `report`,
and `thursday.sh --analyse`, then the context control. All free. `--status` shows what is done per model,
`--dry-run` the commands.

- An unfinished pilot (a few proofs still at server_error) does not hold up the case labels; a rerun fills it
  in. The pilot folder is `<run>/judge/nim/<slug>` (slashes become `_`), the same name `label` writes to.
- Case labels already in `results/ai_vs_human_nim/<slug>/{ai,human}` (say from a hand-run
  `nim_cases.sh run`) are not redone: the stage only rebuilds the report.
- The context control runs last and only for models whose case labels are in.

### Claude judges on the AI cases (paid; needs the author's yes)

Claude's AI-vs-human vote reads judge labels only when the AI group has them; until then it falls back to
premise labels (provisional). This labels the same AI proofs the NIM judges labelled (the `nim_cases.sh`
sample: 20,000 steps stratified by case, seed 0, nested parents skipped: 2,118 Navier–Stokes and 876 Euler
proofs), with the same two Claude judges and config as the human case judges. Estimate (Dec 5, `judge
estimate`, heuristic token counts): Navier–Stokes $14.21, Euler $6.05, about $20 in all. Math Inc's sphere
packing (`sphere_packing_gauss`) is not extracted, so it stays on proxy labels.

```
.venv/bin/python -m markov_lean.ai_cases judge-sample --steps data/cases/nim/ai_steps.parquet
for n in navier_stokes euler; do .venv/bin/python -m markov_lean.judge estimate --steps results/cases/$n/judge_sample/steps.parquet; done
n=navier_stokes; cap=16
.venv/bin/python -m markov_lean.judge submit --steps results/cases/$n/judge_sample/steps.parquet --out results/cases/$n/api --max-dollars $cap
n=euler; cap=7
.venv/bin/python -m markov_lean.judge submit --steps results/cases/$n/judge_sample/steps.parquet --out results/cases/$n/api --max-dollars $cap
CASES="sphere_packing pnt carleson navier_stokes euler" bash scripts/after_case_judges.sh
bash scripts/thursday.sh
```

`after_case_judges.sh` uses `<case>/judge_sample/steps.parquet` for a case with no `<case>/steps.parquet`.

## Figures

Both figures use the shared style in `src/markov_lean/style.py` (shared with the goal-similarity figures): drawn at ICML print
width (6.75 in), 9 pt ticks and 11 pt labels, TrueType fonts embedded, red for the result and blue for the
contrast with a second cue for every color (AI-written ▲, human-written ●, mixed ■ dashed; step-level
filled, proof-level hollow), bold panel letters A, B, C.

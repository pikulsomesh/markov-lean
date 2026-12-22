# Saved inputs for the rebuild

Everything `python scripts/rebuild.py` (or `make rebuild`) reads, about 23 MB. With these files the analysis numbers and figures listed in `docs/provenance.md` come back without a single API call and without downloading LeanDojo. `SHA256SUMS` lists a checksum for every file; CI runs `sha256sum -c SHA256SUMS` before it rebuilds.

| file | rows | what it is | made by | read by stage |
|---|---|---|---|---|
| `pilot_steps.parquet` | 128,559 steps | the pilot sample: 8,423 LeanDojo Benchmark 4 proofs with 8+ steps, goal state before and after each tactic, file path, theorem name. Same table as `results/pilot3/judge/sample_steps.parquet` with the empty `true_area` column dropped | `markov-lean pilot` (configs/pilot.yaml) on LeanDojo train | confound, coherence_checks, bridge_lemmas, context_free, calibration |
| `pilot_judge_labels.parquet` | 267,785 labels | MSC 2020 top-level codes from the two Claude judges (Haiku 5.5 and Sonnet 5.5) for a sample of about 48 steps per proof, with confidence. Same as `results/pilot3/judge/labels.parquet` | `markov-lean judge` through the Anthropic Message Batches API; this is the paid label set (about $78, see `docs/data_card.md`) | as above |
| `premise_labels.parquet` | 259,580 steps | free area labels: the MSC areas of the Mathlib premises each tactic cites, in four variants (all, strict, glue, folder) | `markov-lean premise-labels` on LeanDojo train/val/test with premises | confound, bridge_lemmas, context_free; step_embed |
| `step_proof_view/` | 698 proofs | the StepFun judge's partial one-step-per-request run (whole proof in view, one step's area per request; stopped at 23,666 of about 32,450 requests): `labels.parquet`, `echo.parquet`, `summary.json`. Copied from branch proof-view-labels | the proof-view-run workflow (`src/markov_lean/proof_view.py`) with the StepFun judge | proof_view_step (Appendix F.6) |
| `pilot_msm/` | 8,423 proofs | the label-free Markov state model of the pilot (no judge labels): `msm_report.json`, `implied_timescales.csv`, `ck_test.csv`, `coarse_T.npy`, `micro_to_macro.npy`, `memberships.npy`, `connected.npy`, `microstate_cv.csv`, `assignments.parquet` (per-step microstate ids). The featurizer (35.8 MB) is left out. Copied from branch mac-results | `markov-lean msm` on the pilot | msm appendix figures and macros |
| `pilot_report.json` | | the pilot's run report (sample sizes, judge agreement such as Cohen's kappa 0.71). Copied from branch mac-results | `markov-lean pilot` | paper macros |
| `switches_a.json` | | the judge and macrostate switch tables of the pilot (headline switch rates, noise floor) | `markov-lean switches --run results/pilot3` | coherence_checks (reference values) |
| `significance.json` | | the pilot significance tests (NMI against the judges, permutation nulls) | `markov-lean significance --run results/pilot3` | coherence_checks |
| `ai_human_proofs.csv.gz` | 17,617 proofs | the per-proof table of the committed AI-versus-human run (`results/ai_human_source/proofs.csv.gz`): project, label source, length, switch rate and shuffled switch rate per proof | `python -m markov_lean.ai_human` (Dec 1 run) | ai_vs_human (`--proxy-proofs`) |
| `ai_human_source/` | 11 projects | the same per-proof source-proxy rows split into `<project>/proofs_premise.csv`, the input layout `ai_human` reads. They are cut from `ai_human_proofs.csv.gz` because `cases_source/` was re-extracted after Dec 1 (a few proofs more in some human projects) and no longer holds Navier-Stokes, Euler or RH; with this folder the rebuild matches the committed numbers exactly | split from `ai_human_proofs.csv.gz` | ai_human |
| `cases_source/` | | source-level case studies: per project `proofs_premise.csv`, `proofs_premise_own.csv` (premise label sequences per proof) and `report.json`, plus `summary.json` for all projects (Mathlib, PFR, PNT+, Carleson, sphere packing, sphere eversion, FLT-regular, APAP, sphere packing (Gauss)) | `python -m markov_lean.source_cases run` on the pinned project sources (`configs/cases/*.yaml`) | ai_vs_human |
| `claude_one_goal/` | 2,114 proofs | the Claude one-goal run (Dec 15): Haiku 5.5 labelling one goal per request with the theorem shown (`#one_goal`) and with its name and statement hidden (`#one_goal_bare`), each twice (`_r2`), and whole proofs without the bookkeeping instruction (`#no_bookkeeping`); Sonnet 5.5 one-goal labels on the 445 proofs of the StepFun one-goal sample. `labels.parquet` and `summary.json` copied unchanged from `origin/claude-one-goal-results:results/claude_one_goal/` (Haiku $19.51, Sonnet $33.77) | `markov_lean.claude_one_goal` through `docs/archive/workflows/claude-one-goal.yml` | annotation_matrix |
| `claude_contexts/` | 2,000 proofs | the Haiku context run (Dec 15): Haiku 5.5 labelling each goal with the previous and next goal shown, names hidden (`#neighbours_bare`, context D), and each goal with the names of the lemmas its tactic cites, names hidden (`#premises_bare`, context E). `labels.parquet` and `summary.json` copied unchanged from `origin/claude-contexts-results:results/claude_contexts/` (Haiku $10.29) | `markov_lean.claude_one_goal` through `docs/archive/workflows/claude-contexts.yml` | annotation_matrix, tree_edges_contexts |
| `claude_proof_view/` | 1,921 proofs (1,826 complete) | the Haiku proof-view run (Dec 16): Haiku 5.5 labelling one target step per request with the whole proof in view, theorem name hidden and statement shown (`#proof_view`, prompt `pv1`); each row keeps the asked step (`step`, `asked_step`) and the step the answer wrote back (`echoed_step`, `shown_offset`). The run was trimmed to 28,025 requests: `state.json` lists the 174 proofs dropped after the pilot, 95 of which keep only the few steps the pilot slice labelled. `labels.parquet`, `summary.json` and `state.json` copied unchanged from `origin/claude-proof-view-results:results/claude_proof_view/` (Haiku $15.83) | `markov_lean.claude_one_goal --design proof_view` through `docs/archive/workflows/claude-proof-view.yml` | haiku_proof_view_compare |
| `mathlib_files.csv.gz` | 4,447 files | Mathlib at commit 29dcec074d (the commit LeanDojo Benchmark 4 traced): per file its import depth, transitive ancestors and dependents, direct importers, earliest copyright year, first git add date and line count | `python -m markov_lean.mathlib_meta` on a Mathlib clone (commands in its docstring) | lemma_reuse |
| `context_control/` | 300 proofs | the shuffled-order control, copied unchanged from `origin/mac-results:results/context_control/`: `claude_manifest.json` (per request the reading order shown, `shown_order`), `claude_labels.parquet` (both Claude judges, shuffled and fresh in-order), and the shuffled and in-order labels of the Qwen 2.5 7B control (`qwen_labels.parquet`) and two NVIDIA-hosted judges (`step_labels.parquet`, `glm_labels.parquet`, few proofs) | `markov_lean.claude_context_control`, `context_control`, `nim_context_control` | reading_order |

The AI-written Navier-Stokes and Euler cases are read from the committed `results/cases/{navier_stokes,euler}/csv/`.

Two stages need LeanDojo itself and are skipped unless you pass `--leandojo data/processed` after `scripts/fetch_data.sh` and `markov-lean build-data`: `msm_full_jump` (the full-data Markov model) and `step_embed`. The confound stage also adds one extra row (`premise_leandojo`) when LeanDojo is present.

What is not here, and why, is in `docs/provenance.md` (section "Not reproducible from the repo"): the judge calls themselves and the prover search runs (their saved outputs are here or under `results/`). The labels those calls produced on the gold set and the case studies, and the search runs' summaries, are now copied to main; see the last section.

Licences: the LeanDojo-derived tables (`pilot_steps`, `premise_labels`) carry goal states and tactics from LeanDojo Benchmark 4, whose licence is the one on its Zenodo record (not rechecked for this release), and from Mathlib (Apache-2.0). The case-study tables come from projects that are all Apache-2.0 (checked Dec 8, 2026). The labels themselves are this project's. See `docs/data_card.md`.

## Inputs copied from the data branches (Dec 21, v29)

So that every item in the paper regenerates from main alone, the branch-only inputs the regeneration audit found missing are copied here (no new model calls). Each row gives the file, the branch and path it was copied from, and the git blob sha of the copied file (for a cut-down copy, the sha of the original on the branch). All are listed in `SHA256SUMS` except the search summaries, which live under `results/`. Module defaults now point at these copies; the old flags (`--cases-ref`, `--fetch`, `--ref`, `FROM_BRANCHES=1`, `FROM_BRANCH=1`) still read the branches.

### `data/repro/case_labels/` (22 files, 28.36 MB), from case-labels (b5d5687)

the case-labels branch in its own layout (`results/cases/<project>/api/labels.parquet` with `steps.parquet` or `judge_sample/steps.parquet`, `results/pfr/api/labels.parquet` and `pfr_steps.parquet`, `results/ai_vs_human_nim/<judge>/<side>/labels.parquet`, `data/cases/nim/<side>_steps.parquet`): the Claude and NVIDIA-hosted judges' labels on the research projects (raw model output) and the steps they read. The three `data/cases/nim/*_steps.parquet` tables are cut to the columns the loaders read (`proof_id, step, source, tactic, nested_parent`, plus `state_before_chars`, the length of `state_before`); same rows and order (84 MB on the branch, 11.5 MB here). `goal_constants analyse` without `--skip-cases` still needs the full tables (it reads the goal text)..

Read by: default `--cases-root data/repro/case_labels/results` / `--nim-root data/repro/case_labels` of `python -m markov_lean.transfer`, `transfer_human_only`, `judge_transition_stability`, `transition_structure`, `projects_compare`, `move_triggers`, `context_structure`; `case_checks --root data/repro/case_labels`; read by default (no `git show`) by `annotation_matrix`, `repo_order_compare`, `tree_view_figure`.

| file | source path on the branch | blob sha |
|---|---|---|
| `case_labels/results/cases/pnt/api/labels.parquet` | `case-labels:results/cases/pnt/api/labels.parquet` | `f7db57ceba8c` |
| `case_labels/results/cases/pnt/steps.parquet` | `case-labels:results/cases/pnt/steps.parquet` | `ea8ae531ae6e` |
| `case_labels/results/cases/carleson/api/labels.parquet` | `case-labels:results/cases/carleson/api/labels.parquet` | `897ea3214c42` |
| `case_labels/results/cases/carleson/steps.parquet` | `case-labels:results/cases/carleson/steps.parquet` | `7637bc73723d` |
| `case_labels/results/cases/sphere_packing/api/labels.parquet` | `case-labels:results/cases/sphere_packing/api/labels.parquet` | `6fa9ef0d9519` |
| `case_labels/results/cases/sphere_packing/steps.parquet` | `case-labels:results/cases/sphere_packing/steps.parquet` | `5a0a8c509360` |
| `case_labels/results/cases/euler/api/labels.parquet` | `case-labels:results/cases/euler/api/labels.parquet` | `6ab05f61dc1b` |
| `case_labels/results/cases/euler/judge_sample/steps.parquet` | `case-labels:results/cases/euler/judge_sample/steps.parquet` | `b9cb6a20957a` |
| `case_labels/results/cases/navier_stokes/api/labels.parquet` | `case-labels:results/cases/navier_stokes/api/labels.parquet` | `d2f97517d86a` |
| `case_labels/results/cases/navier_stokes/judge_sample/steps.parquet` | `case-labels:results/cases/navier_stokes/judge_sample/steps.parquet` | `8cb41fd5bbe1` |
| `case_labels/results/pfr/api/labels.parquet` | `case-labels:results/pfr/api/labels.parquet` | `e6cb95d26e3c` |
| `case_labels/results/pfr/pfr_steps.parquet` | `case-labels:results/pfr/pfr_steps.parquet` | `6bf2935624ad` |
| `case_labels/results/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/ai/labels.parquet` | `case-labels:results/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/ai/labels.parquet` | `8b3841e6f577` |
| `case_labels/results/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/human/labels.parquet` | `case-labels:results/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/human/labels.parquet` | `cf8f9b8b7697` |
| `case_labels/results/ai_vs_human_nim/stepfun-ai_step-5-preview/ai/labels.parquet` | `case-labels:results/ai_vs_human_nim/stepfun-ai_step-5-preview/ai/labels.parquet` | `59221feee42c` |
| `case_labels/results/ai_vs_human_nim/stepfun-ai_step-5-preview/human/labels.parquet` | `case-labels:results/ai_vs_human_nim/stepfun-ai_step-5-preview/human/labels.parquet` | `8a4f3e328336` |
| `case_labels/results/ai_vs_human_nim/stepfun-ai_step-5-preview/mixed/labels.parquet` | `case-labels:results/ai_vs_human_nim/stepfun-ai_step-5-preview/mixed/labels.parquet` | `cd81e47c6c5c` |
| `case_labels/results/ai_vs_human_nim/z-ai_glm-5.3-flash/ai/labels.parquet` | `case-labels:results/ai_vs_human_nim/z-ai_glm-5.3-flash/ai/labels.parquet` | `e3ecf9abb0c4` |
| `case_labels/results/ai_vs_human_nim/z-ai_glm-5.3-flash/human/labels.parquet` | `case-labels:results/ai_vs_human_nim/z-ai_glm-5.3-flash/human/labels.parquet` | `330d379d3d3f` |
| `case_labels/data/cases/nim/ai_steps.parquet` | `case-labels:data/cases/nim/ai_steps.parquet` | `aa95fa6ad99e` (cut down; sha of the original) |
| `case_labels/data/cases/nim/human_steps.parquet` | `case-labels:data/cases/nim/human_steps.parquet` | `2c6d742e9f8e` (cut down; sha of the original) |
| `case_labels/data/cases/nim/mixed_steps.parquet` | `case-labels:data/cases/nim/mixed_steps.parquet` | `36b95912a695` (cut down; sha of the original) |

### `data/repro/pilot_judge_nim/` (3 files, 0.03 MB), from mac-results (0e7660f)

the three NVIDIA-hosted third judges' whole-proof labels on a subsample of the pilot proofs (`results/pilot3/judge/nim/<judge>/labels.parquet`; raw model output).

Read by: default `--third` of `python -m markov_lean.two_judge` and `judge_switch`, default `--mathlib-nim` of `judge_transition_stability`.

| file | source path on the branch | blob sha |
|---|---|---|
| `pilot_judge_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/labels.parquet` | `mac-results:results/pilot3/judge/nim/nvidia_nemotron-3.5-super-vl-120b-a12b/labels.parquet` | `6872790eba60` |
| `pilot_judge_nim/stepfun-ai_step-5-preview/labels.parquet` | `mac-results:results/pilot3/judge/nim/stepfun-ai_step-5-preview/labels.parquet` | `d35cc06f5976` |
| `pilot_judge_nim/z-ai_glm-5.3-flash/labels.parquet` | `mac-results:results/pilot3/judge/nim/z-ai_glm-5.3-flash/labels.parquet` | `81d9be71d604` |

### `data/repro/gold/` (10 files, 0.08 MB), from mac-results (0e7660f)

the gold-set labels of every judge (`results/gold/{api/labels.parquet, api_same176.parquet, nim/**/labels.parquet, local/**/labels.parquet}`; raw model output).

Read by: default `--gold-labels` of `judge_checks`, `judge_switch` and `judge_families run`; `python -m markov_lean.gold_by_source same-set --labels data/repro/gold/api_same176.parquet data/repro/gold/nim/*/labels.parquet data/repro/gold/nim/*/*/labels.parquet` (results/gold_by_source/same_set.csv).

| file | source path on the branch | blob sha |
|---|---|---|
| `gold/api/labels.parquet` | `mac-results:results/gold/api/labels.parquet` | `ac42f3f426f0` |
| `gold/api_same176.parquet` | `mac-results:results/gold/api_same176.parquet` | `b82bbbf191aa` |
| `gold/local/qwen2.5_7b-instruct/labels.parquet` | `mac-results:results/gold/local/qwen2.5_7b-instruct/labels.parquet` | `51873e9ac42a` |
| `gold/local/qwen2.5_7b-instruct_v2/labels.parquet` | `mac-results:results/gold/local/qwen2.5_7b-instruct_v2/labels.parquet` | `53d989f40308` |
| `gold/nim/minimaxai/minimax-m3.1-flash/labels.parquet` | `mac-results:results/gold/nim/minimaxai/minimax-m3.1-flash/labels.parquet` | `1c3fb8ba1e9f` |
| `gold/nim/mistral-large-4/labels.parquet` | `mac-results:results/gold/nim/mistral-large-4/labels.parquet` | `91556a9c0420` |
| `gold/nim/mistralai/mistral-large-4-1t-a52b/labels.parquet` | `mac-results:results/gold/nim/mistralai/mistral-large-4-1t-a52b/labels.parquet` | `20c652c020e9` |
| `gold/nim/nemotron-3.5-super/labels.parquet` | `mac-results:results/gold/nim/nemotron-3.5-super/labels.parquet` | `b445936e9a23` |
| `gold/nim/stepfun-ai/step-5-preview/labels.parquet` | `mac-results:results/gold/nim/stepfun-ai/step-5-preview/labels.parquet` | `751ad9272416` |
| `gold/nim/z-ai/glm-5.3-flash/labels.parquet` | `mac-results:results/gold/nim/z-ai/glm-5.3-flash/labels.parquet` | `fdbce118bb24` |

### `data/repro/judge_families/` (14 files, 0.13 MB), from claude/judge-families-results (dc7b8cf)

the judge-families labels (`results/judge_families/{expert,gold_strict,gold_strict_rest}/<judge>/labels.parquet`; raw model output).

Read by: default `--gold-labels` and `--expert-labels` of `python -m markov_lean.judge_families run`; `names_hidden_compare --context "batched whole proof=data/repro/judge_families/expert/stepfun-ai_step-5-preview/labels.parquet"` (scripts/names_hidden_compare.sh).

| file | source path on the branch | blob sha |
|---|---|---|
| `judge_families/expert/mistralai_mistral-large-4-1t-a52b/labels.parquet` | `claude/judge-families-results:results/judge_families/expert/mistralai_mistral-large-4-1t-a52b/labels.parquet` | `aa6edb2b9646` |
| `judge_families/expert/nvidia_nemotron-3-ultra-550b-a55b/labels.parquet` | `claude/judge-families-results:results/judge_families/expert/nvidia_nemotron-3-ultra-550b-a55b/labels.parquet` | `51d2da885ed5` |
| `judge_families/expert/nvidia_nemotron-3.5-lightning-30b-a3b/labels.parquet` | `claude/judge-families-results:results/judge_families/expert/nvidia_nemotron-3.5-lightning-30b-a3b/labels.parquet` | `edf49df651e6` |
| `judge_families/expert/nvidia_nemotron-3.5-super-vl-120b-a12b/labels.parquet` | `claude/judge-families-results:results/judge_families/expert/nvidia_nemotron-3.5-super-vl-120b-a12b/labels.parquet` | `d60e19a8347b` |
| `judge_families/expert/stepfun-ai_step-5-preview/labels.parquet` | `claude/judge-families-results:results/judge_families/expert/stepfun-ai_step-5-preview/labels.parquet` | `46a77dc22339` |
| `judge_families/expert/z-ai_glm-5.3-flash/labels.parquet` | `claude/judge-families-results:results/judge_families/expert/z-ai_glm-5.3-flash/labels.parquet` | `bc95112dfdc8` |
| `judge_families/gold_strict/moonshotai_kimi-k3.1-pro/labels.parquet` | `claude/judge-families-results:results/judge_families/gold_strict/moonshotai_kimi-k3.1-pro/labels.parquet` | `8f3f672bf3ee` |
| `judge_families/gold_strict/nvidia_nemotron-3-ultra-550b-a55b/labels.parquet` | `claude/judge-families-results:results/judge_families/gold_strict/nvidia_nemotron-3-ultra-550b-a55b/labels.parquet` | `0f5707bcdc24` |
| `judge_families/gold_strict/nvidia_nemotron-3.5-lightning-30b-a3b/labels.parquet` | `claude/judge-families-results:results/judge_families/gold_strict/nvidia_nemotron-3.5-lightning-30b-a3b/labels.parquet` | `da2e183c49d9` |
| `judge_families/gold_strict_rest/minimaxai_minimax-m3.1-flash/labels.parquet` | `claude/judge-families-results:results/judge_families/gold_strict_rest/minimaxai_minimax-m3.1-flash/labels.parquet` | `6e7bbaad97b7` |
| `judge_families/gold_strict_rest/mistralai_mistral-large-4-1t-a52b/labels.parquet` | `claude/judge-families-results:results/judge_families/gold_strict_rest/mistralai_mistral-large-4-1t-a52b/labels.parquet` | `03488b394f13` |
| `judge_families/gold_strict_rest/nvidia_nemotron-3.5-super-vl-120b-a12b/labels.parquet` | `claude/judge-families-results:results/judge_families/gold_strict_rest/nvidia_nemotron-3.5-super-vl-120b-a12b/labels.parquet` | `72d4fc581af0` |
| `judge_families/gold_strict_rest/stepfun-ai_step-5-preview/labels.parquet` | `claude/judge-families-results:results/judge_families/gold_strict_rest/stepfun-ai_step-5-preview/labels.parquet` | `aed378b97f96` |
| `judge_families/gold_strict_rest/z-ai_glm-5.3-flash/labels.parquet` | `claude/judge-families-results:results/judge_families/gold_strict_rest/z-ai_glm-5.3-flash/labels.parquet` | `36633d0d6398` |

### `data/repro/error_persistence/step_one_goal_s` (2 files, 0.41 MB), from one-goal-labels (165b6b5)

the 300-proof sample and status of the StepFun names-shown one-goal run (`results/one_goal/stepfun-ai_step-5-preview/{sample,summary}.json`), beside its labels `step_one_goal_labels.parquet`.

Read by: `one_goal.run_file` finds `<stem>_sample.json` beside the labels: `routine_tactics --extra ...@data/repro/error_persistence/step_one_goal_sample.json` (.github/workflows/routine-tactics.yml), `calibration one-goal`, `names_hidden_compare --shown`.

| file | source path on the branch | blob sha |
|---|---|---|
| `error_persistence/step_one_goal_sample.json` | `one-goal-labels:results/one_goal/stepfun-ai_step-5-preview/sample.json` | `ffe91aa83ce7` |
| `error_persistence/step_one_goal_summary.json` | `one-goal-labels:results/one_goal/stepfun-ai_step-5-preview/summary.json` | `62b3f7a9b603` |

### `data/repro/error_persistence/step_one_goal_bare_s` (2 files, 1.18 MB), from one-goal-bare-labels (dd68b38; same blobs at 15d812d)

the 1,000-proof sample and status of the StepFun names-hidden one-goal run (`results/one_goal/stepfun-ai_step-5-preview_goal/{sample,summary}.json`), beside its labels `step_one_goal_bare_labels.parquet`.

Read by: `python -m markov_lean.next_area_heldout` (default when `--fetch` is not given), `names_hidden_compare --labels data/repro/error_persistence/step_one_goal_bare_labels.parquet` (scripts/names_hidden_compare.sh), `calibration one-goal`, `routine_tactics`.

| file | source path on the branch | blob sha |
|---|---|---|
| `error_persistence/step_one_goal_bare_sample.json` | `one-goal-bare-labels:results/one_goal/stepfun-ai_step-5-preview_goal/sample.json` | `bcecbda2c83a` |
| `error_persistence/step_one_goal_bare_summary.json` | `one-goal-bare-labels:results/one_goal/stepfun-ai_step-5-preview_goal/summary.json` | `3ebe0c86e8da` |

### `data/repro/step_proof_view/` (2 files, 4.91 MB), from proof-view-labels (bcde822)

the run sample of the StepFun proof-view run (`sample.json`, unchanged) and its progress log cut to one line per request with the key and the final status (`progress.jsonl`; 16.9 MB on the branch, which also holds the answers).

Read by: `python -m markov_lean.proof_bare_compare --n-boot 1000 --out results/reframe/proof_view_step` (default `--proof-view data/repro/step_proof_view`).

| file | source path on the branch | blob sha |
|---|---|---|
| `step_proof_view/sample.json` | `proof-view-labels:results/one_goal/stepfun-ai_step-5-preview_proof/sample.json` | `9e3158d270a8` |
| `step_proof_view/progress.jsonl` | `proof-view-labels:results/one_goal/stepfun-ai_step-5-preview_proof/progress.jsonl` | `c084fb7973fc` (cut down; sha of the original) |

### `data/repro/context_control/claude_sample.json` (1 files, 0.02 MB), from mac-results (0e7660f)

the 300-proof sample of the Claude context control (`results/context_control/claude/sample.json`).

Read by: `claude_context_control compare --out <dir>` with `claude_labels.parquet` copied to `<dir>/labels.parquet` and this file to `<dir>/sample.json`.

| file | source path on the branch | blob sha |
|---|---|---|
| `context_control/claude_sample.json` | `mac-results:results/context_control/claude/sample.json` | `fe74651dcb28` |

### `data/repro/pilot_msm/micro_T.npy`, `centers.npy` (2 files, 0.42 MB), from mac-results (0e7660f)

the pilot state model's microstate transition matrix and microstate centres (`results/pilot3/msm/micro_T.npy`, `centers.npy`).

Read by: `markov-lean significance --run <dir>` with `<dir>/msm` = `data/repro/pilot_msm` and `<dir>/judge/{labels,sample_steps}.parquet` = the pilot tables (the tree `scripts/paper_snapshot.sh` assembles).

| file | source path on the branch | blob sha |
|---|---|---|
| `pilot_msm/micro_T.npy` | `mac-results:results/pilot3/msm/micro_T.npy` | `5130afcae164` |
| `pilot_msm/centers.npy` | `mac-results:results/pilot3/msm/centers.npy` | `7cefc3b469b6` |

### `data/repro/projects_fig/` (22 files, 2.94 MB), from mac-results (0e7660f)

the per-proof switch tables of the projects figure: the Claude case runs (`results/cases/<case>/switches/{proofs.csv,switches.json}`; the switches.json of carleson, pnt and sphere_packing equal the copies in results/cases), the Claude AI-versus-human summary (`results/ai_human/ai_human.json`) and the NIM judges' `ai_cases` runs (`results/ai_vs_human_nim/<judge>/work{,_mixed}/<case>/proofs_judge.csv`).

Read by: `python -m markov_lean.paper_figures projects --out paper/figures --claude-cases data/repro/projects_fig/cases --claude-ai-human data/repro/projects_fig/ai_human.json --judge-run Nemotron=results/ingest/ai-cases/analyses/nvidia_nemotron-3.5-super-vl-120b-a12b --judge-run Step=results/ingest/ai-cases/analyses/stepfun-ai_step-5-preview`; `scripts/paper_snapshot.sh` (ai_human.json).

| file | source path on the branch | blob sha |
|---|---|---|
| `projects_fig/cases/carleson/switches/proofs.csv` | `mac-results:results/cases/carleson/switches/proofs.csv` | `b5d21f57b475` |
| `projects_fig/cases/carleson/switches/switches.json` | `mac-results:results/cases/carleson/switches/switches.json` | `e621ee74666c` |
| `projects_fig/cases/euler/switches/proofs.csv` | `mac-results:results/cases/euler/switches/proofs.csv` | `9063e124692a` |
| `projects_fig/cases/euler/switches/switches.json` | `mac-results:results/cases/euler/switches/switches.json` | `68a954118b6b` |
| `projects_fig/cases/navier_stokes/switches/proofs.csv` | `mac-results:results/cases/navier_stokes/switches/proofs.csv` | `c0859e9b8d79` |
| `projects_fig/cases/navier_stokes/switches/switches.json` | `mac-results:results/cases/navier_stokes/switches/switches.json` | `d2c9dacbcb28` |
| `projects_fig/cases/pnt/switches/proofs.csv` | `mac-results:results/cases/pnt/switches/proofs.csv` | `5375dfc19c35` |
| `projects_fig/cases/pnt/switches/switches.json` | `mac-results:results/cases/pnt/switches/switches.json` | `edb3767b1645` |
| `projects_fig/cases/sphere_packing/switches/proofs.csv` | `mac-results:results/cases/sphere_packing/switches/proofs.csv` | `19c20fd3c85b` |
| `projects_fig/cases/sphere_packing/switches/switches.json` | `mac-results:results/cases/sphere_packing/switches/switches.json` | `ee34009c722b` |
| `projects_fig/ai_human.json` | `mac-results:results/ai_human/ai_human.json` | `eb447924e17d` |
| `projects_fig/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/work/carleson/proofs_judge.csv` | `mac-results:results/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/work/carleson/proofs_judge.csv` | `a4677e66ee11` |
| `projects_fig/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/work/euler/proofs_judge.csv` | `mac-results:results/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/work/euler/proofs_judge.csv` | `f36ba5ecbfb3` |
| `projects_fig/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/work/navier_stokes/proofs_judge.csv` | `mac-results:results/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/work/navier_stokes/proofs_judge.csv` | `c847d7f9d51c` |
| `projects_fig/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/work/pnt/proofs_judge.csv` | `mac-results:results/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/work/pnt/proofs_judge.csv` | `d9f5ce4df473` |
| `projects_fig/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/work/sphere_packing/proofs_judge.csv` | `mac-results:results/ai_vs_human_nim/nvidia_nemotron-3.5-super-vl-120b-a12b/work/sphere_packing/proofs_judge.csv` | `e24bd16c15c7` |
| `projects_fig/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/carleson/proofs_judge.csv` | `mac-results:results/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/carleson/proofs_judge.csv` | `cef3b499b402` |
| `projects_fig/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/euler/proofs_judge.csv` | `mac-results:results/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/euler/proofs_judge.csv` | `2a1af6d7d972` |
| `projects_fig/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/navier_stokes/proofs_judge.csv` | `mac-results:results/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/navier_stokes/proofs_judge.csv` | `10f3a9ad77b5` |
| `projects_fig/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/pnt/proofs_judge.csv` | `mac-results:results/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/pnt/proofs_judge.csv` | `0aa1f10ba610` |
| `projects_fig/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/sphere_packing/proofs_judge.csv` | `mac-results:results/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/sphere_packing/proofs_judge.csv` | `f191a9d87cad` |
| `projects_fig/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/rh/proofs_judge.csv` | `mac-results:results/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed/rh/proofs_judge.csv` | `700cbd439529` |

### `results/mac_overnight_b64/minif2f/` (4 files, 0.61 MB), from mac-results (0e7660f)

the miniF2F search runs' per-problem summaries (`results/mac_overnight_b64/minif2f/<condition>/seed0/summary.jsonl`; raw search output; kept at their original path, next to the committed `report/`).

Read by: `markov-lean paper --search results/mac_overnight_b64` (the `\resSearch*` macros and `table_search`), `python -m markov_lean.prover_bounds --minif2f-runs results/mac_overnight_b64/minif2f`, `scripts/paper_snapshot.sh`.

| file | source path on the branch | blob sha |
|---|---|---|
| `results/mac_overnight_b64/minif2f/lm/seed0/summary.jsonl` | `mac-results:results/mac_overnight_b64/minif2f/lm/seed0/summary.jsonl` | `83f066a8b344` |
| `results/mac_overnight_b64/minif2f/area_l0.3/seed0/summary.jsonl` | `mac-results:results/mac_overnight_b64/minif2f/area_l0.3/seed0/summary.jsonl` | `4f358927702d` |
| `results/mac_overnight_b64/minif2f/classifier_l0.3/seed0/summary.jsonl` | `mac-results:results/mac_overnight_b64/minif2f/classifier_l0.3/seed0/summary.jsonl` | `b93609c2c530` |
| `results/mac_overnight_b64/minif2f/random_l0.3/seed0/summary.jsonl` | `mac-results:results/mac_overnight_b64/minif2f/random_l0.3/seed0/summary.jsonl` | `9b0263a5872b` |

In all 84 files, 39.1 MB.

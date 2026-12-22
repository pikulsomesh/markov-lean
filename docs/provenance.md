# Where every figure, table and number comes from

This map follows the paper in `paper/`: what draws each figure and table, what it reads, and which result files hold the printed numbers. Every `%` comment beside a number in the `.tex` sources names its source line by line.

To check the core numbers in one command, run `make rebuild-fast`: it reruns the matched-ratio analysis from `data/repro/` with no API calls and compares the results with `repro/expected.json`.

Commands run from the repository root after `pip install -e ".[figures]"`. "Redraw" commands (`--redraw`, `--figure-only`) draw from a saved summary; drop the flag to recompute it first. Where a module writes its figure under `results/`, the copy in `paper/figures/` is that file.

## Main text

| file | used in | made by | reads |
|---|---|---|---|
| `fig_overview.pdf` (Fig 1) | `sections/reframe/intro.tex` | `python -m markov_lean.schematic --out paper/figures` | results/review3/confound/summary.json |
| `fig_repositories.pdf` (Fig 4) | `sections/reframe/prevalence.tex` | `python -m markov_lean.fig_repositories` | results/reframe/annotation_matrix/projects.csv, results/reframe/repo_order_compare/contrasts.csv, results/rebuild/fig_repositories/repo_order_pools, results/rebuild/transfer/differences.csv |
| `fig_reliability_context.pdf` (Fig 2) | `sections/reframe/reliability.tex` | `python -m markov_lean.fig_reliability_context --recompute` | data/repro/pilot_judge_labels.parquet, pilot_steps.parquet; results/robustness/two_judge/summary.json, annotation_matrix, tree_edges_contexts_de, ppi_exact, blind_check, gap_share_ci |
| `fig_transitions.pdf` (Fig 3) | `sections/reframe/transitions.tex` | `python -m markov_lean.fig_transitions --mathlib-labels data/repro/pilot_judge_labels.parquet --mathlib-steps data/repro/pilot_steps.parquet` | data/repro + results/robustness/transition_structure |

Printed numbers in the main text, and the result files that hold them (matched by value against the files each section's comments name):

| section file | files that hold its printed numbers |
|---|---|
| `sections/reframe/abstract.tex` | `results/reframe/annotation_matrix/REPORT.md`, `results/reframe/annotation_matrix/pairs.csv`, `results/rebuild/judge_stability/REPORT.md`, `results/rebuild/context_structure/REPORT.md` |
| `sections/reframe/evidence.tex` | `results/rebuild/context_structure/REPORT.md`, `results/ingest/haiku-search/reports/pooled/report.json`, `results/rebuild/retrieval/REPORT.md` |
| `sections/reframe/intro.tex` | `results/review3/confound/summary.json`, `data/repro/context_control/claude_manifest.json`, `results/rebuild/one_goal_wide/RHO.md` |
| `sections/reframe/method.tex` | `results/rebuild/one_goal_wide/REPORT.md`, `results/reframe/annotation_matrix/pairs.csv`, `results/rebuild/judge_stability/REPORT.md`, `results/rebuild/fig_reliability_context/panel_a.json`, `results/rebuild/one_goal_wide/RHO.md`, `results/rebuild/context_structure/summary.json`, `results/reframe/haiku_proof_view/pairs.csv`, `results/reframe/haiku_proof_view/REPORT.md`, `results/rebuild/arrival_baseline/REPORT.md`, `results/rebuild/transfer/REPORT.md`, `results/robustness/judge_free_agree/summary.json` |
| `sections/reframe/order.tex` | `results/reframe/proof_view_step/REPORT.md`, `results/rebuild/proof_view_wide/RHO.md`, `results/reframe/annotation_matrix/REPORT.md`, `results/rebuild/one_goal_wide/RHO.md`, `results/reframe/annotation_matrix/pairs.csv`, `results/reframe/haiku_no_proof_label/REPORT.md`, `results/error_persistence/sim_grid.csv.gz`, `results/reframe/tree_null_ratio/REPORT.md`, `results/robustness/order_trims/REPORT.md`, `results/error_persistence/no_order_null_reps.csv.gz`, `results/rebuild/gap_share_ci/REPORT.md`, `results/reframe/retrieval/REPORT.md` |
| `sections/reframe/prevalence.tex` | `results/robustness/projects_compare/REPORT.md`, `results/rebuild/transfer/REPORT.md`, `results/rebuild/fig_repositories/fig_repositories.json`, `results/rebuild/fig_repositories/repo_order_pools/summary.json` |
| `sections/reframe/reliability.tex` | `results/rebuild/context_structure/pairs.csv`, `results/robustness/two_judge/REPORT.md`, `results/rebuild/embedding_cells/REPORT.md`, `results/reframe/second_raters/REPORT.md`, `results/rebuild/judge_stability/REPORT.md`, `results/rebuild/fig_reliability_context/fig_reliability_context.json`, `results/rebuild/transfer/REPORT.md`, `results/rebuild/gap_share_ci/REPORT.md`, `results/rebuild/two_judge_ci/run.log`, `results/rebuild/retrieval/REPORT.md`, `results/rebuild/context_structure/classifier.csv`, `results/rebuild/fig_repositories/repo_order_pools/REPORT.md` |
| `sections/reframe/transitions.tex` | `results/robustness/transition_structure/corpora.csv`, `results/robustness/transition_structure/REPORT.md`, `results/rebuild/judge_stability/REPORT.md`, `results/rebuild/context_structure/REPORT.md`, `results/rebuild/gap_share_ci/REPORT.md`, `results/rebuild/fig_transitions/fig_transitions.json` |

One value is printed by no file and follows by arithmetic: the Wilson 95% interval [89.2, 96.2] in `sections/reframe/reliability.tex` is that of 187 agreements out of 200 (`results/rebuild/blind_weighted/`).

## Appendix and generated files

| file | used in | made by | reads |
|---|---|---|---|
| `fig_tree_view.pdf` | `sections/main_full_appendix.tex` | `python -m markov_lean.tree_view_figure` | results/reframe/annotation_matrix/*.csv, data/repro/case_labels/ |
| `fig_progression.pdf` | `sections/main_full_appendix.tex` | `python -m markov_lean.progression_figure` | results/reframe/annotation_matrix, confound, tree_edges, tree_edges_contexts_de, blind_check, shift_joint, error_persistence |
| `tab_contexts.tex` | `sections/main_full_appendix.tex` | `python -m markov_lean.progression_figure` | as the row above |
| `fig_tree_edges.pdf` | `sections/main_full_appendix.tex` | `python -m markov_lean.tree_edges --rewrite`; paper copy of results/reframe/tree_edges/tree_edges.pdf | results/reframe/tree_edges/summary.json |
| `fig_area_moves.pdf` | `sections/dynamics_appendix.tex` | `python -m markov_lean.paper_figures area_moves --pilot <dir with data/repro pilot files as judge_labels/sample_steps>` | data/repro/pilot_judge_labels.parquet, pilot_steps.parquet, results/robustness/{home_model,home_nulls,area_dynamics} |
| `fig_area_matrix.pdf` | `sections/appendix.tex` | `python -m markov_lean.paper_figures area_matrix (same)` | data/repro/pilot_judge_labels.parquet |
| `fig_coherence.pdf` | `sections/confound.tex` | `python -m markov_lean.paper_figures coherence (same)` | data/repro/pilot_judge_labels.parquet, results/review3/confound/summary.json |
| `fig_coherence_folders.pdf` | `sections/confound.tex` | `python -m markov_lean.paper_figures coherence (same)` | results/review3/confound/summary.json |
| `fig_projects.pdf` | `sections/projects_like_appendix.tex` | `python -m markov_lean.paper_figures projects` (command in `docs/paper_figures.md`) | data/repro/projects_fig/ |
| `fig_project_gaps.pdf` | `sections/judges_ai_human.tex` | `python -m markov_lean.paper_figures projects` (command in `docs/paper_figures.md`) | data/repro/projects_fig/ |
| `coherence_checks.pdf` | `sections/review_checks.tex` | `python -m markov_lean.coherence_checks --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet --reference data/repro/switches_a.json --significance data/repro/significance.json` | data/repro |
| `bridge_lemmas.pdf` | `sections/review_checks.tex` | `python -m markov_lean.bridge_lemmas --premise data/repro/premise_labels.parquet ...` | data/repro |
| `confound_calibration.pdf` | `sections/confound.tex` | confound_sim.write_figure(summary.json, cells, grid.csv), which did not finish in 45 min under the shared load) | results/review3/calibration/grid.csv |
| `fig_order_sim.pdf` | `appendix_drafts/order_sim.tex` | `python -m markov_lean.order_sim --redraw` | results/robustness/order_sim/* |
| `fig_goal_focus.pdf` | `appendix_drafts/goal_focus.tex` | `python -m markov_lean.goal_focus --redraw` | results/robustness/goal_focus/summary.json |
| `fig_goal_tree.pdf` | `appendix_drafts/goal_tree.tex` | `python -m markov_lean.goal_tree --redraw` | results/robustness/goal_tree/summary.json |
| `fig_noise_lag.pdf` | `appendix_drafts/noise_lag.tex` | `python -m markov_lean.noise_lag --redraw` | results/robustness/noise_lag/summary.json |
| `subject_notation.pdf` | `appendix_drafts/subject_notation.tex` | `python -m markov_lean.subject_notation --figure-only` | results/subject-notation/summary.json |
| `fig_home_model.pdf` | `sections/dynamics_appendix.tex` | `python -m markov_lean.home_model --figure-only (paper file = copy of results/robustness/home_model/home_model.pdf)` | results/robustness/home_model/simulation.csv |
| `fig_home_nulls.pdf` | `appendix_drafts/home_nulls.tex` | `python -m markov_lean.home_nulls --figure-only (paper file = copy of results/robustness/home_nulls/home_nulls.pdf`; --paper-figure copies) | results/robustness/home_nulls/*.csv |
| `fig_next_area_heldout.pdf` | `appendix_drafts/next_area_heldout.tex` | `python -m markov_lean.next_area_heldout --redraw` | results/robustness/next_area_heldout/summary.json |
| `transition_dynamics.pdf` | `appendix_drafts/transition_structure.tex` | `python -m markov_lean.transition_structure --redraw-dynamics` | results/robustness/transition_structure/{areas,mixing,corpora}.csv |
| `fig_projects_like.pdf` | `sections/projects_like_appendix.tex` | `python -m markov_lean.projects_compare --redraw --paper-figure paper/figures/fig_projects_like` | results/robustness/projects_compare/projects.csv |
| `gold_by_area.pdf` | `appendix_drafts/gold_by_area.tex` | `python -m markov_lean.gold_by_area run` | results/gold_by_area/predictions_*.csv |
| `gold_by_source.pdf` | `appendix_drafts/gold_by_source.tex` | `python -m markov_lean.gold_by_source run` | results/gold_by_source/predictions.csv |
| `fig_paired_stats.pdf` | `appendix_drafts/paired_stats.tex` | `python -m markov_lean.paired_stats figure` | results/reframe/paired_stats/{tree_contrasts,shift_cells,...} |
| `transition_structure.pdf` | `appendix_drafts/transition_structure.tex` | transition_structure.draw on structure() of the Mathlib consensus corpus recomputed from data/repro (fig_transitions.mathlib_structure, paper settings) + committed corpora.csv | data/repro + results/robustness/transition_structure/corpora.csv |
| `judge_families_areas.pdf` | `appendix_drafts/judge_families.tex` | `python -m markov_lean.judge_families redraw` | results/judge_families/analysis/summary.json, switch_sim.csv |
| `judge_families_errors.pdf` | `appendix_drafts/judge_families.tex` | as the row above | as the row above |
| `judge_families_switch.pdf` | `appendix_drafts/judge_families.tex` | as the row above | as the row above |
| `judge_free_agree.pdf` | `appendix_drafts/judge_free_agree.tex` | `python -m markov_lean.judge_free_agree --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet` | data/repro + results/goal-constants/pilot_labels.parquet |
| `fig_error_persistence.pdf` | `appendix_drafts/error_persistence.tex` | error_persistence.draw(summary.json) | results/error_persistence/summary.json |
| `fig_context_pull.pdf` | `appendix_drafts/context_pull.tex` | context_pull.draw(summary.json) | results/robustness/context_pull/summary.json |
| `fig_two_judge.pdf` | `appendix_drafts/two_judge.tex` | two_judge.draw(summary.json) | results/robustness/two_judge/summary.json |
| `fig_routine_tactics.pdf` | `appendix_drafts/routine_tactics.tex` | routine_tactics.redraw | results/robustness/routine_tactics/summary.json |
| `fig_reading_order.pdf` | `appendix_drafts/reading_order.tex` | reading_order.redraw | results/robustness/reading_order/{summary.json,carryover.csv,raw_by_read_distance.csv} |
| `move_triggers_triggers.pdf` | `appendix_drafts/move_triggers.tex` | move_triggers.draw(CSV tables); module writes results/robustness/move_triggers/triggers.pdf | results/robustness/move_triggers/*.csv |
| `move_triggers_length.pdf` | `appendix_drafts/move_triggers.tex` | as the row above | as the row above |
| `move_triggers_disagreement.pdf` | `appendix_drafts/move_triggers.tex` | as the row above | as the row above |
| `fig_suggest_eval.pdf` | `sections/suggest_appendix.tex` | suggest_eval.figure(summary.json); paper file = copy of results/robustness/suggest_eval/suggest_eval.pdf | results/robustness/suggest_eval/summary.json |
| `fig_move_bonus.pdf` | `appendix_drafts/move_bonus.tex` | move_bonus.figure(summary.json); paper file = copy of results/robustness/move_bonus/move_bonus.pdf | results/robustness/move_bonus/summary.json |
| `search_paths.pdf` | `appendix_drafts/search_paths.tex` | search_paths.figure(summary.json) | results/search_paths/summary.json |
| `context_structure.pdf` | `appendix_drafts/context_structure.tex` | `python -m markov_lean.context_structure --figure paper/figures/context_structure` | data/repro/, data/repro/case_labels/ |
| `msm_timescales.pdf` | `sections/msm_appendix.tex` | `python -m markov_lean.msm_figures --msm data/repro/pilot_msm --labels data/repro/pilot_judge_labels.parquet --assignments data/repro/pilot_msm/assignments.parquet --out paper/figures` | data/repro/pilot_msm, pilot_judge_labels.parquet |
| `msm_transitions.pdf` | `sections/msm_appendix.tex` | as the row above | as the row above |
| `msm_areas.pdf` | `sections/msm_appendix.tex` | as the row above | as the row above |
| `msm_area_network.pdf` | `sections/msm_appendix.tex` | as the row above | as the row above |
| `msm_ck_stay.pdf` | `sections/msm_appendix.tex` | as the row above | as the row above |
| `msm_ck.pdf` | `sections/msm_appendix.tex` | as the row above | as the row above |
| `fig_no_order_null.pdf` | `appendix_drafts/error_persistence.tex` | no_order_null.draw(summary.json no_order_null part, no_order_null_reps.csv.gz) | results/error_persistence/{summary.json,no_order_null_reps.csv.gz} |
| `numbers/expert.tex` | `paper/numbers/all.tex` | `python -m markov_lean.ingest numbers expert` | results/calibration/expert |
| `numbers/one-goal.tex` | `paper/numbers/all.tex` | `python -m markov_lean.ingest numbers one-goal --src results/calibration/one_goal/stepfun-ai_step-5-preview` | results/calibration/one_goal/stepfun-ai_step-5-preview |
| `numbers/one-goal-bare.tex` | `paper/numbers/all.tex` | `python -m markov_lean.ingest numbers one-goal-bare --src results/calibration/one_goal/stepfun-ai_step-5-preview_goal` | same folder |
| `numbers/goal-pass.tex` | `paper/numbers/all.tex` | `python -m markov_lean.ingest numbers goal-pass` | results/calibration/goal_only |
| `numbers/ai-cases.tex` | `paper/numbers/all.tex` | `python -m markov_lean.ingest numbers ai-cases --src <root whose results/ai_vs_human_nim = results/ingest/ai-cases/analyses>` | results/ingest/ai-cases/analyses (copy of mac-results analysis folders) |
| `numbers/haiku-search.tex` | `paper/numbers/all.tex` | `python -m markov_lean.ingest numbers haiku-search --src results/ingest/haiku-search/reports` | results/ingest/haiku-search/reports |
| `step_embedding.pdf` | `sections/step_embedding.tex` | `python -m markov_lean.step_embed --steps data/processed/leandojo_train.parquet ... --figures paper/figures (or --redraw from <out>/layouts.npz, sample.parquet)` | LeanDojo train parquet (download), full-fit assignments, premise labels; for redraw results/step-embed/layouts.npz and sample.parquet |
| `step_embedding_subfields.pdf` | `sections/step_embedding.tex` | as the row above | as the row above |
| `snapshot/results_macros.tex` | `results.tex (678 macros, 95 used by the text)` | `bash scripts/paper_snapshot.sh` | results/, data/repro/ (`bash scripts/paper_snapshot.sh`) |
| `snapshot/table_switches.tex` | `sections/appendix.tex` | `bash scripts/paper_snapshot.sh` | data/repro/switches_a.json, results/premise-switches/proofs_8plus/switches/train |
| `snapshot/table_projects.tex` | `sections/projects.tex` | `bash scripts/paper_snapshot.sh` | results/cases/*/summary.json, results/pfr/summary.json |
| `snapshot/table_search.tex` | `sections/search_appendix.tex` | `bash scripts/paper_snapshot.sh` | results/mac_overnight_b64/minif2f/*/seed0/summary.jsonl |
| `figures/preview/results_macros.tex` | `results.tex` | `markov-lean paper (rewrites the preview on every run)` | code only |
| `results/names_hidden_compare/numbers.tex` | `appendix_drafts/names_hidden_vs_batched.tex` | scripts/names_hidden_compare.sh: calibration one-goal + python -m markov_lean.names_hidden_compare --labels <ogb labels> --calibration-summary ... --shown <og labels> --context ... --final --boot 2000 | data/repro/error_persistence/, data/repro/judge_families/expert/ |
| `names_hidden_compare.pdf` | `appendix_drafts/names_hidden_vs_batched.tex` | same command (--figures paper/figures) | data/repro/error_persistence/, data/repro/judge_families/expert/ |
| `judge_stability.pdf` | `appendix_drafts/judge_stability.tex` | judge_transition_stability.draw(summary.json pairs, null->NaN) | results/rebuild/judge_stability/summary.json |
| `label_alignment.pdf` | `appendix_drafts/label_alignment.tex` | label_alignment.draw(summary.json) | results/robustness/label_alignment/summary.json |
| `lemma_reuse.pdf` | `appendix_drafts/lemma_reuse_history.tex` | `python -m markov_lean.lemma_reuse (full run, 2000 boot)` | data/repro/premise_labels.parquet, pilot_judge_labels.parquet, pilot_steps.parquet, mathlib_files.csv.gz |
| `library_history.pdf` | `appendix_drafts/lemma_reuse_history.tex` | `python -m markov_lean.lemma_reuse (full run, 2000 boot)` | data/repro/premise_labels.parquet, pilot_judge_labels.parquet, pilot_steps.parquet, mathlib_files.csv.gz |
| `ai_vs_human.pdf` | `sections/judges_ai_human.tex` | `python -m markov_lean.ai_cases run --case results/cases/navier_stokes/csv --case results/cases/euler/csv --human data/repro/cases_source --proxy-proofs data/repro/ai_human_proofs.csv.gz --denest --rho --rho-ref results/review3/confound/summary.json --figure ...` | results/cases/{navier_stokes,euler}/csv, data/repro/cases_source, ai_human_proofs.csv.gz, results/review3/confound/summary.json |
| `fig_rechecks.pdf` | `appendix_drafts/rechecks.tex` | `python -m markov_lean.rechecks` | data/repro (labels, steps, error_persistence), results/goal-constants/pilot_labels.parquet, results/gold_by_area/predictions_step.csv, results/robustness/goal_tree/summary.json |
| `fig_order_trims.pdf` | `appendix_drafts/order_trims.tex` | `python -m markov_lean.order_trims (full run, 17 min uncontended)` | data/repro |
| `context_free.pdf` | `sections/review_checks.tex` | `python -m markov_lean.context_free --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet --premise data/repro/premise_labels.parquet --figures ...` | data/repro |

## Appendix numbers

For each appendix file, the result files that hold most of its printed numbers (the comments in the `.tex` file name the rest):

| section file | files that hold its printed numbers |
|---|---|
| `` | `results/robustness/routine_tactics/run.log`, `results/review3/calibration/REPORT.md`, `results/reframe/annotation_matrix/REPORT.md`, `results/reframe/annotation_matrix/pairs.csv`, `results/robustness/routine_tactics/variants.csv`, `results/reframe/tree_edges_contexts_de/haiku_D/REPORT.md` |
| `appendix_drafts/adjacent_far.tex` | `results/reframe/adjacent_far/REPORT.md` |
| `appendix_drafts/claude_one_goal.tex` | `results/reframe/annotation_matrix/pairs.csv`, `results/reframe/annotation_matrix/REPORT.md`, `results/reframe/population_hygiene/REPORT.md`, `results/robustness/propensity_ratio/REPORT.md`, `results/reframe/adjacent_far/REPORT.md`, `data/repro/context_control/claude_manifest.json` |
| `appendix_drafts/context_pull.tex` | `results/robustness/context_pull/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/goal-constants/REPORT.md`, `data/repro/pilot_msm/msm_report.json`, `results/robustness/next_area_heldout/REPORT.md`, `data/repro/switches_a.json` |
| `appendix_drafts/context_structure.tex` | `results/rebuild/context_structure/REPORT.md`, `results/rebuild/context_structure/pairs.csv`, `results/rebuild/context_structure/classifier.csv`, `results/rebuild/context_structure/summary.json`, `results/rebuild/transfer/REPORT.md`, `results/reframe/retrieval/REPORT.md` |
| `appendix_drafts/data_flow.tex` | `results/data_flow/REPORT.md`, `results/robustness/noise_lag/REPORT.md`, `results/goal-constants/REPORT.md`, `results/review2/coherence_checks/REPORT.md`, `results/reframe/annotation_matrix/REPORT.md`, `results/robustness/noise_lag/summary.json` |
| `appendix_drafts/error_persistence.tex` | `results/error_persistence/REPORT.md`, `results/reframe/shift_joint/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/context_control/claude/REPORT.md`, `data/repro/cases_source/pnt/proofs_premise_own.csv`, `results/robustness/order_sim/REPORT.md` |
| `appendix_drafts/folder_echo.tex` | `results/robustness/folder_echo/REPORT.md`, `data/repro/context_control/claude_manifest.json` |
| `appendix_drafts/goal_constants.tex` | `results/goal-constants/REPORT.md`, `results/robustness/reviewer/REPORT.md`, `results/robustness/judge_free_agree/REPORT.md`, `results/review3/confound/summary.json` |
| `appendix_drafts/goal_focus.tex` | `results/robustness/goal_focus/REPORT.md`, `data/repro/ai_human_proofs.csv.gz`, `data/repro/context_control/claude_manifest.json`, `data/repro/pilot_msm/msm_report.json`, `data/repro/cases_source/carleson/proofs_premise.csv`, `data/repro/cases_source/carleson/report.json` |
| `appendix_drafts/goal_tree.tex` | `results/robustness/goal_tree/REPORT.md`, `results/robustness/unlinked_steps/REPORT.md`, `results/robustness/have_trace_order/REPORT.md`, `data/repro/cases_source/apap/proofs_premise.csv`, `data/repro/pilot_msm/msm_report.json`, `data/repro/cases_source/sphere_packing_gauss/proofs_premise.csv` |
| `appendix_drafts/gold_by_area.tex` | `results/gold_by_area/REPORT.md`, `results/robustness/rechecks/REPORT.md`, `results/gold_by_source/judge_accuracy/judge_accuracy.md`, `data/repro/context_control/claude_manifest.json`, `results/judge_families/analysis/summary.json` |
| `appendix_drafts/gold_by_source.tex` | `results/gold_by_source/REPORT.md`, `results/gold_by_source/judge_accuracy_original_labels/README.md`, `results/gold_by_source/judge_accuracy_original_labels/judge_accuracy.md`, `results/gold_by_source/judge_accuracy/judge_accuracy.md`, `results/gold_by_source/judge_accuracy_original_labels/judge_accuracy.json`, `data/repro/context_control/claude_manifest.json` |
| `appendix_drafts/haiku_noise.tex` | `results/reframe/haiku_noise/REPORT.md`, `results/reframe/adjacent_far/REPORT.md`, `results/reframe/haiku_noise/noise.csv`, `data/repro/claude_one_goal/labels.parquet` |
| `appendix_drafts/home_nulls.tex` | `results/robustness/home_nulls/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `data/repro/cases_source/carleson/proofs_premise.csv`, `data/repro/cases_source/sphere_packing/proofs_premise_own.csv`, `data/repro/mathlib_files.csv.gz` |
| `appendix_drafts/judge_families.tex` | `results/judge_families/analysis/REPORT.md`, `results/robustness/two_judge/REPORT.md`, `results/review3/calibration/REPORT.md`, `results/gold_by_area/REPORT.md`, `results/gold_by_area/summary.json` |
| `appendix_drafts/judge_free_agree.tex` | `results/robustness/judge_free_agree/REPORT.md`, `results/robustness/judge_free_agree/summary.json`, `results/robustness/two_judge/REPORT.md`, `results/subject-notation/REPORT.md` |
| `appendix_drafts/judge_stability.tex` | `results/rebuild/judge_stability/REPORT.md`, `results/rebuild/judge_stability/pairs.csv`, `results/reframe/annotation_matrix/pairs.csv`, `results/robustness/transition_structure/REPORT.md`, `results/rebuild/context_structure/pairs.csv`, `results/rebuild/one_goal_wide/REPORT.md` |
| `appendix_drafts/judge_switch_replication.tex` | `results/robustness/judge_switch/REPORT.md`, `results/robustness/judge_switch/third_judge.csv`, `results/robustness/judge_switch/summary.json` |
| `appendix_drafts/label_alignment.tex` | `results/robustness/label_alignment/REPORT.md`, `results/error_persistence/summary.json`, `data/repro/README.md`, `results/robustness/move_triggers/REPORT.md`, `data/repro/cases_source/pnt/proofs_premise_own.csv`, `data/repro/context_control/claude_manifest.json` |
| `appendix_drafts/lemma_reuse_history.tex` | `results/robustness/lemma_reuse/REPORT.md`, `results/data_flow/REPORT.md`, `results/robustness/lemma_reuse/summary.json`, `results/robustness/lemma_reuse/lemmas.csv.gz`, `data/repro/context_control/claude_manifest.json` |
| `appendix_drafts/move_bonus.tex` | `results/robustness/move_bonus/REPORT.md`, `data/repro/cases_source/pfr/proofs_premise_own.csv`, `data/repro/cases_source/sphere_eversion/proofs_premise.csv`, `results/robustness/suggest_eval/REPORT.md` |
| `appendix_drafts/move_triggers.tex` | `results/robustness/move_triggers/REPORT.md`, `results/robustness/move_triggers/families.csv`, `results/robustness/unchanged_goals/REPORT.md`, `results/robustness/move_triggers/citations.csv`, `results/robustness/area_dynamics/pairs.csv`, `results/robustness/area_dynamics/summary.json` |
| `appendix_drafts/names_hidden_vs_batched.tex` | `data/repro/context_control/claude_manifest.json`, `results/names_hidden_compare/numbers.tex`, `results/names_hidden_compare/splits.csv`, `results/robustness/retrieval_check/REPORT.md`, `data/repro/error_persistence/README.md`, `data/repro/cases_source/pnt/proofs_premise_own.csv` |
| `appendix_drafts/next_area_heldout.tex` | `results/robustness/next_area_heldout/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/robustness/rechecks/summary.json`, `results/reframe/proof_view_step/REPORT.md` |
| `appendix_drafts/noise_lag.tex` | `results/robustness/noise_lag/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `data/repro/ai_human_proofs.csv.gz`, `results/reframe/annotation_matrix/REPORT.md`, `data/repro/README.md`, `data/repro/cases_source/carleson/proofs_premise_own.csv` |
| `appendix_drafts/one_goal_wide.tex` | `results/rebuild/one_goal_wide/RHO.md`, `results/rebuild/one_goal_wide/REPORT.md`, `data/repro/claude_one_goal/labels.parquet`, `data/repro/claude_one_goal_wide/labels.parquet`, `src/markov_lean/one_goal_wide_rho.py`, `results/reframe/haiku_noise/run.log` |
| `appendix_drafts/order_sim.tex` | `results/robustness/order_sim/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `data/repro/cases_source/pnt/report.json`, `data/repro/cases_source/pnt/proofs_premise.csv`, `data/repro/cases_source/sphere_packing/proofs_premise_own.csv`, `data/repro/cases_source/sphere_eversion/proofs_premise.csv` |
| `appendix_drafts/order_trims.tex` | `results/robustness/order_trims/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/robustness/order_sim/REPORT.md`, `data/repro/switches_a.json`, `data/repro/cases_source/pfr/proofs_premise.csv`, `data/repro/cases_source/pfr/proofs_premise_own.csv` |
| `appendix_drafts/paired_stats.tex` | `results/reframe/paired_stats/REPORT.md`, `results/error_persistence/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/error_persistence/no_order_null.csv`, `results/rebuild/context_structure/pairs.csv`, `results/reframe/tree_edges_contexts_de/haiku_A/summary.json` |
| `appendix_drafts/ppi_exact.tex` | `results/robustness/ppi_exact/REPORT.md`, `results/calibration/expert/labels.csv`, `data/repro/context_control/claude_manifest.json`, `results/robustness/rechecks/REPORT.md`, `results/reframe/annotation_matrix/pairs.csv` |
| `appendix_drafts/proof_view_step.tex` | `results/reframe/haiku_no_proof_label/REPORT.md`, `results/reframe/haiku_proof_view/REPORT.md`, `results/reframe/proof_view_step/REPORT.md`, `results/rebuild/proof_view_wide/RHO.md`, `results/rebuild/gap_share_ci/REPORT.md`, `data/repro/claude_no_proof_label/labels.parquet` |
| `appendix_drafts/reading_order.tex` | `results/robustness/reading_order/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/robustness/retrieval_check/REPORT.md`, `data/repro/context_control/claude_labels.parquet`, `data/repro/context_control/glm_labels.parquet` |
| `appendix_drafts/rechecks.tex` | `results/robustness/rechecks/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/goal-constants/expert_comparison.csv`, `results/gold_by_area/REPORT.md`, `results/goal-constants/REPORT.md`, `results/robustness/rechecks/summary.json` |
| `appendix_drafts/repo_order_compare.tex` | `results/reframe/repo_order_compare/REPORT.md`, `results/cases/carleson/switches/REPORT.md`, `results/reframe/repo_order_compare/contrasts.csv`, `results/rebuild/context_structure/pairs.csv`, `results/cases/pnt/switches/switches.json`, `results/robustness/headline/REPORT.md` |
| `appendix_drafts/rerun_blocks.tex` | `results/reframe/rerun_blocks/REPORT.md`, `results/reframe/rerun_blocks/summary.json`, `results/reframe/paired_stats/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/robustness/transition_structure/REPORT.md` |
| `appendix_drafts/retrieval_recall.tex` | `results/rebuild/retrieval/REPORT.md`, `results/robustness/retrieval_check/REPORT.md` |
| `appendix_drafts/routine_tactics.tex` | `results/robustness/routine_tactics/REPORT.md`, `results/robustness/routine_tactics/run.log`, `results/rebuild/one_goal_wide/RHO.md`, `data/repro/error_persistence/README.md`, `data/repro/cases_source/pnt/proofs_premise_own.csv`, `data/repro/cases_source/pfr/proofs_premise_own.csv` |
| `appendix_drafts/search_paths.tex` | `results/search_paths/README.md`, `results/robustness/retrieval_check/REPORT.md`, `results/robustness/transition_structure/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/reframe/retrieval/REPORT.md`, `results/robustness/transition_structure/corpora.csv` |
| `appendix_drafts/shift_joint.tex` | `results/reframe/shift_joint/REPORT.md`, `results/rebuild/context_structure/pairs.csv`, `results/reframe/tree_no_order/REPORT.md`, `results/robustness/headline/REPORT.md`, `results/reframe/annotation_matrix/REPORT.md`, `results/error_persistence/REPORT.md` |
| `appendix_drafts/subject_notation.tex` | `results/subject-notation/REPORT.md`, `results/subject-notation/summary.json`, `results/robustness/unchanged_goals/REPORT.md`, `results/reframe/haiku_noise/noise.csv` |
| `appendix_drafts/transfer.tex` | `results/rebuild/transfer/REPORT.md`, `results/rebuild/transfer/summary.json`, `results/rebuild/transfer/deviations.csv` |
| `appendix_drafts/transition_structure.tex` | `results/robustness/transition_structure/REPORT.md`, `results/robustness/transition_structure/corpora.csv`, `results/robustness/area_dynamics/REPORT.md`, `results/robustness/transition_structure/summary.json`, `results/robustness/transition_structure/areas.csv`, `data/repro/context_control/claude_manifest.json` |
| `appendix_drafts/tree_no_order.tex` | `results/reframe/tree_no_order/REPORT.md`, `results/reframe/trace_pinned/REPORT.md`, `results/reframe/tree_edges/summary.json`, `results/robustness/order_sim/run.log`, `results/reframe/shift_joint/REPORT.md`, `results/reframe/annotation_matrix/pairs.csv` |
| `appendix_drafts/tree_null_ratio.tex` | `results/reframe/tree_null_ratio/REPORT.md`, `results/robustness/order_trims/REPORT.md`, `data/repro/cases_source/pnt/proofs_premise_own.csv`, `data/repro/cases_source/sphere_packing_gauss/proofs_premise_own.csv`, `data/repro/README.md`, `results/robustness/next_area_heldout/REPORT.md` |
| `appendix_drafts/two_judge.tex` | `results/robustness/two_judge/REPORT.md`, `results/rebuild/fig_reliability_context/panel_a.json`, `results/robustness/two_judge/summary.json`, `results/robustness/projects_compare/REPORT.md`, `data/repro/switches_a.json`, `results/robustness/routine_tactics/run.log` |
| `appendix_drafts/v17_arrival_transfer.tex` | `results/rebuild/arrival_baseline/REPORT.md`, `results/robustness/transition_structure/corpora.csv`, `results/rebuild/transfer_human_only/REPORT.md`, `results/reframe/retrieval/REPORT.md`, `results/robustness/retrieval_check/REPORT.md`, `results/rebuild/transfer/REPORT.md` |
| `appendix_drafts/v21_embedding_cells.tex` | `results/rebuild/embedding_cells/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/robustness/transition_structure/REPORT.md` |
| `figures/tab_contexts.tex` | `results/reframe/annotation_matrix/pairs.csv`, `results/reframe/tree_edges_contexts_de/summary.csv` |
| `sections/appendix.tex` | `results/robustness/grouped_ratio/REPORT.md`, `results/review2/coherence_checks/REPORT.md`, `results/rebuild/context_structure/REPORT.md`, `results/data_flow/REPORT.md`, `results/robustness/judge_free_agree/REPORT.md`, `data/repro/context_control/claude_manifest.json` |
| `sections/case_studies_appendix.tex` | `results/robustness/projects_compare/REPORT.md`, `results/robustness/transition_structure/REPORT.md`, `data/repro/cases_source/sphere_packing/proofs_premise_own.csv`, `results/ingest/ai-cases/analyses/stepfun-ai_step-5-preview/analysis_mixed/REPORT.md`, `results/reframe/annotation_matrix/pairs.csv`, `results/rebuild/transfer/REPORT.md` |
| `sections/confound.tex` | `results/review3/confound/REPORT.md`, `results/review3/calibration/REPORT.md`, `results/review3/confound/summary.json`, `data/repro/context_control/claude_manifest.json`, `results/robustness/transition_structure/REPORT.md` |
| `sections/dynamics_appendix.tex` | `results/robustness/area_dynamics/REPORT.md`, `results/robustness/home_model/REPORT.md`, `results/reframe/annotation_matrix/summary.json`, `results/robustness/projects_compare/summary.json`, `data/repro/cases_source/sphere_packing/proofs_premise_own.csv`, `results/robustness/suggest_eval/REPORT.md` |
| `sections/expert_appendix.tex` | `results/rebuild/blind_weighted/REPORT.md`, `results/reframe/second_raters/REPORT.md`, `results/reframe/blind_check/REPORT.md`, `results/calibration/expert/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/robustness/ppi_exact/REPORT.md` |
| `sections/formal.tex` | `configs/pilot.yaml`, `results/reframe/haiku_noise/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/error_persistence/run.log` |
| `sections/judges_ai_human.tex` | `results/gold_by_source/same_set.csv`, `results/review3/ai_vs_human/REPORT.md`, `results/robustness/case/REPORT.md`, `data/repro/context_control/claude_manifest.json`, `results/three_judges/three_judges.md`, `results/robustness/judge/REPORT.md` |
| `sections/lean_formal.tex` | `results/robustness/case/REPORT.md`, `formal/ProofAreas/Certificates.lean`, `results/robustness/routine_tactics/summary.json`, `results/ingest/ai-cases/analyses/nvidia_nemotron-3.5-super-vl-120b-a12b/analysis/ai_cases.json`, `data/repro/switches_a.json` |
| `sections/lemma_kinds_appendix.tex` | `results/robustness/lemma_kinds/REPORT.md` |
| `sections/main_full_appendix.tex` | `results/reframe/annotation_matrix/REPORT.md`, `results/reframe/annotation_matrix/pairs.csv`, `results/reframe/shift_joint/REPORT.md`, `results/reframe/tree_edges/REPORT.md`, `results/robustness/goal_tree/REPORT.md`, `results/reframe/tree_edges_contexts_de/README.md` |
| `sections/msm_appendix.tex` | `data/repro/significance.json`, `data/repro/pilot_msm/msm_report.json`, `results/robustness/projects_compare/REPORT.md`, `data/repro/pilot_msm/assignments.parquet`, `paper/snapshot/table_areas.tex`, `results/robustness/lemma_reuse/REPORT.md` |
| `sections/projects.tex` | `results/robustness/projects_compare/REPORT.md` |
| `sections/projects_like_appendix.tex` | `results/robustness/projects_compare/REPORT.md`, `results/reframe/annotation_matrix/REPORT.md`, `results/robustness/projects_compare/projects.csv`, `results/reframe/shift_joint/REPORT.md`, `results/reframe/sorry_scan/REPORT.md`, `results/robustness/area_dynamics/summary.json` |
| `sections/related_extended.tex` | `results/error_persistence/no_order_null.log` |
| `sections/retrieval_appendix.tex` | `results/robustness/retrieval_check/REPORT.md`, `results/reframe/retrieval/REPORT.md`, `results/data_flow/rebuilt.json`, `results/robustness/judge_switch/REPORT.md` |
| `sections/review_checks.tex` | `results/review2/bridge_lemmas/REPORT.md`, `results/review2/coherence_checks/REPORT.md`, `results/review2/context_free/REPORT.md`, `results/reframe/annotation_matrix/REPORT.md`, `results/review2/bridge_lemmas/summary.json`, `results/robustness/reviewer/REPORT.md` |
| `sections/search_appendix.tex` | `paper/numbers/haiku-search.tex`, `results/robustness/prover_bounds/summary.json`, `results/ingest/haiku-search/reports/pooled/report.json`, `paper/snapshot/results_macros.tex`, `results/rebuild/transfer/REPORT.md`, `results/robustness/lemma_reuse/bridges.csv` |
| `sections/step_embedding.tex` | `results/step-embed/README.md`, `results/step-embed/metrics.json` |
| `sections/suggest_appendix.tex` | `results/robustness/suggest_eval/REPORT.md`, `results/robustness/retrieval_check/REPORT.md`, `results/robustness/projects_compare/REPORT.md`, `results/reframe/tree_edges_contexts_de/haiku_D/REPORT.md`, `results/robustness/judge_switch/REPORT.md`, `results/robustness/move_bonus/REPORT.md` |
| `snapshot/table_projects.tex` | `paper/snapshot/table_projects.tex`, `results/review3/ai_vs_human/REPORT.md`, `results/cases/carleson/summary.json`, `results/cases/sphere_packing/summary.json`, `results/robustness/routine_tactics/run.log`, `results/cases/pnt/summary.json` |
| `snapshot/table_search.tex` | `paper/snapshot/table_search.tex`, `results/mac_overnight_b64/report/report.md` |
| `snapshot/table_switches.tex` | `paper/snapshot/table_switches.tex`, `results/rebuild/context_structure/REPORT.md` |

## Saved label sets that were paid for

| tag | saved copy | model and API |
|---|---|---|
| **J** | `data/repro/pilot_judge_labels.parquet` (steps in `data/repro/pilot_steps.parquet`) | Claude Haiku 5.5 and Sonnet 5.5, Anthropic Message Batches API |
| **G-API** | `data/repro/gold/api/` | Claude judges on the gold set, Anthropic API |
| **G-NIM** | `data/repro/gold/nim/`, `data/repro/pilot_judge_nim/` | GLM, Step, Nemotron, MiniMax, Mistral Large through NVIDIA's hosted API |
| **CJ** | `data/repro/case_labels/` | Claude and NVIDIA-hosted judges on the research repositories |
| **CC** | `data/repro/context_control/claude_labels.parquet` | Claude relabelling for the context control |

The local Qwen judge and the search model are free.

## Not reproducible from the repo

- The judge calls themselves (the label sets above), the gold-set labels made by hand, and the prover search runs: they are saved inputs, not recomputed.
- Needs the LeanDojo Benchmark 4 download (`scripts/fetch_data.sh`): the premise-label ratio on all of LeanDojo, the step-embedding figures and numbers, the full-data Markov model, the retrieval checks, and the move-bonus and suggestion evaluations.
- Needs a Hugging Face encoder: the encoder rows of the embedding-cells check.
- The search-path figure's per-attempt traces are not in the repository; the figure redraws from its saved summary.
- Classifier-based numbers can differ in the last digit between machines.

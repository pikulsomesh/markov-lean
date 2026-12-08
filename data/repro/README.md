# Saved inputs for the rebuild

Everything `python scripts/rebuild.py` (or `make rebuild`) reads, about 23 MB. With these files the analysis numbers and figures listed in `docs/provenance.md` come back without a single API call and without downloading LeanDojo. `SHA256SUMS` lists a checksum for every file; CI runs `sha256sum -c SHA256SUMS` before it rebuilds.

| file | rows | what it is | made by | read by stage |
|---|---|---|---|---|
| `pilot_steps.parquet` | 128,559 steps | the pilot sample: 8,423 LeanDojo Benchmark 4 proofs with 8+ steps, goal state before and after each tactic, file path, theorem name. Same table as `results/pilot3/judge/sample_steps.parquet` with the empty `true_area` column dropped | `markov-lean pilot` (configs/pilot.yaml) on LeanDojo train | confound, coherence_checks, bridge_lemmas, context_free, calibration |
| `pilot_judge_labels.parquet` | 267,785 labels | MSC 2020 top-level codes from the two Claude judges (Haiku 5.5 and Sonnet 5.5) for a sample of about 48 steps per proof, with confidence. Same as `results/pilot3/judge/labels.parquet` | `markov-lean judge` through the Anthropic Message Batches API; this is the paid label set (about $78, see `docs/data_card.md`) | as above |
| `premise_labels.parquet` | 259,580 steps | free area labels: the MSC areas of the Mathlib premises each tactic cites, in four variants (all, strict, glue, folder) | `markov-lean premise-labels` on LeanDojo train/val/test with premises | confound, bridge_lemmas, context_free; step_embed |
| `switches_a.json` | | the judge and macrostate switch tables of the pilot (headline switch rates, noise floor) | `markov-lean switches --run results/pilot3` | coherence_checks (reference values) |
| `significance.json` | | the pilot significance tests (NMI against the judges, permutation nulls) | `markov-lean significance --run results/pilot3` | coherence_checks |
| `ai_human_proofs.csv.gz` | 17,617 proofs | the per-proof table of the committed AI-versus-human run (`results/ai_human_source/proofs.csv.gz`): project, label source, length, switch rate and shuffled switch rate per proof | `python -m markov_lean.ai_human` (Dec 1 run) | ai_vs_human (`--proxy-proofs`) |
| `ai_human_source/` | 11 projects | the same per-proof source-proxy rows split into `<project>/proofs_premise.csv`, the input layout `ai_human` reads. They are cut from `ai_human_proofs.csv.gz` because `cases_source/` was re-extracted after Dec 1 (a few proofs more in some human projects) and no longer holds Navier-Stokes, Euler or RH; with this folder the rebuild matches the committed numbers exactly | split from `ai_human_proofs.csv.gz` | ai_human |
| `cases_source/` | | source-level case studies: per project `proofs_premise.csv`, `proofs_premise_own.csv` (premise label sequences per proof) and `report.json`, plus `summary.json` for all projects (Mathlib, PFR, PNT+, Carleson, sphere packing, sphere eversion, FLT-regular, APAP, sphere packing (Gauss)) | `python -m markov_lean.source_cases run` on the pinned project sources (`configs/cases/*.yaml`) | ai_vs_human |
| `mathlib_files.csv.gz` | 4,447 files | Mathlib at commit 29dcec074d (the commit LeanDojo Benchmark 4 traced): per file its import depth, transitive ancestors and dependents, direct importers, earliest copyright year, first git add date and line count | `python -m markov_lean.mathlib_meta` on a Mathlib clone (commands in its docstring) | lemma_reuse |

The AI-written Navier-Stokes and Euler cases are read from the committed `results/cases/{navier_stokes,euler}/csv/`.

Two stages need LeanDojo itself and are skipped unless you pass `--leandojo data/processed` after `scripts/fetch_data.sh` and `markov-lean build-data`: `msm_full_jump` (the full-data Markov model) and `step_embed`. The confound stage also adds one extra row (`premise_leandojo`) when LeanDojo is present.

What is not here, and why, is in `docs/provenance.md` (section "Not reproducible from the repo"): the judge calls themselves, the gold set, the case-study judge runs and the prover search runs.

Licences: the LeanDojo-derived tables (`pilot_steps`, `premise_labels`) carry goal states and tactics from LeanDojo Benchmark 4, whose licence is the one on its Zenodo record (not rechecked for this release), and from Mathlib (Apache-2.0). The case-study tables come from projects that are all Apache-2.0 (checked Dec 8, 2026). The labels themselves are this project's. See `docs/data_card.md`.

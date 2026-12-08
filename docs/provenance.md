# Provenance of every number, figure and table in the paper

This file maps each number, figure and table in `paper/` (in `main.tex` order) to the file and key it comes from, the module that wrote it, the inputs that module read, whether those inputs were bought from a paid API, and how to regenerate it. Paid label sets carry a tag: **J** (the Claude pilot judge labels), **G-API** (Claude judges on the gold set), **G-NIM** (other model families on the gold set and the pilot, through the NVIDIA NIM API), **CJ** (Claude judge labels on the case-study projects) and **CC** (the Claude context-control relabelling); everything else comes from LeanDojo, the project sources or local models. The last column says how to get the value back: `rebuild: <stage>` means `python scripts/rebuild.py` (also `make rebuild`) recomputes it from the saved inputs in `data/repro/` with no paid calls and writes it under `rebuild/<same relative path>`; `committed only`, `mac-results only` and `not reproducible from the repo` say where the only copy lives and why. Running `python scripts/rebuild.py --fast` and then `python scripts/check_numbers.py --rebuilt rebuild` checks the main numbers against `repro/expected.json`; the check ids in square brackets in the last column name the entries that cover a row.

Values "as printed" are from the committed `paper/main.pdf` (text extracted with `pdftotext`). A red dash in the PDF is written **dash**. Where `main.pdf` shows a figure or table from `paper/figures/preview/` (stamped "synthetic preview, not a result"), the row says **preview**: those panels hold made-up numbers.

**Where the files live.**
- Committed: tracked on `main`, plus `results/review2/{coherence_checks,context_free,bridge_lemmas}/` and the saved-input bundle `data/repro/`.
- Branch `mac-results`: the snapshot of the Mac's `results/` (one snapshot commit, "Mac results snapshot 2026-12-08-1020"). Read a file with `git show origin/mac-results:<path>`. Rows give these paths as `<path>` (branch `mac-results`).
- Not in the repo: outputs that exist only in a cloud results folder outside git. Rows give their repo-relative path and say "not in the repo".

**How macros reach the PDF.** Every `\res...` macro and every `\resultstable{table_*}` or `\maybefigure{...}` without a committed file comes from one build step, `markov-lean paper --results results --paper paper` (`src/markov_lean/paper.py`). It writes `paper/figures/results_macros.tex`, `paper/figures/table_*.tex` and `paper/figures/*.pdf`. None of these outputs is committed, and the snapshot on `mac-results` does not hold them either. Only `paper/figures/preview/` (synthetic previews and red dashes) and 8 real PDFs are committed (see Producers). In the table, "then paper" means this build step reads the upstream file named in the row.

**Paid-API label sets.**

| tag | file | model / API |
|---|---|---|
| **J** | `data/repro/pilot_judge_labels.parquet` (committed; the Mac original is `results/pilot3/judge/labels.parquet`, branch `mac-results`, identical to `results/pilot3/judge/run/labels.parquet`), with steps `data/repro/pilot_steps.parquet` (= `results/pilot3/judge/sample_steps.parquet` without the empty `true_area` column) | Claude Haiku 5.5 and Sonnet 5.5, Anthropic Message Batches API |
| **G-API** | `results/gold/api/labels.parquet` (branch `mac-results`) | Claude judges on the gold set, Anthropic API |
| **G-NIM** | `results/gold/nim/<org>/<model>/labels.parquet`, `results/pilot3/judge/nim/<model>/labels.parquet` (branch `mac-results`) | GLM, Step, Nemotron, MiniMax, Mistral Large via the NVIDIA NIM hosted API |
| **CJ** | `results/cases/<name>/api/labels.parquet`, `results/pfr/api/` (branch `mac-results`); also `results/ai_human/` (judge-label AI vs human, branch `mac-results`, not used by the text) | case-study judge labels, Claude |
| **CC** | `results/context_control/claude/labels.parquet` (branch `mac-results`) | context-control relabelling, Claude |

The Ollama Qwen judge (`results/gold/local/`, `results/pilot3/judge/local/`) and the search LLM (llama.cpp, Q4_K_M) are local and free.

**Shorthand.**
- S3 = `results/review3/confound/summary.json` (committed)
- CAL = `results/review3/calibration/summary.json` (committed)
- CC2 = `results/review2/coherence_checks/summary.json` (committed)
- CFR = `results/review2/context_free/summary.json` (committed)
- BL = `results/review2/bridge_lemmas/summary.json` (committed)
- SW = `data/repro/switches_a.json` (committed; byte-identical to `results/pilot3/switches/switches.json`, branch `mac-results`), keys `headline.<source>.<key>`
- SIG = `data/repro/significance.json` (committed; byte-identical to `results/pilot3/significance/significance.json`, branch `mac-results`)
- PR = `results/pilot3/pilot_report.json` (branch `mac-results`)
- TJ = `results/three_judges/three_judges.json` (branch `mac-results`)
- CTL = `results/context_control/claude/comparison.json` (branch `mac-results`), keys under `judges.consensus.ordered_vs_shuffled` (the file's `main_contrast`)
- CMP = `results/cases/compare.json` (branch `mac-results`), keys `vs_control.<name>.<stat>`

## 1. Provenance table (main.tex order)

### Abstract (`sections/abstract.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| abstract:6, intro:45, exp:35,98,135 | proofs with judge labels (`\resSwitchJudgeProofs`) | 7,781 | SW `headline.judge.n_proofs` = 7781 | `markov-lean switches --run results/pilot3`, then paper | J, `results/pilot3/msm/assignments.parquet` (branch `mac-results`) | yes, J | committed only |
| abstract:7, exp:14–17 | gold accuracy Haiku/Sonnet with CIs, family accuracy, majority (`\resGoldAcc*`, `\resGoldFamAcc*`, `\resGoldMajority`) | **dash** | `results/gold/accuracy/judge_accuracy.json` (branch `mac-results`) `judges.<judge>.strict.accuracy`/`accuracy_ci`, `.family.accuracy`, `.strict.majority_baseline_accuracy`. Would print Haiku 88.8 [86.1, 91.4], Sonnet 87.5 [84.6, 90.5], family 86.7 / 86.9, majority 40.8 (546 strict problems). See Gaps: paper only finds this folder when given `--accuracy results/gold/accuracy` | `markov-lean judge-accuracy`, then paper `--accuracy` | `data/gold/msc_gold.csv`, G-API | yes, G-API | mac-results only |
| abstract:10–13, intro:25–28, exp:51–57 | coherence ρ_wp (all3) and calibrated ρ (`\resCoherenceWP`, `\resCoherenceCal` + Lo/Hi) | 0.90 [0.87, 0.92]; 0.94 [0.90, 0.98] | S3 `matched["consensus@all3"].ratio_wp` 0.897 / `ratio_wp_ci`; `calibrated["judge/classifier@all3"].ratio` 0.937 / `ci` | `markov_lean.confound`, then paper (`CONFOUND_MACROS`) | J, premise labels, LeanDojo | yes, J | rebuild: confound [coherence_rho_wp_all3, coherence_rho_wp_all3_lo, coherence_rho_wp_all3_hi, calibrated_all3] |
| abstract:18, exp:194,211 | macrostate NMI vs judges (`\resMacroNMI`), gate threshold | 0.05; 0.15 | PR `eval.macrostates.nmi` 0.0500 (SIG `partitions.msm.nmi.value` 0.0505 also rounds to 0.05); threshold PR `eval.gate1.threshold` 0.15 and `configs/pilot.yaml` | `markov-lean pilot` (configs/pilot.yaml), then paper | LeanDojo train, J | yes, J | mac-results only |
| abstract:21 | search gains (`\resSearchGainMiniF`, `\resSearchClassifierGainMiniF`) | **dash** | `results/mac_overnight_b64/minif2f/<cond>/seed0/summary.jsonl` (branch `mac-results`); report `results/mac_overnight_b64/report/paired.csv`: area +0.8 [0.0, 2.0] points, classifier +0.4 [0.0, 1.2] | `markov-lean search-eval` (configs/search_eval_cpu_b64.yaml, then `_mac_classifier.yaml`), then paper `--search results/mac_overnight_b64` | miniF2F test, `results/pilot3/msm`, `results/pilot3/classifier_prior` (branch `mac-results`), local LLM | no | mac-results only |

### Intro (`sections/intro.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| intro:24 | share of proofs with a judge switch (`\resSwitchJudgeHas`) | 35.9 | SW `headline.judge.has_switch` 0.3587; CC2 reproduces it | as abstract:6 | as abstract:6 | yes, J | rebuild: coherence_checks [has_switch_consensus] |
| intro:25–28, 45 | coherence and calibrated ratio, proof count | as abstract | as abstract rows | as abstract | as abstract | yes, J | as abstract rows |

### Related (`sections/related.tex`)

No quantitative claims.

### Method (`sections/method.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| method (passim) | ≥8 steps, 48-step judge sample, ≤10 positions, five Jaccard bins, 10/5 cosine quantiles, SVD to 128, n∈{100,200,400}, m=10, gap ≥1.5, NMI ≥0.15 (line 117), 95% bootstrap (line 82) | as listed | `configs/pilot.yaml`, `configs/judge.yaml`, `configs/full.yaml`; confound defaults `max_lag=10`, `far_min=3` in `src/markov_lean/confound.py` | config | none | no | committed only (config) |
| method:27 | gold problems (`\resGoldProblems`) | **dash** | `results/gold/accuracy/judge_accuracy.json` (branch `mac-results`) `gold.status.strict + family` = 546 + 346 = 892 | as abstract:7 | gold set | yes, G-API | mac-results only |

### Experiments (`sections/experiments.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| exp:6–7; Table 1 `table_data` (exp:28) | proofs, steps (`\resNumProofs`, `\resNumSteps`); LeanDojo row 8,423 / 128,559; miniF2F test 244; other rows **dash** | 8,423; 128,559 | PR `data.n_proofs` 8423, `data.n_steps` 128559 (same in `results/pilot3/msm/msm_report.json`, branch `mac-results`); `results/real-labelfree/full/full_report.json` (not in the repo) overrides when present. Other rows: `<full>/project/summary.parquet` (not in the repo) | `markov-lean pilot` / `markov-lean full`, then paper `--full` | `data/leandojo/leandojo_{train,val,test}.parquet`, processed benchmark files | no | mac-results only |
| exp:13 | step-level κ between Claude judges (`\resJudgeKappa`) | 0.71 | PR `judge_agreement.step.kappa` 0.709; also `results/pilot3/agreement/judge_agreement.json` `step.pair_overlap[0].kappa` (branch `mac-results`) | `markov-lean pilot` / `markov-lean judge-agreement`, then paper | J | yes, J | mac-results only |
| exp:19 | Fleiss κ and number of judges (`\resThreeFleiss`, `\resThreeJudges`) | **dash** | TJ `agreement.step.common.fleiss_kappa` 0.724, `fleiss_kappa_ci95` [0.653, 0.784], `len(judges)` 3 (Haiku, Sonnet, GLM) | `markov_lean.three_judges`, then paper | J, G-NIM pilot labels, G-API, G-NIM gold | yes, J + G-API + G-NIM | mac-results only |
| exp:34–44; Table 2 `table_switches` (exp:141) judge rows | has-switch 35.9 [34.8, 37.0]; Markov 49.3; pooled 88.1; off-mode 10.7 / noise 14.7; rate 0.115 vs shuffle 0.162; noise floor has 0.769, rate 0.272, dwell 3.982, off 0.147 | as listed | SW judge: `has_switch`, `has_switch_ci95`, `has_switch_markov`, `has_switch_pooled`, `off_mode`, `off_mode_noise`, `switch_rate`, `switch_rate_shuffle`, noise-floor fields (all match) | as abstract:6 | as abstract:6 | yes, J | committed only; CC2 reproduces has-switch, rate and ε: rebuild: coherence_checks [has_switch_consensus, judge_switch_rate, noise_rate_epsilon] |
| Table 2 macrostate rows; exp:136 (`\resSwitchMacroProofs`) | macrostate switching | 8,423 and table cells | SW `headline.macrostate.*` | `markov-lean switches --run results/pilot3`, then paper | `results/pilot3/msm/assignments.parquet` (branch `mac-results`) | no | committed only |
| exp:106–109,133–136; Table 2 premise rows | premise rate 0.421 vs shuffle 0.431; 6,662 proofs; ≥8 steps; coverage 32.6% | as listed | `results/premise-switches/proofs_8plus/switches/train/switches.json` `headline.premise.*`; `coverage.json` (not in the repo) | `markov-lean premise-labels`, then paper | LeanDojo premises | no | not reproducible from the repo (outputs not committed; rerun `premise-labels` on LeanDojo) |
| exp:53 | permutation p and count | p = 0.0005, 2,000 permutations | S3 `permutation["consensus@all3"].p_one_sided` 0.0005, `n_perm` | confound | J | yes, J | rebuild: confound (full mode for 2,000 permutations) |
| exp:54–55 | classifier-label control; next-tactic control | 0.96 [0.93, 0.99]; 0.99 | S3 `matched["control:classifier@all3"].ratio_wp` 0.957 [0.927, 0.989]; `matched["control:tactic@all3"].ratio_wp` 0.990 | confound | J, steps | yes, J (classifier trained on J) | rebuild: confound [classifier_control_all3, tactic_control_all3, calibration_classifier_control] |
| exp:58 | per-judge ρ | Haiku 0.85, Sonnet 0.87 | S3 `matched["haiku@all3"]` 0.846, `matched["sonnet@all3"]` 0.865 | confound | J | yes, J | rebuild: confound [coherence_haiku_all3, coherence_sonnet_all3] |
| exp:60–62 | folders below 1; least-similar bin | 14 of 18 folders (p<0.05 Holm); Jaccard <0.25 bin 0.94 [0.92, 0.97] | S3 `folder_summary.holm_below_05` / `n`; `bins[0].ratio_wp` 0.940 [0.915, 0.967] | confound | J | yes, J | rebuild: confound [folders_holm_below_1, least_similar_bin] |
| exp:64 | cosine-only ρ (`\resCoherenceWPCos`) | 0.83 [0.80, 0.85] | S3 `matched["consensus"].ratio_wp` 0.826 | confound, then paper | J | yes, J | rebuild: confound [coherence_rho_wp_cosine] |
| exp:56–57 | calibrated ρ (`\resCoherenceCal`) | 0.94 [0.90, 0.98] | S3 `calibrated["judge/classifier@all3"]` | confound, then paper | J | yes, J | rebuild: confound [calibrated_all3] |
| exp:67–72 | simulation: bias −0.04 to −0.01; true effect 0.90–0.95; null 0.96–0.97; 74% false rejection | as listed | CAL `bias_at_tau.*.noise=0.02.rho_wp_all3` (−0.042, −0.009, −0.007); inversion `tau` 0.903–0.946; `null["argmax/noise=0"]` 0.957 and `null["argmax/noise=0.02"]` 0.973; `null["argmax/noise=0.02"].reject_perm_05` 0.74 | `markov_lean.confound_sim` | J (to fit the simulator) | yes, J | rebuild: calibration (full mode only, about 3.3 h) |
| exp:77–82 | context control (`\resCtlProofs`, `\resCtlOrdered`, `\resCtlShuffled`, `\resCtlMatchedShuffled` + CIs) | **dash** | CTL `proofs_compared` 265, `conditions.ordered.ratio` 0.74 [0.68, 0.80], `conditions.shuffled.ratio` 0.73 [0.67, 0.79], `content_matched.shuffled.matched_ratio` 0.84 [0.72, 1.05] (sample of 300 proofs; 265 labelled in both orders) | `markov_lean.context_control label` then `compare`, then paper | J, pilot steps, CC | yes, CC | mac-results only |
| exp:87, Fig. `confound.pdf` | confound figure | figure | `paper/figures/confound.pdf` (committed) | confound `--figures` | J | yes, J | rebuild: confound (to `rebuild/figures/confound.pdf`) |
| exp:90 | "10%" (noise) | 10% | narrative bound from the calibration ε grid {0, 0.02, 0.135}; no single key | none | none | no | not reproducible from the repo (hand-derived; no key) |
| exp:111–113 | premise/judge agreement; judge sequences through confusion | 60%; 0.99 | CFR `attenuation.premise.agreement` 0.597; `attenuation.premise.judge_through_premise_confusion` 0.989 | `markov_lean.context_free` | J, premise labels | yes, J | rebuild: context_free [premise_judge_agreement, judge_through_premise_confusion] |
| exp:106 (premise ρ_wp text) | premise areas ρ_wp | 1.02 [1.00, 1.04] | S3 `matched["premise_leandojo@all3"].ratio_wp` 1.017 [0.996, 1.039] | confound | premise labels, LeanDojo | no (premise path only) | rebuild: confound with `--leandojo data/processed` [premise_leandojo, optional] |
| exp:152–160 | case judge ratios; case vs control rates (`\resCase*`) | **dash** | `results/cases/<name>/switches/switches.json` and `results/pfr/switches/switches.json` `headline.judge.switch_rate / switch_rate_shuffle`: Sphere 0.74, PNT+ 0.69, PFR 0.69, Carleson 0.67; CMP `vs_control.<name>.switch_rate.difference`/`ci95`: Sphere +0.011 [−0.014, 0.037], PNT+ +0.007 [−0.011, 0.025], PFR +0.076 [0.053, 0.098] (all branch `mac-results`) | `markov-lean switches` on case judge labels (`scripts/after_case_judges.sh`), then paper | case `steps.parquet`, CJ | yes, CJ | mac-results only |
| exp:170–174; `table_ai_human` (jah:64); fig `ai_human` (jah:68) | AI vs human (`\resAIHPremiseAI/Human/Diff/P`), 90% CI inside ±0.05 | 0.96; 0.97; −0.010 [−0.034, +0.012]; p = 0.46; 90% CI [−0.030, 0.008] in ±0.05. Table 7 and Fig. 13 are **preview** | `results/ai_human_source/ai_human.json` `sources.premise_proxy.comparison.length_adjusted.{ai,human}.ratio`, `.ratio_difference(_ci95/_ci90)`, `.equivalent_within_margin`, `project_permutation.p_two_sided` (all match) | `markov_lean.ai_human`, then paper | `data/repro/cases_source/`, `data/repro/ai_human_proofs.csv.gz`, committed case CSVs | no | rebuild: ai_human [aih_ratio_ai, aih_ratio_human, aih_difference, aih_difference_ci90_lo, aih_difference_ci90_hi] |
| exp:182–183 | slowest timescale; failed checks (`\resSlowestTimescale`, `\resChecksFailed`) | 78.8; 3 | `results/real-labelfree/full/msm/msm_report.json` `timescales_steps[0]` 78.83; count of `checks.*.passed == False` (not in the repo). See Gaps: the pilot model on `mac-results` gives 735.8 | `markov-lean full`, then paper | LeanDojo | no | not reproducible from the repo (outputs not committed; rerun `markov-lean full` on LeanDojo) |
| exp:184 | occupancy of largest macrostate | 85.7% | `results/real-labelfree/macrostate_occupancy.json` `full.largest` 0.8572 (not in the repo) | `markov-lean full` + ad-hoc summary script | LeanDojo | no | not reproducible from the repo (outputs and summary script not committed) |
| exp:185 | largest-state share over 12 settings | 86–98% | `results/real-nonrev/README.md`, `stability/sweep.csv` reversible column 85.7–98.0% (not in the repo) | `markov-lean nonrev-check` + sweep script | real-labelfree features | no | not reproducible from the repo (outputs and sweep script not committed) |
| exp:186–188 | spectral gap; ARI across settings | 1.01–1.24; 0.06–0.29 | `results/real-labelfree/stability/stability_sweep.csv` `check_spectral_gap` 1.009–1.237; `ari_vs_reference` at k=200/400 0.057–0.287 (not in the repo) | stability refits (script not committed) | real-labelfree features | no | not reproducible from the repo (outputs and script not committed) |
| exp:189–190 | non-reversible fits differ by about 1.5 points; detailed balance never rejected | 1.5 points | `results/real-nonrev/README.md` (not in the repo) | `markov-lean nonrev-check` | real-labelfree/full | no | not reproducible from the repo (outputs not committed) |
| exp:192 | steps never leaving their microstate | 43% | `results/giant-state/README.md` (not in the repo) | `markov-lean full --config configs/full_jump.yaml` (seeds 0–2) + giant-state scripts | LeanDojo | no | not reproducible from the repo (README not committed; the seed-0 fit is rebuild: msm_full_jump, but the 43% summary is not computed there) |
| exp:195 | folder NMI (`\resFolderNMI`) | 0.56 | PR `eval.folder_baseline.nmi` 0.560; SIG `partitions.folder.nmi` 0.560 | `markov-lean pilot`, then paper | J | yes, J | mac-results only (SIG copy committed) |
| exp:197 | k-means NMI (`\resKmeansNMI`) | **dash** | `results/pilot3/robustness/baselines.csv` (`kmeans_steps`): never produced (the Mac log shows the robustness stage skipped) | `markov-lean robustness --pilot results/pilot3 --jobs 6`, then paper | J, pilot msm | yes, J | not reproducible from the repo (never run) |
| exp:198–199 | AMI giant-state vs default | 0.37–0.40 vs 0.10–0.18 | `results/giant-state/README.md` (`candidates_summary.csv`) (not in the repo) | giant-state sweep | J (AMI vs judges) | yes, J | not reproducible from the repo (outputs not committed) |
| exp:203–213; Fig. `fig:areas` = `judge_confusion` + `area_network`; `\resNetFlows`, `\resNetAreas`, `\resNetCoverage` | figure; 16 flows, 8 areas, 98% | left panel (`judge_confusion`) **preview**; right panel real but drawn over macrostates M1 to M10; 16; 8; 98% | paper `_flow`. The printed counts came from the macrostate fallback (`flow_areas` "macrostates (no judge labels yet)"), not from judge areas; see Gaps. With judge labels: `results/pilot3/judge/labels.parquet` merged with `results/pilot3/msm/assignments.parquet`; `judge_confusion` from the same labels (branch `mac-results`) | `markov-lean paper` (outputs not committed) | J, assignments | yes, J | mac-results only |

### Search (`sections/search.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| search:10,30,63 | 8 samples, temperature 1.0, top-p 0.95, depth 32, λ = 0.3 | as listed | `configs/search.yaml`, `configs/search_eval_cpu_b64.yaml`, `configs/search_eval_cpu_classifier.yaml` | config | none | no | committed only (config) |
| search:17–18,41–51,62 | expansions, wall time, seeds, problems, base/area/random/classifier solve rates, gains, CIs, p (`\resSearch*`) | **dash** | `results/mac_overnight_b64/minif2f/{lm,area_l0.3,random_l0.3,classifier_l0.3}/seed0/summary.jsonl`; report `results/mac_overnight_b64/report/{pass_at_k,paired}.csv` (branch `mac-results`): 64 expansions, 1200 s, 1 seed, 244 problems; LM 40.6%, area 41.4%, random 41.0%, classifier 41.0%; area vs LM +0.8 [0.0, 2.0], McNemar p 0.50; classifier vs LM +0.4 [0.0, 1.2], p 1.00 | `markov-lean search-eval`, then paper `--search results/mac_overnight_b64` | miniF2F test, `results/pilot3/msm`, `results/pilot3/classifier_prior` (branch `mac-results`), local LLM | no (local LLM) | mac-results only (rerun takes about 90 h on the Mac) |
| search:67, Table 3 `table_search` | search table | **dash** (all cells) | same | then paper | same | no | mac-results only |
| search:54–56 | earlier PutnamBench run, 12 expansions per problem, all conditions tie | 12 | `results/mac_overnight/report/pass_at_k.csv` and `paired.csv` (branch `mac-results`): budget 12 expansions, 180 s; PutnamBench 150 problems, LM / area / random all 1.3%, 0 discordant problems; runs in `results/mac_overnight/putnam/<cond>/seed0/` | `markov-lean search-eval --config configs/search_eval_cpu_overnight.yaml` | PutnamBench, `results/pilot3/msm`, local LLM | no | mac-results only |
| search (hardware) | Q4_K_M, 16 GB | as listed | hardware fact; `results/mac_overnight_b64/report/LOCAL_MODEL.txt` (branch `mac-results`) | none | none | no | committed only (text) |

### Discussion (`sections/discussion.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| disc:6 | coherence leaves 6–10% | 6–10% | derived: 1 − 0.94 (S3 calibrated) and 1 − 0.90 (S3 all3) | confound | J | yes, J | rebuild: confound (hand-derived from [calibrated_all3, coherence_rho_wp_all3]) |
| disc:8 | 29% fewer switches | 29% | derived: 1 − CC2 headline 0.71 | coherence_checks | J | yes, J | rebuild: coherence_checks (hand-derived from [shuffle_ratio_consensus]) |
| disc (text) | a third of steps (bridge Loss_0; premise coverage) | a third | BL `loss.goal.k0` 33.1%; premise coverage 32.6% | bridge_lemmas; premise-labels | premise labels, J | yes, J (bridge) | rebuild: bridge_lemmas [premise_loss_k0] |
| disc:36 | context-control proofs (`\resCtlProofs`) | **dash** | CTL `proofs_compared` 265 | as exp:77 | as exp:77 | yes, CC | mac-results only |
| disc:41 | cosine vs all3 ρ | 0.83; 0.90 | S3 as exp:64 and abstract | confound | J | yes, J | rebuild: confound [coherence_rho_wp_cosine, coherence_rho_wp_all3] |
| disc:47 | multi-goal share | 0.85% | CC2 multi-goal share 0.0085 | coherence_checks | J | yes, J | rebuild: coherence_checks |
| disc (judges) | GLM and Step pass, Nemotron and MiniMax fail | qualitative | TJ `judge_checks.<judge>.status`; see jah:9–11 | three_judges | G-API, G-NIM | yes, G-NIM | mac-results only |

### Statements (`sections/statements.tex`)

No quantitative claims.

### Appendix (`sections/appendix.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| app (repro) | 16 GB, 4-core | as listed | narrative | none | none | no | committed only (text) |
| app:24,60 | lag; macrostates (`\resLag`, `\resNumMacrostates`) | 1; 10 | `results/real-labelfree/full/msm/msm_report.json` `lag`, `n_macrostates` (not in the repo); `results/pilot3/msm/msm_report.json` (branch `mac-results`) gives the same 1 and 10 | `markov-lean full`, then paper | LeanDojo | no | mac-results only (pilot fit); full fit not in the repo |
| app:44–45 | null p-values (`\resNullRowP`, `\resNullProofP`, `\resNullWithinP`) | 0.001; **dash**; 0.918 | Row: SIG `shuffle_nulls.msm.global.p` 0.000999 (paper falls back to it when robustness is missing); Proof: `results/pilot3/robustness/robustness.json`, never produced; Within: SIG `shuffle_nulls.msm.within_proof.p` 0.918 | `markov-lean significance`; `markov-lean robustness` (not run), then paper | J, pilot msm | yes, J | Row, Within: committed only. Proof: not reproducible from the repo (never run) |
| app:49, Table 4 `table_areas` | macrostates NMI 0.05 [0.04, 0.06], ARI 0.00; folder 0.56 [0.55, 0.57], ARI 0.41 [0.39, 0.43]; null rows 0.00 (steps shuffled) and 0.05 (within-proof); other rows **dash** | as listed | SIG `partitions.msm.nmi` 0.0505 [0.0413, 0.0623], `.ari` −0.0004; `partitions.folder.nmi` 0.560 [0.555, 0.572], `.ari` 0.408 [0.391, 0.426]; `shuffle_nulls.msm.global.null_mean` 0.00086; `within_proof.null_mean` 0.0506. Other rows (random, namespace, k-means, AMI, synthetic) need `robustness/baselines.csv`, never produced | `markov-lean significance` (+ robustness), then paper | J | yes, J | filled rows: committed only; dash rows: not reproducible from the repo (never run) |
| app:54–75 | figures `implied_timescales`, `transition_matrix`, `chapman_kolmogorov_diagonal`, `chapman_kolmogorov` | figures | `results/real-labelfree/full/msm/{implied_timescales.csv, coarse_T.npy, ck_test.csv}` (not in the repo) | `markov-lean full`, then paper `_build_msm` | LeanDojo | no | not reproducible from the repo (outputs not committed) |
| app:92 | fig `switches` | **preview** | `results/pilot3/switches/switches.pdf` and `switches.csv`, `proofs.csv` (branch `mac-results`); not copied to `paper/figures/` | `markov-lean switches --run results/pilot3`, then paper | J, assignments | yes, J | mac-results only |
| app:106–111; fig `area_chord` | chord areas; coverage; "<1%" | 8; 100%; 1% | paper `_flow`. The printed figure labels its arcs M3 to M10 and Other: it was drawn from macrostate flows, not judge areas (see Gaps) | `markov-lean paper` | J, assignments (branch `mac-results`) | yes, J | mac-results only |

### Appendix: projects (`sections/projects.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| proj:22–35 | case premise rates, case vs control rates with CI and p, case judge ratios (`\resCase*`) | **dash** | Premise: `results/cases/{sphere_packing,pnt,carleson}/summary.json` and `results/pfr/summary.json` `switches.premise_area.switches_per_move`: Carleson 0.500, Sphere 0.560, PNT+ 0.497, PFR 0.446. Judge vs control: CMP `vs_control.<name>.switch_rate` with p: Sphere +0.011 (p 0.37), PNT+ +0.007 (p 0.45), PFR +0.076 (p 0.0005). Judge ratios as exp:152 (all branch `mac-results`) | case extraction, then `markov-lean switches` on case labels (`scripts/after_case_judges.sh`), then paper | case `steps.parquet` (branch `mac-results`; committed CSVs only for euler, navier_stokes, rh), CJ | yes, CJ (judge ratios); premise rates no | mac-results only |
| proj:48, `table_projects` | projects table (Table 5) | **dash** | same summaries and switch runs | then paper | same | yes, CJ | mac-results only |

### Appendix: review checks (`sections/review_checks.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| rc (coherence para) | headline ratio and variants: Haiku, Sonnet, tie-break, top-10 merge, coarse-6, single-goal | 0.71 [0.70, 0.72]; 0.72; 0.71; 0.69; 0.69; 0.70; 0.71 | CC2 `variants[*].result.ratio` (also `REPORT.md`, `variants.csv`) | `markov_lean.coherence_checks` | J | yes, J | rebuild: coherence_checks [shuffle_ratio_consensus] |
| rc | 17 folders in 0.62–0.75 (all 17 Holm); 32+ labelled steps 0.56 | as listed | CC2 by-folder and by-length | same | J | yes, J | rebuild: coherence_checks |
| rc:21–22 | half-excess lag; Sonnet | 1.96 [1.89, 2.08]; 1.92 | CC2 decay (`lag.csv`) | same | J | yes, J | rebuild: coherence_checks |
| rc:23–29 | Jaccard ≥0.75 vs <0.25; thinned; confidence filters | 0.32 [0.28, 0.35]; 1.07 [1.04, 1.10]; 0.88 [0.87, 0.89]; 0.79; 0.88 | CC2 bins, thin, confidence | same | J | yes, J | rebuild: coherence_checks |
| rc:30–32 | judges NMI and κ; folder vs single judge; macrostates | 0.62; 0.71; 0.45–0.49; 0.05 | CC2 agreement; macrostates from SIG | coherence_checks; significance | J | yes, J | rebuild: coherence_checks (macrostate value: committed only) |
| rc:33–35 | Sonnet proof label = consensus; folder-pool null | 79.5%; 0.545 vs 0.115 | CC2 0.795; CC2 `reproduction.headline.switch_rate_pooled` 0.5445 vs SW judge `switch_rate` | coherence_checks | J | yes, J | rebuild: coherence_checks [judge_switch_rate] |
| rc:37–39; fig `coherence_checks.pdf` | figure | figure | `paper/figures/coherence_checks.pdf` (committed) | coherence_checks | J | yes, J | rebuild: coherence_checks (to `rebuild/figures/`) |
| rc (context-free) | classifier accuracy (target) and file | 0.75 (0.52); 0.63 | CFR `classifier_scores.judge_full.accuracy` 0.746 and siblings | `markov_lean.context_free` | J, premise labels | yes, J | rebuild: context_free [classifier_accuracy_full] |
| rc | ratios on classifier/permuted labels; tactic truth; classifier; permuted | 0.69 [0.68, 0.70]; 0.67 [0.66, 0.68]; 0.71 [0.70, 0.72]; 0.98; 0.69; 0.68 | CFR `attenuation.*` | same | J | yes, J | rebuild: context_free [classifier_label_ratio] |
| rc | cosine; AUROC; decile doubling | 0.89 (0.893); 0.64 [0.63, 0.65]; 0.05 → 0.112 | CFR adjacent `cos_full`; `pairs.headline.auroc_within` 0.638 | same | J | yes, J | rebuild: context_free [pairs_auroc_within] |
| rc | agreement 0.89 vs 0.82; excess; bound | 0.030 [0.025, 0.036]; ≤0.021 | CFR fine `judge`; fine `clf_judge_target` | same | J | yes, J | rebuild: context_free |
| rc | ρ_cm for classifier, file, file-permuted, target and tactic-pred | 1.06 / 1.03; 0.99; 0.92 | CFR fine `clf_judge_full`, `clf_file_full`, `file_perm`, `target` 0.921, `tactic_pred` 0.915 | same | J | yes, J | rebuild: context_free |
| rc (iv) | judge through confusion; premise agreement | 0.90 / 0.98 (0.896 / 0.977); 60%; 0.99 | CFR `attenuation.premise.*` | same | J, premise labels | yes, J | rebuild: context_free [premise_judge_agreement, judge_through_premise_confusion] |
| rc:113–116; fig `context_free.pdf` | figure | figure | `paper/figures/context_free.pdf` (committed) | context_free | J | yes, J | rebuild: context_free |
| rc (bridge) | strict premise vs judge agreement; κ; high-confidence | 78.4%; κ 0.763; 92.8% at conf [0.8, 1.0) | BL `variants.strict.validation.judge_vs_premise.{accuracy,kappa}.est` | `markov_lean.bridge_lemmas` | premise labels, J | yes, J | rebuild: bridge_lemmas [strict_premise_judge_agreement, strict_premise_judge_kappa] |
| rc | cross-area premises (stay); conservative | 30.8% [29.5, 32.2]; 19.7% | BL `stay` | same | same | yes, J | rebuild: bridge_lemmas |
| rc | Loss k=0 / k=3 (goal); file_area | 33.1% / 13.6%; 33.2% / 14.9% | BL `variants.strict.retrieval.goal`, `.file_area` | same | same | yes, J | rebuild: bridge_lemmas [premise_loss_k0] |
| rc | odds ratio; lift | 7.34 [6.37, 8.58] (`all_pairs`); 2.74 [2.33, 3.16]; 17.8% | BL `variants.strict.coupling.*` | same | same | yes, J | rebuild: bridge_lemmas [coupling_odds_ratio] |
| rc | premise vs judge ratio | 0.983 [0.969, 0.998]; 0.908 [0.885, 0.931] | BL | same | same | yes, J | rebuild: bridge_lemmas |
| rc | Gini; lemmas for 50% | 0.830 vs null 0.667; 421 | BL `variants.strict.concentration.cross.gini`; `top_bridge_lemmas.csv` | same | premise labels | no | rebuild: bridge_lemmas [bridge_gini] |
| rc:176–179; fig `bridge_lemmas.pdf` | figure | figure | `paper/figures/bridge_lemmas.pdf` (committed) | bridge_lemmas | premise, J | yes, J | rebuild: bridge_lemmas |
| rc:95–104 (Ctl) | context-control macros (`\resCtlProofs`, `\resCtlSteps`, `\resCtlOrdered`, `\resCtlShuffled`, `\resCtlMatchedOrdered`, `\resCtlMatchedShuffled`) | **dash** | CTL: 265 proofs, 2,978 steps, ordered 0.74 [0.68, 0.80], shuffled 0.73 [0.67, 0.79], matched ordered 0.81, matched shuffled 0.84 [0.72, 1.05] | as exp:77 | as exp:77 | yes, CC | mac-results only |

### Appendix: confound (`sections/confound.tex`; source comment at line 4 names S3)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| conf (naive) | naive ratio, least-similar bin | 1.07 | S3 `bins[0].naive_ratio` 1.070 | confound | J | yes, J | rebuild: confound [naive_ratio_least_similar_bin] |
| conf (bins) | per-bin ρ_wp; permutation p | 0.94 [0.92, 0.97], 0.83, 0.80, 0.61, 0.86; p ≤ 0.001 | S3 `bins[*].ratio_wp`, `perm_p` (`bins.csv`) | confound | J | yes, J | rebuild: confound [least_similar_bin] |
| conf (headline) | cosine-only; all3 | 0.83 [0.80, 0.85]; 0.90 [0.87, 0.92] | S3 `matched["consensus"]`, `matched["consensus@all3"]` | confound | J | yes, J | rebuild: confound [coherence_rho_wp_cosine, coherence_rho_wp_all3] |
| conf (null) | permutation null | 1.000 [0.977, 1.022] | S3 `permutation["consensus"].null_mean/null_q` (cosine cells). See Gaps: the all3 null is [0.977, 1.024] | confound | J | yes, J | rebuild: confound |
| conf | coverage; classifier accuracy | 45–47%; 74% | S3 coverage all3 0.445, consensus 0.474; `classifier_accuracy` 0.743 | confound | J | yes, J | rebuild: confound (classifier skipped in `--fast`) |
| conf | controls: classifier; tactic; classifier pooled | 0.98 [0.95, 1.01]; 0.98 [0.98, 0.99]; 1.09 | S3 `matched["control:classifier"]` 0.979 [0.950, 1.010]; `["control:tactic"]` 0.983 [0.976, 0.990]; `["control:classifier"].ratio_pooled` | confound | J | yes, J | rebuild: confound |
| conf | calibrated all3 / headline; tactic-calibrated; 22% | 0.94 [0.90, 0.98]; 0.84; 0.91 [0.88, 0.93]; 22% = 1 − 0.78 | S3 `calibrated["judge/classifier@all3"]`, `["judge/classifier"]`, `["judge/tactic@all3"]`; `matched["consensus"].ratio_pooled` 0.78 | confound | J | yes, J | rebuild: confound [calibrated_all3, coherence_pooled_cosine] |
| conf | per-judge (cosine; all3) | 0.805 / 0.828; 0.846 / 0.865 | S3 `matched["haiku"]`, `["sonnet"]`, `@all3` | confound | J | yes, J | rebuild: confound [coherence_haiku_all3, coherence_sonnet_all3] |
| conf | length bands | 0.81–0.85 | S3 length bands | confound | J | yes, J | rebuild: confound |
| conf | structural; core; low-Jaccard | 0.885 [0.852, 0.920]; 0.934 [0.888, 0.983]; 0.909 [0.869, 0.950] | S3 `matched["real_moves:structural"]` and siblings | confound | J | yes, J | rebuild: confound [structural_moves] |
| conf | folders below 1; Holm; leave-one-folder-out | 17 / 18; 14; 0.818–0.829 | S3 `folder_summary`, `lofo` | confound | J | yes, J | rebuild: confound [folders_holm_below_1] |
| conf:60–66 | regression: standardised effects; odds ratios; proofs; bootstraps | 0.830 [0.809, 0.856]; 0.871 [0.851, 0.889]; 1.23 / 1.28 / 1.39; 2,763; 200 | S3 `regression` (`regression.csv`): ORs 1.232 / 1.276 / 1.393, `n_proofs` 2763, `n_boot` 200 | confound (`--n-boot-reg 200`; originally finished with `--regression-only`) | J | yes, J | rebuild: confound, full mode (regression skipped in `--fast`) [regression_standardised] |
| conf:68–72 | premise ρ: pilot; LeanDojo; proofs; coverage | 1.00 [0.97, 1.02] (0.997 [0.974, 1.019]); 1.01 [0.99, 1.03] (1.007 [0.988, 1.028]); 16,298; 21% | S3 `matched["premise_pilot"]`, `["premise_leandojo"]`, `proofs_with_2plus_labels`, coverage 0.212 | confound | premise labels, LeanDojo | no | rebuild: confound; LeanDojo values need `--leandojo data/processed` [premise_pilot, premise_leandojo] |
| conf:76–109 (calibration, source comment line 76) | 8 γ values, ε ∈ {0, 0.02, 0.135}; 100 reps; 200 permutations | as listed | CAL `settings` | `markov_lean.confound_sim` | J | yes, J | rebuild: calibration (full mode only) |
| conf (calib) | null ratio sampled/argmax/target (noise 0.02); argmax noise 0 | 0.994 / 0.973 / 1.003; 0.957 | CAL `null[*]` | same | J | yes, J | rebuild: calibration |
| conf (calib) | false rejections | 0.14 / 0.74 / 0.00 | CAL `null[*].reject_perm_05` | same | J | yes, J | rebuild: calibration |
| conf (calib) | bias of ρ_wp all3; target headline | −0.009 / −0.042 / −0.007; −0.068 | CAL `bias_at_tau.*.rho_wp_all3` | same | J | yes, J | rebuild: calibration |
| conf (calib) | pooled headline bias; shuffle bias | +0.033 / +0.040 / −0.083; −0.077 / −0.250 / −0.311 | CAL `bias_at_tau.*.pooled_headline`, `.shuffle` | same | J | yes, J | rebuild: calibration |
| conf (calib) | inversion τ | 0.905 / 0.934 / 0.903; 0.946 | CAL inversion `tau` | same | J | yes, J | rebuild: calibration |
| conf (calib) | calibrated all3 bias | −0.003; +0.032 / +0.033 | CAL `calibrated_all3` | same | J | yes, J | rebuild: calibration |
| conf (calib) | classifier control in the simulator | 0.957 | CAL `classifier_control.rho_wp_all3` 0.957 | same | J | yes, J | rebuild: calibration [calibration_classifier_control] |
| conf:111–113; fig `confound_calibration.pdf` | figure | figure | `paper/figures/confound_calibration.pdf` (committed) | confound_sim | J | yes, J | rebuild: calibration |

### Appendix: judges and AI vs human (`sections/judges_ai_human.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| jah:9–11 | gold problems; accuracy of Haiku, GLM, Step, Nemotron, MiniMax | 176; 83.0%; 83.5%; 83.0%; 78.4%; 73.3% (hand-typed) | TJ `third_judge.gold_problems_matched` 176, `third_judge.best_claude_gold_accuracy` 0.830 (Haiku on the same 176; also `results/gold/accuracy_nim_same176/judge_accuracy.json` `judges.claude-haiku-5-5.strict.accuracy` 0.830); TJ `gold.judges["nim/z-ai/glm-5.3-flash"].strict.accuracy` 0.835, `["nim/stepfun-ai/step-5-preview"]` 0.830, `["nim/nvidia/nemotron-3.5-super-vl-120b-a12b"]` 0.784, `["nim/minimaxai/minimax-m3.1-flash"]` 0.733. All five match | `markov_lean.three_judges` (and `markov-lean judge-accuracy --out results/gold/accuracy_nim_same176`) | gold set, G-API, G-NIM | yes, G-API (Haiku) + G-NIM (GLM, Step, Nemotron, MiniMax) | mac-results only |
| jah:38–49; `table_three_judges` (Table 6); fig `three_judges` (Fig. 12) | pairwise κ, Fleiss κ, gold accuracy | Table 6 **preview** (dashes); Fig. 12 **preview**, prints "Fleiss 0.74" | TJ: step Fleiss 0.724 [0.653, 0.784] on 1,365 steps in 96 proofs; pairwise κ Haiku–Sonnet 0.754, Haiku–GLM 0.681, Sonnet–GLM 0.737; proof Fleiss 0.815; gold accuracy as jah:9–11 | `markov_lean.three_judges`, then paper | J, G-NIM pilot labels, G-API, G-NIM gold | yes, J + G-API + G-NIM | mac-results only |
| jah (text after table) | Fleiss over all judges; κ between the Claude judges | – judges, – [–, –]; 0.71 | TJ as above (3 judges, 0.72 [0.65, 0.78]); 0.71 = PR `judge_agreement.step.kappa` 0.709 | as above | as above | yes | mac-results only |
| jah:26 | parent–child pairs: NS, Euler vs pilot | 14.6%, 18.0% vs 1.8% | `results/review3/ai_vs_human/REPORT.md` ("extraction artefact"), from `ai_cases.containers`; `ai_cases.json` | `markov_lean.ai_cases run` | committed case CSVs, `data/repro/cases_source/`, pilot steps | no | rebuild: ai_vs_human |
| jah:29–30 | no-nesting premise ratio NS and Euler; human range | 0.95 (0.948, 0.954); 0.93–1.01 (0.935–1.007) | `results/review3/ai_vs_human/comparison.csv` rows "exact_denested / premise" column `switch_ratio_shuffle`; human source-proxy rows | same | same | no | rebuild: ai_vs_human, drifts with current code (Gaps item 14) [ns_denested_shuffle_ratio, euler_denested_shuffle_ratio] |
| jah:33–34 | ρ_wp premise, no nesting | 0.90 [0.87, 0.94] NS (0.904 [0.867, 0.940]); 0.95 [0.90, 1.01] Euler (0.952 [0.896, 1.005]); vs 1.02 | `comparison.csv` `rho_wp_all3`; 1.02 from S3 `premise_leandojo` | same; confound | same | no | rebuild: ai_vs_human (after confound), drifts with current code (Gaps item 14) [ns_denested_rho_wp, euler_denested_rho_wp] |
| jah:57–68; `table_ai_human` (Table 7), fig `ai_human` (Fig. 13) | AI vs human table and figure | **preview** (both) | `results/ai_human_source/ai_human.json` | `markov_lean.ai_human`, then paper (the stage also writes the figure to `rebuild/figures/`) | as exp:170 | no | rebuild: ai_human |
| jah:77–79; fig `ai_vs_human.pdf` (Fig. 14) | figure | figure | `paper/figures/ai_vs_human.pdf` (committed) | ai_cases | same | no | rebuild: ai_vs_human |

### Appendix: step embedding (`sections/step_embedding.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| se:6–8 | sample size | 60,601 steps; 4,000 proofs; 1,609 files; 29 areas | `results/step-embed/metrics.json` `n_steps`, `n_proofs`, `n_files`, `n_areas` | `markov_lean.step_embed` (needs umap-learn) | LeanDojo, premise labels, full_jump assignments | no | rebuild: step_embed (needs `--leandojo data/processed`) |
| se:17–19 | goal-state purity vs shuffle; tactic purity | 68% vs 6%; 15% | `views.goal_state.purity` 0.677 / shuffle 0.064; `tactic.purity` 0.149 | same | same | no | rebuild: step_embed [step_embed_goal_purity, optional] |
| se:20–21 | subfields 28 and 26 | 47% vs 18%; 65% vs 25% | subfields 28: 0.472 / 0.183; 26: 0.654 / 0.250 | same | same | no | rebuild: step_embed |
| se:22–24 | moves: consecutive, random pair, switch, stay | 0.14; 0.90; 0.13; 0.11 | `goal_and_target.moves.*` 0.141, 0.905, 0.130, 0.109 | same | same | no | rebuild: step_embed |
| se:25 | traced proof: seven areas in 18 steps | 7; 18 | only `results/step-embed/README.md` (traced proof `spectrum.exp_mem_exp`), not in `metrics.json` | same | same | no | committed only (README text; the stage does not write it to a key) |
| se:29–30 | k-means NMI goal+target, goal state; MSM microstate NMI | 0.34; 0.51; 0.43 | `kmeans100_nmi` 0.336, 0.508; `msm_microstate_nmi` 0.433 | same | same | no | rebuild: step_embed after msm_full_jump [step_embed_kmeans_nmi, optional] |
| se:32–48; figs `step_embedding.pdf`, `step_embedding_subfields.pdf` | figures | figures | committed in `paper/figures/` | same | same | no | rebuild: step_embed |

### Appendix: formal (`sections/formal.tex`)

| paper location | claim | value as printed | output file + key | producer | inputs | paid API? | regenerate |
|---|---|---|---|---|---|---|---|
| formal:175 | judge disagreement ε | 0.147 | SW judge noise-floor ε 0.1475; CC2 `reproduction.noise_rate` 0.1475 | `markov-lean switches`; coherence_checks | J | yes, J | rebuild: coherence_checks [noise_rate_epsilon] |
| formal:176 | c ≈ 2ε − ε² | 0.27 | derived; matches noise-floor rate 0.272 (Table 2) | none | none | yes, J | committed only (derived) |
| formal (passim) | d = 128, T = 0.1, gap 1.5, NMI 0.15 | as listed | configs (`configs/pilot.yaml`, `configs/full.yaml`) | config | none | no | committed only (config) |
| formal:250 | detectable gain for n = 244 at δ = 0.10 | 5.7 points | `results/review2/search_power/power.json` `[1].mde_normal` 0.0567 (n = 244, discordance 0.10) (not in the repo); 244 = miniF2F test | ad-hoc script; no module or CLI recorded | none (pure simulation) | no | not reproducible from the repo (script and output not committed) |

`sections/case_studies.tex` is not `\input` by main.tex or appendix.tex (orphaned). It holds config numbers only (0.7, 4–14, 80%) and is not tabulated.

## 2. Producers

Status values:
- **committed**: tracked on `main`, or in the working tree as listed in the intro.
- **mac-results**: in the snapshot on branch `mac-results` only.
- **not in the repo**: in a cloud results folder outside git only.
- **rebuild stage**: regenerated by `python scripts/rebuild.py` into `rebuild/<same relative path>` (figures into `rebuild/figures/`).

| output folder | command | inputs | run time | status | rebuild stage |
|---|---|---|---|---|---|
| `paper/figures/results_macros.tex`, `table_*.tex`, generated `*.pdf` | `markov-lean paper --results results --paper paper` (add `--accuracy results/gold/accuracy --search results/mac_overnight_b64` for the Mac layout) | every folder below | seconds | not committed and not on `mac-results` (the Mac log marks the step done, but its outputs were not snapshotted); only `preview/` committed | none |
| `paper/figures/{ai_vs_human, bridge_lemmas, coherence_checks, confound, confound_calibration, context_free, step_embedding, step_embedding_subfields}.pdf` | written by the producing modules with `--figures paper/figures` | see rows | n/a | committed | ai_vs_human, bridge_lemmas, coherence_checks, confound, calibration, context_free, step_embed |
| `data/repro/` | copies of the inputs below (see intro) | n/a | n/a | committed | input to every stage |
| `results/pilot3/` (`pilot_report.json`, `msm/`, `judge/labels.parquet`, `judge/sample_steps.parquet`, `judge/nim/`, `judge/local/`, `agreement/`, `bridges/`, `classifier_prior/`) | `markov-lean pilot` (configs/pilot.yaml) + Claude judging (Anthropic Batches) + `scripts/after_judges.sh` | LeanDojo train | unknown | mac-results; J and steps also in `data/repro/` | none |
| `results/pilot3/significance` | `markov-lean significance --run results/pilot3` | J, pilot msm | unknown | mac-results; copy `data/repro/significance.json` committed | none (input to coherence_checks) |
| `results/pilot3/switches` | `markov-lean switches --run results/pilot3` | J, assignments | unknown | mac-results; copy `data/repro/switches_a.json` committed | none (headline reproduced by coherence_checks) |
| `results/pilot3/agreement` | `markov-lean judge-agreement --run results/pilot3` | J, local Qwen labels | unknown | mac-results | none |
| `results/pilot3/robustness` | `markov-lean robustness --pilot results/pilot3 --jobs 6` | pilot msm, J | unknown | never produced (`results/pilot3/.after_judges/after_judges.log` on `mac-results`: "skipped (add --robustness)") | none |
| `results/gold/{api, nim, local, accuracy, accuracy_nim, accuracy_nim_same176, accuracy_test}` | `markov-lean gold-set steps --strict-only`; `markov-lean nim-judge label`; `markov-lean judge-accuracy --labels <label sets> --out results/gold/accuracy` (and `_nim`, `_nim_same176`, `_test`) | `data/gold/msc_gold.csv`; G-API, G-NIM | unknown | mac-results | none |
| `results/three_judges` | `python -m markov_lean.three_judges --run results/pilot3 --gold-labels results/gold/api/labels.parquet results/gold/nim` | J, G-NIM, gold | unknown | mac-results | none |
| `results/context_control/claude` | `python -m markov_lean.context_control label --run results/pilot3 --proofs 300`; `python -m markov_lean.context_control compare --out results/context_control/claude` (`scripts/claude_context_control.sh`) | pilot steps; CC | unknown | mac-results (also free NIM and Qwen variants under `results/context_control/`) | none |
| `results/mac_overnight_b64/` (miniF2F, 4 conditions, 64 expansions) | `CONFIG=configs/search_eval_cpu_b64.yaml OUT=results/mac_overnight_b64 scripts/mac_overnight.sh`, then the same with `configs/search_eval_cpu_classifier.yaml` and `CONDITIONS=classifier_l0.3`; report by `markov-lean search-report` | miniF2F test, `results/pilot3/msm`, `results/pilot3/classifier_prior`, local LLM | about 90 h by the config's estimate; the classifier run was capped at 60 h | mac-results | none |
| `results/mac_overnight/` (miniF2F + PutnamBench, 3 conditions, 12 expansions) | `CONFIG=configs/search_eval_cpu_overnight.yaml OUT=results/mac_overnight scripts/mac_overnight.sh` | miniF2F test, PutnamBench, `results/pilot3/msm`, local LLM | logs Nov 25–27 | mac-results | none |
| `results/cases/<name>/` for sphere_packing, pnt, carleson (`steps.parquet`, `summary.json`, `api/`, `switches/`), `results/cases/compare.json`, `results/pfr/` | case extraction (`scripts/case_extract.sh`, `scripts/pfr_extract.sh`) + Claude judges + `markov-lean switches` (`scripts/after_case_judges.sh`) | case steps; CJ | unknown | mac-results | none |
| `results/cases/{euler, navier_stokes, rh}/` (`csv/`, `state/`, `summary.json`) | `python -m markov_lean.case_study` (CI extraction) | project sources | unknown | committed (their `api/`, `switches/`, `judge_sample/` are mac-results) | input to ai_vs_human, ai_human |
| `results/cases/source/` | `python -m markov_lean.source_cases run --mathlib <path to mathlib4>` | project sources, Mathlib | unknown | copy `data/repro/cases_source/` committed (without the steps and labels parquet) | input to ai_vs_human, ai_human |
| `results/ai_human/` (judge and premise sources) | `python -m markov_lean.ai_human` on judge labels | CJ | unknown | mac-results; not used by the text (see Gaps) | none |
| `results/real-labelfree/` (full, full_min2, stability, macrostate_occupancy.json) | `markov-lean full` (configs/full.yaml) + stability refits (scripts not committed) | `data/leandojo/leandojo_{train,val,test}.parquet` | full 75 s; full_min2 211 s | not in the repo | none |
| `results/real-nonrev/` | `markov-lean nonrev-check` (+ scripts not committed) | real-labelfree | unknown | not in the repo | none |
| `results/giant-state/` (full_jump, sweep) | `markov-lean full --config configs/full_jump.yaml` (seeds 0–2) + scripts not committed | LeanDojo | unknown | not in the repo | msm_full_jump (seed-0 fit only, to `rebuild/giant-state/full_jump`) |
| `results/real-switches/` | `markov-lean switches --run results/real-labelfree/full --sources macrostate` | real-labelfree | unknown | not in the repo | none |
| `results/premise-switches/` (all_proofs, proofs_8plus) | `markov-lean premise-labels --steps data/leandojo/leandojo_{train,val,test}.parquet --out results/premise-switches/all_proofs`; same with `--min-switch-steps 8 --out results/premise-switches/proofs_8plus` | LeanDojo premises | about 3 min each | `all_proofs/labels.parquet` committed as `data/repro/premise_labels.parquet`; the rest not in the repo | none (labels are an input) |
| `results/review2/coherence_checks` | `python -m markov_lean.coherence_checks --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet --reference data/repro/switches_a.json --significance data/repro/significance.json --out results/review2/coherence_checks` | J | 127 s | committed | coherence_checks |
| `results/review2/context_free` | `python -m markov_lean.context_free --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet --premise data/repro/premise_labels.parquet --out results/review2/context_free` | J, premise labels | 17.1 min | committed | context_free |
| `results/review2/bridge_lemmas` | `python -m markov_lean.bridge_lemmas --premise data/repro/premise_labels.parquet --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet --out results/review2/bridge_lemmas` | premise labels, J | 55 s | committed | bridge_lemmas |
| `results/review2/search_power` | no module (ad-hoc simulation, 4,000 draws) | none | unknown | not in the repo | none |
| `results/review3/confound` | `python -m markov_lean.confound --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet --premise data/repro/premise_labels.parquet --leandojo data/processed --out results/review3/confound --figures paper/figures --n-boot 2000 --n-perm 2000 --n-boot-reg 200` | J, premise labels, LeanDojo | about 6 min + about 13 min regression (summary `seconds` 1120) | committed (README, REPORT, bins, matched, regression, summary); pdf/png/npy not in the repo except `paper/figures/confound.pdf` | confound |
| `results/review3/calibration` | `python -m markov_lean.confound_sim --reps 100 --jobs 4 --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet --out results/review3/calibration` | J | 11,840 s (about 3.3 h) | committed (REPORT, grid.csv, summary.json) | calibration (full mode only) |
| `results/review3/ai_vs_human` | `python -m markov_lean.ai_cases run --case results/cases/navier_stokes/csv --case results/cases/euler/csv --human data/repro/cases_source --proxy-proofs data/repro/ai_human_proofs.csv.gz --work <scratch dir> --out results/review3/ai_vs_human --denest --rho` | committed case CSVs, `data/repro/cases_source/` | about 3 min | committed (REPORT, ai_cases.json, by_length, comparison) | ai_vs_human (after confound) |
| `results/ai_human_source` | `python -m markov_lean.ai_human --cases results/cases --source data/repro/ai_human_source --out results/ai_human_source` (the per-project source-proxy tables of the Dec 1 run; `results/cases/source/` was re-extracted later and no longer holds Navier-Stokes, Euler or RH) | `data/repro/cases_source/`, committed case CSVs | about 2 min | committed (README, ai_human.json, ai_human.md, projects.csv); `proofs.csv.gz` committed as `data/repro/ai_human_proofs.csv.gz` | ai_human |
| `results/step-embed` | `python -m markov_lean.step_embed --steps data/processed/leandojo_train.parquet --labels data/repro/premise_labels.parquet --assignments <full_jump fit>/msm/assignments.parquet --out results/step-embed --figures paper/figures` | LeanDojo, premise labels, full_jump | about 15 min | committed (README, metrics.json) | step_embed (after msm_full_jump; needs `--leandojo data/processed`) |
| `data/leandojo`, `data/processed` | `scripts/fetch_data.sh` | LeanDojo release | n/a | not in the repo (download) | input to msm_full_jump, step_embed, confound (LeanDojo part) |

Added after this table was drawn up (Dec 8, from the robustness work merged to `main`): `results/robustness/headline/` (`python -m markov_lean.headline_checks --labels ... --steps ... --out results/robustness/headline`; the specification curve with median 0.849 and 99.8% of specs below 1, and the Mantel-Haenszel odds ratio 0.789) is rebuilt by stage `headline_checks` [spec_curve_median, spec_curve_share_below_1, headline_mh_odds_ratio]. `results/robustness/{judge,reviewer,case}/` need the gold and context-control labels (branch `mac-results`), LeanDojo, or the case judge labels, so the rebuild does not run them.

## 3. Gaps

### Untraceable or hand-derived numbers

1. **5.7 points** (formal.tex:250): `results/review2/search_power/power.json` holds the value, but no module or CLI produced it and neither the script nor the output is in the repo. The Mac search runs also show that the assumed discordance of 10% is far above what was observed (0.4–0.8% in `results/mac_overnight_b64/report/detectable.csv`, branch `mac-results`), so the paper's own runs could not detect any gain at that budget.
2. **"seven areas in 18 steps"** (step_embedding.tex:25): only in `results/step-embed/README.md`, not in `metrics.json`; the step_embed stage does not write it to a key.
3. The **"10%"** (experiments.tex:90) and **"6–10%" / "29%" / "22%"** values are derived by hand from other keys. They agree with their keys but have no key of their own.
4. The **context_free** CLI was reconstructed (the module docstring shows `...`). The rebuild stage now gives a working command line.
5. **MSM full-fit numbers** (78.8 steps, 85.7%, 86–98%, gap 1.01–1.24, ARI 0.06–0.29, 1.5 points, 43%, AMI 0.37–0.40, and the four MSM appendix figures): their outputs and the stability, non-reversible and giant-state summary scripts are not in the repo. Only the seed-0 `full_jump` fit is a rebuild stage (msm_full_jump), and it does not write these summaries.
6. **Premise rows of Table 2** (6,662 proofs, 0.421 vs 0.431, 32.6% coverage): `results/premise-switches/proofs_8plus/` is not in the repo; only the all-proofs labels are (`data/repro/premise_labels.parquet`).

### Source exists only on branch `mac-results`

These are resolved (the files exist and match the printed values where the PDF prints one) but are not regenerated by the rebuild, because they need paid labels or Mac-only runs:

1. `results/pilot3/pilot_report.json`: `\resMacroNMI` (0.0500), `\resFolderNMI` (0.560), `\resJudgeKappa` (0.709), `\resNumProofs`/`\resNumSteps`, gate threshold. SIG and `data/repro/switches_a.json` carry committed copies of the NMI and switching values.
2. Gold and three-judge outputs (`results/gold/accuracy*/`, `results/three_judges/`): `\resGold*`, `\resThree*`, Table 6, Fig. 12, and the hand-typed jah:9–11 accuracies (all five match).
3. `results/context_control/claude/comparison.json`: `\resCtl*`.
4. `results/mac_overnight_b64/` and `results/mac_overnight/`: every `\resSearch*`, Table 3, and the "12 expansions on PutnamBench" sentence (now traced to `results/mac_overnight/report/`).
5. Case judge runs (`results/cases/<name>/{api,switches}/`, `results/cases/compare.json`, `results/pfr/`): every `\resCase*` and Table 5.

### Never produced

1. `results/pilot3/robustness/{baselines.csv, robustness.json}`: `\resKmeansNMI`, `\resNullProofP`, and the random, namespace, k-means, AMI and synthetic rows of Table 4 print as dashes. The Mac log on `mac-results` shows the robustness stage was skipped. `\resNullRowP` (0.001) is filled from the significance fallback, which is correct.

### Values that disagree with their source, or are internally inconsistent

1. **confound.tex permutation null**: the paper prints "1.000 [0.977, 1.022]" in a sentence about the all3 ratio. The S3 all3 null (`permutation["consensus@all3"].null_q`) is [0.977, **1.024**]; 1.022 is the cosine-cell null (`permutation["consensus"]`).
2. **Fig. 12 (three judges) vs text**: Fig. 12 prints "Fleiss 0.74", but it is the synthetic preview (`paper/figures/preview/three_judges.pdf`, made-up numbers, and its legend names Nemotron as the third judge). The real value is 0.724 [0.653, 0.784] in TJ `agreement.step.common.fleiss_kappa`, with GLM as the third judge; the text macro (exp:19 and the jah paragraph) prints a dash. A rebuild of the paper on the `mac-results` tree would print 0.72 in the text and replace the figure.
3. **formal.tex 5.7 points**: this matches the normal approximation (`mde_normal` 0.0567). The simulation in the same file gives 6.0 (`mde_sim` 0.06), and its README calls 6.0 the main figure.
4. **step_embed `--assignments results/full_jump/msm/assignments.parquet`** (README of `results/step-embed/`): no folder has that name. The fit lived in `results/giant-state/full_jump/` (not in the repo); the rebuild uses `rebuild/giant-state/full_jump/msm/assignments.parquet`.
5. **Area-flow figures and their counts describe macrostates, not judge areas.** Fig. 7 (`area_chord`) as printed labels its arcs M3 to M10 and Other, and its caption numbers (8 areas, 100% coverage) and Fig. 2's right panel with its caption numbers (`\resNetFlows` 16, `\resNetAreas` 8, `\resNetCoverage` 98%; the printed nodes are M-labelled macrostates) come from `paper.py`'s fallback "macrostates (no judge labels yet)". The build that made `main.pdf` had no judge labels under `results/pilot3/judge/`. The captions call them "areas" and "moves between areas". With `results/pilot3/judge/labels.parquet` from `mac-results` in place, the paper build would draw judge-MSC flows and these counts may change.
6. **Synthetic previews in `main.pdf`**: Fig. 2 left panel (`judge_confusion`), Fig. 6 (`switches`), Fig. 12 (`three_judges`), Fig. 13 (`ai_human`), Table 6 (`table_three_judges`) and Table 7 (`table_ai_human`) are printed from `paper/figures/preview/` with the "synthetic preview, not a result" stamp. Real sources exist for all of them: `results/pilot3/` and `results/three_judges/` (branch `mac-results`) and `results/ai_human_source/` (committed).
7. **Gold accuracies, main text vs appendix**: the main-text macros (exp:14–17, abstract:7) would print Haiku 88.8% and Sonnet 87.5% (546 strict problems, `results/gold/accuracy/judge_accuracy.json`), while the appendix hand-types 83.0% for Haiku on the 176 problems the NIM judges also labelled. Both are correct for their sets, but the text should say which set each number uses. Also, `paper.py` looks for `judge_accuracy.json` under `results/pilot3/judge_accuracy/` or `results/judge_accuracy/`, so a plain `markov-lean paper --results results` on the `mac-results` tree leaves these dashes; `--accuracy results/gold/accuracy` (as `scripts/after_judges.sh` passes) fills them.
8. **Slowest timescale source**: the printed 78.8 steps comes from the full fit (`results/real-labelfree/full/msm/msm_report.json`, not in the repo). The `mac-results` tree has no `full_report.json`, so a paper build there falls back to `results/pilot3/msm/msm_report.json`, whose slowest timescale is 735.8 steps (same lag 1, 10 macrostates and 3 failed checks). Building from `mac-results` alone would change `\resSlowestTimescale`.
9. **AI vs human input shadowing**: on `mac-results`, `results/ai_human/ai_human.json` (judge and premise sources, CJ labels) exists, and `paper.py` reads it before `results/ai_human_source/ai_human.json`. That file has no `premise_proxy` source, so a build on the `mac-results` tree would turn `\resAIHPremise*` (0.96, 0.97, −0.010, p = 0.46) into dashes. Build with only `results/ai_human_source/` present, or the rebuild's output.
10. **Search source selection**: with no `results/search_eval/`, `paper.py` picks the first folder with search runs in name order, which is `results/mac_overnight` (12 expansions, no classifier condition). The text describes the 64-expansion run with a classifier prior, so the build needs `--search results/mac_overnight_b64`.
11. **Context-control proof count**: the control sampled 300 proofs; Sonnet relabelled 300, Haiku 280, and the consensus contrast that `\resCtlProofs` reads covers 265 (`results/context_control/claude/REPORT.md`, branch `mac-results`). The text will print 265, which is the consensus count, not the number relabelled.
12. **Macrostate NMI, two sources**: the text (`\resMacroNMI`, PR) uses 0.0500 and Table 4 (SIG) 0.0505 [0.041, 0.062]. Both print 0.05; they differ because the pilot report scores 113,952 steps and the significance run 112,289 (steps that also have a folder label).
13. **Gold judges not in the paper**: TJ also holds Mistral Large on 160 gold problems (89.4%, gold test passed, no pilot labels), which the appendix does not mention.
14. **No-nesting AI rows are stale against the current code.** `results/review3/ai_vs_human/comparison.csv` was written on Dec 1. Between Dec 4 and Dec 6 the nested-parent heuristic moved into `case_study.nested_parents` and changed, and the rebuild with today's code keeps fewer denested steps (Navier-Stokes 6,768 proofs against 6,922; Euler 3,424 against 3,490). The denested premise rows then come out as ρ_wp 0.92 for Navier-Stokes (paper 0.90) and 0.94 for Euler (paper 0.95), shuffle ratios 0.953 and 0.956 (paper 0.95 and 0.95). The rows with nesting kept match within 1e-4 (the shuffle ratios move only with the number of shuffles). `scripts/check_numbers.py` reports these four checks as "known drift" rather than failing; rerunning `python scripts/rebuild.py --stage confound --stage ai_vs_human`, copying `rebuild/review3/ai_vs_human/` over the committed folder and updating the two sentences (jah:29–34) would close it.

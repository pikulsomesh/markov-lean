# Data card

What `scripts/fetch_data.sh` downloads, what we use from each source, and the known gaps. Raw files go to `data/raw/` and the converted tables to `data/processed/<source>_<split>.parquet`; neither is committed.

Licenses below come from each source's own page as last checked; recheck before redistributing anything.

| source | where it comes from | size | what we use | rows in `steps` |
|---|---|---|---|---|
| LeanDojo Benchmark 4 | Zenodo record 12740403 (v10), `leandojo_benchmark_4.tar.gz`; URL and MD5 from ReProver's `scripts/download_data.py` | about 68 MB compressed | `random/{train,val,test}.json`: per theorem `full_name`, `file_path` and the `traced_tactics` list (`tactic`, `state_before`, `state_after`) | one per traced tactic |
| Lean Workbook (steps) | Hugging Face `internlm/Lean-Workbook`, file `wkbk_1009.parquet` | about 5 MB | `id`, `status`, `tactic`, `state_before`, `state_after` | one per problem with a tactic (`workbook_train`) |
| Lean Workbook (statements) | same dataset, file `lean_workbook.json` | about 95 MB | `formal_statement` only; this file has no tactic data | about 140k, `step = -1` (`workbook_statements_train`) |
| miniF2F (Lean 4) | `datasets/minif2f.jsonl` in GitHub `deepseek-ai/DeepSeek-Prover-V1.5` | small | `name`, `split`, `goal`, `formal_statement` | 488 (244 val, 244 test), `step = -1` |
| ProofNet (Lean 4) | `datasets/proofnet.jsonl` in the same repo (the original ProofNet repo points to this port) | small | `name`, `split`, `goal`, `formal_statement` | 371 (185 val, 186 test), `step = -1` |
| PutnamBench | GitHub `trishullab/PutnamBench`, Lean 4 files under `lean4/` (672 Lean 4 problems per its site) | small | theorem statements | one per theorem, `step = -1` |

## Field notes

- **LeanDojo step numbers.** LeanDojo's export drops tactics whose `state_before` is `no goals` and focusing dots (`·`), so `step` counts the kept tactics. Order within a proof is the order LeanDojo traced them, which follows the source. Field names confirmed from the export code in `lean-dojo/LeanDojo`, `scripts/generate-benchmark-lean4.ipynb`.
- **LeanDojo splits.** We read the `random` split strategy. `novel_premises` is available through `load_leandojo(..., strategy="novel_premises")`.
- **LeanDojo Mathlib version.** The benchmark was traced on one fixed Mathlib commit (the `commit` field). File paths and names can differ from current Mathlib; the Lean project in `lean/` pins a newer Mathlib for the search phase.
- **Lean Workbook.** `wkbk_1009.parquet` records at most one tactic per problem, so it carries no step-to-step transitions. It is useful for extra goal states and judge validation, not for the transition matrix. Rows whose `status` says disproved are dropped by default. `lean_workbook.json` has no tactics at all (first run on the Mac Mini, 2026-11-25: 140,214 rows, `status` absent, `proof` empty), so it is loaded as statements.
- **Statement-only benchmarks.** miniF2F, ProofNet and PutnamBench have no proofs; they are search targets, not training trajectories. For miniF2F and ProofNet, `state_before` is the initial goal state from DeepSeek-Prover's files, which also give the valid/test split. We use these copies because DeepSeek-Prover-V1.5 is our search prover, so its evaluations and ours see the same statements. For PutnamBench, `state_before` is the statement text from the `.lean` file, from the keyword to the `:=` that closes it, doc comment dropped. That `:=` is the first one outside brackets that does not belong to a `let`/`have`/`letI`/`haveI` in the statement, so 19 of the 672 problems that bind a value inside the statement (for example `let (a, b, c, d) := putnam_1985_a1_solution;`) load whole; before the fix of 2026-11-25 they were cut at that `let`. The data loader, `search-eval` and the gold set share this parser (`data.statement_end`). A `putnam_test.parquet` built before that fix should be rebuilt.
- **Repeated names.** ProofNet reuses names such as `exercise_1_1` across textbooks; repeats get `#2`, `#3` suffixes in `proof_id`.
- **Areas.** No source carries MSC codes. Labels come from the LLM judges (`labels` table) and from cited premises, and the Mathlib folder in `file_path` is the baseline. See "Labels and judge models" below.

## Labels and judge models

No source carries area labels, so every area label in the paper comes from one of these. All of them are saved; the one-command rebuild (`make rebuild`) reads the saved copies in `data/repro/` and never calls a model.

| label set | model | how it was called | what it labels | cost |
|---|---|---|---|---|
| pilot judge labels (`data/repro/pilot_judge_labels.parquet`, 267,785 rows) | `claude-haiku-5-5` and `claude-sonnet-5-5` | Anthropic Message Batches API, effort low (`configs/judge.yaml`) | MSC 2020 top-level code and confidence for a sample of about 48 steps per proof, 8,423 pilot proofs | about $78 estimated at submission, batch price (cap $85 per submission) |
| gold-set check | the same two Claude models | Batches API | the gold problems (`data/gold/msc_gold.csv`; labels come from benchmark metadata, never from a model, see `docs/judge_accuracy.md`) | about $4 |
| context control | the same two Claude models | Batches API | 300 pilot proofs relabelled for the context-control experiment (`docs/context_control.md`) | about $6 |
| case-study judge labels | the same two Claude models | Batches API | PFR, PNT+, Carleson, sphere packing (human) and the AI-written Navier-Stokes and Euler projects | about $65 in total |
| extra judges | `z-ai/glm-5.3-flash`, `stepfun-ai/step-5-preview`, `nvidia/nemotron-3.5-super-vl-120b-a12b`, `minimaxai/minimax-m3.1-flash` | NVIDIA's hosted NIM API (`docs/nim_judge.md`) | gold set, a pilot subsample and the case studies; a judge counts only if it passes the gold-set gate | no charge |
| local judge | `qwen2.5:7b-instruct` (4-bit) | Ollama on the author's machine (`docs/local_judge.md`) | agreement checks and the context control | free |
| premise labels (`data/repro/premise_labels.parquet`, 259,580 steps) | none | `markov-lean premise-labels`: the MSC areas of the Mathlib files that hold the premises a tactic cites (four variants: all, strict, glue, folder) | every LeanDojo step with cited premises | free |

The search experiments use DeepSeek-Prover-V1.5-RL (4-bit GGUF, llama.cpp) locally; they make no API calls. Dollar figures are the estimates the batch runner recorded before each submission, not invoices.

## Case-study projects

Lean projects the case studies and the AI-versus-human comparison extract proofs from, pinned in `configs/cases/*.yaml`. Licences are each repository's `LICENSE` file as checked on Dec 8, 2026.

| project | repository | toolchain | authorship | licence |
|---|---|---|---|---|
| PFR | `teorth/pfr` | Lean v4.37.0-rc1 | human | Apache-2.0 |
| PNT+ | `AlexKontorovich/PrimeNumberTheoremAnd` | Lean v4.36.0 | human | Apache-2.0 |
| Carleson | `fpvandoorn/carleson` | Lean v4.36.0-rc1 | human | Apache-2.0 |
| Sphere packing | `thefundamentaltheor3m/Sphere-Packing-Lean` | Lean v4.37.0-rc1 | human | Apache-2.0 |
| Sphere eversion | `leanprover-community/sphere-eversion` | Lean v4.35.0 | human | Apache-2.0 |
| FLT regular | `leanprover-community/flt-regular` | Lean v4.37.0-rc1 | human | Apache-2.0 |
| APAP | `YaelDillies/LeanAPAP` | Lean v4.37.0-rc1 | human | Apache-2.0 |
| Navier-Stokes, Euler | `openai/NavierStokesAndEuler` | Lean v4.34.0-rc2 | AI-written, per its publisher | Apache-2.0 |
| Sphere packing (Math Inc) | `math-inc/Sphere-Packing-Lean` | Lean v4.28.0 | largely AI-written, per its publisher | Apache-2.0 |
| Riemann hypothesis | `leanprover-community/riemann-hypothesis` | Lean v4.37.0-rc1 | mixed (reported on its own) | Apache-2.0 |
| Mathlib sample | `leanprover-community/mathlib4` | master at extraction time | human | Apache-2.0 |

Each config pins a commit (`rev`). The source-level extraction (`markov_lean.source_cases`) reads every project against one Mathlib checkout; the exact extraction for the AI-written projects runs in CI on each project's own toolchain (`docs/ci_extract.md`).

## Lean versions

- **LeanDojo Benchmark 4:** traced on one fixed Mathlib commit (the `commit` field in the export); goal states are as Lean printed them then.
- **Case studies:** the toolchain in each `configs/cases/*.yaml` (table above).
- **Search phase:** `lean/` pins a Mathlib release at setup time (`scripts/` writes the `rev`).

## The saved-input bundle `data/repro/`

About 23 MB of Parquet, JSON and CSV that the rebuild reads instead of the raw data and the paid labels: the pilot steps, the pilot judge labels, the premise labels, the pilot switch and significance tables, the AI-versus-human proof table and the source-level case studies. `data/repro/README.md` lists each file, what made it and which stage reads it; `data/repro/SHA256SUMS` holds checksums. The LeanDojo-derived tables carry goal states and tactics from LeanDojo Benchmark 4 (licence as on its Zenodo record; recheck before redistributing) and Mathlib (Apache-2.0).

## Memory on the Mac Mini

`load_leandojo` reads one split file at a time; `random/train.json` is a few hundred MB unpacked. `build_all(..., max_theorems=N)` caps the theorems per split if memory is tight.

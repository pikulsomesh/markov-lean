# markov-lean

**Do Lean proofs move between areas of mathematics?** This repo holds the code, saved labels and results behind an analysis paper (ICML 2027 submission, `paper/`) that asks how often a formal proof changes mathematical area from one tactic step to the next, and whether that is more or less often than you would expect from how alike the steps look.

Each proof in LeanDojo Benchmark 4 is a sequence of goal states. Each sampled step gets an MSC 2020 top-level area from two LLM judges (Claude Haiku 5.5 and Sonnet 5.5), and every step also gets a free label from the Mathlib premises its tactic cites. The headline measure is the within-proof matched ratio: the area-switch rate of adjacent steps divided by the switch rate of far-apart steps in the same proof that are matched on goal-state similarity. Below 1 means proofs stay in an area longer than their content alone explains. On the pilot of 8,423 proofs it is 0.90 [0.87, 0.92] (95% proof bootstrap, all three judge-agreement cells). The paper also tests whether metastable "areas" found by a Markov state model over goal states line up with the judges, compares human-written with AI-written Lean projects, and tries the area model as a prior in a prover's search.

## Install

Python 3.10 or newer.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[figures]"          # analysis and figures; add ,dev for the tests and ,judge for the API judges
pytest                                # optional, needs .[dev]
```

## Reproduce the numbers in one command

```bash
make rebuild-fast    # about 15 min on a laptop: every analysis stage, fewer bootstrap draws
make rebuild         # full settings (2,000 draws), plus the 3-hour calibration simulation
```

Both run `scripts/rebuild.py`, which reads only the saved labels in `data/repro/`, makes no API calls (it strips any `*_API_KEY` from the environment of every step) and downloads nothing. Outputs land in `rebuild/` in the same layout as `results/`, figures in `rebuild/figures/`, a log per stage in `rebuild/logs/`. At the end `scripts/check_numbers.py` compares the rebuilt numbers with the values the paper prints (`repro/expected.json`, 43 checks) and writes `rebuild/CHECK.md`; it exits non-zero if any number is out of tolerance. Point estimates do not depend on the number of bootstrap draws, so the fast run checks them to 1e-3; interval ends are checked only in the full run. `python scripts/rebuild.py --list` shows the stages, and `--stage NAME` runs one.

Two stages need the LeanDojo data itself (`scripts/fetch_data.sh`, then `markov-lean build-data`): the full-data Markov model and the step-embedding appendix. Pass `LEANDOJO=data/processed` to `make rebuild` to include them.

The GitHub workflow `.github/workflows/reproduce.yml` runs the fast rebuild and the number check on every pull request that touches the code, configs, saved inputs or results; the full rebuild can be started by hand from the Actions tab (mode `full`).

What the rebuild cannot regenerate, and why (the judge calls, the gold set, the prover search runs, some Mac-only outputs), is listed in `docs/provenance.md`. `REPRODUCE.md` describes the longer path from raw data to the paper on a Mac, including the paid judge step.

## Where results live

| path | what |
|---|---|
| `results/review3/confound/` | the headline within-proof matched ratio, its permutation null, controls and regression (`summary.json`, `REPORT.md`) |
| `results/review3/calibration/` | the simulation that calibrates the matched ratio against planted coherence |
| `results/review2/{coherence_checks,context_free,bridge_lemmas}/` | the label-noise checks, the context-free classifier and the premise-label (bridge lemma) analysis |
| `results/review3/ai_vs_human/`, `results/ai_human_source/` | AI-written against human-written proofs |
| `results/cases/` | the case-study projects (extracted steps and labels for the AI-written ones) |
| `results/step-embed/` | the step-embedding appendix metrics |
| `paper/figures/` | committed figure PDFs; `markov-lean paper --results results --paper paper` writes the macros and tables the LaTeX reads |

## How the labels were made and what they cost

| labels | how | cost |
|---|---|---|
| Pilot area labels (`data/repro/pilot_judge_labels.parquet`) | Claude Haiku 5.5 and Sonnet 5.5, Anthropic Message Batches API, low effort, about 48 sampled steps per proof on 8,423 proofs (`configs/judge.yaml`) | about $78 estimated at submission (batch price; cap $85) |
| Gold-set check | the same two judges on the hand-labelled gold problems | about $4 |
| Context control | Claude relabelling of 300 pilot proofs for the context-control experiment | about $6 |
| Case-study labels | Claude judges on PFR, PNT+, Carleson, sphere packing and the AI-written Navier-Stokes and Euler projects | about $65 in total |
| Extra judges | GLM, Step, Nemotron, MiniMax through NVIDIA's hosted API; a local Qwen 2.5 7B through Ollama | no charge |
| Premise labels | the MSC areas of the Mathlib premises each tactic cites, computed from LeanDojo | free |

The dollar figures are the estimates the batch runner recorded before each submission. All paid label sets are saved, so nothing in the rebuild calls an API. Sources, licences, Lean versions and judge models are in `docs/data_card.md`.

## Layout

| path | what it holds |
|---|---|
| `src/markov_lean/` | Python package: data loaders, featurizer, Markov model, judges, evaluation |
| `scripts/` | setup and download scripts for the Mac Mini and EC2 |
| `lean/` | Lean project pinned to a Mathlib release (search phase) |
| `configs/` | run configs |
| `docs/schema.md` | the tables every module reads and writes |
| `docs/data_card.md` | where each dataset comes from and its license |
| `docs/local_judge.md` | a third, local MSC judge (Ollama on the Mac Mini) and the cross-family agreement report |
| `paper/` | the ICML 2027 submission (LaTeX source, figures, committed `main.pdf`; see `paper/README.md`) |
| `skills/iclr-paper-writing/` | the paper-writing skill every edit to `paper/` follows (claim-to-evidence ledger, evidence-tied hedging, official venue style); MIT license and upstream credits inside |
| `docs/provenance.md` | every number, figure and table in the paper mapped to the script and file that produce it, and how to regenerate it |
| `data/repro/` | the saved inputs the one-command rebuild reads (about 23 MB, with checksums) |
| `scripts/rebuild.py`, `repro/expected.json` | the one-command rebuild and the paper numbers it is checked against |
| `docs/nim_judge.md` | the same judge on NVIDIA's hosted API (build.nvidia.com), in parallel under its rate limit, and a model benchmark |
| `docs/robustness_checks.md` | robustness and reviewer checks on the existing labels (spec curve, clustered intervals, judge-free label, shuffled-order control, every judge on the gold set, case studies); outputs in `results/robustness/` |

## Where things run

- **Mac Mini (M2, 16 GB):** downloads, trajectory extraction, the Markov model pilot, judge runs.
- **EC2 g6.xlarge (L4, 24 GB):** prover runs for the search experiments.
- **Cloud Claude sessions:** code, tests and analysis of the Parquet outputs pushed back to the repo. These sessions can't download from Hugging Face, Zenodo or the Lean release hosts.

Keys stay in environment variables on the machine that uses them (`ANTHROPIC_API_KEY`, AWS CLI profile). Never commit them.

## Quick start (Mac Mini)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,judge]"
pytest
```

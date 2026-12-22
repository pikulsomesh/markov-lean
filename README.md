# markov-lean

**Do Lean proofs move between areas of mathematics?** Code, saved labels and results behind an analysis paper (ICML 2027 submission, source in `paper/`).

Large language model judges give each step of 8,423 proofs from Mathlib a top-level area of the Mathematics Subject Classification (MSC 2020). The answer depends on who reads the proof and how: four defensible labelling rules give 36% to 61% of the same proofs a change of area. In the ratio of adjacent to equally similar distant steps' switch rates (1 means no order), Claude Haiku's labels show order when it labels a whole proof in one answer (0.845) and almost none when it reads one goal (0.986).

## Start here

| you want to | go to |
|---|---|
| read the paper | `paper/main.pdf` (build it with `make -C paper`, see `paper/README.md`) |
| check the headline numbers | `make rebuild-fast` (below) |
| find what made a figure, table or number | `docs/provenance.md` |
| see the saved labels | `data/repro/README.md` |
| run the whole pipeline from raw data | `REPRODUCE.md` |

## Install

Python 3.10 or newer.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[figures]"          # analysis and figures
pip install -e ".[dev,judge,search,figures]" && pytest   # everything CI runs
```

## Rebuild the numbers

```bash
make rebuild-fast    # about 15 min on a laptop: every analysis stage, fewer bootstrap draws
make rebuild         # full settings (2,000 draws), plus the 3-hour calibration simulation
```

Both run `scripts/rebuild.py`, which reads saved inputs, makes no API calls (it strips any `*_API_KEY` from the environment of every step) and downloads nothing. Outputs land in `rebuild/`. `scripts/check_numbers.py` then compares the rebuilt numbers with `repro/expected.json` and fails if one is out of tolerance. `python scripts/rebuild.py --list` shows the stages.

The rebuild covers the core matched-ratio analysis. Every other result folder has its own module, listed in `docs/provenance.md`. A few stages need the LeanDojo Benchmark 4 download (`scripts/fetch_data.sh`, then `markov-lean build-data`, then `LEANDOJO=data/processed make rebuild`).

## Layout

| path | what it holds |
|---|---|
| `paper/` | LaTeX source. Main text in `sections/reframe/`, appendix in `sections/` and `appendix_drafts/`, figures in `figures/`, generated numbers in `numbers/` and `snapshot/` |
| `src/markov_lean/` | the Python package: loaders, judges, analyses, figures, `markov-lean` command line |
| `scripts/` | rebuild, export and data-collection scripts |
| `configs/` | run settings |
| `data/` | saved inputs: judge labels and step tables (`repro/`, with checksums), human labels (`expert/`), gold set (`gold/`) |
| `results/` | committed outputs of each analysis, one folder per analysis |
| `repro/` | the expected values the rebuild is checked against |
| `tests/` | tests (`pytest`) |
| `formal/` | Lean proofs of the bounds stated in the appendix (`formal/README.md`) |
| `lean/` | Lean project used by the proof-search experiment |
| `docs/` | method notes per analysis; `docs/*.html` is the project website (built by `site_src/`) |
| `docs/archive/workflows/` | one-off GitHub workflows that bought or ran label sets, kept as a record; they no longer trigger |
| `docs/mac/` | notes for the local search runs on a Mac |

## Where the main text comes from

| item | made by | from |
|---|---|---|
| Figure: overview | `python -m markov_lean.schematic --out paper/figures` | `results/review3/confound/summary.json` |
| Figure: reliability and context | `python -m markov_lean.fig_reliability_context --recompute` | `data/repro/`, `results/robustness/`, `results/reframe/` |
| Figure: transitions | `python -m markov_lean.fig_transitions --mathlib-labels data/repro/pilot_judge_labels.parquet --mathlib-steps data/repro/pilot_steps.parquet` | `data/repro/`, `results/robustness/transition_structure/` |
| Figure: repositories | `python -m markov_lean.fig_repositories` | `results/reframe/annotation_matrix/`, `results/reframe/repo_order_compare/`, `results/rebuild/` |

## How the labels were made and what they cost

| labels | how | cost |
|---|---|---|
| Area labels (`data/repro/pilot_judge_labels.parquet`) | Claude Haiku 5.5 and Sonnet 5.5, Anthropic Message Batches API, about 48 sampled steps per proof on 8,423 proofs (`configs/judge.yaml`) | about $78 estimated at submission (cap $85) |
| Reading-context runs (`data/repro/claude_*/`) | the same judges with one goal, neighbouring goals or one target step per request | per run in `data/repro/README.md` |
| Gold-set check | both judges on the hand-labelled gold problems | about $4 |
| Context control | Claude relabelling of 300 proofs | about $6 |
| Repository labels | Claude judges on the research repositories | about $65 in total |
| Other judges | GLM, Step, Nemotron and MiniMax through NVIDIA's hosted API; a local Qwen 2.5 7B | no charge |
| Premise labels | the MSC areas of the Mathlib premises each tactic cites | free |

All paid label sets are saved, so nothing in the rebuild calls an API. Sources, licences, Lean versions and judge models are in `docs/data_card.md`. Keys stay in environment variables (`ANTHROPIC_API_KEY`, `NVIDIA_API_KEY`); never commit them.

## Anonymous copy for submission

```bash
bash scripts/anon_export.sh          # writes dist/code-anon.zip, or lists what stops it
```

It archives the committed files, removes names, accounts, repository links, local paths and batch ids, and writes no zip if its check finds any of them. Upload the zip as supplementary material.

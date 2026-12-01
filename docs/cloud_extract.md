# Case extraction on a cloud machine (Claude Code on the web)

`scripts/cloud_extract.sh <case>` runs the whole extraction of one case study (RH, Navier-Stokes or
Euler) on a Linux machine with full network access: clone at the pinned commit, Lean toolchain via
elan, `lake exe cache get`, `lake build`, ExtractSteps.lean on every included file, the steps
table, then CSV and text exports. It spends nothing and reads no API key. It resumes where it
stopped if rerun on the same machine.

## One case per session

Each web session is its own machine (4 vCPU, ~15 GB RAM, ~30 GB disk), so run each case in its own
session, all three at once. The environment needs full network access (github.com,
releases.lean-lang.org, the Mathlib cache, and for RH rh-cache.taucetiproject.org and
cache.taucetiproject.org).

Prompt to paste into a new session on pikulsomesh/markov-lean (replace `rh` with `navier_stokes` or
`euler`):

> Check out branch claude/cloud-extract. Run `bash scripts/cloud_extract.sh rh` in the background
> with its output in `results/cases/rh/run.out`, and check on it every 30 minutes with
> `bash scripts/cloud_extract.sh rh --status` until it prints "done". Don't change the script or
> any other file. When it's done, make a branch `claude/extract-rh` from main, commit only
> `results/cases/rh/csv/`, `results/cases/rh/summary.json` and `results/cases/rh/state/`, push it
> and open a PR titled "RH step tables (cloud extraction)". If it stops with an error, show me the
> last 40 lines of `results/cases/rh/logs/run.log` and stop.

## What comes out (results/cases/<case>/)

- `csv/steps_compact.csv`: one row per step without the long goal texts.
- `csv/free_labels.csv`, `csv/premises.csv`: free area labels and premises per step.
- `csv/steps_full-NNN.csv`: every column, in parts of at most 45 MB (below GitHub's 100 MB limit).
- `csv/summary.txt`: counts, steps per file, failed files, sha256 of every CSV.
- `steps.parquet`, `premises.parquet`, `free_labels.parquet`, `raw/`: the pipeline's own files;
  these stay out of git.

## Timing and limits

- RH brings prebuilt project files, so most of its time is extraction (about 400 files).
  Navier-Stokes and Euler build the project first. Expect several hours to about a day per case.
- Keep the session open in a tab or check back on it; a session left idle for long can be
  reclaimed, and a new machine starts the case from scratch.
- `FILE_JOBS` (default 3) sets how many files are extracted at once; each takes 2 to 4 GB.

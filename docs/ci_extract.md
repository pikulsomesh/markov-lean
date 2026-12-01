# Case extraction smoke test on GitHub-hosted runners

`.github/workflows/case-extract-smoke.yml` checks, before the Mac spends days on them, that the
exact step extraction works for the three case studies it processes next:

| case | config | Lean | project build |
|---|---|---|---|
| Riemann hypothesis | `configs/cases/rh.yaml` | v4.37.0-rc1 | prebuilt by the project's own `lake exe cache get` (Lake `srcDir` is `src`) |
| Navier–Stokes | `configs/cases/navier_stokes.yaml` | v4.34.0-rc2 | Mathlib cache only; the project's modules are compiled |
| Euler | `configs/cases/euler.yaml` | v4.34.0-rc2 | same repository and commit as Navier–Stokes |

`scripts/pfr/ExtractSteps.lean` has run on Lean 4.36 and 4.37 but never on 4.34, so Navier–Stokes
and Euler are the real test. Every job runs on `ubuntu-latest` (never the Mac's self-hosted runners).

## What a run does

One job per case (and per shard, see below), `fail-fast` off, so one broken case does not hide
the others. Each job runs the same commands as `scripts/case_extract.sh` stages 1 to 4, directly
and without the Mac's memory guard (`mac_guard.py` is Mac machinery and is not used here):

1. Frees runner disk (removes .NET, Android, GHC and the CodeQL toolcache), installs elan with no
   default toolchain, clones the project at the config's pinned commit, lets its `lean-toolchain`
   pick Lean (a warning if it differs from the config's `toolchain`), and runs `lake exe cache get`
   with Python 3.12 on `PATH` (RH's cache script needs 3.11 or newer).
2. Picks a few files (`limit`, default 3) from the config's included files: the ones whose import
   closure holds the fewest project modules, then the fewest lines
   (`python scripts/ci/case_smoke.py pick`), so little of the project has to be compiled.
3. Preflight: `lake env lean scripts/pfr/ExtractSteps.lean`, which fails with a clear error if
   the extractor itself does not compile on that Lean.
4. Stage 2: `lake build` of the picked modules. As in `case_extract.sh`, a module that fails to
   build is left out (with any picked module that imports it), not fatal.
5. Stage 3: `lake env lean --run scripts/pfr/ExtractSteps.lean <file> <module> <out.jsonl>` per file,
   2 at a time, 40 minutes at most per file.
6. Stage 4: `python -m markov_lean.case_study convert` on that partial output, then
   `case_smoke.py check` asserts `steps.parquet` is non-empty with the `steps` columns
   (`markov_lean.data.STEP_COLUMNS`).

A job passes when at least one file was extracted and the steps table checks out; a file that
failed is a warning with its first error line. Outputs:

- the run's summary page: one table (case, Lean version, files tried, files ok, steps, the first
  error line of each failure), also a row per job;
- an artifact per job, `case-extract-<case>-<k>of<N>`: `raw/*.jsonl`, `steps.parquet`,
  `premises.parquet`, `free_labels.parquet`, `summary.json` and `logs/` (clone, toolchain, cache,
  build, preflight, one log per extracted file, disk use). Kept 14 days.

It also runs on pull requests that change the workflow, `scripts/ci/`, `scripts/pfr/`,
`src/markov_lean/case_study.py` or the three configs. A newer push cancels the older run.

## Dispatch

Actions tab, "Case extraction smoke", "Run workflow", or:

```
gh workflow run case-extract-smoke.yml --ref main                                  # all three, 3 files each
gh workflow run case-extract-smoke.yml --ref main -f cases=navier_stokes,euler -f limit=5
gh run watch                                                                        # follow it
gh run download <run-id> -n case-extract-navier_stokes-0of1                         # fetch one case's output
```

Inputs: `cases` (comma-separated config names), `limit` (files per job; 0 means every file of the
shard), `shards` (jobs per case, default 1), `jobs` (files extracted at once per job, default 2).
Expect roughly half an hour to an hour per case for a smoke run, most of it the toolchain and
Mathlib cache download (and, for Navier–Stokes and Euler, compiling the picked files' imports).

## A full sharded run (not the default; nothing big runs unless dispatched)

`shards=N` gives each case N jobs; shard k takes every N-th included file (in the sorted order
`python -m markov_lean.case_study files` prints) and, with `limit=0`, extracts all of them; the
per-file limit rises to 90 minutes and the job limit to 355 minutes. The output per shard is the
same `raw/*.jsonl` files as the Mac's `results/cases/<name>/raw`, so the shards' artifacts can be
merged into one folder and converted once. What it would need:

- **Time.** A GitHub-hosted job stops at 6 hours. RH (~165k exact steps, heavy files with
  `maxHeartbeats 4000000`) is 10 to 20 hours of single-file Mac time, so at least 6 to 8 shards,
  more for safety. The smoke run's per-file times (in each extraction log) are the measurement to
  size it from.
- **Parallel jobs.** A public repository on the free plan gets about 20 concurrent standard jobs
  (4 vCPU, 16 GB RAM); the workflow caps itself at 20 (`max-parallel`). Hosted minutes are free
  for public repositories. Other workflows (CI) queue behind a large run.
- **Disk.** Each job holds a toolchain (~3.3 GB), the project's Mathlib checkout and prebuilt files
  (6 to 7 GB) and the compressed cache (~2 GB); after the clean-up step a hosted runner has
  comfortably more than that (each job logs `df -h`).
- **Builds.** RH's cache is prebuilt, so its shards start extracting at once. Navier–Stokes and
  Euler have no prebuilt project files: every shard would compile most of the project's 2,655
  files itself, which may not fit in 6 hours with 4 cores. That needs a build job first whose
  `.lake/build` the shards restore (artifact or cache, several GB; not written yet).
- **Memory.** 16 GB per runner; `jobs=1` for RH, as on the Mac.

**Decision that stands:** the owner wants RH and Navier–Stokes produced on the Mac for
consistency ("Let's run both of these on the Mac. We need to be consistent.", Nov 28;
`docs/cases.md`). So these hosted runs are a risk check of the extraction, not a source of
results, unless he decides otherwise. Same Lean, same extractor and same commands should give the
same steps, but that has not been compared (a smoke run's files against the same files from the
Mac would show it).

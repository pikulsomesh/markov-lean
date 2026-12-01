# Cross-area case studies

PFR showed that a famous cross-area proof mixes more areas than a typical Mathlib proof
but orders them the same way (judge labels: 0.242 switches per move against a shuffle of
0.352, ratio 0.69; the Mathlib pilot is 0.115 against 0.162, ratio 0.71). This page extends
that to other proofs that are publicly described as crossing fields, with within-area
controls, in two stages:

1. **Source proxy, anywhere, seconds** (`python -m markov_lean.source_cases`): reads the
   `.lean` files, splits tactic proofs into steps by layout, and labels each step by the
   Mathlib folders of the lemmas it cites, with the same resolver as the LeanDojo premise
   labels. It also runs on all of Mathlib with the same code, so comparisons are like for like.
2. **Exact extraction, Mac** (`scripts/case_extract.sh configs/cases/<name>.yaml`): the PFR
   route for any project. It builds the project from its own Mathlib cache and extracts steps,
   goal states and elaborated premises with `scripts/pfr/ExtractSteps.lean`. Its
   `steps.parquet` then goes to the judges (after Dec 1) and to `markov-lean project` for the
   label-free macrostates, exactly as PFR did.

## Candidates

| project | config | Lean | complete? | areas crossed (published) |
|---|---|---|---|---|
| Polynomial Freiman-Ruzsa (teorth/pfr) | `pfr` | 4.37-rc1 | yes | entropy and probability for additive combinatorics ([Tao's blog](https://terrytao.wordpress.com/2023/11/13/on-a-conjecture-of-marton/), [arXiv 2311.05762](https://arxiv.org/abs/2311.05762), [Quanta](https://www.quantamagazine.org/a-team-of-math-proves-a-critical-link-between-addition-and-sets-20231206/)) |
| Sphere packing in dimension 8, human-led (thefundamentaltheor3m) | `sphere_packing` | 4.37-rc1 | no, ~60 sorried proofs (dropped) | modular forms, Fourier analysis and the Cohn-Elkies LP bound for discrete geometry ([arXiv 2604.23468](https://arxiv.org/abs/2604.23468), [Cohn's survey](https://arxiv.org/abs/1611.01685), [Quanta](https://www.quantamagazine.org/sphere-packing-solved-in-higher-dimensions-20160330)) |
| Sphere packing, Math Inc completion (largely AI-written) | `sphere_packing_gauss` | 4.28 | yes (dims 8 and 24) | same mathematics; a human-versus-AI style contrast |
| Prime Number Theorem and more (PNT+, Kontorovich and Tao) | `pnt` | 4.36.0 | Weak and Medium PNT done; IEANTN folder excluded | complex analysis (residues, Perron, Mellin) and Fourier analysis for primes ([blueprint](https://alexkontorovich.github.io/PrimeNumberTheoremAnd/web)) |
| Kelley-Meka bounds (LeanAPAP) | `apap` | 4.37-rc1 | finite-field case only | discrete Fourier analysis and almost-periodicity for 3-AP-free sets ([Quanta](https://quantamagazine.org/surprise-computer-science-proof-stuns-mathematicians-20230321), [Bloom-Sisask](https://arxiv.org/abs/2302.07211)) |
| Sphere eversion | `sphere_eversion` | 4.35 | yes | differential topology by convex integration, with analysis and linear algebra ([arXiv 2210.07746](https://arxiv.org/abs/2210.07746)) |
| Carleson's theorem (control) | `carleson` | 4.36-rc1 | yes | one field: harmonic analysis on doubling metric measure spaces ([arXiv 2609.31334](https://arxiv.org/abs/2609.31334)) |
| FLT for regular primes (control) | `flt_regular` | 4.37-rc1 | yes | one field: algebraic number theory ([arXiv 2410.01466](https://arxiv.org/abs/2410.01466)) |

Not usable now: the exponential Ramsey bound, the cap set bound, unit fractions and the
Liquid Tensor Experiment are Lean 3 only; Imperial's FLT project is unfinished. Each config's
module table (which project file counts as which MSC area) is a judgement call, like
`configs/pfr_msc.yaml`; it affects only `premise_own` and `file_area`.

## Source proxy results (Nov 27)

`premise` labels, Mathlib premises only, proofs with 2+ labelled steps; shuffle and Markov
nulls with 1,000 draws (p floor 0.002).

| case | proofs | switches/move | shuffle | ratio | has switch |
|---|---|---|---|---|---|
| Mathlib (c47f9ad9) | 33,377 | 0.400 | 0.408 | 0.98 | 0.54 |
| PFR | 356 | 0.474 | 0.486 | 0.98 | 0.72 |
| Sphere packing (human) | 260 | 0.608 | 0.630 | 0.97 | 0.79 |
| Sphere packing (Math Inc) | 506 | 0.574 | 0.605 | 0.95 | 0.83 |
| PNT+ | 966 | 0.535 | 0.555 | 0.96 | 0.77 |
| LeanAPAP | 77 | 0.607 | 0.602 | 1.01 | 0.71 |
| Sphere eversion | 195 | 0.426 | 0.449 | 0.95 | 0.60 |
| Carleson (control) | 955 | 0.493 | 0.528 | 0.94 | 0.72 |
| FLT regular (control) | 98 | 0.543 | 0.560 | 0.97 | 0.79 |

Calibration: the proxy gives PFR 0.474 (0.492 with PFR's own lemmas) where the exact
extraction gave 0.446 (0.495), and Mathlib 0.400 where LeanDojo's traced tactics gave 0.392.

Reading: every research project mixes premise areas more than Mathlib does, at every proof
length (`switch_by_length.pdf`), and every one is only slightly more ordered than its own
shuffle. The cross-area projects (sphere packing, PNT+) mix the most, but the within-area
Carleson control also sits well above Mathlib, so premise labels alone do not separate
"cross-area mathematics" from "long research proofs that cite many Mathlib folders". The
judge labels, which read what a step is about, are the test that can.

## Mac commands

The three extractions run in the Mac run queue (`docs/mac_queue.md`), one after another, after
the Putnam search ends and before the 64-expansion miniF2F search:

```
cd ~/markov-lean && git pull
scripts/mac_queue.sh            # start
scripts/mac_queue.sh --status   # check
```

Each extraction needs about 12 GB while it builds and gives it back at its end (stage 6, or at
once after a failure). One project alone: `bash scripts/case_extract.sh configs/cases/pnt.yaml`
(`--status` shows its steps, `--clean` frees its build files).

## Exact extraction results (Nov 27, Mac)

Free labels from the exact extraction (`results/cases/<name>/summary.json`); judge cost from
stage 5 (Message Batches, heuristic token counts):

| case | proofs | steps | modules | premise_area switches/move | has switch | premise_own_area | judge estimate |
|---|---|---|---|---|---|---|---|
| Sphere packing | 784 | 6,159 | 64 | 0.560 | 51.0% | | $4.78 |
| PNT+ | 1,644 | 26,791 | 92 | 0.497 | 60.0% | 0.517 | $13.51 |
| Carleson (control) | 2,153 | 32,510 | 117 | 0.500 | 56.0% | 0.525 | $17.98 |

PNT+ leaves out `Mathlib/NumberTheory/Chebyshev.lean`, which needs a lemma newer than its
Mathlib pin and which nothing in the project imports. As with the source proxy, the control
switches about as often as the cross-area projects on premise labels, so the judges decide.

## Nested parents (flag, Dec 1)

The extractor records a nested tactic block twice: the parent (`have h : T := by simp [foo]`, citing every
premise inside it) and then each child (`simp [foo]`). These pairs are 15-18% of adjacent pairs in the
Navier–Stokes and Euler extractions against about 2% in LeanDojo, and almost never switch area
(`results/review3/ai_vs_human/REPORT.md`). `case_study convert` now marks them in a `nested_parent` column of
`steps.parquet` (every row kept) and writes their share as `nested_parent_share` in `summary.json`;
`ai_cases steps` adds the same column to its exports. One heuristic serves every consumer
(`case_study.nested_parents`; `denest` drops the flagged rows). The judges (`judge estimate|submit`,
`nim-judge label|estimate|bench`, the local judge) skip flagged rows by default (`--keep-nested` keeps them),
so no request is spent on the duplicates; tables without the column are judged exactly as before. Case
folders converted before Dec 1 have no column: rerun `python -m markov_lean.case_study convert ...` on their
`raw` folder (seconds, no Lean) before the judge plan below to add it, which also lowers its estimates.

## Judge plan (after Dec 1)

About $36 in all by the estimates. Each submit is capped about 30% above its estimate, so the
most it can spend is $49 ($7 + $18 + $24); the config's $85 per submit cap stays as the outer
limit. Run them one at a time, cheapest first, and compare each one's real cost in the
Anthropic console with its estimate before submitting the next. The judges are API calls
only, so they don't compete with a search running on the Mac.

```
cd ~/markov-lean
for c in sphere_packing:7 pnt:18 carleson:24; do
  n=${c%:*}; cap=${c#*:}
  .venv/bin/python -m markov_lean.judge submit --steps results/cases/$n/steps.parquet \
    --out results/cases/$n/api --max-dollars $cap --dry-run      # writes requests, spends nothing
done
# then, one case at a time (sphere_packing, then pnt, then carleson), checking each one's cost:
n=sphere_packing; cap=7
.venv/bin/python -m markov_lean.judge submit --steps results/cases/$n/steps.parquet --out results/cases/$n/api --max-dollars $cap
```

Once a case's batches have ended (usually within a day), one command does the rest and spends nothing:

```
bash scripts/after_case_judges.sh            # collect, switch tests, compare with Carleson, rebuild the paper
bash scripts/after_case_judges.sh --status   # what is in and what is waiting
```

It collects each submitted case's labels through `scripts/collect_batches.py`, whose client can
only read batch status and results. A case not yet submitted, or still running, is listed and
skipped, so the command can run after each case and again at the end. The analysis runs under
the memory guard's shared lock, so it waits for a search or extraction to finish first. It runs
`judge agree` and `markov-lean switches` on judge labels per case, `python -m
markov_lean.case_study compare` against Carleson (`results/cases/compare.json`, PFR included
from `results/pfr/switches`), then `markov-lean paper` and `make -B -C paper`. The paper's
cross-area table (`table_projects`, appendix "Cross-area research projects") already shows the
free-label columns from each `summary.json`; its judge columns and the comparison numbers fill
in from these runs.

`--markov-group none --pooled-within all` as for PFR, since the case steps have no Mathlib
folder. The comparison is each case's switches per move against its own shuffle: Mathlib
pilot 0.115 vs 0.162 (ratio 0.71), PFR 0.242 vs 0.352 (0.69). The cross-area claim needs
sphere packing and PNT+ to switch more than the Carleson control on judge labels.

Rerun the source proxy (here or on the Mac; needs a mathlib4 checkout and the projects):

```
python -m markov_lean.source_cases run --mathlib ~/mathlib4 \
  --case configs/cases/pfr.yaml=~/pfr --case configs/cases/pnt.yaml=~/PrimeNumberTheoremAnd --out results/cases/source
```

## Scoping: Riemann hypothesis and Navier–Stokes (Nov 28, nothing run or spent)

Sizes are from the repositories themselves (read Nov 28). Proofs and steps come from the
layout proxy (`source_cases` step splitter); the exact extraction has given about 1.27 times the
proxy's steps on the three cases done so far (PNT+ 1.23, Carleson 1.27, sphere packing 1.31), so
"exact" below is proxy × 1.27.

| | RH (readable edition) | Navier–Stokes | Euler |
|---|---|---|---|
| repo, commit | leanprover-community/riemann-hypothesis `88806fa` | openai/NavierStokesAndEuler `f9e8bc5` | same repo |
| Lean, Mathlib | v4.37.0-rc1, Mathlib `31ce06e`, plus Tau Ceti | v4.34.0-rc2, Mathlib v4.34.0-rc2 | same |
| files, lines | 800, 479k (Lib 495 / 287k, New 305 / 193k) | 816, 429k | 1,839, 212k |
| theorems (grep) | ~17,500 | ~26,600 | ~10,700 |
| tactic proofs, proxy steps | 14,766, 129,702 | 20,776, 130,729 | 8,334, 54,223 |
| exact steps (×1.27) | ~165k | ~166k | ~69k |
| sorry / axioms | none in `src`; Comparator: only propext, choice, Quot.sound | none in the main results (formalization.yaml; the `sorry`s are in the Comparator challenge files) | same |
| prebuilt cache | yes: Mathlib, Tau Ceti and the project (`lake exe cache get`) | Mathlib only; the project's 2,655 files must be built | same build |
| written by | the original by Levent Alpöge "with Claude" (README); this edition is a rewriting, copyright Anthropic (NOTICE), cleaned by ~196 community contributors; the human share is not stated | OpenAI's model: "Lean formalization and verification took an additional 17 hours via GPT-6 Astra" (OpenAI blog); no human split given | same |
| areas | own folders: 11 number theory 69% of steps, 14 algebraic geometry (étale, p-adic Hodge) 16%, 22 representation theory 10% | one field, 35 PDE (project metadata 35Q30) | 35 (35Q31) |
| role | cross-area case | within-area, AI-written | within-area, AI-written |

The original RH release (17M lines, "~100 GB and hours") now lives on the `original` and
`alpoge` branches; `main` is the condensed edition above and is the one to use.

**Setup.** No new pipeline: `case_extract.sh` already installs each project's own toolchain and
Mathlib (PFR and sphere packing ran on 4.37-rc1, Carleson on 4.36-rc1). RH keeps its modules
under `src/` (Lake `srcDir`), so its config sets `src_dir: src` and the script drops that prefix
from module names. RH's cache script needs python3 3.11 or newer; the script uses the repo's
venv Python when the system one is older. `ExtractSteps.lean` has not run on Lean 4.34 yet
(it ran on 4.36 and 4.37), so Navier–Stokes is the first test of it there.

**Decision (Nov 28, his words):** "Let's run both of these on the Mac. We need to be consistent."
No AWS. They are queue stages 7 to 9 (`docs/mac_queue.md`), after the search and the Qwen control.

**Disk and RAM.** Each project needs more than the 13 GB now free on the Mac: RH about 15-20 GB
(toolchain, Mathlib and Tau Ceti caches, the project's prebuilt files), Navier–Stokes and Euler
about 15-20 GB with their own build. Stage 6 gives it back. The queue starts RH with 15 GB free,
since its files are prebuilt (his yes, Nov 28), and Navier–Stokes and Euler with 20 GB; a stage that
runs out of disk fails, frees its build files and can be rerun, keeping the steps it extracted. RH sets `maxHeartbeats 4000000` and
`--tstack=400000`, so run it with `JOBS=1` on 16 GB.

**Hours (rough; the first chunk will measure it).** PNT+ extracted 26.8k steps in under an hour.
RH has six times the steps and heavier files: about 10-20 h of Mac time with `JOBS=1`, so 1-2 days
with runner pauses. Navier–Stokes and Euler also need a full build of 641k lines first: about
2-4 days in all.

**Chunks over days.** Stage 3 already writes one file per module and skips finished modules, and
the memory guard pauses around runner jobs, so `scripts/mac_queue.sh --stop` and a rerun lose at
most the module in flight. Each project can run as its own queue stage after `minif2f_b64` and
`qwen_context_control`, in sequence: RH (prebuilt, so it starts extracting at once), then
Navier–Stokes, then Euler.

**AWS alternative.** Extraction is CPU and memory work; the g6.xlarge (4 vCPU) does not help.
A c7i.8xlarge (32 vCPU, 64 GiB; $1.428 an hour on demand in Ohio, aws-pricing.com, Nov 28) with
`JOBS=8` would plausibly do RH in 3-6 h and Navier–Stokes plus Euler in 6-12 h: roughly $15-30
of the $100 credit with its disk. It needs a 32-vCPU standard-instance quota and a check that the
credit covers non-GPU instances. The output is the same either way (same Lean, same extractor),
so a split (RH on the Mac, Navier–Stokes on AWS) keeps one method.

**Judge cost**, scaled from Carleson ($0.86 Haiku + $17.12 Sonnet for 32.5k steps):

| | full, Haiku + Sonnet | full, Haiku only | 30k-step sample, Haiku + Sonnet |
|---|---|---|---|
| RH | ~$91 | ~$4.4 | ~$17 |
| Navier–Stokes | ~$91 | ~$4.4 | ~$17 |
| Euler | ~$38 | ~$1.8 | (pool with Navier–Stokes) |

The judge config caps a submit at $85, so a full two-judge run cannot go in one submit anyway.
Keeping the same two judges as the other cases on a sample is the like-for-like choice.

**Sampling design (RH; the same for Navier–Stokes and Euler pooled).** Sample whole proofs with
2+ steps (switches are within a proof), stratified by top folder (24 `Lib` areas and 8 `New`
folders, in proportion to their steps) and by length bin (2-3, 4-7, 8-15, 16+), with the bin shares
set to Carleson's and PNT+'s so lengths match the other cases. Target about 30k exact steps
(about 2,300 proofs), fixed seed, the list written before any submit. Run the same switch test
(shuffle and Markov nulls, `--markov-group none --pooled-within all`).

**AI angle (a hypothesis to test).** Compare AI-written projects (Navier–Stokes, Euler, Math Inc's
sphere packing, and RH as AI-assisted with unclear share) with human-written ones (Mathlib pilot,
PFR, PNT+, Carleson, human-led sphere packing) on judge-label switches per move, its ratio to the
project's own shuffle, and the share of proofs that switch, within length bins and weighted to
one length mix. The cleanest single contrast is the same mathematics by different authors:
extract `sphere_packing_gauss` too (Lean 4.28, ~24k exact steps, about $13 to judge).
- Supports the angle: AI-written proofs switch more per move than human ones at matched length
  and stay as far below their shuffle (ratio about 0.7). Then "AI crosses areas more often, and
  as coherently", which extends the area-coherence headline.
- Refutes it: no difference at matched length, or more switching but at the shuffle's level
  (mixing without order). The first says coherence comes from Lean and Mathlib, not the author,
  which also fits the headline; the second would be a finding about AI proofs in its own right.
- Limits: authorship is coarse (RH's human share is unknown), Navier–Stokes is one field so it
  tests coherence more than crossing, and each project is one sample of its authors.

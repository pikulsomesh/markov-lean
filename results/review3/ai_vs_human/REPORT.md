# AI-written Navier–Stokes and Euler against the human case studies (free labels, Dec 1 2026)

_No-nesting rows regenerated on Dec 8 with the current nested-parent heuristic (`case_study.nested_parents`); other rows unchanged._

`python -m markov_lean.ai_cases run` on the exact cloud extractions `results/cases/{navier_stokes,euler}/csv`
(both from openai/NavierStokesAndEuler `f9e8bc5`, Lean written by OpenAI's model, one field: PDE), against the
source-proxy human cases (`results/cases/source`, `python -m markov_lean.source_cases run`) and the earlier
source-proxy rows of the AI cases (`results/ai_human_source/proofs.csv.gz`). No judge labels, no API call.

**Same statistic, not the same extraction.** The AI rows go through `source_cases.analyse_case`, the code that
produced the human rows: `switches.analyse_source`, per-proof switch rate (switches per move between consecutive
labelled steps, proofs with 2+ labelled steps, each proof weighted equally), within-proof shuffle, pooled Markov
and noise nulls (1,000 draws, p floor 0.002), length bins 2-3 ... 32+, seed 0. Labels: `premise` = Mathlib
premises by folder (`premise_area`), `premise_own` = also the project's own lemmas (`premise_own_area`);
recomputing them from `premises.csv` reproduces the CSV labels exactly (mismatch 0.0). But the AI labels come
from elaborated premises of exactly extracted steps, the human proxy labels from names cited in the source text
of layout-split steps. Ratio intervals: 2,000 proof bootstraps of mean rate / mean shuffle.

## The extraction artefact

The exact extractor records a nested tactic block twice: the parent (`have h : T := by simp [foo]`, which cites
every premise inside it) and then each child (`simp [foo]`). Parent-child pairs are 14.6% of adjacent step pairs
in Navier–Stokes and 18.0% in Euler, against 1.8% in the pilot's LeanDojo steps and 2.1-2.4% in LeanDojo
val/test (same detector, `ai_cases.containers`). On labelled adjacent pairs the switch rate is 0.11 for
parent-child against 0.43 otherwise (Navier–Stokes). This makes exact-extraction steps look more ordered for a
mechanical reason, so every exact result is also given with the parents dropped ("no nesting": 19,511 and
10,543 steps removed). The human exact extractions on the Mac (Carleson, PNT+, sphere packing, PFR) use the same
extractor, so they share the artefact.

## (a) Per case, premise labels

| case | authorship | steps from | labels | proofs | labelled steps | switch rate [95% CI] | shuffle | ratio [95% CI] | shuffle p | rho_wp all3 [95% CI] | rho_wp headline |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Navier–Stokes | ai | exact | premise | 8,417 | 37,762 | 0.378 [0.370, 0.386] | 0.424 | 0.891 [0.885, 0.898] | 0.002 | 0.793 [0.770, 0.819] | 0.815 |
| Navier–Stokes | ai | exact | premise_own | 16,165 | 85,892 | 0.339 [0.334, 0.345] | 0.363 | 0.935 [0.930, 0.940] | 0.002 | 0.832 [0.813, 0.853] | 0.843 |
| Navier–Stokes | ai | exact, no nesting | premise | 6,768 | 25,759 | 0.470 [0.460, 0.480] | 0.493 | 0.954 [0.948, 0.959] | 0.002 | 0.921 [0.881, 0.963] | 0.904 |
| Navier–Stokes | ai | exact, no nesting | premise_own | 15,073 | 68,131 | 0.367 [0.361, 0.374] | 0.378 | 0.972 [0.968, 0.977] | 0.002 | 0.915 [0.890, 0.941] | 0.933 |
| Euler | ai | exact | premise | 4,105 | 18,615 | 0.456 [0.445, 0.467] | 0.500 | 0.912 [0.904, 0.920] | 0.002 | 0.825 [0.790, 0.865] | 0.858 |
| Euler | ai | exact | premise_own | 6,824 | 36,090 | 0.409 [0.400, 0.418] | 0.436 | 0.939 [0.932, 0.946] | 0.002 | 0.830 [0.805, 0.857] | 0.848 |
| Euler | ai | exact, no nesting | premise | 3,424 | 12,499 | 0.539 [0.526, 0.553] | 0.564 | 0.956 [0.948, 0.963] | 0.002 | 0.938 [0.883, 0.992] | 0.933 |
| Euler | ai | exact, no nesting | premise_own | 6,223 | 27,057 | 0.447 [0.438, 0.458] | 0.464 | 0.964 [0.957, 0.971] | 0.002 | 0.890 [0.854, 0.927] | 0.900 |
| Navier–Stokes | ai | source proxy | premise | 5,133 | 17,187 | 0.470 | 0.490 | 0.959 [0.953, 0.966] | | – | – |
| Euler | ai | source proxy | premise | 2,219 | 7,181 | 0.493 | 0.506 | 0.974 [0.965, 0.983] | | – | – |
| Sphere packing (Math Inc) | ai | source proxy | premise | 506 | 5,662 | 0.574 [0.543, 0.605] | 0.605 | 0.948 [0.930, 0.968] | 0.002 | – | – |
| Riemann hypothesis | mixed | source proxy | premise | 6,861 | 29,028 | 0.589 | 0.611 | 0.964 [0.959, 0.969] | | – | – |
| Carleson | human | source proxy | premise | 955 | 6,027 | 0.493 [0.469, 0.518] | 0.528 | 0.935 [0.919, 0.950] | 0.002 | – | – |
| PNT+ | human | source proxy | premise | 966 | 7,442 | 0.535 [0.512, 0.556] | 0.555 | 0.963 [0.947, 0.979] | 0.002 | – | – |
| Sphere packing (human) | human | source proxy | premise | 260 | 1,110 | 0.608 [0.562, 0.653] | 0.630 | 0.965 [0.940, 0.988] | 0.002 | – | – |
| Sphere eversion | human | source proxy | premise | 195 | 845 | 0.426 [0.371, 0.486] | 0.449 | 0.948 [0.916, 0.983] | 0.006 | – | – |
| FLT regular | human | source proxy | premise | 98 | 519 | 0.543 [0.468, 0.614] | 0.560 | 0.969 [0.921, 1.017] | 0.194 | – | – |
| PFR | human | source proxy | premise | 356 | 2,454 | 0.474 [0.433, 0.514] | 0.486 | 0.975 [0.948, 1.004] | 0.068 | – | – |
| LeanAPAP | human | source proxy | premise | 77 | 295 | 0.607 [0.514, 0.700] | 0.602 | 1.007 [0.960, 1.058] | 0.717 | – | – |
| Mathlib (c47f9ad9) | human | source proxy | premise | 33,377 | 128,304 | 0.400 [0.395, 0.404] | 0.408 | 0.980 [0.977, 0.983] | 0.002 | – | – |

`premise_own` rows for every case, the Markov null and dwell are in `comparison.csv`; by-length rows in
`by_length.csv`. Source-proxy AI and RH rows come from `ai_human` (exact shuffle expectation, no Markov or noise
null, so no p). rho_wp is `confound.matched_ratio` (adjacent against lag 3-10 pairs of the same proof in the same
goal-similarity cell; "all3" = cosine cells x goal-target Jaccard bins, the pilot's 0.90; "headline" = cosine
cells, the pilot's 0.83), all proofs with 2+ labelled steps (no subsampling), 1,000 proof bootstraps; matched
coverage of adjacent pairs 0.13-0.34. The human proxy cases have no goal states, so rho_wp cannot be computed for
them. Mathlib references from `results/review3/confound`: premise labels on all LeanDojo proofs 1.017
[0.996, 1.039] (all3) / 1.007 (headline); judge consensus 0.90 [0.87, 0.92] (all3) / 0.83 (headline).

Exact human extractions (Mac, `docs/cases.md`; pooled switches/move over all moves, no shuffle): sphere packing
0.560, PNT+ 0.497, Carleson 0.500. The same statistic for the AI cases: 0.360 (Navier–Stokes), 0.450 (Euler).

## (b) More, less or equally coherent?

- Like for like (source proxy on both sides; earlier `ai_human` run): equally coherent. Navier–Stokes 0.959 and
  Euler 0.974 sit inside the human range (0.935-1.007); AI minus human length-adjusted ratio difference -0.010
  [-0.034, 0.012], equivalent within +-0.05, project-permutation p = 0.46.
- Exact AI against proxy human (this run): raw exact steps look clearly more ordered (0.891, 0.912; length-
  adjusted difference -0.076 [-0.104, -0.050], project-permutation p = 0.028, the smallest attainable with 2
  against 7 projects). Most of that is the nesting artefact: without the parents the ratios are 0.948 and 0.954,
  inside the human range (plain difference -0.016 [-0.039, 0.005], equivalent within +-0.05; length-adjusted
  -0.034 [-0.056, -0.014], p = 0.083, not equivalent). The residual length-adjusted gap comes from longer proofs:
  at 8-15 labelled steps the no-nesting ratio is 0.836 for both AI cases against Carleson 0.872, PNT+ 0.936,
  sphere packing 0.921 and Mathlib 0.937. Mixed extraction, so a rough view only.
- Closest human analysis cases: Carleson (one-field control) is the most ordered human case, 0.935 [0.919,
  0.950]; no-nesting Navier–Stokes 0.948 [0.942, 0.954] and Euler 0.954 [0.947, 0.962] sit between it and PNT+
  0.963 [0.947, 0.979] / sphere packing 0.965 [0.940, 0.988]. On exact pooled switches/move the AI cases switch
  less often (0.36, 0.45 against 0.50-0.56), as expected of a one-field PDE project citing fewer Mathlib folders.
- Goal-matched (rho_wp), new: premise labels on the AI cases keep an order effect at fixed goal similarity (no
  nesting: 0.904 [0.867, 0.940] Navier–Stokes, 0.952 [0.896, 1.005] Euler), where premise labels on Mathlib show
  none (1.017). With nesting it is 0.79-0.83, the artefact again. There is no human rho_wp on the same
  extraction yet, so this cannot be read as AI against human.

Bound on all of the above: both AI cases are one repository, one authoring system and one field (PDE, MSC 35),
so topic and authorship are confounded. Math Inc's sphere packing (proxy only) is the only second AI system, and
its matched human pair showed no difference (excess -0.009 [-0.028, 0.009], `ai_human_source`).

## (c) Enough for the AI-vs-human venue leg?

No, not on its own. `configs/venue.yaml` reads `results/ai_human/ai_human.json`, judge source final, earlier
sources provisional. What exists is a provisional pass by equivalence on source-proxy premise labels
(`results/ai_human_source`). This run adds exact AI steps but cannot move that leg: its comparison mixes
extractions, its raw exact difference is an extractor artefact, the no-nesting length-adjusted difference is
small (-0.03) with p = 0.083 over 36 relabellings, the labels are label-free premise folders only, and the AI
side is effectively n = 1 repository in one field. Status of the leg: provisional (proxy, equivalence). It needs
judge labels on both sides, the human exact cases' free labels in the same run, and ideally a second AI system.

## (d) What Thursday's free NIM judge labels would add

Labels from one pinned NIM model on a Navier–Stokes + Euler sample give the judge-label switch rate, its shuffle
ratio and rho_wp for AI-written proofs: the first non-premise evidence for the AI side. The NIM judge sends one
request per proof (at most 48 shown steps); sample sizes from `nim_judge`'s own `stratified_sample` over the
27,732 Navier–Stokes and Euler proofs with 2+ steps (219,718 steps):

| target steps | proofs = requests | at 35/min (default `--rpm`) | at 40/min | share with 4+ steps |
|---|---|---|---|---|
| 5,000 | 666 | 19 min | 17 min | 0.67 |
| 10,000 | 1,274 | 36 min | 32 min | 0.69 |
| 20,000 | 2,598 | 74 min | 65 min | 0.68 |
| 30,000 | 3,873 | 111 min | 97 min | 0.67 |

Plus retries; Navier–Stokes is about 72% of each sample. Suggested: 20,000 steps (about 2,600 requests, just
over an hour), about 1,700 proofs with 4+ steps for rho_wp (the pilot had 6,577 matched proofs and +-0.02;
expect about +-0.04). The Claude case judges are a different labeller, so for an AI-vs-human contrast run the
same NIM model on a matched sample of the human exact cases (Carleson, PNT+, sphere packing; about 1,000-1,300
requests each for 10,000 steps); otherwise judge and authorship are confounded. Commands (no API call until the
last):

```
python -m markov_lean.ai_cases steps --case results/cases/navier_stokes/csv --out data/cases/navier_stokes/steps.parquet
python -m markov_lean.ai_cases steps --case results/cases/euler/csv --out data/cases/euler/steps.parquet
markov-lean nim-judge label --steps data/cases/navier_stokes/steps.parquet --model <pinned id> \
    --sample-steps 14000 --stratify-by source --out results/cases/navier_stokes/judge/nim/<model>
```

## Doubts

- The nesting detector catches a parent only when its next step's text sits inside a block it opens; deeper or
  reformatted nesting can remain, so the no-nesting rows may still carry some of the artefact.
- LeanDojo premise labels give rho_wp about 1.0 on Mathlib, the AI exact labels 0.90-0.95 without nesting:
  extractor, project or author, unresolved until the human exact cases get rho_wp with the same code
  (`ai_cases run --case results/cases/carleson ...` reads `case_study convert` folders directly).
- Proxy and exact differ a lot for Navier–Stokes (0.959 against 0.891 raw): the free-label comparison depends on
  the extraction more than on the author.

Files: `comparison.csv` (one row per case x extraction x label source, `authorship` ai/human/mixed),
`by_length.csv`, `ai_cases.json` (relabel check, pooled switches, rho_wp details, group tests); figure
`paper/figures/ai_vs_human.pdf`.

Rerun (about 20 min, 4 cores):

```
python -m markov_lean.ai_cases run --case results/cases/navier_stokes/csv --case results/cases/euler/csv \
  --human results/cases/source --proxy-proofs results/ai_human_source/proofs.csv.gz --work /tmp/ai_cases \
  --out results/review3/ai_vs_human --denest --rho --rho-ref results/review3/confound/summary.json \
  --figure paper/figures/ai_vs_human
```

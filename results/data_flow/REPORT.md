# Data flow: every Mathlib population count, traced to its filter

`python scripts/data_flow.py` (pandas, no API call, about 5 seconds) rebuilds each count from the saved inputs in
`data/repro/` or reads it from the committed result file that holds it, and checks it against the value the
paper prints. `counts.csv` has one row per count: id, how it was obtained (`rebuilt` or `traced`), the filter,
the value, the printed value, where the paper prints it, and the source. `rebuilt.json` holds every rebuilt
number, including some the paper does not print.

**Result: 75 counts, all 75 reproduce.** No printed count is wrong. Ten places describe a correct count with
the wrong population or unit; they are listed below with a suggested fix. The draft table is
`paper/appendix_drafts/data_flow.tex`, included from `paper/sections/appendix.tex`.

## The flow

| population | filter | proofs | steps |
|---|---|---|---|
| LeanDojo Benchmark 4, all splits | every traced proof | 61,544 | 259,580 |
| training split | random split, train | 59,557 | 250,814 |
| pilot | train proofs with 8+ tactic steps (all of them; no sampling) | 8,423 | 128,559 |
| labelled steps | both judges (at most 48 steps shown a proof; 170 pilot proofs are longer) | 8,423 | 125,469 |
| consensus | 1+ step where both judges give the same 2-digit MSC | 7,926 | 91,195 |
| headline | 2+ consensus steps | 7,781 | 91,050 (83,269 moves, 9,069 switches, 2,791 switching proofs) |
| headline, file in commit metadata | file in `mathlib_files.csv.gz` (4,447 files) | 7,651 | |
| headline, held-out folds 1-4 | md5 of file path mod 5 != 0 | 6,227 | 66,366 moves, 7,278 switches |
| retrieval evaluation | folds 1-4, step cites a corpus lemma (`retrieval_check/summary.json` eval) | 4,889 | 15,322 |
| headline, nested blocks once | still 8+ tactics (`projects_compare` mathlib main) | 7,578 | 80,708 moves |
| headline with cited-lemma labels | 2+ steps with both a consensus and a cited-lemma (plain) label | 5,664 | |
| coarse groups / merged pairs | consensus recomputed after merging codes (`variants.csv`) | 8,185 / 8,143 | |
| cited lemmas, pilot | 2+ cited-lemma (plain) steps | 6,662 | 29.9% of pilot steps labelled |
| cited lemmas, all splits | 2+ cited-lemma (plain) steps | 16,298 | 32.6% of all steps labelled |
| cited lemmas, strict, all splits | 2+ strict cited-lemma steps | 10,199 | |
| ... with file metadata | file in `mathlib_files.csv.gz` | 10,198 | |
| shuffled-order control | 300 sampled pilot proofs; Haiku labelled 280 in every run; consensus in both orders 265 (2,978 steps); consensus in every run 257 (2,763 steps) | | |
| third judge | random subsample (`judge_switch/summary.json` third) | 125 | 312 Claude switches |
| GLM | proofs all three judges labelled | 96 | 1,365 |
| step embedding | 4,000 random pilot proofs whose file has an area (seed 0) | 4,000 | 60,601 |
| expert sample | pairs entering the within-proof ratio: adjacent 83,269 (9,069 + 74,200), far 160,164 (29,426 + 130,738) | | 303 steps |
| traced lemmas | distinct theorem names / filed in exactly one file | 61,542 / 61,540 | |

Batteries (the general-purpose Lean library) and Aesop ship inside LeanDojo Benchmark 4 under `.lake/packages`:
1,019 proofs in all, 150 of the 8,423 pilot proofs and 130 of the 7,781 headline proofs. The paper calls all of
them Mathlib proofs.

## Places where the wording does not match the count

a. `appendix_drafts/move_triggers.tex:48`: "all 8,423 proofs, of which the 7,781 with 8 or more tactics enter the
   main text". All 8,423 have 8+ tactics; the 7,781 are those with 2+ consensus-labelled steps.
b. `appendix_drafts/lemma_reuse_history.tex:110`: "7,781 pilot proofs, the Mathlib sample both judges labelled".
   Both judges labelled all 8,423; the 7,781 are those with 2+ consensus steps.
c. `sections/dynamics_appendix.tex:21`: "(4,220 to 997 proofs at risk)". The counts are steps at risk (a proof
   contributes one per step away from home), and the five-or-more bin has 3,096. Suggest "(4,220 steps at risk
   one step away, 997 at four, 3,096 at five or more)".
d. 10,199 (`lemma_reuse_history.tex:76,112`) and 10,198 (`:191`): both correct. 10,198 are the 10,199
   strict cited-lemma proofs whose file is in the commit metadata (the missing one is a Batteries file). Say so
   at line 191, or use 10,199 there if the analysis does not need the metadata.
e. The cited-lemma populations use two variants and two pools, and the text names neither: 16,298 (plain,
   all splits), 6,662 (plain, pilot), 10,199 (strict, all splits), 5,664 (headline proofs with 2+ steps that
   carry both labels). Name the variant and pool where each appears (`experiments.tex:138,192,197`,
   `confound.tex:95`, `review_checks.tex:210`, `lemma_reuse_history.tex:76`).
f. `sections/experiments.tex:192-193`: "over the \resSwitchPremiseProofs{} [6,662] proofs ... (32.6% of steps cite
   a lemma ...)". 32.6% is the share over all 259,580 benchmark steps; over the pilot's 128,559 steps it is
   29.9%. Use 29.9% or say "of all benchmark steps".
g. Shuffled-order control: `review_checks.tex:193` "both judges labelled \resCtlProofs{} [265] proofs" against
   `experiments.tex:99` and `review_checks.tex:130,202` "257 proofs". 300 pilot proofs were sampled and
   relabelled; 265 have consensus steps in both orders (the raw ratio's population); 257 have consensus steps in
   every run (the cross-run comparisons). Suggest "both judges relabelled 300 sampled proofs; 265 keep 2+
   consensus steps in both orders" and keep 257 where all runs are compared.
h. `sections/appendix.tex:17` (Table 1): the row "LeanDojo Benchmark 4 & 8,423 & 128,559" is the pilot (training
   split, 8+ tactics), not the benchmark (61,544 proofs, 259,580 steps). `experiments.tex:6` "After filtering to
   proofs of at least 8 tactics" should say training-split proofs (val and test have 145 and 135 more).
i. "Mathlib proofs" include 150 Batteries and Aesop proofs in the pilot (130 in the headline); "61,542 traced
   lemmas ... in Mathlib" include 1,019 from Batteries and Aesop. One sentence in the data section would cover it.
j. `abstract.tex:14`, `intro.tex:87`, `discussion.tex:7`: the prevalence is "the share of proofs of 8 or more
   tactics" whose consensus labels change area. It is computed over the 7,781 proofs with 2+ consensus steps
   (2,791 / 7,781 = 35.9%); over all 8,423 proofs of 8+ tactics the same switches give 33.1%, since a proof with
   fewer than two consensus steps cannot switch. Say "proofs of 8 or more tactics with two or more steps both
   judges label alike".
k. `sections/step_embedding.tex:7`: "4,000 random LeanDojo proofs with eight or more tactics": they are drawn
   from the training split only (the pilot pool) and need a file with an area. Suggest "4,000 random pilot proofs".

Not checked here: counts from the research projects, the case studies, the gold set and the search runs (not
Mathlib populations), and the one-goal judge sample (300 / 269 / 264 proofs in `paper/numbers/one-goal.tex`,
produced by `scripts/ingest.sh`).

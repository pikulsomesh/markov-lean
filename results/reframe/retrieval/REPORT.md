# Premise retrieval with area information: more retrievers, metrics and controls

This extends the premise retrieval check in `results/robustness/retrieval_check/` (same steps, same cited premises, same folds, same BM25 and BM25 + popularity retrievers). It adds a third retriever and its fusion with BM25, recall@10/50/100 and the mean reciprocal rank for every condition, a hard filter with fallback, a bonus for premises from other areas, and controls that hand the same bonus or filter a random area of the same distribution. Numbers for the conditions both runs share are the same as in that folder.

**The dense retriever here is not a neural embedder.** It is latent semantic analysis (LSA): TF-IDF weights of the Lean identifiers and symbols, projected onto 256 directions by a truncated singular value decomposition, and ranked by cosine similarity. It needs no GPU and no download, and it stands in for a learned dense retriever such as ReProver only in that it compares goals and premises in a low-dimensional space instead of by shared terms.

## Plain-language summary

* **Retrievers without area information.** Recall@10 with no filter: BM25 26.9% [25.9, 27.8] (MRR 0.161 [0.155, 0.167]); BM25 + popularity 28.6% [27.6, 29.5] (MRR 0.170 [0.164, 0.176]); LSA (TF-IDF + SVD) 21.5% [20.7, 22.3] (MRR 0.133 [0.128, 0.139]); BM25 + LSA fused (RRF) 25.0% [24.1, 25.9] (MRR 0.153 [0.148, 0.159]). The strongest at 10 is BM25 + popularity. LSA is a linear projection of word counts, not a neural embedder, so it is a weak stand-in for a learned dense retriever.
* **A hard area filter costs recall with every retriever.** Change in recall@10 against no filter: BM25 -5.0 [-5.7, -4.4] points; BM25 + popularity -4.6 [-5.4, -4.0] points; LSA (TF-IDF + SVD) -3.9 [-4.5, -3.3] points; BM25 + LSA fused (RRF) -4.3 [-5.0, -3.7] points; in MRR: BM25 -0.030 [-0.034, -0.026]; BM25 + popularity -0.029 [-0.033, -0.025]; LSA (TF-IDF + SVD) -0.025 [-0.028, -0.021]; BM25 + LSA fused (RRF) -0.029 [-0.032, -0.025].
* **Filtering with a fallback.** Putting the step's area first and filling the remaining slots from the unfiltered ranking (BM25 + popularity) changes recall@10 by -4.2 [-4.8, -3.5] points and recall@100 by -9.2 [-10.2, -8.3] against no filter, and recall@100 by +0.8 [+0.6, +1.0] against the plain hard filter. The fallback makes every premise reachable again but keeps the reordering that pushes other areas down (the bonus of `boost_area` at its largest size). It only differs from the hard filter where the step's area holds fewer premises than k; with the whitelist counted as inside the area (`area_wl_fill`) that never happens within the top 100, so it equals `area_wl` there (+0.0 [+0.0, +0.0] at 100).
* **The real area against a random one.** With BM25 + popularity, the soft bonus for the step's own area (beta = 0.2) changes recall@10 by +0.2 [-0.1, +0.5] points; the same bonus for a random area drawn from the step's own proof by -0.3 [-0.6, -0.0], and for a random area drawn from all judged steps by -0.8 [-0.9, -0.7]. Real minus random (proof): +0.5 [+0.4, +0.6] points, and on switch steps +2.6 [+1.6, +3.7]. The draw from the proof equals the step's own area 83% of the time (most proofs stay in one area), so this control differs from the real label mostly where a proof mixes areas. As a hard filter, the step's area keeps recall@10 at 23.9% [23.0, 24.8], a random area from the proof at 21.3% [20.5, 22.2] and a random area from all steps at 2.3% [2.2, 2.5].
* **A bonus for other areas.** Giving the same bonus to premises filed in another area (whitelist excluded) changes recall@10 by -3.3 [-3.7, -3.0] points (BM25 + popularity); on switch steps by -2.5 [-3.6, -1.5]. Tuned on its own on the tuning fold, its best size is beta = 0.0.
* **Stay and switch steps.** With BM25 + popularity, the own-area bonus changes recall@10 by +1.5 [+0.4, +2.7] points on switch steps and -0.0 [-0.4, +0.3] on stay steps (switch minus stay +1.6 [+0.5, +2.8]); the hard filter by -3.8 [-6.1, -1.4] and -4.8 [-5.5, -4.0].
* **Proofs with and without an area transition.** With BM25 + popularity, the hard filter changes recall@10 by -3.6 [-4.8, -2.5] points in proofs with at least one transition and -5.2 [-6.1, -4.4] in proofs without one; the own-area bonus by +0.8 [+0.3, +1.3] and -0.2 [-0.6, +0.2].

All intervals are 95% bootstrap intervals over proofs (2,000 resamples); changes are paired, on the same steps. Figure: `retrieval_reframe.pdf` / `.png` (A: recall@10 of each retriever under four conditions; B: change in recall@10 against no filter for the step's area, random areas and other areas, on stay and switch steps, BM25 + popularity; C: change in recall@10 as the bonus size grows, BM25 + popularity, all steps).

## Definitions

* **Area**: a two-digit MSC 2020 class (Mathematics Subject Classification). A step's area is the class both Claude judges gave its goal (the consensus). A premise's area is the class of its Mathlib folder.
* **Cited premises** (targets): the lemmas named in the step's tactic text that the corpus holds, as in the earlier check.
* **Recall@k**: the share of a step's cited premises among the k premises ranked highest, averaged over steps (ties in random order, in expectation).
* **MRR** (mean reciprocal rank): for each step, 1 divided by the rank of its best-ranked cited premise (0 when a filter removes all of them), averaged over steps. A premise's rank is its expected position when ties are put in random order; with several cited premises the step takes the largest of their expected reciprocal ranks.
* **BM25** and **BM25 + popularity**: as in the earlier check (k1 = 1.2, b = 0.75; popularity weight gamma = 0.3, tuned on the tuning fold).
* **LSA**: TF-IDF (sublinear term frequency) over the BM25 terms that occur in at least 2 premises (15,174 terms), truncated SVD to 256 dimensions (49.6% of the TF-IDF variance), cosine similarity between the goal and the premise text.
* **BM25 + LSA fused (RRF)**: reciprocal rank fusion, the sum over the two rankings of 1 / (60 + rank). Under a hard filter, the fused order is restricted to the allowed premises.
* **Bonus** (soft conditions): the retriever's score divided by the query's top score (BM25 + popularity is already on that scale), plus beta for the premises the condition favours.
* **Stay / switch step**: the next step's consensus area equals / differs from this step's.
* **Proof with a transition**: a proof in which at least one pair of consecutive judged steps has different consensus areas; every evaluation step of the proof falls in that group.
* **Random area (proof)**: for each step, an area drawn at random from the consensus areas of all judged steps of its own proof, each with its frequency there (the step's own area included). **Random area (all)**: drawn from the consensus areas of all judged steps. Both keep the distribution of the real label and drop its link to the step. Each random condition is the average of 4 independent draws per step. The draw equals the step's own area 83.0% of the time (proof) and 6.9% (all).

Conditions:

* `none`: no filter
* `area`: hard filter: premise area equals the step's consensus area
* `area_wl`: hard filter to the step's area, infrastructure whitelist always allowed
* `area_fill`: rerank with fallback: premises of the step's area first, in the retriever's order, then every other premise in the retriever's order, so no premise is unreachable
* `area_wl_fill`: as area_fill, with the whitelist counted as inside the area
* `boost_area`: no filter; bonus beta for premises in the step's consensus area
* `boost_area_sw`: as boost_area, beta tuned for switch steps (an upper bound: a prover does not know which steps switch)
* `boost_next3`: no filter; bonus for premises in the 3 areas predicted for the next step
* `boost_cross`: no filter; bonus (the boost_area beta) for premises filed in another area than the step's, whitelist excluded
* `area_rand_proof`: hard filter to a random area drawn from the consensus areas of the step's own proof
* `area_rand_global`: hard filter to a random area drawn from the consensus areas of all judged steps
* `boost_rand_proof`: bonus (the boost_area beta) for a random area drawn from the step's own proof
* `boost_rand_global`: bonus (the boost_area beta) for a random area drawn from all judged steps

Bonus sizes (beta), tuned on the tuning fold for mean recall@10 over all steps (`_sw`: over switch steps). `boost_area` takes the best positive beta, so its bonus is always on; `boost_cross` and the random bonuses reuse it for the same retriever, so that only which premises get the bonus changes. The last column is the best beta for the cross-area bonus tuned on its own:

| retriever | boost_area | boost_area_sw | boost_next3 | boost_cross (own tuning) |
|---|---|---|---|---|
| BM25 | 0.2 | 0.3 | 0.0 | 0.0 |
| BM25 + popularity | 0.2 | 0.3 | 0.0 | 0.0 |
| LSA (TF-IDF + SVD) | 0.05 | 0.2 | 0.05 | 0.0 |
| BM25 + LSA fused (RRF) | 0.2 | 0.3 | 0.1 | 0.0 |

For the other bonuses, a beta of 0 means no bonus helped on the tuning fold, so the condition equals `none`.

## Data

* Corpus: 61,540 premises (LeanDojo Benchmark 4 Mathlib theorems, name and statement).
* Evaluation: 15,322 steps in 4,889 proofs with 20,272 cited premises (folds 1 to 4 of 5; fold 0 tunes gamma and beta). 10,864 stay steps, 1,172 switch steps; steps whose next step has no consensus area count in the other groups only.
* Proof split: 5,580 steps in 1,574 proofs with a transition, 9,742 steps in 3,315 proofs without one (judged steps: 91,195 in 7,926 proofs).

## BM25

All evaluation steps; second line of each cell: paired change against no filter (percentage points for recall, raw units for MRR).

| condition | recall@10 | recall@50 | recall@100 | MRR |
|---|---|---|---|---|
| `none` | 26.9% [25.9, 27.8] | 41.1% [40.0, 42.2] | 47.5% [46.3, 48.6] | 0.161 [0.155, 0.167] |
| `area` | 21.9% [21.0, 22.7]<br>-5.0 [-5.7, -4.4] | 33.9% [32.8, 34.9]<br>-7.3 [-8.1, -6.5] | 38.9% [37.7, 40.0]<br>-8.6 [-9.4, -7.7] | 0.131 [0.125, 0.136]<br>-0.030 [-0.034, -0.026] |
| `area_wl` | 23.0% [22.2, 23.9]<br>-3.8 [-4.4, -3.3] | 35.8% [34.7, 36.9]<br>-5.4 [-6.1, -4.7] | 41.2% [40.0, 42.4]<br>-6.3 [-7.0, -5.5] | 0.137 [0.131, 0.143]<br>-0.024 [-0.028, -0.021] |
| `area_fill` | 22.3% [21.4, 23.2]<br>-4.6 [-5.2, -4.0] | 34.6% [33.5, 35.6]<br>-6.6 [-7.4, -5.8] | 39.6% [38.5, 40.8]<br>-7.8 [-8.7, -7.0] | 0.134 [0.128, 0.139]<br>-0.027 [-0.031, -0.024] |
| `area_wl_fill` | 23.0% [22.2, 23.9]<br>-3.8 [-4.4, -3.3] | 35.8% [34.7, 36.9]<br>-5.4 [-6.1, -4.7] | 41.2% [40.0, 42.4]<br>-6.3 [-7.0, -5.5] | 0.137 [0.131, 0.143]<br>-0.024 [-0.028, -0.021] |
| `boost_area` | 26.9% [26.0, 27.9]<br>+0.0 [-0.2, +0.3] | 41.7% [40.6, 42.7]<br>+0.5 [+0.2, +0.9] | 47.8% [46.7, 48.9]<br>+0.3 [-0.0, +0.7] | 0.162 [0.156, 0.168]<br>+0.001 [-0.000, +0.002] |
| `boost_area_sw` | 26.3% [25.4, 27.3]<br>-0.5 [-0.9, -0.2] | 40.8% [39.7, 41.8]<br>-0.4 [-0.8, +0.1] | 46.8% [45.7, 47.9]<br>-0.7 [-1.2, -0.2] | 0.160 [0.154, 0.166]<br>-0.001 [-0.003, -0.000] |
| `boost_next3` | 26.9% [25.9, 27.8]<br>+0.0 [+0.0, +0.0] | 41.1% [40.0, 42.2]<br>+0.0 [+0.0, +0.0] | 47.5% [46.3, 48.6]<br>+0.0 [+0.0, +0.0] | 0.161 [0.155, 0.167]<br>+0.000 [+0.000, +0.000] |
| `boost_cross` | 24.1% [23.2, 25.0]<br>-2.8 [-3.1, -2.4] | 35.1% [34.0, 36.1]<br>-6.0 [-6.5, -5.6] | 39.4% [38.3, 40.5]<br>-8.1 [-8.7, -7.5] | 0.148 [0.142, 0.154]<br>-0.013 [-0.014, -0.011] |
| `area_rand_proof` | 19.6% [18.8, 20.4]<br>-7.3 [-7.9, -6.7] | 30.5% [29.5, 31.5]<br>-10.7 [-11.5, -9.9] | 35.0% [33.9, 36.1]<br>-12.4 [-13.3, -11.6] | 0.117 [0.112, 0.122]<br>-0.044 [-0.048, -0.040] |
| `area_rand_global` | 2.0% [1.9, 2.1]<br>-24.9 [-25.8, -24.0] | 3.1% [3.0, 3.3]<br>-38.0 [-39.1, -37.0] | 3.6% [3.4, 3.8]<br>-43.9 [-44.9, -42.8] | 0.012 [0.011, 0.013]<br>-0.149 [-0.155, -0.144] |
| `boost_rand_proof` | 26.5% [25.6, 27.4]<br>-0.4 [-0.6, -0.2] | 40.7% [39.6, 41.7]<br>-0.4 [-0.8, -0.1] | 46.6% [45.5, 47.6]<br>-0.9 [-1.2, -0.5] | 0.160 [0.154, 0.166]<br>-0.001 [-0.002, -0.000] |
| `boost_rand_global` | 26.4% [25.5, 27.3]<br>-0.5 [-0.6, -0.4] | 39.6% [38.5, 40.6]<br>-1.5 [-1.7, -1.3] | 45.1% [44.0, 46.2]<br>-2.4 [-2.6, -2.1] | 0.159 [0.153, 0.165]<br>-0.002 [-0.003, -0.002] |

Change in recall@10 against no filter by group (points):

| condition | stay | switch | switch minus stay | proofs with a transition | proofs without one | with minus without |
|---|---|---|---|---|---|---|
| `area` | -4.8 [-5.5, -4.1] | -6.1 [-8.2, -3.9] | -1.3 [-3.4, +0.9] | -4.7 [-5.8, -3.6] | -5.2 [-6.0, -4.4] | +0.5 [-0.7, +1.9] |
| `area_wl` | -3.4 [-4.0, -2.8] | -6.2 [-8.1, -4.2] | -2.9 [-4.8, -0.8] | -4.3 [-5.2, -3.3] | -3.6 [-4.2, -2.9] | -0.7 [-1.8, +0.6] |
| `area_fill` | -4.5 [-5.2, -3.8] | -4.9 [-6.8, -2.8] | -0.4 [-2.4, +1.7] | -3.9 [-5.0, -2.9] | -4.9 [-5.7, -4.2] | +1.0 [-0.3, +2.3] |
| `area_wl_fill` | -3.4 [-4.0, -2.8] | -6.2 [-8.1, -4.2] | -2.9 [-4.8, -0.8] | -4.3 [-5.2, -3.3] | -3.6 [-4.2, -2.9] | -0.7 [-1.8, +0.6] |
| `boost_area` | -0.0 [-0.3, +0.2] | +0.8 [-0.1, +1.8] | +0.9 [-0.1, +1.9] | +0.4 [-0.1, +0.8] | -0.1 [-0.4, +0.1] | +0.5 [-0.0, +1.0] |
| `boost_area_sw` | -0.6 [-0.9, -0.3] | +0.1 [-1.1, +1.3] | +0.7 [-0.5, +1.9] | -0.0 [-0.6, +0.5] | -0.8 [-1.2, -0.5] | +0.8 [+0.1, +1.5] |
| `boost_next3` | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| `boost_cross` | -2.8 [-3.2, -2.4] | -2.6 [-3.6, -1.6] | +0.2 [-0.9, +1.3] | -2.4 [-2.9, -2.0] | -3.0 [-3.4, -2.5] | +0.5 [-0.1, +1.2] |
| `area_rand_proof` | -6.2 [-6.9, -5.6] | -13.4 [-15.4, -11.4] | -7.2 [-9.1, -5.0] | -10.1 [-11.2, -9.2] | -5.7 [-6.5, -4.9] | -4.5 [-5.8, -3.2] |
| `area_rand_global` | -25.4 [-26.4, -24.5] | -21.7 [-24.2, -19.5] | +3.7 [+1.1, +6.1] | -20.3 [-21.6, -19.0] | -27.5 [-28.7, -26.3] | +7.2 [+5.6, +8.9] |
| `boost_rand_proof` | -0.2 [-0.5, +0.0] | -1.7 [-2.6, -0.8] | -1.5 [-2.4, -0.5] | -0.8 [-1.2, -0.4] | -0.2 [-0.4, +0.1] | -0.6 [-1.1, -0.2] |
| `boost_rand_global` | -0.5 [-0.6, -0.4] | -0.5 [-0.8, -0.2] | -0.1 [-0.4, +0.3] | -0.5 [-0.6, -0.3] | -0.5 [-0.6, -0.4] | +0.0 [-0.2, +0.2] |

Change in MRR against no filter by group:

| condition | stay | switch | proofs with a transition | proofs without one |
|---|---|---|---|---|
| `area` | -0.029 [-0.033, -0.025] | -0.040 [-0.055, -0.025] | -0.030 [-0.037, -0.023] | -0.031 [-0.036, -0.026] |
| `area_wl` | -0.022 [-0.025, -0.018] | -0.040 [-0.054, -0.026] | -0.027 [-0.034, -0.021] | -0.023 [-0.027, -0.019] |
| `area_fill` | -0.027 [-0.031, -0.023] | -0.032 [-0.046, -0.017] | -0.025 [-0.031, -0.018] | -0.029 [-0.034, -0.024] |
| `area_wl_fill` | -0.022 [-0.025, -0.018] | -0.040 [-0.054, -0.026] | -0.027 [-0.034, -0.021] | -0.023 [-0.027, -0.019] |
| `boost_area` | +0.000 [-0.001, +0.001] | +0.003 [-0.003, +0.009] | +0.003 [+0.001, +0.004] | -0.000 [-0.001, +0.001] |
| `boost_area_sw` | -0.002 [-0.004, -0.001] | +0.002 [-0.006, +0.009] | +0.001 [-0.001, +0.004] | -0.003 [-0.004, -0.001] |
| `boost_next3` | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| `boost_cross` | -0.013 [-0.014, -0.011] | -0.013 [-0.018, -0.009] | -0.011 [-0.013, -0.009] | -0.013 [-0.015, -0.012] |
| `area_rand_proof` | -0.038 [-0.042, -0.034] | -0.087 [-0.100, -0.073] | -0.063 [-0.070, -0.056] | -0.034 [-0.039, -0.029] |
| `area_rand_global` | -0.151 [-0.157, -0.144] | -0.147 [-0.165, -0.128] | -0.128 [-0.137, -0.119] | -0.162 [-0.169, -0.154] |
| `boost_rand_proof` | -0.001 [-0.002, +0.000] | -0.004 [-0.008, +0.000] | -0.002 [-0.003, -0.001] | -0.001 [-0.002, +0.001] |
| `boost_rand_global` | -0.002 [-0.003, -0.002] | -0.002 [-0.003, -0.001] | -0.002 [-0.003, -0.002] | -0.002 [-0.003, -0.002] |

Paired comparisons (all steps; recall in points, MRR in raw units):

| comparison | recall@10 | recall@100 | MRR | recall@10, switch steps |
|---|---|---|---|---|
| `boost_area` minus `boost_rand_proof` | +0.4 [+0.3, +0.6] | +1.2 [+1.0, +1.4] | +0.002 [+0.001, +0.002] | +2.5 [+1.6, +3.5] |
| `boost_area` minus `boost_rand_global` | +0.5 [+0.3, +0.7] | +2.7 [+2.3, +3.1] | +0.003 [+0.002, +0.004] | +1.4 [+0.5, +2.3] |
| `area` minus `area_rand_proof` | +2.3 [+2.0, +2.5] | +3.9 [+3.5, +4.2] | +0.014 [+0.012, +0.016] | +7.3 [+5.6, +9.0] |
| `area` minus `area_rand_global` | +19.9 [+19.0, +20.7] | +35.3 [+34.2, +36.4] | +0.119 [+0.114, +0.124] | +15.6 [+13.6, +17.9] |
| `boost_area` minus `boost_cross` | +2.8 [+2.4, +3.2] | +8.4 [+7.8, +9.1] | +0.013 [+0.012, +0.015] | +3.4 [+2.1, +4.8] |
| `area_fill` minus `area` | +0.5 [+0.3, +0.6] | +0.7 [+0.5, +1.0] | +0.003 [+0.002, +0.004] | +1.2 [+0.6, +1.9] |
| `area_wl_fill` minus `area_wl` | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.000 [+0.000, +0.000] | +0.0 [+0.0, +0.0] |

## BM25 + popularity

All evaluation steps; second line of each cell: paired change against no filter (percentage points for recall, raw units for MRR).

| condition | recall@10 | recall@50 | recall@100 | MRR |
|---|---|---|---|---|
| `none` | 28.6% [27.6, 29.5] | 45.7% [44.6, 46.8] | 53.9% [52.7, 54.9] | 0.170 [0.164, 0.176] |
| `area` | 23.9% [23.0, 24.8]<br>-4.6 [-5.4, -4.0] | 38.0% [37.0, 39.1]<br>-7.7 [-8.6, -6.8] | 43.9% [42.8, 45.1]<br>-10.0 [-11.0, -9.0] | 0.141 [0.135, 0.147]<br>-0.029 [-0.033, -0.025] |
| `area_wl` | 25.4% [24.5, 26.3]<br>-3.2 [-3.8, -2.6] | 41.2% [40.0, 42.3]<br>-4.6 [-5.4, -3.8] | 48.7% [47.5, 49.9]<br>-5.2 [-6.0, -4.3] | 0.149 [0.143, 0.155]<br>-0.021 [-0.024, -0.017] |
| `area_fill` | 24.4% [23.5, 25.3]<br>-4.2 [-4.8, -3.5] | 38.7% [37.6, 39.8]<br>-7.0 [-7.9, -6.2] | 44.7% [43.6, 45.8]<br>-9.2 [-10.2, -8.3] | 0.144 [0.138, 0.150]<br>-0.026 [-0.030, -0.022] |
| `area_wl_fill` | 25.4% [24.5, 26.3]<br>-3.2 [-3.8, -2.6] | 41.2% [40.0, 42.3]<br>-4.6 [-5.4, -3.8] | 48.7% [47.5, 49.9]<br>-5.2 [-6.0, -4.3] | 0.149 [0.143, 0.155]<br>-0.021 [-0.024, -0.017] |
| `boost_area` | 28.7% [27.8, 29.7]<br>+0.2 [-0.1, +0.5] | 46.0% [44.9, 47.1]<br>+0.3 [-0.2, +0.8] | 53.4% [52.2, 54.4]<br>-0.5 [-1.0, +0.0] | 0.170 [0.164, 0.176]<br>+0.000 [-0.001, +0.002] |
| `boost_area_sw` | 28.2% [27.3, 29.1]<br>-0.3 [-0.7, +0.0] | 44.9% [43.8, 46.0]<br>-0.8 [-1.3, -0.2] | 52.0% [50.8, 53.1]<br>-1.9 [-2.5, -1.3] | 0.168 [0.162, 0.174]<br>-0.002 [-0.003, -0.000] |
| `boost_next3` | 28.6% [27.6, 29.5]<br>+0.0 [+0.0, +0.0] | 45.7% [44.6, 46.8]<br>+0.0 [+0.0, +0.0] | 53.9% [52.7, 54.9]<br>+0.0 [+0.0, +0.0] | 0.170 [0.164, 0.176]<br>+0.000 [+0.000, +0.000] |
| `boost_cross` | 25.2% [24.3, 26.2]<br>-3.3 [-3.7, -3.0] | 37.4% [36.3, 38.4]<br>-8.3 [-8.9, -7.7] | 42.7% [41.6, 43.8]<br>-11.1 [-11.8, -10.4] | 0.154 [0.148, 0.160]<br>-0.016 [-0.017, -0.014] |
| `area_rand_proof` | 21.3% [20.5, 22.2]<br>-7.2 [-7.9, -6.6] | 34.0% [33.0, 35.0]<br>-11.7 [-12.6, -10.9] | 39.3% [38.2, 40.4]<br>-14.6 [-15.5, -13.7] | 0.125 [0.120, 0.130]<br>-0.045 [-0.049, -0.041] |
| `area_rand_global` | 2.3% [2.2, 2.5]<br>-26.2 [-27.1, -25.4] | 3.8% [3.6, 4.0]<br>-41.9 [-43.0, -40.9] | 4.4% [4.2, 4.6]<br>-49.5 [-50.5, -48.4] | 0.014 [0.013, 0.015]<br>-0.156 [-0.162, -0.150] |
| `boost_rand_proof` | 28.2% [27.3, 29.2]<br>-0.3 [-0.6, -0.0] | 44.6% [43.5, 45.7]<br>-1.1 [-1.5, -0.6] | 51.6% [50.5, 52.7]<br>-2.2 [-2.7, -1.7] | 0.168 [0.162, 0.174]<br>-0.002 [-0.003, -0.001] |
| `boost_rand_global` | 27.8% [26.8, 28.7]<br>-0.8 [-0.9, -0.7] | 43.0% [41.9, 44.0]<br>-2.7 [-3.0, -2.4] | 49.8% [48.8, 50.9]<br>-4.0 [-4.4, -3.6] | 0.166 [0.160, 0.172]<br>-0.003 [-0.004, -0.003] |

Change in recall@10 against no filter by group (points):

| condition | stay | switch | switch minus stay | proofs with a transition | proofs without one | with minus without |
|---|---|---|---|---|---|---|
| `area` | -4.8 [-5.5, -4.0] | -3.8 [-6.1, -1.4] | +1.0 [-1.4, +3.5] | -3.6 [-4.8, -2.5] | -5.2 [-6.1, -4.4] | +1.6 [+0.2, +3.1] |
| `area_wl` | -3.1 [-3.7, -2.5] | -4.2 [-6.3, -2.1] | -1.1 [-3.3, +1.2] | -2.9 [-4.0, -1.8] | -3.3 [-4.1, -2.7] | +0.4 [-0.8, +1.7] |
| `area_fill` | -4.4 [-5.2, -3.7] | -2.6 [-4.9, -0.3] | +1.8 [-0.5, +4.2] | -2.8 [-4.0, -1.7] | -5.0 [-5.8, -4.1] | +2.1 [+0.7, +3.5] |
| `area_wl_fill` | -3.1 [-3.7, -2.5] | -4.2 [-6.3, -2.1] | -1.1 [-3.3, +1.2] | -2.9 [-4.0, -1.8] | -3.3 [-4.1, -2.7] | +0.4 [-0.8, +1.7] |
| `boost_area` | -0.0 [-0.4, +0.3] | +1.5 [+0.4, +2.7] | +1.6 [+0.5, +2.8] | +0.8 [+0.3, +1.3] | -0.2 [-0.6, +0.2] | +1.0 [+0.3, +1.7] |
| `boost_area_sw` | -0.6 [-1.0, -0.1] | +1.3 [-0.1, +2.8] | +1.9 [+0.4, +3.3] | +0.5 [-0.2, +1.2] | -0.8 [-1.3, -0.3] | +1.4 [+0.5, +2.2] |
| `boost_next3` | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| `boost_cross` | -3.4 [-3.9, -3.0] | -2.5 [-3.6, -1.5] | +0.9 [-0.3, +2.0] | -2.9 [-3.5, -2.4] | -3.6 [-4.1, -3.0] | +0.7 [-0.1, +1.5] |
| `area_rand_proof` | -6.4 [-7.1, -5.6] | -12.6 [-14.8, -10.6] | -6.3 [-8.4, -4.1] | -9.8 [-10.9, -8.8] | -5.8 [-6.6, -4.9] | -4.1 [-5.5, -2.7] |
| `area_rand_global` | -27.1 [-28.1, -26.0] | -21.5 [-24.0, -19.2] | +5.5 [+3.0, +8.0] | -21.2 [-22.5, -19.9] | -29.1 [-30.4, -27.9] | +8.0 [+6.2, +9.7] |
| `boost_rand_proof` | -0.3 [-0.7, +0.1] | -1.1 [-2.0, -0.2] | -0.8 [-1.8, +0.1] | -0.4 [-0.8, +0.0] | -0.3 [-0.7, +0.1] | -0.1 [-0.7, +0.5] |
| `boost_rand_global` | -0.8 [-1.0, -0.7] | -0.4 [-0.7, -0.1] | +0.4 [+0.1, +0.8] | -0.7 [-0.9, -0.5] | -0.9 [-1.1, -0.7] | +0.2 [-0.1, +0.5] |

Change in MRR against no filter by group:

| condition | stay | switch | proofs with a transition | proofs without one |
|---|---|---|---|---|
| `area` | -0.028 [-0.033, -0.024] | -0.030 [-0.046, -0.014] | -0.024 [-0.032, -0.017] | -0.031 [-0.036, -0.026] |
| `area_wl` | -0.019 [-0.023, -0.016] | -0.031 [-0.045, -0.016] | -0.020 [-0.027, -0.014] | -0.021 [-0.025, -0.017] |
| `area_fill` | -0.026 [-0.031, -0.022] | -0.022 [-0.037, -0.007] | -0.019 [-0.026, -0.012] | -0.030 [-0.034, -0.025] |
| `area_wl_fill` | -0.019 [-0.023, -0.016] | -0.031 [-0.045, -0.016] | -0.020 [-0.027, -0.014] | -0.021 [-0.025, -0.017] |
| `boost_area` | -0.000 [-0.002, +0.001] | +0.005 [-0.000, +0.010] | +0.004 [+0.001, +0.006] | -0.001 [-0.003, +0.000] |
| `boost_area_sw` | -0.003 [-0.005, -0.002] | +0.004 [-0.003, +0.012] | +0.002 [-0.001, +0.005] | -0.004 [-0.006, -0.002] |
| `boost_next3` | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| `boost_cross` | -0.016 [-0.017, -0.014] | -0.016 [-0.021, -0.010] | -0.015 [-0.017, -0.012] | -0.016 [-0.018, -0.014] |
| `area_rand_proof` | -0.038 [-0.043, -0.034] | -0.085 [-0.099, -0.070] | -0.062 [-0.069, -0.055] | -0.035 [-0.040, -0.030] |
| `area_rand_global` | -0.158 [-0.165, -0.151] | -0.149 [-0.167, -0.131] | -0.133 [-0.142, -0.124] | -0.169 [-0.177, -0.162] |
| `boost_rand_proof` | -0.002 [-0.003, -0.000] | -0.004 [-0.007, -0.001] | -0.002 [-0.004, -0.001] | -0.002 [-0.003, -0.000] |
| `boost_rand_global` | -0.003 [-0.004, -0.003] | -0.004 [-0.005, -0.002] | -0.003 [-0.004, -0.003] | -0.003 [-0.004, -0.003] |

Paired comparisons (all steps; recall in points, MRR in raw units):

| comparison | recall@10 | recall@100 | MRR | recall@10, switch steps |
|---|---|---|---|---|
| `boost_area` minus `boost_rand_proof` | +0.5 [+0.4, +0.6] | +1.7 [+1.5, +2.0] | +0.002 [+0.002, +0.003] | +2.6 [+1.6, +3.7] |
| `boost_area` minus `boost_rand_global` | +1.0 [+0.7, +1.3] | +3.5 [+3.0, +4.0] | +0.004 [+0.003, +0.005] | +2.0 [+0.9, +3.1] |
| `area` minus `area_rand_proof` | +2.6 [+2.3, +2.9] | +4.6 [+4.2, +5.0] | +0.016 [+0.014, +0.018] | +8.9 [+7.0, +10.8] |
| `area` minus `area_rand_global` | +21.6 [+20.7, +22.4] | +39.5 [+38.4, +40.7] | +0.127 [+0.122, +0.133] | +17.7 [+15.5, +20.2] |
| `boost_area` minus `boost_cross` | +3.5 [+3.0, +4.0] | +10.6 [+9.8, +11.4] | +0.016 [+0.014, +0.018] | +4.1 [+2.6, +5.7] |
| `area_fill` minus `area` | +0.5 [+0.3, +0.6] | +0.8 [+0.6, +1.0] | +0.003 [+0.002, +0.004] | +1.2 [+0.6, +1.8] |
| `area_wl_fill` minus `area_wl` | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.000 [+0.000, +0.000] | +0.0 [+0.0, +0.0] |

## LSA (TF-IDF + SVD)

All evaluation steps; second line of each cell: paired change against no filter (percentage points for recall, raw units for MRR).

| condition | recall@10 | recall@50 | recall@100 | MRR |
|---|---|---|---|---|
| `none` | 21.5% [20.7, 22.3] | 34.9% [33.8, 35.9] | 41.2% [40.1, 42.3] | 0.133 [0.128, 0.139] |
| `area` | 17.6% [16.9, 18.4]<br>-3.9 [-4.5, -3.3] | 29.6% [28.6, 30.6]<br>-5.3 [-6.1, -4.5] | 35.0% [34.0, 36.2]<br>-6.2 [-7.1, -5.4] | 0.108 [0.103, 0.114]<br>-0.025 [-0.028, -0.021] |
| `area_wl` | 18.3% [17.5, 19.0]<br>-3.2 [-3.7, -2.8] | 30.6% [29.6, 31.6]<br>-4.2 [-4.9, -3.6] | 36.4% [35.3, 37.5]<br>-4.8 [-5.6, -4.1] | 0.113 [0.107, 0.118]<br>-0.020 [-0.024, -0.017] |
| `area_fill` | 18.0% [17.2, 18.8]<br>-3.5 [-4.1, -3.0] | 30.2% [29.2, 31.2]<br>-4.7 [-5.5, -3.9] | 35.7% [34.7, 36.9]<br>-5.5 [-6.4, -4.7] | 0.111 [0.106, 0.116]<br>-0.022 [-0.026, -0.019] |
| `area_wl_fill` | 18.3% [17.5, 19.0]<br>-3.2 [-3.7, -2.8] | 30.6% [29.6, 31.6]<br>-4.2 [-4.9, -3.6] | 36.4% [35.3, 37.5]<br>-4.8 [-5.6, -4.1] | 0.113 [0.107, 0.118]<br>-0.020 [-0.024, -0.017] |
| `boost_area` | 21.7% [20.9, 22.6]<br>+0.2 [+0.1, +0.3] | 35.5% [34.5, 36.5]<br>+0.7 [+0.5, +0.8] | 41.9% [40.8, 43.0]<br>+0.7 [+0.4, +0.9] | 0.134 [0.129, 0.140]<br>+0.001 [+0.001, +0.002] |
| `boost_area_sw` | 21.3% [20.5, 22.1]<br>-0.2 [-0.5, +0.1] | 35.5% [34.5, 36.5]<br>+0.6 [+0.3, +1.1] | 42.0% [40.9, 43.1]<br>+0.8 [+0.3, +1.2] | 0.130 [0.125, 0.135]<br>-0.003 [-0.005, -0.001] |
| `boost_next3` | 21.6% [20.7, 22.4]<br>+0.1 [-0.1, +0.2] | 35.2% [34.1, 36.2]<br>+0.3 [+0.1, +0.5] | 41.5% [40.4, 42.6]<br>+0.3 [+0.1, +0.5] | 0.134 [0.128, 0.139]<br>+0.001 [+0.000, +0.001] |
| `boost_cross` | 20.9% [20.1, 21.7]<br>-0.6 [-0.7, -0.4] | 33.9% [32.9, 34.9]<br>-1.0 [-1.1, -0.8] | 40.1% [39.0, 41.2]<br>-1.1 [-1.3, -0.9] | 0.130 [0.125, 0.136]<br>-0.003 [-0.003, -0.002] |
| `area_rand_proof` | 15.9% [15.2, 16.6]<br>-5.6 [-6.2, -5.1] | 26.7% [25.7, 27.6]<br>-8.2 [-8.9, -7.5] | 31.6% [30.5, 32.6]<br>-9.7 [-10.5, -8.9] | 0.098 [0.093, 0.102]<br>-0.035 [-0.039, -0.032] |
| `area_rand_global` | 1.6% [1.5, 1.7]<br>-19.9 [-20.7, -19.1] | 2.7% [2.5, 2.8]<br>-32.2 [-33.2, -31.2] | 3.2% [3.1, 3.4]<br>-38.0 [-39.1, -36.9] | 0.010 [0.009, 0.010]<br>-0.123 [-0.129, -0.118] |
| `boost_rand_proof` | 21.6% [20.8, 22.5]<br>+0.1 [-0.0, +0.2] | 35.3% [34.2, 36.3]<br>+0.4 [+0.3, +0.6] | 41.7% [40.6, 42.8]<br>+0.5 [+0.3, +0.7] | 0.134 [0.128, 0.140]<br>+0.001 [+0.000, +0.001] |
| `boost_rand_global` | 21.5% [20.6, 22.3]<br>-0.0 [-0.1, -0.0] | 34.9% [33.8, 35.8]<br>-0.0 [-0.1, +0.0] | 41.2% [40.0, 42.3]<br>-0.1 [-0.1, -0.0] | 0.133 [0.128, 0.139]<br>-0.000 [-0.000, +0.000] |

Change in recall@10 against no filter by group (points):

| condition | stay | switch | switch minus stay | proofs with a transition | proofs without one | with minus without |
|---|---|---|---|---|---|---|
| `area` | -3.8 [-4.4, -3.2] | -4.3 [-6.2, -2.4] | -0.6 [-2.4, +1.3] | -3.5 [-4.5, -2.6] | -4.1 [-4.8, -3.4] | +0.5 [-0.7, +1.6] |
| `area_wl` | -3.0 [-3.5, -2.5] | -4.5 [-6.1, -2.9] | -1.6 [-3.2, +0.1] | -3.4 [-4.2, -2.6] | -3.2 [-3.8, -2.6] | -0.2 [-1.2, +0.8] |
| `area_fill` | -3.5 [-4.1, -2.9] | -3.6 [-5.4, -1.9] | -0.2 [-2.0, +1.6] | -3.0 [-3.9, -2.1] | -3.8 [-4.5, -3.1] | +0.8 [-0.3, +1.9] |
| `area_wl_fill` | -3.0 [-3.5, -2.5] | -4.5 [-6.1, -2.9] | -1.6 [-3.2, +0.1] | -3.4 [-4.2, -2.6] | -3.2 [-3.8, -2.6] | -0.2 [-1.2, +0.8] |
| `boost_area` | +0.2 [+0.0, +0.3] | +0.3 [-0.0, +0.7] | +0.2 [-0.3, +0.6] | +0.4 [+0.2, +0.7] | +0.1 [-0.1, +0.2] | +0.3 [+0.1, +0.6] |
| `boost_area_sw` | -0.4 [-0.8, -0.1] | +0.8 [-0.2, +1.8] | +1.2 [+0.2, +2.3] | +0.6 [+0.1, +1.1] | -0.7 [-1.1, -0.3] | +1.3 [+0.7, +1.9] |
| `boost_next3` | +0.0 [-0.1, +0.2] | +0.2 [-0.1, +0.4] | +0.1 [-0.2, +0.4] | +0.2 [-0.0, +0.3] | +0.0 [-0.1, +0.2] | +0.1 [-0.1, +0.4] |
| `boost_cross` | -0.6 [-0.8, -0.4] | -0.2 [-0.7, +0.2] | +0.4 [-0.1, +0.9] | -0.5 [-0.8, -0.3] | -0.6 [-0.8, -0.4] | +0.1 [-0.2, +0.4] |
| `area_rand_proof` | -4.9 [-5.5, -4.3] | -10.3 [-12.1, -8.7] | -5.5 [-7.3, -3.8] | -7.8 [-8.7, -7.0] | -4.3 [-5.1, -3.6] | -3.5 [-4.7, -2.4] |
| `area_rand_global` | -20.5 [-21.4, -19.6] | -17.3 [-19.4, -15.2] | +3.3 [+1.0, +5.5] | -16.4 [-17.6, -15.3] | -21.9 [-23.0, -20.9] | +5.5 [+4.0, +7.1] |
| `boost_rand_proof` | +0.1 [-0.0, +0.3] | +0.1 [-0.2, +0.3] | -0.0 [-0.4, +0.2] | +0.1 [-0.1, +0.3] | +0.1 [-0.1, +0.2] | +0.0 [-0.2, +0.3] |
| `boost_rand_global` | -0.0 [-0.1, -0.0] | -0.1 [-0.2, +0.0] | -0.0 [-0.2, +0.1] | -0.0 [-0.1, +0.0] | -0.0 [-0.1, -0.0] | +0.0 [-0.1, +0.1] |

Change in MRR against no filter by group:

| condition | stay | switch | proofs with a transition | proofs without one |
|---|---|---|---|---|
| `area` | -0.024 [-0.028, -0.020] | -0.034 [-0.047, -0.021] | -0.026 [-0.032, -0.020] | -0.024 [-0.029, -0.019] |
| `area_wl` | -0.018 [-0.021, -0.015] | -0.037 [-0.049, -0.025] | -0.024 [-0.030, -0.019] | -0.018 [-0.022, -0.014] |
| `area_fill` | -0.021 [-0.025, -0.018] | -0.029 [-0.042, -0.017] | -0.023 [-0.029, -0.017] | -0.022 [-0.026, -0.017] |
| `area_wl_fill` | -0.018 [-0.021, -0.015] | -0.037 [-0.049, -0.025] | -0.024 [-0.030, -0.019] | -0.018 [-0.022, -0.014] |
| `boost_area` | +0.001 [+0.000, +0.002] | +0.001 [-0.001, +0.003] | +0.001 [+0.000, +0.002] | +0.001 [+0.001, +0.002] |
| `boost_area_sw` | -0.004 [-0.007, -0.002] | -0.002 [-0.009, +0.005] | -0.000 [-0.003, +0.003] | -0.005 [-0.007, -0.002] |
| `boost_next3` | +0.000 [-0.000, +0.001] | -0.000 [-0.002, +0.002] | +0.001 [-0.000, +0.001] | +0.001 [+0.000, +0.001] |
| `boost_cross` | -0.003 [-0.004, -0.002] | -0.003 [-0.006, -0.001] | -0.003 [-0.004, -0.002] | -0.002 [-0.003, -0.002] |
| `area_rand_proof` | -0.030 [-0.034, -0.026] | -0.071 [-0.083, -0.058] | -0.052 [-0.058, -0.046] | -0.026 [-0.031, -0.021] |
| `area_rand_global` | -0.125 [-0.132, -0.120] | -0.119 [-0.136, -0.104] | -0.105 [-0.113, -0.097] | -0.134 [-0.141, -0.127] |
| `boost_rand_proof` | +0.001 [+0.000, +0.001] | -0.002 [-0.004, -0.000] | -0.000 [-0.001, +0.000] | +0.001 [+0.001, +0.002] |
| `boost_rand_global` | -0.000 [-0.000, +0.000] | -0.000 [-0.000, +0.000] | -0.000 [-0.000, +0.000] | -0.000 [-0.000, +0.000] |

Paired comparisons (all steps; recall in points, MRR in raw units):

| comparison | recall@10 | recall@100 | MRR | recall@10, switch steps |
|---|---|---|---|---|
| `boost_area` minus `boost_rand_proof` | +0.1 [+0.1, +0.2] | +0.2 [+0.1, +0.3] | +0.001 [+0.000, +0.001] | +0.3 [-0.1, +0.6] |
| `boost_area` minus `boost_rand_global` | +0.2 [+0.1, +0.4] | +0.7 [+0.5, +0.9] | +0.001 [+0.001, +0.002] | +0.4 [+0.0, +0.8] |
| `area` minus `area_rand_proof` | +1.7 [+1.5, +2.0] | +3.5 [+3.1, +3.8] | +0.011 [+0.009, +0.012] | +6.0 [+4.5, +7.7] |
| `area` minus `area_rand_global` | +16.0 [+15.3, +16.8] | +31.8 [+30.8, +32.9] | +0.099 [+0.094, +0.104] | +12.9 [+10.9, +14.9] |
| `boost_area` minus `boost_cross` | +0.8 [+0.6, +1.0] | +1.8 [+1.4, +2.1] | +0.004 [+0.003, +0.005] | +0.5 [-0.1, +1.1] |
| `area_fill` minus `area` | +0.4 [+0.2, +0.5] | +0.7 [+0.5, +0.9] | +0.002 [+0.002, +0.004] | +0.7 [+0.2, +1.2] |
| `area_wl_fill` minus `area_wl` | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.000 [+0.000, +0.000] | +0.0 [+0.0, +0.0] |

## BM25 + LSA fused (RRF)

All evaluation steps; second line of each cell: paired change against no filter (percentage points for recall, raw units for MRR).

| condition | recall@10 | recall@50 | recall@100 | MRR |
|---|---|---|---|---|
| `none` | 25.0% [24.1, 25.9] | 40.3% [39.2, 41.4] | 46.9% [45.8, 48.0] | 0.153 [0.148, 0.159] |
| `area` | 20.7% [19.8, 21.5]<br>-4.3 [-5.0, -3.7] | 33.6% [32.5, 34.6]<br>-6.7 [-7.5, -5.9] | 38.9% [37.8, 40.1]<br>-8.0 [-8.9, -7.2] | 0.125 [0.120, 0.130]<br>-0.029 [-0.032, -0.025] |
| `area_wl` | 21.6% [20.8, 22.4]<br>-3.4 [-4.0, -2.9] | 35.2% [34.1, 36.3]<br>-5.1 [-5.7, -4.4] | 41.1% [39.9, 42.2]<br>-5.9 [-6.5, -5.2] | 0.130 [0.125, 0.136]<br>-0.023 [-0.027, -0.020] |
| `area_fill` | 21.1% [20.3, 21.9]<br>-3.9 [-4.5, -3.3] | 34.2% [33.2, 35.3]<br>-6.0 [-6.8, -5.3] | 39.7% [38.6, 40.8]<br>-7.2 [-8.1, -6.4] | 0.128 [0.122, 0.133]<br>-0.026 [-0.029, -0.022] |
| `area_wl_fill` | 21.6% [20.8, 22.4]<br>-3.4 [-4.0, -2.9] | 35.2% [34.1, 36.3]<br>-5.1 [-5.7, -4.4] | 41.1% [39.9, 42.2]<br>-5.9 [-6.5, -5.2] | 0.130 [0.125, 0.136]<br>-0.023 [-0.027, -0.020] |
| `boost_area` | 25.2% [24.3, 26.1]<br>+0.2 [-0.0, +0.4] | 41.0% [39.9, 42.0]<br>+0.7 [+0.5, +0.9] | 47.7% [46.6, 48.8]<br>+0.8 [+0.5, +1.0] | 0.150 [0.144, 0.156]<br>-0.003 [-0.005, -0.002] |
| `boost_area_sw` | 24.8% [23.9, 25.7]<br>-0.2 [-0.5, +0.1] | 41.1% [40.0, 42.1]<br>+0.8 [+0.5, +1.1] | 47.7% [46.6, 48.8]<br>+0.8 [+0.5, +1.1] | 0.148 [0.142, 0.154]<br>-0.005 [-0.007, -0.003] |
| `boost_next3` | 25.0% [24.2, 25.9]<br>+0.0 [-0.1, +0.1] | 40.5% [39.4, 41.6]<br>+0.2 [+0.1, +0.4] | 47.1% [46.0, 48.3]<br>+0.2 [+0.1, +0.4] | 0.152 [0.146, 0.158]<br>-0.001 [-0.002, -0.000] |
| `boost_cross` | 24.0% [23.1, 24.8]<br>-1.0 [-1.3, -0.8] | 38.5% [37.4, 39.5]<br>-1.8 [-2.1, -1.5] | 44.6% [43.5, 45.7]<br>-2.3 [-2.6, -2.0] | 0.138 [0.132, 0.143]<br>-0.016 [-0.018, -0.014] |
| `area_rand_proof` | 18.5% [17.7, 19.3]<br>-6.5 [-7.1, -5.9] | 30.3% [29.3, 31.3]<br>-10.0 [-10.8, -9.2] | 35.0% [33.9, 36.1]<br>-11.9 [-12.8, -11.1] | 0.112 [0.107, 0.117]<br>-0.042 [-0.046, -0.038] |
| `area_rand_global` | 1.9% [1.7, 2.0]<br>-23.2 [-24.0, -22.3] | 3.1% [2.9, 3.3]<br>-37.2 [-38.2, -36.2] | 3.6% [3.5, 3.8]<br>-43.3 [-44.4, -42.2] | 0.011 [0.010, 0.012]<br>-0.142 [-0.148, -0.137] |
| `boost_rand_proof` | 25.0% [24.2, 25.9]<br>+0.0 [-0.2, +0.2] | 40.7% [39.6, 41.7]<br>+0.4 [+0.2, +0.6] | 47.2% [46.0, 48.2]<br>+0.2 [-0.0, +0.5] | 0.149 [0.143, 0.155]<br>-0.004 [-0.006, -0.003] |
| `boost_rand_global` | 24.9% [24.1, 25.8]<br>-0.1 [-0.1, -0.0] | 40.2% [39.1, 41.2]<br>-0.1 [-0.2, -0.1] | 46.7% [45.6, 47.8]<br>-0.2 [-0.3, -0.1] | 0.151 [0.146, 0.157]<br>-0.002 [-0.002, -0.002] |

Change in recall@10 against no filter by group (points):

| condition | stay | switch | switch minus stay | proofs with a transition | proofs without one | with minus without |
|---|---|---|---|---|---|---|
| `area` | -4.2 [-4.9, -3.5] | -5.8 [-7.7, -3.7] | -1.6 [-3.7, +0.5] | -3.8 [-4.9, -2.8] | -4.7 [-5.5, -3.9] | +0.9 [-0.4, +2.2] |
| `area_wl` | -3.1 [-3.7, -2.5] | -5.8 [-7.7, -3.9] | -2.7 [-4.7, -0.7] | -3.5 [-4.5, -2.6] | -3.4 [-4.0, -2.7] | -0.2 [-1.3, +1.0] |
| `area_fill` | -3.9 [-4.5, -3.2] | -4.6 [-6.5, -2.7] | -0.7 [-2.7, +1.2] | -3.1 [-4.2, -2.1] | -4.3 [-5.1, -3.6] | +1.2 [-0.0, +2.6] |
| `area_wl_fill` | -3.1 [-3.7, -2.5] | -5.8 [-7.7, -3.9] | -2.7 [-4.7, -0.7] | -3.5 [-4.5, -2.6] | -3.4 [-4.0, -2.7] | -0.2 [-1.3, +1.0] |
| `boost_area` | +0.1 [-0.2, +0.3] | +0.6 [+0.0, +1.2] | +0.5 [-0.1, +1.2] | +0.5 [+0.1, +0.9] | +0.0 [-0.3, +0.3] | +0.5 [+0.0, +1.0] |
| `boost_area_sw` | -0.3 [-0.7, +0.0] | +0.1 [-0.7, +0.9] | +0.4 [-0.5, +1.3] | +0.3 [-0.2, +0.8] | -0.5 [-0.9, -0.1] | +0.8 [+0.2, +1.4] |
| `boost_next3` | +0.1 [-0.1, +0.2] | -0.1 [-0.5, +0.2] | -0.2 [-0.6, +0.1] | +0.0 [-0.1, +0.2] | +0.0 [-0.1, +0.2] | +0.0 [-0.2, +0.2] |
| `boost_cross` | -1.0 [-1.2, -0.7] | -1.0 [-1.8, -0.3] | -0.0 [-0.8, +0.7] | -1.0 [-1.3, -0.6] | -1.1 [-1.4, -0.9] | +0.1 [-0.3, +0.6] |
| `area_rand_proof` | -5.6 [-6.3, -4.9] | -12.7 [-14.7, -10.9] | -7.1 [-9.1, -5.1] | -9.0 [-10.0, -8.0] | -5.1 [-5.9, -4.3] | -3.9 [-5.2, -2.7] |
| `area_rand_global` | -23.7 [-24.6, -22.7] | -20.6 [-23.0, -18.4] | +3.1 [+0.6, +5.5] | -18.9 [-20.1, -17.7] | -25.6 [-26.7, -24.4] | +6.7 [+5.0, +8.3] |
| `boost_rand_proof` | +0.0 [-0.2, +0.3] | -0.5 [-1.0, +0.0] | -0.5 [-1.1, +0.1] | +0.0 [-0.3, +0.3] | +0.0 [-0.2, +0.3] | -0.0 [-0.4, +0.4] |
| `boost_rand_global` | -0.1 [-0.1, -0.0] | -0.2 [-0.4, +0.0] | -0.1 [-0.3, +0.1] | -0.1 [-0.2, +0.0] | -0.1 [-0.1, -0.0] | -0.0 [-0.1, +0.1] |

Change in MRR against no filter by group:

| condition | stay | switch | proofs with a transition | proofs without one |
|---|---|---|---|---|
| `area` | -0.028 [-0.033, -0.024] | -0.035 [-0.050, -0.020] | -0.027 [-0.033, -0.020] | -0.030 [-0.035, -0.025] |
| `area_wl` | -0.021 [-0.025, -0.018] | -0.038 [-0.052, -0.025] | -0.025 [-0.032, -0.019] | -0.022 [-0.026, -0.018] |
| `area_fill` | -0.026 [-0.030, -0.021] | -0.028 [-0.043, -0.014] | -0.022 [-0.028, -0.016] | -0.028 [-0.033, -0.023] |
| `area_wl_fill` | -0.021 [-0.025, -0.018] | -0.038 [-0.051, -0.025] | -0.025 [-0.032, -0.019] | -0.022 [-0.026, -0.018] |
| `boost_area` | -0.004 [-0.006, -0.002] | -0.000 [-0.007, +0.006] | -0.002 [-0.004, +0.001] | -0.004 [-0.006, -0.002] |
| `boost_area_sw` | -0.006 [-0.008, -0.004] | -0.004 [-0.012, +0.004] | -0.004 [-0.008, -0.001] | -0.006 [-0.008, -0.003] |
| `boost_next3` | -0.001 [-0.002, -0.000] | -0.001 [-0.004, +0.002] | -0.000 [-0.002, +0.001] | -0.002 [-0.003, -0.001] |
| `boost_cross` | -0.015 [-0.018, -0.013] | -0.017 [-0.023, -0.011] | -0.016 [-0.020, -0.013] | -0.015 [-0.018, -0.013] |
| `area_rand_proof` | -0.036 [-0.041, -0.032] | -0.080 [-0.094, -0.066] | -0.059 [-0.065, -0.052] | -0.032 [-0.038, -0.027] |
| `area_rand_global` | -0.144 [-0.151, -0.138] | -0.139 [-0.158, -0.122] | -0.121 [-0.130, -0.113] | -0.154 [-0.162, -0.147] |
| `boost_rand_proof` | -0.005 [-0.006, -0.003] | -0.006 [-0.011, -0.000] | -0.005 [-0.007, -0.003] | -0.004 [-0.006, -0.002] |
| `boost_rand_global` | -0.002 [-0.002, -0.002] | -0.003 [-0.004, -0.001] | -0.002 [-0.003, -0.002] | -0.002 [-0.002, -0.002] |

Paired comparisons (all steps; recall in points, MRR in raw units):

| comparison | recall@10 | recall@100 | MRR | recall@10, switch steps |
|---|---|---|---|---|
| `boost_area` minus `boost_rand_proof` | +0.2 [+0.1, +0.3] | +0.5 [+0.4, +0.7] | +0.001 [+0.001, +0.002] | +1.0 [+0.4, +1.7] |
| `boost_area` minus `boost_rand_global` | +0.3 [+0.1, +0.5] | +0.9 [+0.7, +1.2] | -0.001 [-0.003, +0.000] | +0.8 [+0.2, +1.4] |
| `area` minus `area_rand_proof` | +2.2 [+1.9, +2.4] | +3.9 [+3.6, +4.3] | +0.013 [+0.011, +0.015] | +6.9 [+5.3, +8.6] |
| `area` minus `area_rand_global` | +18.8 [+18.0, +19.6] | +35.3 [+34.3, +36.4] | +0.114 [+0.109, +0.119] | +14.8 [+12.8, +16.9] |
| `boost_area` minus `boost_cross` | +1.3 [+1.0, +1.6] | +3.1 [+2.7, +3.5] | +0.012 [+0.010, +0.015] | +1.6 [+0.7, +2.6] |
| `area_fill` minus `area` | +0.5 [+0.3, +0.6] | +0.8 [+0.5, +1.0] | +0.003 [+0.002, +0.004] | +1.2 [+0.6, +1.8] |
| `area_wl_fill` minus `area_wl` | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.000 [+0.000, +0.000] | +0.0 [+0.0, +0.0] |

## Bonus size (BM25 + popularity, evaluation folds)

Change in recall@10 against no filter (points) as beta grows; the same bonus given to the step's own area, to other areas, and to a random area. This sweep is descriptive: beta is chosen on the tuning fold above, not here.

| beta | steps | step's area | other areas | random (proof) | random (all) |
|---|---|---|---|---|---|
| 0.05 | all | +0.2 [+0.1, +0.4] | -0.4 [-0.5, -0.2] | +0.1 [-0.1, +0.2] | -0.0 [-0.1, +0.0] |
| 0.05 | stay | +0.1 [-0.1, +0.2] | -0.3 [-0.5, -0.2] | +0.0 [-0.1, +0.2] | -0.0 [-0.1, -0.0] |
| 0.05 | switch | +1.2 [+0.6, +2.0] | -0.5 [-1.1, +0.0] | +0.1 [-0.5, +0.6] | -0.0 [-0.2, +0.1] |
| 0.1 | all | +0.2 [-0.0, +0.4] | -1.3 [-1.6, -1.0] | -0.0 [-0.2, +0.2] | -0.1 [-0.2, -0.1] |
| 0.1 | stay | +0.1 [-0.2, +0.3] | -1.3 [-1.6, -0.9] | -0.0 [-0.3, +0.2] | -0.2 [-0.2, -0.1] |
| 0.1 | switch | +1.3 [+0.5, +2.2] | -0.7 [-1.3, -0.1] | -0.1 [-0.8, +0.6] | -0.2 [-0.4, -0.0] |
| 0.2 | all | +0.2 [-0.1, +0.5] | -3.3 [-3.7, -3.0] | -0.3 [-0.6, -0.0] | -0.8 [-0.9, -0.7] |
| 0.2 | stay | -0.0 [-0.4, +0.3] | -3.4 [-3.9, -3.0] | -0.3 [-0.7, +0.1] | -0.8 [-1.0, -0.7] |
| 0.2 | switch | +1.5 [+0.4, +2.7] | -2.5 [-3.6, -1.5] | -1.1 [-2.0, -0.2] | -0.4 [-0.7, -0.1] |
| 0.3 | all | -0.3 [-0.7, +0.0] | -6.8 [-7.4, -6.3] | -1.1 [-1.5, -0.8] | -2.4 [-2.7, -2.2] |
| 0.3 | stay | -0.6 [-1.0, -0.1] | -7.1 [-7.7, -6.4] | -1.0 [-1.4, -0.6] | -2.6 [-2.9, -2.3] |
| 0.3 | switch | +1.3 [-0.1, +2.8] | -4.8 [-6.3, -3.5] | -2.3 [-3.4, -1.2] | -1.6 [-2.2, -1.0] |
| 0.5 | all | -1.9 [-2.4, -1.4] | -15.3 [-16.2, -14.6] | -3.6 [-4.1, -3.1] | -9.4 [-9.9, -8.8] |
| 0.5 | stay | -2.3 [-2.9, -1.7] | -16.2 [-17.2, -15.3] | -3.3 [-3.9, -2.7] | -9.8 [-10.4, -9.2] |
| 0.5 | switch | +0.1 [-1.8, +2.1] | -9.8 [-11.7, -8.1] | -6.2 [-7.9, -4.7] | -7.2 [-8.6, -5.9] |
| 1 | all | -4.2 [-4.8, -3.5] | -21.9 [-22.9, -21.0] | -6.9 [-7.6, -6.3] | -26.0 [-26.9, -25.1] |
| 1 | stay | -4.4 [-5.2, -3.7] | -23.2 [-24.3, -22.1] | -6.1 [-6.8, -5.4] | -26.8 [-27.9, -25.8] |
| 1 | switch | -2.6 [-4.9, -0.3] | -13.9 [-16.1, -11.9] | -12.2 [-14.2, -10.2] | -21.2 [-23.7, -19.0] |

## Caveats

* LSA is a linear, count-based model fitted on the premise corpus alone; a neural retriever trained on proof data could use area information differently, and this run says nothing about one.
* The fused retriever ranks by rank positions only, so the hard filter restricts the fused order rather than fusing two filtered rankings.
* The random conditions average a few draws per step; the intervals resample proofs, not draws.
* Steps, targets, the whitelist and the area of a premise are those of the earlier check, with its caveats (targets from tactic text only, folder areas, no accessibility restriction).

## Command

From the repository root, with the inputs of the earlier check (LeanDojo tables in `data/leandojo/`, the judge sample in `data/pilot3/`, the premise labels of `markov-lean premise-labels`):

```
PYTHONPATH=src python -m markov_lean.retrieval_check --reframe \
    --premise results/premise-switches/all_proofs/labels.parquet \
    --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet \
    --corpus data/leandojo/leandojo_train.parquet data/leandojo/leandojo_val.parquet data/leandojo/leandojo_test.parquet \
    --out results/reframe/retrieval --cache /tmp/work/retrieval_cache
```

This checkout holds none of those four inputs, so the run behind these numbers read the same files from a copy outside the repository; `summary.json` records the exact command and paths.

Runtime: 17 minutes on 4 CPU cores with the cache of the earlier check in place (add about 15 minutes to build it). No API call, no download. Tests: `PYTHONPATH=src python -m pytest -q tests/test_retrieval_check.py tests/test_retrieval_conditions.py`.

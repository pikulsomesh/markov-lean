# Premise retrieval recall with transition-aware reranking

Existing data only, no API call. Command: `python -m markov_lean.retrieval_recall --cache /tmp/work/retrieval_cache --out results/rebuild/retrieval`. 2000 bootstrap resamples of proofs, 95% percentile intervals; differences paired. Run time 752 s.

Terms. BM25 (Okapi best matching 25) ranks candidate lemmas by the goal's words; BM25 + popularity adds gamma times the lemma's log citation count in the training folds. Recall@k is the share of a step's cited lemmas among the k ranked highest, averaged over steps; MRR (mean reciprocal rank) is the mean over steps of one over the rank of the best-ranked cited lemma. An area is a two-digit MSC 2020 (Mathematics Subject Classification) code: the step's is the Claude judges' consensus, a lemma's that of its Mathlib folder. Each reranker adds lambda ln w(a, c) to the base score, with the BM25 part divided by the query's top BM25 score: transition-aware w = P[a, c] (Mathlib moves, stays included, add-one smoothing, other folds only); destination frequency w = share of arrivals in c; random w = a row-permuted P with the transition-aware lambda; candidates with no area get w = 1/63. The current-area filter keeps only candidates in the step's area.

## Plain-language summary

* **BM25.** Recall@10 26.9 [25.9, 27.8]%. Current-area filter: change -5.0 [-5.6, -4.4] points. Transition-aware rerank (lambda = 0.02): +0.1 [-0.1, +0.2] points at 10, +0.6 [+0.3, +0.9] at 100, MRR +0.001 [+0.001, +0.002]. Destination-frequency rerank (lambda = 0): +0.0 [+0.0, +0.0] points at 10. Random rerank (mean of 5 seeds): -0.1 [-0.2, -0.0] points at 10. Transition minus destination: +0.1 [-0.1, +0.2]; transition minus random: +0.2 [+0.0, +0.3].
  On switch steps (the next step changes area), transition-aware minus base: +0.7 [+0.0, +1.4] points at 10; current-area filter -6.1 [-8.2, -4.0].
* **BM25 + popularity.** Recall@10 28.6 [27.6, 29.5]%. Current-area filter: change -4.6 [-5.3, -4.0] points. Transition-aware rerank (lambda = 0.05): -0.0 [-0.4, +0.3] points at 10, -1.1 [-1.6, -0.6] at 100, MRR -0.001 [-0.002, +0.001]. Destination-frequency rerank (lambda = 0.02): +0.0 [-0.1, +0.2] points at 10. Random rerank (mean of 5 seeds): -2.3 [-2.5, -2.0] points at 10. Transition minus destination: -0.1 [-0.4, +0.2]; transition minus random: +2.2 [+1.9, +2.6].
  On switch steps (the next step changes area), transition-aware minus base: +1.7 [+0.6, +2.8] points at 10; current-area filter -3.8 [-6.1, -1.3].

## Data

* Candidate pool: 61,540 Mathlib theorems with a tactic proof in LeanDojo Benchmark 4 (59,236 with a folder area). Text: full name and statement.
* Evaluation: 15,322 steps of 4,889 proofs in folds 1 to 4, 20,272 cited premises (10,864 stay steps, 1,172 switch steps; the rest have no consensus area on the next step and count only in 'all'). Tuning: 3,684 steps of fold 0. The stay and switch split uses the next step's label, which a prover does not have, so it describes where reranking helps; it is not a condition a prover could select on. As in `retrieval_check`, the step's area is the consensus of judges that read the tactic text, which can name the cited lemmas.
* Transition statistics: 7,779 consensus-labelled Mathlib proofs (per fold 1,554, 1,671, 1,698, 1,464, 1,392); a step in fold f uses the four other folds only.
* Inputs are the `retrieval_check` cache `/tmp/work/retrieval_cache` (SHA-256 prefixes in summary.json). Check against the committed `results/robustness/retrieval_check/recall.csv`: bm25 base R@10 committed 26.88%, here 26.88%; bm25 base R@100 committed 47.47%, here 47.47%; bm25 area_filter R@10 committed 21.86%, here 21.86%; bm25 area_filter R@100 committed 38.90%, here 38.90%.
* Tuned on fold 0: gamma = 0.3; lambda bm25:transition = 0.02, bm25:destination = 0, bm25_pop:transition = 0.05, bm25_pop:destination = 0.02, bm25:random0 = 0.02, bm25:random1 = 0.02, bm25:random2 = 0.02, bm25:random3 = 0.02, bm25:random4 = 0.02, bm25_pop:random0 = 0.05, bm25_pop:random1 = 0.05, bm25_pop:random2 = 0.05, bm25_pop:random3 = 0.05, bm25_pop:random4 = 0.05.

## Recall and MRR

Recall in %, MRR as a fraction; all evaluation steps.

| base | condition | Recall@10 | Recall@50 | Recall@100 | MRR |
|---|---|---|---|---|---|
| BM25 | base retrieval | 26.9 [25.9, 27.8] | 41.1 [40.0, 42.3] | 47.5 [46.3, 48.6] | 0.161 [0.155, 0.168] |
| BM25 | current-area filter | 21.9 [21.0, 22.7] | 33.9 [32.8, 35.0] | 38.9 [37.8, 40.0] | 0.131 [0.125, 0.136] |
| BM25 | transition-aware rerank | 26.9 [26.0, 27.9] | 41.7 [40.6, 42.9] | 48.1 [46.9, 49.2] | 0.162 [0.156, 0.169] |
| BM25 | destination-frequency rerank | 26.9 [25.9, 27.8] | 41.1 [40.0, 42.3] | 47.5 [46.3, 48.6] | 0.161 [0.155, 0.168] |
| BM25 | random rerank (5 seeds) | 26.8 [25.8, 27.7] | 40.7 [39.6, 41.8] | 46.6 [45.5, 47.8] | 0.161 [0.155, 0.167] |
| BM25 + popularity | base retrieval | 28.6 [27.6, 29.5] | 45.7 [44.5, 46.8] | 53.9 [52.7, 55.0] | 0.170 [0.164, 0.176] |
| BM25 + popularity | current-area filter | 23.9 [23.0, 24.8] | 38.0 [36.9, 39.1] | 43.9 [42.8, 45.0] | 0.141 [0.135, 0.147] |
| BM25 + popularity | transition-aware rerank | 28.5 [27.6, 29.5] | 45.4 [44.3, 46.5] | 52.8 [51.7, 53.9] | 0.169 [0.163, 0.175] |
| BM25 + popularity | destination-frequency rerank | 28.6 [27.6, 29.6] | 45.4 [44.3, 46.5] | 53.4 [52.2, 54.5] | 0.170 [0.164, 0.176] |
| BM25 + popularity | random rerank (5 seeds) | 26.3 [25.4, 27.2] | 39.8 [38.7, 40.8] | 45.7 [44.6, 46.7] | 0.160 [0.153, 0.166] |

## Change against the base retriever (paired)

Percentage points for recall, fraction for MRR.

| base | condition | steps | Recall@10 | Recall@50 | Recall@100 | MRR |
|---|---|---|---|---|---|---|
| BM25 | current-area filter | all | -5.0 [-5.6, -4.4] | -7.3 [-8.1, -6.5] | -8.6 [-9.4, -7.7] | -0.030 [-0.034, -0.026] |
| BM25 | current-area filter | stay | -4.8 [-5.5, -4.1] | -7.1 [-8.0, -6.2] | -8.4 [-9.4, -7.4] | -0.029 [-0.033, -0.025] |
| BM25 | current-area filter | switch | -6.1 [-8.2, -4.0] | -8.1 [-10.9, -5.4] | -9.2 [-12.2, -6.3] | -0.040 [-0.056, -0.025] |
| BM25 | transition-aware rerank | all | +0.1 [-0.1, +0.2] | +0.6 [+0.3, +0.8] | +0.6 [+0.3, +0.9] | +0.001 [+0.001, +0.002] |
| BM25 | transition-aware rerank | stay | -0.0 [-0.2, +0.2] | +0.4 [+0.1, +0.7] | +0.5 [+0.2, +0.9] | +0.001 [+0.000, +0.001] |
| BM25 | transition-aware rerank | switch | +0.7 [+0.0, +1.4] | +1.2 [+0.4, +2.1] | +1.3 [+0.4, +2.2] | +0.001 [-0.002, +0.004] |
| BM25 | destination-frequency rerank | all | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.000 [+0.000, +0.000] |
| BM25 | destination-frequency rerank | stay | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.000 [+0.000, +0.000] |
| BM25 | destination-frequency rerank | switch | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.000 [+0.000, +0.000] |
| BM25 | random rerank (5 seeds) | all | -0.1 [-0.2, -0.0] | -0.5 [-0.6, -0.4] | -0.8 [-1.0, -0.7] | -0.001 [-0.001, -0.000] |
| BM25 | random rerank (5 seeds) | stay | -0.1 [-0.2, +0.0] | -0.5 [-0.7, -0.4] | -0.8 [-1.0, -0.7] | -0.000 [-0.001, +0.000] |
| BM25 | random rerank (5 seeds) | switch | -0.1 [-0.3, +0.1] | -0.2 [-0.7, +0.3] | -0.5 [-1.1, -0.0] | -0.001 [-0.003, +0.000] |
| BM25 | transition minus destination | all | +0.1 [-0.1, +0.2] | +0.6 [+0.3, +0.8] | +0.6 [+0.3, +0.9] | +0.001 [+0.001, +0.002] |
| BM25 | transition minus destination | stay | -0.0 [-0.2, +0.2] | +0.4 [+0.1, +0.7] | +0.5 [+0.2, +0.9] | +0.001 [+0.000, +0.001] |
| BM25 | transition minus destination | switch | +0.7 [+0.0, +1.4] | +1.2 [+0.4, +2.1] | +1.3 [+0.4, +2.2] | +0.001 [-0.002, +0.004] |
| BM25 | transition minus random | all | +0.2 [+0.0, +0.3] | +1.0 [+0.8, +1.3] | +1.4 [+1.1, +1.7] | +0.002 [+0.001, +0.002] |
| BM25 | transition minus random | stay | +0.1 [-0.1, +0.3] | +0.9 [+0.6, +1.2] | +1.4 [+1.0, +1.7] | +0.001 [+0.000, +0.002] |
| BM25 | transition minus random | switch | +0.8 [+0.2, +1.5] | +1.4 [+0.6, +2.2] | +1.8 [+1.0, +2.7] | +0.002 [-0.000, +0.004] |
| BM25 + popularity | current-area filter | all | -4.6 [-5.3, -4.0] | -7.7 [-8.6, -6.9] | -10.0 [-10.9, -9.0] | -0.029 [-0.033, -0.025] |
| BM25 + popularity | current-area filter | stay | -4.8 [-5.5, -4.0] | -7.7 [-8.7, -6.8] | -10.0 [-11.0, -9.0] | -0.028 [-0.033, -0.024] |
| BM25 + popularity | current-area filter | switch | -3.8 [-6.1, -1.3] | -7.1 [-10.1, -4.1] | -9.1 [-12.4, -5.8] | -0.030 [-0.047, -0.014] |
| BM25 + popularity | transition-aware rerank | all | -0.0 [-0.4, +0.3] | -0.3 [-0.8, +0.2] | -1.1 [-1.6, -0.6] | -0.001 [-0.002, +0.001] |
| BM25 + popularity | transition-aware rerank | stay | -0.3 [-0.7, +0.1] | -0.7 [-1.2, -0.1] | -1.5 [-2.1, -0.9] | -0.002 [-0.004, -0.000] |
| BM25 + popularity | transition-aware rerank | switch | +1.7 [+0.6, +2.8] | +1.8 [+0.1, +3.4] | +2.3 [+0.3, +4.4] | +0.006 [+0.001, +0.012] |
| BM25 + popularity | destination-frequency rerank | all | +0.0 [-0.1, +0.2] | -0.3 [-0.4, -0.1] | -0.5 [-0.7, -0.3] | +0.000 [-0.000, +0.000] |
| BM25 + popularity | destination-frequency rerank | stay | +0.0 [-0.1, +0.2] | -0.2 [-0.4, -0.0] | -0.4 [-0.6, -0.1] | +0.000 [-0.000, +0.000] |
| BM25 + popularity | destination-frequency rerank | switch | +0.1 [-0.4, +0.6] | -0.3 [-1.0, +0.3] | -0.9 [-1.8, -0.2] | +0.000 [-0.002, +0.002] |
| BM25 + popularity | random rerank (5 seeds) | all | -2.3 [-2.5, -2.0] | -5.9 [-6.4, -5.5] | -8.2 [-8.7, -7.7] | -0.010 [-0.011, -0.009] |
| BM25 + popularity | random rerank (5 seeds) | stay | -2.4 [-2.7, -2.1] | -6.2 [-6.6, -5.7] | -8.6 [-9.2, -8.0] | -0.010 [-0.011, -0.009] |
| BM25 + popularity | random rerank (5 seeds) | switch | -1.2 [-1.9, -0.5] | -4.9 [-6.1, -3.6] | -6.3 [-7.9, -4.9] | -0.006 [-0.009, -0.004] |
| BM25 + popularity | transition minus destination | all | -0.1 [-0.4, +0.2] | -0.0 [-0.5, +0.5] | -0.6 [-1.1, -0.1] | -0.001 [-0.002, +0.000] |
| BM25 + popularity | transition minus destination | stay | -0.4 [-0.8, +0.0] | -0.5 [-1.0, +0.1] | -1.1 [-1.7, -0.5] | -0.002 [-0.004, -0.001] |
| BM25 + popularity | transition minus destination | switch | +1.6 [+0.5, +2.7] | +2.1 [+0.4, +3.7] | +3.2 [+1.4, +5.3] | +0.006 [+0.000, +0.012] |
| BM25 + popularity | transition minus random | all | +2.2 [+1.9, +2.6] | +5.7 [+5.1, +6.2] | +7.1 [+6.5, +7.7] | +0.009 [+0.008, +0.011] |
| BM25 + popularity | transition minus random | stay | +2.1 [+1.7, +2.5] | +5.5 [+4.9, +6.1] | +7.1 [+6.5, +7.8] | +0.008 [+0.007, +0.010] |
| BM25 + popularity | transition minus random | switch | +2.9 [+1.7, +4.0] | +6.6 [+4.9, +8.4] | +8.5 [+6.6, +10.6] | +0.013 [+0.008, +0.018] |

## Random seeds

| base | seed | lambda | Recall@10 | change against base |
|---|---|---|---|---|
| BM25 | 0 | 0.02 | 26.7 [25.8, 27.6] | -0.2 [-0.3, -0.1] |
| BM25 | 1 | 0.02 | 26.7 [25.8, 27.7] | -0.2 [-0.3, -0.0] |
| BM25 | 2 | 0.02 | 26.9 [25.9, 27.8] | -0.0 [-0.1, +0.1] |
| BM25 | 3 | 0.02 | 26.9 [25.9, 27.8] | -0.0 [-0.1, +0.1] |
| BM25 | 4 | 0.02 | 26.7 [25.7, 27.6] | -0.2 [-0.3, -0.1] |
| BM25 + popularity | 0 | 0.05 | 26.7 [25.8, 27.7] | -1.9 [-2.2, -1.6] |
| BM25 + popularity | 1 | 0.05 | 25.9 [25.0, 26.9] | -2.7 [-3.0, -2.3] |
| BM25 + popularity | 2 | 0.05 | 26.7 [25.8, 27.7] | -1.8 [-2.2, -1.5] |
| BM25 + popularity | 3 | 0.05 | 26.4 [25.4, 27.3] | -2.2 [-2.6, -1.8] |
| BM25 + popularity | 4 | 0.05 | 25.9 [24.9, 26.8] | -2.7 [-3.1, -2.3] |

## Sensitivity to lambda (evaluation folds, Recall@10 in %, all steps)

| base | condition | lambda 0.005 | lambda 0.01 | lambda 0.02 | lambda 0.05 | lambda 0.1 | lambda 0.2 | lambda 0.5 |
|---|---|---|---|---|---|---|---|---|
| BM25 | transition-aware rerank | 27.0 [26.1, 28.0] | 26.9 [26.1, 28.0] | 26.9 [26.0, 27.9] | 26.6 [25.6, 27.5] | 24.9 [24.1, 26.0] | 22.8 [21.9, 23.7] | 22.2 [21.4, 23.1] |
| BM25 | destination-frequency rerank | 26.9 [26.0, 27.9] | 26.9 [26.0, 27.9] | 26.8 [25.9, 27.9] | 26.6 [25.7, 27.7] | 25.9 [24.9, 26.8] | 24.3 [23.5, 25.3] | 18.3 [17.6, 19.1] |
| BM25 | random rerank (5 seeds) | 26.9 [25.9, 27.9] | 26.8 [25.9, 27.9] | 26.8 [25.8, 27.8] | 25.2 [24.4, 26.2] | 15.7 [15.1, 16.4] | 5.9 [5.5, 6.3] | 2.6 [2.4, 2.8] |
| BM25 + popularity | transition-aware rerank | 28.7 [27.7, 29.8] | 28.7 [27.7, 29.9] | 28.7 [27.8, 29.9] | 28.5 [27.5, 29.6] | 26.7 [25.8, 27.7] | 24.7 [23.8, 25.6] | 24.2 [23.3, 25.1] |
| BM25 + popularity | destination-frequency rerank | 28.5 [27.5, 29.6] | 28.6 [27.6, 29.7] | 28.6 [27.6, 29.7] | 28.4 [27.4, 29.5] | 27.5 [26.6, 28.6] | 25.5 [24.6, 26.5] | 18.7 [17.8, 19.4] |
| BM25 + popularity | random rerank (5 seeds) | 28.6 [27.6, 29.6] | 28.5 [27.5, 29.6] | 28.4 [27.4, 29.5] | 26.3 [25.4, 27.4] | 15.5 [14.8, 16.1] | 6.1 [5.7, 6.5] | 3.0 [2.8, 3.2] |

Sweep intervals use 200 resamples; random is the mean over the five seeds. The tuned lambda is the fold-0 choice; the sweep shows how much the choice matters on the scored folds.

## What is not here

* Research projects. Their cited lemmas are project lemmas or Mathlib lemmas of the Mathlib version each project pins, while the candidate pool is LeanDojo Benchmark 4's Mathlib snapshot; scoring them would need, per project, a candidate pool of its own lemmas with statements and a resolver of its cited names at its pinned Mathlib version. The traces carry cited names (`csv/premises.csv` for Navier-Stokes, Euler and RH) but no such pool is built in the repository.
* Dense retrievers. As in `retrieval_check`, only bag-of-words retrievers run here (no model download).

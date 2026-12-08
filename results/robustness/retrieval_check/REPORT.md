# Premise retrieval with and without the step's area

Does knowing a step's mathematical area help or hurt a real premise retriever? The paper's count (limiting retrieval to the goal's area would exclude a cited premise on 33.1% [31.9, 34.4] of steps) uses no retriever. Here a retriever ranks the whole premise corpus for each step's goal, and we measure how many of the step's cited premises it finds, with and without area information.

## Plain-language summary

Numbers are for BM25 + popularity, the stronger of the two retrievers, on 15,322 steps of 4,889 proofs; the BM25 tables below point the same way.

* **A hard area filter loses recall.** Filtering to the step's area lets through 59.2% [58.0, 60.4] of cited premises (recall@all), so a filtered retriever can never find the rest. Recall@10 falls from 28.6% [27.6, 29.5] to 23.9% [23.0, 24.8] (-4.6 [-5.4, -4.0] points) and recall@100 from 53.9% [52.7, 54.9] to 43.9% [42.8, 45.1] (-10.0 [-11.0, -9.0] points). The loss in the top 10 is smaller than the share filtered out because the unfiltered retriever already ranks premises from other areas low: it puts 14.9% [13.7, 16.1] of them in its top 10, against 33.5% [32.2, 34.7] of premises from the step's own area.
* **The whitelist removes about half of it.** Always allowing infrastructure premises raises recall@all to 78.7% [77.7, 79.7]; it wins back 48.3% [42.7, 54.2] of the recall@100 the area filter lost and 31.2% [24.0, 38.9] of the recall@10. The filtered retriever still trails the unfiltered one (-3.2 [-3.8, -2.6] points at 10, -5.2 [-6.0, -4.3] at 100). The rest of the loss is ordinary mathematics from other areas: of the cited premises outside the whitelist, the step's area holds 70.6% [69.2, 71.8] (so about 3 in 10 lie elsewhere, in line with the paper's count without a retriever).
* **The file-area baseline is at least as good.** Filtering to the area of the theorem's file lets through 60.9% [59.7, 62.1] of cited premises (step area minus file area: -1.7 [-2.8, -0.7] points) and changes recall@10 by -1.4 [-1.8, -0.9] points, against -4.6 [-5.4, -4.0] for the judged step area (difference -3.3 [-3.9, -2.7]). As a hard filter, the judges' step area does worse than the file's folder.
* **Switch steps.** A hard area filter lets through 49.3% [46.3, 52.3] of the premises cited at switch steps against 61.6% [60.2, 63.0] at stay steps. A soft bonus for the step's own area (beta = 0.2) changes recall@10 by +1.5 [+0.4, +2.7] points on switch steps and -0.0 [-0.4, +0.3] on stay steps (+0.2 [-0.1, +0.5] on all steps): small, and on switch steps only. A bonus for the three predicted next areas did not help on the tuning fold (beta = 0.0); tuned for switch steps (beta = 0.2, an upper bound) it changes recall@10 on switch steps by +0.2 [-0.6, +0.9] points and on stay steps by -0.4 [-0.8, -0.2].

## Definitions

* **Area**: a two-digit MSC 2020 class (Mathematics Subject Classification). A step's area is the class both Claude judges gave its goal (the consensus). A premise's area is the class of its Mathlib folder (`configs/premise_msc.yaml`, glue folders keeping their code).
* **Cited premises** (the targets): lemma names parsed from the tactic text and resolved exactly or inside the theorem's own namespaces, kept when the lemma is in the corpus. The theorem being proved is never a target or a candidate.
* **Recall@k**: the share of a step's cited premises among the k premises the retriever ranks highest, averaged over steps (ties in random order, in expectation). **Recall@all** is the share a filter lets through at all, the ceiling for any retriever that uses the filter.
* **BM25** (Okapi best matching 25): a bag-of-words ranking. Each distinct term of the goal adds its inverse document frequency (rarer terms weigh more) times a saturating function of how often it occurs in the premise, normalised by premise length (k1 = 1.2, b = 0.75). Terms are identifiers, their dotted and underscored parts, and non-ASCII symbols such as ∑ or ≤.
* **BM25 + popularity**: BM25 divided by the query's top score, plus gamma times the premise's log citation count in Mathlib proofs from other folds, scaled to [0, 1]; gamma tuned on the tuning fold (gamma = 0.3).
* **Switch step**: the next step's consensus area differs from this step's. **Stay step**: it is the same. Steps whose next step has no consensus area count only in "all".
* **Infrastructure whitelist** (always allowed in the `_wl` conditions): premises in folders that map to no area or to a glue folder (logic, sets, basic order, `Data/Fin`, `Data/Fintype`, `Data/List`, intervals, `Algebra/Order` inequalities, the basic group and ring identities), premises outside Mathlib, names whose last part is about casts, coercions or algebra maps (`cast`, `coe`, `natCast`, `intCast`, `ofNat`, `algebraMap`, `toReal`, `ofReal`, `lift`), and basic ring and order identities by name (`mul_comm`, `add_assoc`, `mul_one`, `sub_self`, `two_mul`, `le_trans`, `mul_pos`, `add_le_add`, `sq_nonneg` and about 120 others; `INFRA_NAME_RE` and `BASIC_IDENTITIES` in the module).

Conditions:

* `none`: no filter
* `area`: hard filter: premise area equals the step's consensus area
* `area_wl`: hard filter to the step's area, infrastructure whitelist always allowed
* `file`: hard filter: premise area equals the area of the theorem's file
* `file_wl`: hard filter to the file's area, infrastructure whitelist always allowed
* `pred3_wl`: hard filter to the 3 areas a goal-text model predicts for this step, plus the whitelist
* `boost_area`: no filter; bonus for premises in the step's consensus area (tuned beta = 0.2 for BM25, 0.2 with popularity; beta = 0 means no boost helped on the tuning fold, so the condition equals `none`)
* `boost_next3`: no filter; bonus for premises in the 3 areas predicted for the next step (tuned beta = 0.0 for BM25, 0.0 with popularity; beta = 0 means no boost helped on the tuning fold, so the condition equals `none`)
* `boost_area_sw`: as boost_area, with beta tuned for switch steps (an upper bound: a prover does not know which steps switch) (tuned beta = 0.3 for BM25, 0.3 with popularity; beta = 0 means no boost helped on the tuning fold, so the condition equals `none`)
* `boost_next3_sw`: as boost_next3, with beta tuned for switch steps (the same upper bound) (tuned beta = 0.1 for BM25, 0.2 with popularity; beta = 0 means no boost helped on the tuning fold, so the condition equals `none`)

## Data

* Corpus: 61,540 premises, every uniquely filed theorem of the LeanDojo Benchmark 4 Mathlib tables (the same index that places cited lemmas for the premise labels, so the Mathlib version is the sample's own). Text: full name and statement (the goal before the first tactic of its own proof). 18.2% of premises are on the whitelist.
* Judged steps with a consensus area: 91,195; 53,260 cite at least one name in the tactic text, 113,346 names in all.
* Cited names found in the corpus: 25,027 (22.1% of cited names). The rest are local hypotheses the parser could not rule out, definitions, instances, term-proved lemmas and Lean core names, none of which the corpus holds.
* Evaluation steps: 19,006 with at least one found premise (8,475 with every cited name found). Fold 0 of 5 (Mathlib files hashed) tunes gamma and beta; all numbers below are on the other four folds: 15,322 steps in 4,889 proofs (1,172 switch steps, 10,864 stay steps).
* Goal-text area models (logistic regression on TF-IDF features, term frequency times inverse document frequency of the goal's identifiers, trained out of fold): current area top-1 73.4%, top-3 92.4%; next area top-3 93.2% (on switch steps 69.4%).

## BM25: recall on all evaluation steps

| condition | recall@1 | recall@10 | recall@50 | recall@100 | recall@all |
|---|---|---|---|---|---|
| `none` | 8.4% [7.9, 8.9] | 26.9% [25.9, 27.8] | 41.1% [40.0, 42.2] | 47.5% [46.3, 48.6] | 100.0% [100.0, 100.0] |
| `area` | 6.8% [6.4, 7.2] | 21.9% [21.0, 22.7] | 33.9% [32.8, 34.9] | 38.9% [37.7, 40.0] | 59.2% [58.0, 60.4] |
| `area_wl` | 7.1% [6.6, 7.6] | 23.0% [22.2, 23.9] | 35.8% [34.7, 36.9] | 41.2% [40.0, 42.4] | 78.7% [77.7, 79.7] |
| `file` | 8.1% [7.7, 8.6] | 25.7% [24.8, 26.6] | 38.6% [37.5, 39.7] | 43.5% [42.4, 44.6] | 60.9% [59.7, 62.1] |
| `file_wl` | 8.4% [7.9, 8.8] | 26.4% [25.5, 27.3] | 39.9% [38.8, 41.0] | 45.3% [44.2, 46.4] | 80.4% [79.5, 81.3] |
| `pred3_wl` | 7.5% [7.0, 7.9] | 24.0% [23.1, 24.9] | 37.3% [36.2, 38.3] | 43.1% [41.9, 44.3] | 86.0% [85.2, 86.8] |
| `boost_area` | 8.5% [8.0, 9.0] | 26.9% [26.0, 27.9] | 41.7% [40.6, 42.7] | 47.8% [46.7, 48.9] | 100.0% [100.0, 100.0] |
| `boost_next3` | 8.4% [7.9, 8.9] | 26.9% [25.9, 27.8] | 41.1% [40.0, 42.2] | 47.5% [46.3, 48.6] | 100.0% [100.0, 100.0] |
| `boost_area_sw` | 8.4% [7.9, 8.8] | 26.3% [25.4, 27.3] | 40.8% [39.7, 41.8] | 46.8% [45.7, 47.9] | 100.0% [100.0, 100.0] |
| `boost_next3_sw` | 8.5% [8.0, 8.9] | 26.8% [25.9, 27.7] | 41.3% [40.2, 42.3] | 47.6% [46.4, 48.7] | 100.0% [100.0, 100.0] |

Change against no filter (percentage points, paired):

| condition | steps | recall@1 | recall@10 | recall@50 | recall@100 | recall@all |
|---|---|---|---|---|---|---|
| `area` | all | -1.6 [-1.9, -1.3] | -5.0 [-5.7, -4.4] | -7.3 [-8.1, -6.5] | -8.6 [-9.4, -7.7] | -40.8 [-42.0, -39.6] |
| `area` | switch | -2.0 [-3.3, -0.8] | -6.1 [-8.2, -3.9] | -8.1 [-10.8, -5.5] | -9.2 [-12.0, -6.3] | -50.7 [-53.7, -47.7] |
| `area` | stay | -1.6 [-1.9, -1.3] | -4.8 [-5.5, -4.1] | -7.1 [-8.0, -6.2] | -8.4 [-9.4, -7.5] | -38.4 [-39.8, -37.0] |
| `area` | switch minus stay | -0.5 [-1.7, +0.8] | -1.3 [-3.4, +0.9] | -1.0 [-3.8, +1.8] | -0.8 [-3.5, +2.2] | -12.3 [-15.6, -9.1] |
| `area_wl` | all | -1.3 [-1.6, -1.1] | -3.8 [-4.4, -3.3] | -5.4 [-6.1, -4.7] | -6.3 [-7.0, -5.5] | -21.3 [-22.3, -20.3] |
| `area_wl` | switch | -2.0 [-3.2, -0.8] | -6.2 [-8.1, -4.2] | -7.5 [-10.0, -4.9] | -8.1 [-10.8, -5.5] | -28.8 [-31.5, -26.1] |
| `area_wl` | stay | -1.2 [-1.5, -0.9] | -3.4 [-4.0, -2.8] | -4.9 [-5.7, -4.2] | -5.9 [-6.7, -5.1] | -19.9 [-21.0, -18.9] |
| `area_wl` | switch minus stay | -0.8 [-2.0, +0.4] | -2.9 [-4.8, -0.8] | -2.5 [-5.0, +0.1] | -2.2 [-5.0, +0.6] | -8.9 [-11.7, -6.1] |
| `file` | all | -0.3 [-0.5, -0.1] | -1.2 [-1.5, -0.9] | -2.5 [-3.0, -2.0] | -4.0 [-4.6, -3.3] | -39.1 [-40.3, -37.9] |
| `file` | switch | -0.3 [-0.8, +0.2] | -1.1 [-2.2, -0.1] | -2.9 [-4.3, -1.5] | -5.0 [-6.7, -3.4] | -54.4 [-57.4, -51.5] |
| `file` | stay | -0.4 [-0.6, -0.2] | -1.1 [-1.5, -0.7] | -2.4 [-3.0, -1.7] | -3.8 [-4.5, -3.1] | -35.7 [-37.1, -34.4] |
| `file` | switch minus stay | +0.1 [-0.4, +0.6] | -0.0 [-1.1, +1.0] | -0.5 [-2.1, +1.0] | -1.3 [-3.0, +0.5] | -18.8 [-21.9, -15.6] |
| `file_wl` | all | -0.1 [-0.2, +0.0] | -0.5 [-0.7, -0.3] | -1.2 [-1.6, -0.9] | -2.2 [-2.6, -1.7] | -19.6 [-20.5, -18.7] |
| `file_wl` | switch | +0.0 [-0.3, +0.3] | -0.6 [-1.6, +0.2] | -2.2 [-3.5, -0.8] | -3.7 [-5.4, -2.1] | -31.4 [-34.0, -28.5] |
| `file_wl` | stay | -0.1 [-0.2, +0.0] | -0.2 [-0.4, +0.0] | -0.9 [-1.3, -0.5] | -1.8 [-2.3, -1.3] | -17.5 [-18.5, -16.6] |
| `file_wl` | switch minus stay | +0.1 [-0.3, +0.4] | -0.4 [-1.4, +0.5] | -1.2 [-2.6, +0.1] | -1.9 [-3.6, -0.3] | -13.8 [-16.6, -10.9] |
| `pred3_wl` | all | -1.0 [-1.2, -0.8] | -2.9 [-3.3, -2.5] | -3.9 [-4.4, -3.3] | -4.3 [-4.9, -3.8] | -14.0 [-14.8, -13.2] |
| `pred3_wl` | switch | -1.2 [-2.0, -0.5] | -4.2 [-5.5, -2.9] | -5.3 [-6.8, -3.7] | -5.4 [-7.1, -3.7] | -18.9 [-21.3, -16.4] |
| `pred3_wl` | stay | -0.8 [-1.0, -0.6] | -2.3 [-2.7, -1.9] | -3.3 [-3.9, -2.8] | -3.8 [-4.4, -3.3] | -12.8 [-13.6, -12.0] |
| `pred3_wl` | switch minus stay | -0.5 [-1.3, +0.3] | -1.9 [-3.2, -0.5] | -1.9 [-3.6, -0.3] | -1.5 [-3.3, +0.2] | -6.1 [-8.5, -3.5] |
| `boost_area` | all | +0.1 [-0.1, +0.2] | +0.0 [-0.2, +0.3] | +0.5 [+0.2, +0.9] | +0.3 [-0.0, +0.7] | +0.0 [+0.0, +0.0] |
| `boost_area` | switch | +0.0 [-0.6, +0.5] | +0.8 [-0.1, +1.8] | +2.1 [+0.7, +3.5] | +2.6 [+1.1, +4.1] | +0.0 [+0.0, +0.0] |
| `boost_area` | stay | +0.0 [-0.1, +0.1] | -0.0 [-0.3, +0.2] | +0.3 [-0.1, +0.7] | +0.0 [-0.4, +0.4] | +0.0 [+0.0, +0.0] |
| `boost_area` | switch minus stay | -0.0 [-0.6, +0.5] | +0.9 [-0.1, +1.9] | +1.8 [+0.4, +3.3] | +2.6 [+1.0, +4.1] | +0.0 [+0.0, +0.0] |
| `boost_next3` | all | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| `boost_next3` | switch | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| `boost_next3` | stay | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| `boost_next3` | switch minus stay | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| `boost_area_sw` | all | -0.1 [-0.2, +0.1] | -0.5 [-0.9, -0.2] | -0.4 [-0.8, +0.1] | -0.7 [-1.2, -0.2] | +0.0 [+0.0, +0.0] |
| `boost_area_sw` | switch | +0.0 [-0.7, +0.8] | +0.1 [-1.1, +1.3] | +1.1 [-0.6, +2.9] | +1.4 [-0.4, +3.2] | +0.0 [+0.0, +0.0] |
| `boost_area_sw` | stay | -0.1 [-0.3, -0.0] | -0.6 [-0.9, -0.3] | -0.6 [-1.1, -0.1] | -1.1 [-1.6, -0.5] | +0.0 [+0.0, +0.0] |
| `boost_area_sw` | switch minus stay | +0.2 [-0.6, +0.9] | +0.7 [-0.5, +1.9] | +1.7 [-0.1, +3.5] | +2.5 [+0.6, +4.3] | +0.0 [+0.0, +0.0] |
| `boost_next3_sw` | all | +0.0 [-0.0, +0.1] | -0.1 [-0.2, +0.1] | +0.1 [-0.1, +0.4] | +0.1 [-0.1, +0.3] | +0.0 [+0.0, +0.0] |
| `boost_next3_sw` | switch | -0.2 [-0.4, +0.0] | -0.3 [-0.7, +0.2] | +0.9 [+0.2, +1.5] | +0.4 [-0.4, +1.1] | +0.0 [+0.0, +0.0] |
| `boost_next3_sw` | stay | +0.0 [-0.0, +0.1] | -0.0 [-0.2, +0.2] | +0.0 [-0.2, +0.3] | +0.1 [-0.2, +0.4] | +0.0 [+0.0, +0.0] |
| `boost_next3_sw` | switch minus stay | -0.2 [-0.5, -0.0] | -0.3 [-0.7, +0.2] | +0.8 [+0.2, +1.6] | +0.3 [-0.5, +1.0] | +0.0 [+0.0, +0.0] |

Recall by move type:

| condition | switch @10 | stay @10 | switch @100 | stay @100 | switch @all | stay @all |
|---|---|---|---|---|---|---|
| `none` | 23.5% [21.2, 26.1] | 27.5% [26.4, 28.5] | 38.6% [35.6, 41.6] | 49.4% [48.1, 50.7] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| `area` | 17.4% [15.3, 19.7] | 22.7% [21.7, 23.7] | 29.4% [26.8, 32.1] | 41.0% [39.7, 42.3] | 49.3% [46.3, 52.3] | 61.6% [60.2, 63.0] |
| `area_wl` | 17.3% [15.1, 19.5] | 24.1% [23.1, 25.1] | 30.5% [27.8, 33.2] | 43.5% [42.2, 44.8] | 71.2% [68.5, 73.9] | 80.1% [79.0, 81.1] |
| `file` | 22.4% [20.0, 24.8] | 26.4% [25.3, 27.4] | 33.5% [30.6, 36.5] | 45.6% [44.3, 46.9] | 45.6% [42.6, 48.5] | 64.3% [62.9, 65.6] |
| `file_wl` | 22.8% [20.5, 25.3] | 27.3% [26.2, 28.3] | 34.8% [31.9, 37.9] | 47.6% [46.3, 48.9] | 68.6% [66.0, 71.5] | 82.5% [81.5, 83.4] |
| `pred3_wl` | 19.3% [17.2, 21.6] | 25.1% [24.1, 26.2] | 33.2% [30.4, 36.0] | 45.5% [44.3, 46.8] | 81.1% [78.7, 83.6] | 87.2% [86.4, 88.0] |
| `boost_area` | 24.3% [21.9, 26.8] | 27.4% [26.3, 28.5] | 41.1% [38.2, 44.2] | 49.4% [48.1, 50.6] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| `boost_next3` | 23.5% [21.2, 26.1] | 27.5% [26.4, 28.5] | 38.6% [35.6, 41.6] | 49.4% [48.1, 50.7] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| `boost_area_sw` | 23.6% [21.1, 26.1] | 26.8% [25.8, 27.9] | 40.0% [37.1, 42.9] | 48.3% [47.1, 49.6] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| `boost_next3_sw` | 23.2% [20.9, 25.8] | 27.5% [26.4, 28.5] | 38.9% [36.0, 41.9] | 49.5% [48.2, 50.7] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |

## BM25 + popularity: recall on all evaluation steps

| condition | recall@1 | recall@10 | recall@50 | recall@100 | recall@all |
|---|---|---|---|---|---|
| `none` | 8.7% [8.1, 9.2] | 28.6% [27.6, 29.5] | 45.7% [44.6, 46.8] | 53.9% [52.7, 54.9] | 100.0% [100.0, 100.0] |
| `area` | 7.2% [6.7, 7.7] | 23.9% [23.0, 24.8] | 38.0% [37.0, 39.1] | 43.9% [42.8, 45.1] | 59.2% [58.0, 60.4] |
| `area_wl` | 7.5% [7.0, 8.0] | 25.4% [24.5, 26.3] | 41.2% [40.0, 42.3] | 48.7% [47.5, 49.9] | 78.7% [77.7, 79.7] |
| `file` | 8.4% [7.9, 8.9] | 27.2% [26.3, 28.1] | 41.6% [40.5, 42.7] | 47.3% [46.1, 48.4] | 60.9% [59.7, 62.1] |
| `file_wl` | 8.6% [8.1, 9.1] | 28.1% [27.2, 29.1] | 44.0% [42.9, 45.1] | 51.4% [50.2, 52.5] | 80.4% [79.5, 81.3] |
| `pred3_wl` | 7.7% [7.3, 8.2] | 25.9% [25.0, 26.8] | 41.8% [40.7, 42.8] | 49.5% [48.3, 50.6] | 86.0% [85.2, 86.8] |
| `boost_area` | 8.7% [8.2, 9.2] | 28.7% [27.8, 29.7] | 46.0% [44.9, 47.1] | 53.4% [52.2, 54.4] | 100.0% [100.0, 100.0] |
| `boost_next3` | 8.7% [8.1, 9.2] | 28.6% [27.6, 29.5] | 45.7% [44.6, 46.8] | 53.9% [52.7, 54.9] | 100.0% [100.0, 100.0] |
| `boost_area_sw` | 8.6% [8.0, 9.0] | 28.2% [27.3, 29.1] | 44.9% [43.8, 46.0] | 52.0% [50.8, 53.1] | 100.0% [100.0, 100.0] |
| `boost_next3_sw` | 8.6% [8.1, 9.1] | 28.3% [27.4, 29.2] | 44.9% [43.8, 46.0] | 52.2% [51.0, 53.3] | 100.0% [100.0, 100.0] |

Change against no filter (percentage points, paired):

| condition | steps | recall@1 | recall@10 | recall@50 | recall@100 | recall@all |
|---|---|---|---|---|---|---|
| `area` | all | -1.5 [-1.8, -1.1] | -4.6 [-5.4, -4.0] | -7.7 [-8.6, -6.8] | -10.0 [-11.0, -9.0] | -40.8 [-42.0, -39.6] |
| `area` | switch | -1.5 [-2.8, -0.2] | -3.8 [-6.1, -1.4] | -7.1 [-10.0, -4.2] | -9.1 [-12.2, -5.8] | -50.7 [-53.7, -47.7] |
| `area` | stay | -1.4 [-1.8, -1.1] | -4.8 [-5.5, -4.0] | -7.7 [-8.7, -6.8] | -10.0 [-11.1, -8.9] | -38.4 [-39.8, -37.0] |
| `area` | switch minus stay | -0.1 [-1.3, +1.3] | +1.0 [-1.4, +3.5] | +0.7 [-2.3, +3.5] | +0.9 [-2.2, +4.1] | -12.3 [-15.6, -9.1] |
| `area_wl` | all | -1.2 [-1.4, -0.9] | -3.2 [-3.8, -2.6] | -4.6 [-5.4, -3.8] | -5.2 [-6.0, -4.3] | -21.3 [-22.3, -20.3] |
| `area_wl` | switch | -1.7 [-2.8, -0.5] | -4.2 [-6.3, -2.1] | -4.9 [-7.7, -2.4] | -5.4 [-8.5, -2.5] | -28.8 [-31.5, -26.1] |
| `area_wl` | stay | -1.0 [-1.3, -0.7] | -3.1 [-3.7, -2.5] | -4.6 [-5.4, -3.8] | -5.1 [-6.1, -4.3] | -19.9 [-21.0, -18.9] |
| `area_wl` | switch minus stay | -0.7 [-1.9, +0.5] | -1.1 [-3.3, +1.2] | -0.4 [-3.3, +2.3] | -0.2 [-3.3, +2.8] | -8.9 [-11.7, -6.1] |
| `file` | all | -0.3 [-0.5, -0.1] | -1.4 [-1.8, -0.9] | -4.1 [-4.7, -3.5] | -6.6 [-7.3, -5.8] | -39.1 [-40.3, -37.9] |
| `file` | switch | -0.1 [-0.7, +0.5] | -0.8 [-1.9, +0.4] | -5.1 [-6.8, -3.3] | -8.2 [-10.3, -6.1] | -54.4 [-57.4, -51.5] |
| `file` | stay | -0.3 [-0.5, -0.1] | -1.4 [-1.9, -0.9] | -3.9 [-4.7, -3.2] | -6.1 [-7.0, -5.3] | -35.7 [-37.1, -34.4] |
| `file` | switch minus stay | +0.2 [-0.4, +0.9] | +0.6 [-0.7, +1.9] | -1.2 [-3.0, +0.9] | -2.0 [-4.2, +0.1] | -18.8 [-21.9, -15.6] |
| `file_wl` | all | -0.1 [-0.2, +0.0] | -0.4 [-0.7, -0.1] | -1.7 [-2.2, -1.2] | -2.5 [-3.1, -1.9] | -19.6 [-20.5, -18.7] |
| `file_wl` | switch | +0.2 [-0.2, +0.7] | -0.4 [-1.4, +0.6] | -3.0 [-4.6, -1.3] | -4.4 [-6.5, -2.4] | -31.4 [-34.0, -28.5] |
| `file_wl` | stay | -0.0 [-0.2, +0.1] | -0.3 [-0.6, -0.0] | -1.6 [-2.1, -1.0] | -2.2 [-2.8, -1.6] | -17.5 [-18.5, -16.6] |
| `file_wl` | switch minus stay | +0.2 [-0.2, +0.7] | -0.1 [-1.1, +0.9] | -1.5 [-3.1, +0.2] | -2.2 [-4.3, -0.1] | -13.8 [-16.6, -10.9] |
| `pred3_wl` | all | -0.9 [-1.1, -0.7] | -2.7 [-3.1, -2.2] | -3.9 [-4.5, -3.4] | -4.4 [-5.0, -3.8] | -14.0 [-14.8, -13.2] |
| `pred3_wl` | switch | -1.1 [-1.8, -0.4] | -3.7 [-5.0, -2.4] | -5.1 [-6.7, -3.5] | -5.3 [-7.2, -3.5] | -18.9 [-21.3, -16.4] |
| `pred3_wl` | stay | -0.7 [-0.9, -0.5] | -2.3 [-2.7, -1.9] | -3.5 [-4.1, -2.9] | -4.0 [-4.7, -3.4] | -12.8 [-13.6, -12.0] |
| `pred3_wl` | switch minus stay | -0.4 [-1.1, +0.4] | -1.4 [-2.8, -0.0] | -1.6 [-3.2, +0.2] | -1.3 [-3.1, +0.6] | -6.1 [-8.5, -3.5] |
| `boost_area` | all | +0.0 [-0.1, +0.1] | +0.2 [-0.1, +0.5] | +0.3 [-0.2, +0.8] | -0.5 [-1.0, +0.0] | +0.0 [+0.0, +0.0] |
| `boost_area` | switch | +0.0 [-0.4, +0.4] | +1.5 [+0.4, +2.7] | +2.9 [+1.3, +4.6] | +2.5 [+0.4, +4.5] | +0.0 [+0.0, +0.0] |
| `boost_area` | stay | +0.0 [-0.1, +0.2] | -0.0 [-0.4, +0.3] | -0.1 [-0.6, +0.4] | -0.9 [-1.5, -0.3] | +0.0 [+0.0, +0.0] |
| `boost_area` | switch minus stay | -0.0 [-0.4, +0.4] | +1.6 [+0.5, +2.8] | +3.0 [+1.2, +4.7] | +3.4 [+1.2, +5.4] | +0.0 [+0.0, +0.0] |
| `boost_next3` | all | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| `boost_next3` | switch | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| `boost_next3` | stay | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| `boost_next3` | switch minus stay | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| `boost_area_sw` | all | -0.1 [-0.3, +0.0] | -0.3 [-0.7, +0.0] | -0.8 [-1.3, -0.2] | -1.9 [-2.5, -1.3] | +0.0 [+0.0, +0.0] |
| `boost_area_sw` | switch | +0.0 [-0.7, +0.7] | +1.3 [-0.1, +2.8] | +2.1 [-0.0, +4.0] | +1.7 [-0.7, +4.0] | +0.0 [+0.0, +0.0] |
| `boost_area_sw` | stay | -0.2 [-0.4, -0.0] | -0.6 [-1.0, -0.1] | -1.3 [-1.9, -0.7] | -2.4 [-3.1, -1.8] | +0.0 [+0.0, +0.0] |
| `boost_area_sw` | switch minus stay | +0.2 [-0.5, +1.0] | +1.9 [+0.4, +3.3] | +3.3 [+1.2, +5.4] | +4.1 [+1.7, +6.5] | +0.0 [+0.0, +0.0] |
| `boost_next3_sw` | all | -0.0 [-0.1, +0.1] | -0.3 [-0.5, -0.0] | -0.8 [-1.2, -0.4] | -1.7 [-2.1, -1.2] | +0.0 [+0.0, +0.0] |
| `boost_next3_sw` | switch | +0.0 [-0.3, +0.4] | +0.2 [-0.6, +0.9] | -0.2 [-1.3, +0.9] | -0.6 [-1.9, +0.7] | +0.0 [+0.0, +0.0] |
| `boost_next3_sw` | stay | +0.0 [-0.1, +0.1] | -0.4 [-0.8, -0.2] | -0.9 [-1.3, -0.4] | -1.6 [-2.1, -1.1] | +0.0 [+0.0, +0.0] |
| `boost_next3_sw` | switch minus stay | +0.0 [-0.3, +0.4] | +0.6 [-0.2, +1.4] | +0.7 [-0.5, +1.8] | +1.0 [-0.4, +2.4] | +0.0 [+0.0, +0.0] |

Recall by move type:

| condition | switch @10 | stay @10 | switch @100 | stay @100 | switch @all | stay @all |
|---|---|---|---|---|---|---|
| `none` | 23.5% [21.1, 26.2] | 29.4% [28.3, 30.5] | 43.9% [40.9, 47.0] | 55.9% [54.6, 57.1] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| `area` | 19.8% [17.5, 22.1] | 24.7% [23.6, 25.7] | 34.8% [32.1, 37.6] | 45.9% [44.6, 47.2] | 49.3% [46.3, 52.3] | 61.6% [60.2, 63.0] |
| `area_wl` | 19.3% [17.2, 21.7] | 26.3% [25.2, 27.4] | 38.5% [35.7, 41.4] | 50.7% [49.4, 52.0] | 71.2% [68.5, 73.9] | 80.1% [79.0, 81.1] |
| `file` | 22.8% [20.4, 25.3] | 28.0% [26.9, 29.1] | 35.7% [32.8, 38.7] | 49.7% [48.4, 51.0] | 45.6% [42.6, 48.5] | 64.3% [62.9, 65.6] |
| `file_wl` | 23.1% [20.7, 25.7] | 29.1% [28.0, 30.2] | 39.5% [36.5, 42.4] | 53.7% [52.4, 55.0] | 68.6% [66.0, 71.5] | 82.5% [81.5, 83.4] |
| `pred3_wl` | 19.8% [17.6, 22.2] | 27.1% [26.0, 28.2] | 38.6% [35.6, 41.6] | 51.8% [50.6, 53.1] | 81.1% [78.7, 83.6] | 87.2% [86.4, 88.0] |
| `boost_area` | 25.1% [22.6, 27.6] | 29.4% [28.3, 30.5] | 46.4% [43.4, 49.3] | 55.0% [53.8, 56.2] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| `boost_next3` | 23.5% [21.1, 26.2] | 29.4% [28.3, 30.5] | 43.9% [40.9, 47.0] | 55.9% [54.6, 57.1] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| `boost_area_sw` | 24.9% [22.5, 27.4] | 28.9% [27.8, 29.9] | 45.6% [42.7, 48.5] | 53.5% [52.2, 54.7] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| `boost_next3_sw` | 23.7% [21.2, 26.3] | 29.0% [27.9, 30.1] | 43.3% [40.4, 46.3] | 54.2% [52.9, 55.4] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |

## Cited premises outside the whitelist

The same measures on each step's non-infrastructure cited premises only (steps with at least one; 11,916 steps). These are the lemmas a whitelist cannot rescue.

| retriever | condition | recall@10 | recall@100 | recall@all | change @10 | change @100 | change @all |
|---|---|---|---|---|---|---|---|
| bm25 | `none` | 32.3% [31.2, 33.4] | 56.6% [55.4, 57.8] | 100.0% [100.0, 100.0] |  |  |  |
| bm25 | `area` | 27.2% [26.2, 28.3] | 48.1% [46.8, 49.4] | 70.6% [69.2, 71.8] | -5.0 [-5.8, -4.3] | -8.5 [-9.4, -7.5] | -29.4 [-30.8, -28.2] |
| bm25 | `area_wl` | 26.8% [25.7, 27.8] | 47.1% [45.8, 48.3] | 70.6% [69.2, 71.8] | -5.5 [-6.2, -4.8] | -9.5 [-10.4, -8.6] | -29.4 [-30.8, -28.2] |
| bm25 | `file` | 31.8% [30.7, 32.9] | 53.8% [52.5, 55.0] | 72.9% [71.6, 74.0] | -0.5 [-0.8, -0.2] | -2.8 [-3.4, -2.2] | -27.1 [-28.4, -26.0] |
| bm25 | `file_wl` | 31.6% [30.5, 32.7] | 53.1% [51.8, 54.3] | 72.9% [71.6, 74.0] | -0.7 [-1.0, -0.4] | -3.5 [-4.1, -2.9] | -27.1 [-28.4, -26.0] |
| bm25 | `pred3_wl` | 28.3% [27.2, 29.3] | 50.5% [49.3, 51.8] | 80.6% [79.6, 81.7] | -4.0 [-4.6, -3.5] | -6.1 [-6.8, -5.3] | -19.4 [-20.4, -18.3] |
| bm25 | `boost_area` | 32.6% [31.5, 33.6] | 57.5% [56.3, 58.7] | 100.0% [100.0, 100.0] | +0.3 [+0.0, +0.6] | +0.9 [+0.5, +1.4] | +0.0 [+0.0, +0.0] |
| bm25 | `boost_next3` | 32.3% [31.2, 33.4] | 56.6% [55.4, 57.8] | 100.0% [100.0, 100.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| bm25 | `boost_area_sw` | 32.0% [30.9, 33.1] | 56.6% [55.4, 57.8] | 100.0% [100.0, 100.0] | -0.3 [-0.7, +0.1] | +0.0 [-0.5, +0.6] | +0.0 [+0.0, +0.0] |
| bm25 | `boost_next3_sw` | 32.3% [31.2, 33.3] | 57.0% [55.8, 58.2] | 100.0% [100.0, 100.0] | +0.0 [-0.1, +0.2] | +0.4 [+0.1, +0.6] | +0.0 [+0.0, +0.0] |
| bm25_pop | `none` | 34.0% [32.9, 35.1] | 62.2% [61.0, 63.4] | 100.0% [100.0, 100.0] |  |  |  |
| bm25_pop | `area` | 29.4% [28.3, 30.5] | 53.3% [52.0, 54.5] | 70.6% [69.2, 71.8] | -4.6 [-5.4, -3.9] | -8.9 [-10.0, -7.9] | -29.4 [-30.8, -28.2] |
| bm25_pop | `area_wl` | 28.6% [27.6, 29.7] | 51.7% [50.5, 53.0] | 70.6% [69.2, 71.8] | -5.4 [-6.2, -4.7] | -10.5 [-11.5, -9.5] | -29.4 [-30.8, -28.2] |
| bm25_pop | `file` | 33.5% [32.3, 34.6] | 57.6% [56.3, 58.8] | 72.9% [71.6, 74.0] | -0.5 [-0.9, -0.1] | -4.6 [-5.4, -3.9] | -27.1 [-28.4, -26.0] |
| bm25_pop | `file_wl` | 33.1% [32.0, 34.2] | 56.6% [55.3, 57.7] | 72.9% [71.6, 74.0] | -0.9 [-1.3, -0.5] | -5.7 [-6.4, -4.9] | -27.1 [-28.4, -26.0] |
| bm25_pop | `pred3_wl` | 30.0% [29.0, 31.1] | 55.3% [54.1, 56.5] | 80.6% [79.6, 81.7] | -4.0 [-4.5, -3.5] | -7.0 [-7.7, -6.2] | -19.4 [-20.4, -18.3] |
| bm25_pop | `boost_area` | 34.5% [33.4, 35.6] | 63.2% [62.1, 64.3] | 100.0% [100.0, 100.0] | +0.5 [+0.1, +0.8] | +1.0 [+0.5, +1.5] | +0.0 [+0.0, +0.0] |
| bm25_pop | `boost_next3` | 34.0% [32.9, 35.1] | 62.2% [61.0, 63.4] | 100.0% [100.0, 100.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| bm25_pop | `boost_area_sw` | 34.0% [32.9, 35.1] | 61.9% [60.7, 63.1] | 100.0% [100.0, 100.0] | -0.0 [-0.4, +0.4] | -0.3 [-0.9, +0.4] | +0.0 [+0.0, +0.0] |
| bm25_pop | `boost_next3_sw` | 33.9% [32.8, 35.0] | 62.0% [60.8, 63.1] | 100.0% [100.0, 100.0] | -0.1 [-0.4, +0.2] | -0.2 [-0.7, +0.2] | +0.0 [+0.0, +0.0] |

## Where the unfiltered retriever ranks premises from other areas

Recall of single cited premises (not averaged per step) by the unfiltered retriever, for premises inside the step's area and outside it. Outside-area premises that the whitelist does not cover are the ones a filter with a whitelist still removes.

| retriever | premises | n | recall@10 | recall@100 |
|---|---|---|---|---|
| bm25 | inside area | 11,512 | 31.3% [30.1, 32.5] | 57.7% [56.2, 59.2] |
| bm25 | outside area | 8,760 | 13.9% [12.8, 15.2] | 25.5% [23.9, 27.1] |
| bm25 | outside area infra | 4,319 | 5.5% [4.4, 6.8] | 11.1% [9.4, 12.9] |
| bm25 | outside area not infra | 4,441 | 22.1% [20.3, 23.9] | 39.5% [37.3, 41.7] |
| bm25_pop | inside area | 11,512 | 33.5% [32.2, 34.7] | 64.2% [62.8, 65.5] |
| bm25_pop | outside area | 8,760 | 14.9% [13.7, 16.1] | 31.9% [30.3, 33.6] |
| bm25_pop | outside area infra | 4,319 | 6.3% [5.1, 7.8] | 18.7% [16.8, 20.7] |
| bm25_pop | outside area not infra | 4,441 | 23.2% [21.4, 25.0] | 44.8% [42.6, 46.9] |

## Judged step area against the file-area baseline

Paired difference in recall (percentage points), step-area filter minus file-area filter.

| retriever | comparison | steps | recall@10 | recall@100 | recall@all |
|---|---|---|---|---|---|
| bm25 | `area_minus_file` | all | -3.8 [-4.4, -3.2] | -4.6 [-5.4, -3.8] | -1.7 [-2.8, -0.7] |
| bm25 | `area_minus_file` | switch | -5.0 [-7.1, -2.9] | -4.2 [-6.9, -1.4] | +3.7 [-0.0, +7.5] |
| bm25 | `area_minus_file` | stay | -3.7 [-4.3, -3.1] | -4.6 [-5.5, -3.8] | -2.7 [-3.7, -1.7] |
| bm25 | `area_wl_minus_file_wl` | all | -3.4 [-3.9, -2.8] | -4.1 [-4.9, -3.4] | -1.7 [-2.6, -0.8] |
| bm25 | `area_wl_minus_file_wl` | switch | -5.6 [-7.5, -3.6] | -4.4 [-7.0, -1.7] | +2.6 [-1.0, +6.1] |
| bm25 | `area_wl_minus_file_wl` | stay | -3.2 [-3.8, -2.6] | -4.1 [-4.9, -3.3] | -2.4 [-3.3, -1.4] |
| bm25_pop | `area_minus_file` | all | -3.3 [-3.9, -2.7] | -3.4 [-4.2, -2.6] | -1.7 [-2.8, -0.7] |
| bm25_pop | `area_minus_file` | switch | -3.0 [-5.4, -0.6] | -0.9 [-3.9, +2.3] | +3.7 [-0.0, +7.5] |
| bm25_pop | `area_minus_file` | stay | -3.4 [-4.0, -2.7] | -3.8 [-4.7, -3.0] | -2.7 [-3.7, -1.7] |
| bm25_pop | `area_wl_minus_file_wl` | all | -2.8 [-3.3, -2.2] | -2.7 [-3.5, -1.9] | -1.7 [-2.6, -0.8] |
| bm25_pop | `area_wl_minus_file_wl` | switch | -3.8 [-6.0, -1.5] | -1.0 [-4.0, +2.1] | +2.6 [-1.0, +6.1] |
| bm25_pop | `area_wl_minus_file_wl` | stay | -2.8 [-3.4, -2.2] | -2.9 [-3.8, -2.1] | -2.4 [-3.3, -1.4] |

## How much of the hard-filter loss the whitelist removes

Share of the recall lost by a hard filter (against no filter) that adding the whitelist wins back.

| retriever | filter | recall@10 | recall@100 | recall@all |
|---|---|---|---|---|
| bm25 | `area` | 23.6% [18.0, 29.6] | 26.8% [22.0, 31.9] | 47.9% [46.1, 49.6] |
| bm25 | `file` | 60.4% [45.3, 75.7] | 45.5% [37.3, 54.0] | 49.9% [48.2, 51.7] |
| bm25_pop | `area` | 31.2% [24.0, 38.9] | 48.3% [42.7, 54.2] | 47.9% [46.1, 49.6] |
| bm25_pop | `file` | 67.6% [51.5, 87.3] | 62.1% [55.1, 69.7] | 49.9% [48.2, 51.7] |

## Sensitivity: steps whose every cited name is in the corpus

| retriever | condition | recall@10 | recall@100 | recall@all |
|---|---|---|---|---|
| bm25 | `none` | 34.9% [33.6, 36.3] | 57.4% [56.0, 58.9] | 100.0% [100.0, 100.0] |
| bm25 | `area` | 28.9% [27.5, 30.2] | 47.7% [46.2, 49.3] | 66.3% [64.8, 67.8] |
| bm25 | `area_wl` | 30.2% [28.8, 31.5] | 50.1% [48.6, 51.6] | 80.0% [78.7, 81.2] |
| bm25 | `file` | 33.3% [31.9, 34.6] | 52.5% [51.0, 53.9] | 68.5% [67.0, 69.8] |
| bm25 | `file_wl` | 34.2% [32.9, 35.6] | 54.5% [53.0, 56.0] | 82.2% [81.0, 83.3] |
| bm25 | `pred3_wl` | 31.0% [29.7, 32.3] | 51.8% [50.2, 53.3] | 86.2% [85.2, 87.3] |
| bm25 | `boost_area` | 35.2% [33.9, 36.6] | 58.4% [56.9, 59.8] | 100.0% [100.0, 100.0] |
| bm25 | `boost_next3` | 34.9% [33.6, 36.3] | 57.4% [56.0, 58.9] | 100.0% [100.0, 100.0] |
| bm25 | `boost_area_sw` | 34.6% [33.2, 35.9] | 57.4% [55.9, 58.8] | 100.0% [100.0, 100.0] |
| bm25 | `boost_next3_sw` | 34.9% [33.6, 36.3] | 57.5% [56.0, 58.9] | 100.0% [100.0, 100.0] |
| bm25_pop | `none` | 36.8% [35.5, 38.3] | 62.8% [61.4, 64.2] | 100.0% [100.0, 100.0] |
| bm25_pop | `area` | 31.2% [29.8, 32.5] | 52.2% [50.7, 53.8] | 66.3% [64.8, 67.8] |
| bm25_pop | `area_wl` | 32.6% [31.2, 34.0] | 56.1% [54.5, 57.6] | 80.0% [78.7, 81.2] |
| bm25_pop | `file` | 34.9% [33.6, 36.3] | 55.9% [54.4, 57.4] | 68.5% [67.0, 69.8] |
| bm25_pop | `file_wl` | 36.2% [34.8, 37.6] | 59.5% [58.1, 61.0] | 82.2% [81.0, 83.3] |
| bm25_pop | `pred3_wl` | 33.1% [31.8, 34.6] | 57.0% [55.5, 58.5] | 86.2% [85.2, 87.3] |
| bm25_pop | `boost_area` | 37.2% [35.8, 38.5] | 63.2% [61.8, 64.5] | 100.0% [100.0, 100.0] |
| bm25_pop | `boost_next3` | 36.8% [35.5, 38.3] | 62.8% [61.4, 64.2] | 100.0% [100.0, 100.0] |
| bm25_pop | `boost_area_sw` | 36.7% [35.3, 38.0] | 61.9% [60.5, 63.4] | 100.0% [100.0, 100.0] |
| bm25_pop | `boost_next3_sw` | 36.4% [35.1, 37.8] | 61.6% [60.2, 63.0] | 100.0% [100.0, 100.0] |

## Tuning fold (fold 0, recall@10)

Popularity weight gamma = 0.3. Boost size beta against recall@10 on the tuning fold (BM25 + popularity):

| beta | `boost_area` all | `boost_area` switch | `boost_next3` all | `boost_next3` switch |
|---|---|---|---|---|
| 0.0 | 29.9% | 20.1% | 29.9% | 20.1% |
| 0.02 | 30.0% | 20.6% | 29.9% | 20.1% |
| 0.05 | 30.2% | 21.6% | 29.8% | 20.1% |
| 0.1 | 30.2% | 22.0% | 29.8% | 20.3% |
| 0.2 | 30.6% | 22.4% | 29.8% | 20.8% |
| 0.3 | 30.4% | 23.5% | 29.4% | 20.7% |
| 0.5 | 27.8% | 21.6% | 28.3% | 20.3% |
| 1.0 | 25.4% | 20.4% | 27.5% | 19.8% |

The tuning fold has 3,684 steps; its switch-step numbers rest on a few hundred steps, so the switch-tuned betas are noisy. Whole grid: `tuning.csv`.

## What was not run, and caveats

* **ReProver** (the LeanDojo dense retriever, `kaiyuy/leandojo-lean4-retriever-byt5-small`) was not run: this environment's network proxy refuses connections to Hugging Face and to Zenodo, so neither the model weights nor the LeanDojo Benchmark 4 `corpus.jsonl` could be downloaded. BM25 is the standard sparse baseline in the LeanDojo paper; the popularity prior is a cheap stand-in for what a trained retriever learns about frequently used lemmas. A dense retriever ranks better, which moves the filtered conditions toward their recall@all ceilings; recall@all does not depend on the retriever.
* The corpus holds only theorems with tactic proofs, a fraction of LeanDojo's full premise corpus (which also has definitions, instances and term-proved lemmas), so absolute recall is higher than it would be with the full corpus; this inflates every condition alike, and the ceilings (recall@all) do not depend on the corpus size.
* Candidates are not restricted to premises accessible at the step (defined earlier in imported files), because the tables carry no positions; the same holds for every condition.
* Targets come from the tactic text, which misses lemmas used inside `simp` sets and automation; those tend to be infrastructure, so the whitelist's role is probably understated.
* The `area` filter and the `boost_area` bonus use the judges' consensus area of the step, which a prover would not have; `pred3_wl` shows what a goal-text model gives instead.
* Areas of premises come from their Mathlib folder, a judgement-call map; a step's area comes from the judges. The two disagree on about 30% of steps even when a step's premises agree with each other.

## Command

From the repository root, with the LeanDojo tables in `data/leandojo/`, the judge sample in `data/pilot3/` and the premise labels of `markov-lean premise-labels`:

```
PYTHONPATH=src python -m markov_lean.retrieval_check \
    --premise results/premise-switches/all_proofs/labels.parquet \
    --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet \
    --corpus data/leandojo/leandojo_train.parquet data/leandojo/leandojo_val.parquet data/leandojo/leandojo_test.parquet \
    --out results/robustness/retrieval_check --cache /tmp/work/retrieval_cache
```

Runtime: about 15 minutes on two CPU cores from scratch, about 6 once the inputs and the goal-text area models are cached in `--cache`. Tests: `PYTHONPATH=src python -m pytest -q tests/test_retrieval_check.py`.

# The move bonus end to end, with predicted switches

Inputs: data/pilot3 judge labels and steps, the retrieval_check cache (61,540-theorem corpus). No API call.
Command: `python -m markov_lean.move_bonus --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet --rc-cache <retrieval_check cache> --out results/robustness/move_bonus`.

See the module docstring for definitions. Retriever: BM25 + popularity (gamma = 0.3), as in retrieval_check. Brackets: 95% intervals from 2000 bootstrap resamples of proofs; changes are paired, in percentage points. Folds 1 to 4: 15,322 steps in 4,889 proofs, 1,801 true post-switch steps.

## Plain-language summary

* Judged timing, origin and destination on BM25 + popularity: recall@10 on true post-switch steps +2.3 [+0.5, +4.1] points, recall@100 +9.9 [+7.4, +12.3]; on all steps +0.3 [+0.1, +0.5] at 10.
* Judged timing and origin, tool destination: on true post-switch steps +0.9 [+0.0, +1.9] at 10, +6.6 [+5.0, +8.2] at 100.
* All predicted by the next-area tool (beta 0.1 tuned for all steps): all steps +0.1 [-0.0, +0.2] at 10, +0.4 [+0.2, +0.6] at 100; true post-switch +0.0 [-0.3, +0.4] at 10.
* All predicted by the tagger reading the step's goal (beta 0.1): all steps +0.1 [-0.0, +0.2] at 10, +0.4 [+0.2, +0.6] at 100; true post-switch +0.2 [-0.3, +0.6] at 10.
* With beta tuned on post-switch steps (an upper bound), all predicted by the tool: all steps -0.2 [-0.5, +0.1] at 10 and +1.2 [+0.7, +1.6] at 100; true post-switch +0.4 [-0.5, +1.3] at 10 and +4.1 [+2.7, +5.6] at 100, against +2.6 [+1.3, +4.0] at 100 with permuted tables.
* Permuted tables (the control) give about the same gain as real tables whenever beta is tuned for all steps, so the small gain left with predicted switches is mostly not specific to the predicted move.

## Tuned bonus weights (fold 0)

| variant | beta, all steps | beta, post-switch steps |
|---|---|---|
| judged timing, origin and destination | 0.5 | 0.5 |
| judged timing and origin, tool destination | 0.2 | 0.3 |
| all predicted: next-area tool | 0.1 | 0.5 |
| all predicted: tagger on the step's goal | 0.1 | 0.3 |
| control: tool, permuted tables | 0.1 | 0.5 |
| control: tagger, permuted tables | 0.1 | 0.3 |

## How good the predictions are on these steps

Steps with a previous labelled step: 13,870. The tagger's origin area equals the judged one on 73.0% of them.

| predictor | flagged share | flagged precision | flagged recall | switch AUROC | mean weight, post-switch | mean weight, stay | destination top-3 on true switches |
|---|---|---|---|---|---|---|---|
| tool | 16.5% | 21.2% | 26.9% | 0.655 | 0.356 | 0.252 | 49.9% |
| tagger, own goal | 24.5% | 20.3% | 38.2% | 0.662 | 0.415 | 0.274 | 52.7% |

With the judged origin, the tool's destination top-3 is 83.0%.

## Change in recall against BM25 + popularity (beta tuned for all steps)

| variant | steps | recall@1 | recall@10 | recall@50 | recall@100 |
|---|---|---|---|---|---|
| judged timing, origin and destination | all | -0.0 [-0.2, +0.1] | +0.3 [+0.1, +0.5] | +0.8 [+0.5, +1.0] | +1.2 [+0.9, +1.5] |
| judged timing, origin and destination | true post-switch | -0.4 [-1.4, +0.6] | +2.3 [+0.5, +4.1] | +6.6 [+4.1, +8.8] | +9.9 [+7.4, +12.3] |
| judged timing, origin and destination | stay | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| judged timing, origin and destination | flagged by tool | -0.2 [-0.7, +0.2] | +1.1 [+0.5, +1.8] | +1.8 [+0.9, +2.7] | +2.1 [+1.2, +3.0] |
| judged timing, origin and destination | flagged by tagger | -0.2 [-0.6, +0.1] | +0.6 [+0.0, +1.1] | +1.4 [+0.7, +2.1] | +1.6 [+0.9, +2.3] |
| judged timing and origin, tool destination | all | +0.0 [-0.1, +0.1] | +0.1 [+0.0, +0.2] | +0.6 [+0.4, +0.7] | +0.8 [+0.6, +1.0] |
| judged timing and origin, tool destination | true post-switch | +0.1 [-0.5, +0.8] | +0.9 [+0.0, +1.9] | +4.7 [+3.3, +6.1] | +6.6 [+5.0, +8.2] |
| judged timing and origin, tool destination | stay | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| judged timing and origin, tool destination | flagged by tool | -0.1 [-0.3, +0.2] | +0.5 [+0.2, +0.9] | +1.1 [+0.5, +1.8] | +1.3 [+0.6, +1.9] |
| judged timing and origin, tool destination | flagged by tagger | -0.0 [-0.2, +0.2] | +0.2 [-0.1, +0.5] | +0.9 [+0.5, +1.4] | +1.2 [+0.6, +1.7] |
| all predicted: next-area tool | all | -0.1 [-0.1, +0.0] | +0.1 [-0.0, +0.2] | +0.4 [+0.3, +0.6] | +0.4 [+0.2, +0.6] |
| all predicted: next-area tool | true post-switch | -0.0 [-0.2, +0.1] | +0.0 [-0.3, +0.4] | +1.2 [+0.6, +1.8] | +0.9 [+0.3, +1.6] |
| all predicted: next-area tool | stay | -0.1 [-0.2, -0.0] | +0.1 [-0.0, +0.2] | +0.4 [+0.2, +0.6] | +0.4 [+0.2, +0.5] |
| all predicted: next-area tool | flagged by tool | -0.3 [-0.6, -0.0] | +0.4 [-0.1, +0.9] | +1.2 [+0.5, +1.8] | +1.0 [+0.4, +1.6] |
| all predicted: next-area tool | flagged by tagger | -0.1 [-0.3, +0.1] | +0.1 [-0.2, +0.5] | +1.0 [+0.4, +1.6] | +0.8 [+0.4, +1.3] |
| all predicted: tagger on the step's goal | all | -0.1 [-0.1, +0.0] | +0.1 [-0.0, +0.2] | +0.5 [+0.3, +0.7] | +0.4 [+0.2, +0.6] |
| all predicted: tagger on the step's goal | true post-switch | -0.0 [-0.2, +0.1] | +0.2 [-0.3, +0.6] | +1.1 [+0.5, +1.8] | +1.0 [+0.3, +1.8] |
| all predicted: tagger on the step's goal | stay | -0.1 [-0.2, +0.0] | +0.1 [-0.0, +0.2] | +0.4 [+0.2, +0.6] | +0.4 [+0.2, +0.6] |
| all predicted: tagger on the step's goal | flagged by tool | -0.3 [-0.6, +0.0] | +0.4 [-0.0, +0.9] | +1.3 [+0.6, +2.1] | +1.1 [+0.4, +1.9] |
| all predicted: tagger on the step's goal | flagged by tagger | -0.2 [-0.4, +0.0] | +0.1 [-0.2, +0.5] | +1.3 [+0.6, +2.0] | +1.0 [+0.4, +1.7] |
| control: tool, permuted tables | all | -0.0 [-0.1, +0.0] | +0.1 [-0.1, +0.2] | +0.3 [+0.2, +0.5] | +0.3 [+0.1, +0.5] |
| control: tool, permuted tables | true post-switch | -0.0 [-0.2, +0.1] | -0.0 [-0.5, +0.4] | +0.7 [+0.1, +1.2] | +0.9 [+0.2, +1.7] |
| control: tool, permuted tables | stay | -0.0 [-0.1, +0.0] | +0.1 [-0.0, +0.2] | +0.3 [+0.2, +0.5] | +0.2 [+0.1, +0.4] |
| control: tool, permuted tables | flagged by tool | -0.2 [-0.5, +0.0] | +0.3 [-0.1, +0.8] | +0.9 [+0.3, +1.5] | +0.7 [+0.1, +1.3] |
| control: tool, permuted tables | flagged by tagger | -0.0 [-0.2, +0.1] | +0.1 [-0.3, +0.5] | +0.8 [+0.3, +1.4] | +0.8 [+0.3, +1.3] |
| control: tagger, permuted tables | all | -0.0 [-0.1, +0.0] | +0.0 [-0.1, +0.2] | +0.3 [+0.2, +0.5] | +0.3 [+0.2, +0.5] |
| control: tagger, permuted tables | true post-switch | -0.0 [-0.2, +0.1] | -0.1 [-0.5, +0.3] | +0.8 [+0.2, +1.4] | +0.9 [+0.2, +1.6] |
| control: tagger, permuted tables | stay | -0.0 [-0.1, +0.1] | +0.1 [-0.1, +0.2] | +0.3 [+0.1, +0.5] | +0.3 [+0.1, +0.5] |
| control: tagger, permuted tables | flagged by tool | -0.1 [-0.3, +0.1] | +0.3 [-0.1, +0.7] | +0.9 [+0.2, +1.5] | +0.6 [-0.1, +1.2] |
| control: tagger, permuted tables | flagged by tagger | -0.0 [-0.2, +0.1] | +0.0 [-0.4, +0.4] | +0.8 [+0.3, +1.5] | +0.7 [+0.2, +1.3] |

## Change in recall against BM25 + popularity (beta tuned for post-switch steps)

| variant | steps | recall@1 | recall@10 | recall@50 | recall@100 |
|---|---|---|---|---|---|
| judged timing, origin and destination | all | -0.0 [-0.2, +0.1] | +0.3 [+0.1, +0.5] | +0.8 [+0.5, +1.0] | +1.2 [+0.9, +1.5] |
| judged timing, origin and destination | true post-switch | -0.4 [-1.4, +0.6] | +2.3 [+0.5, +4.1] | +6.6 [+4.1, +8.8] | +9.9 [+7.4, +12.3] |
| judged timing, origin and destination | stay | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| judged timing, origin and destination | flagged by tool | -0.2 [-0.7, +0.2] | +1.1 [+0.5, +1.8] | +1.8 [+0.9, +2.7] | +2.1 [+1.2, +3.0] |
| judged timing, origin and destination | flagged by tagger | -0.2 [-0.6, +0.1] | +0.6 [+0.0, +1.1] | +1.4 [+0.7, +2.1] | +1.6 [+0.9, +2.3] |
| judged timing and origin, tool destination | all | +0.0 [-0.1, +0.1] | +0.1 [-0.1, +0.2] | +0.7 [+0.5, +0.9] | +0.9 [+0.7, +1.2] |
| judged timing and origin, tool destination | true post-switch | +0.1 [-0.6, +0.8] | +0.6 [-0.7, +1.9] | +6.2 [+4.4, +8.0] | +7.8 [+5.8, +9.8] |
| judged timing and origin, tool destination | stay | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| judged timing and origin, tool destination | flagged by tool | -0.0 [-0.4, +0.3] | +0.6 [+0.2, +1.1] | +1.5 [+0.7, +2.3] | +1.6 [+0.9, +2.4] |
| judged timing and origin, tool destination | flagged by tagger | +0.0 [-0.2, +0.3] | +0.2 [-0.2, +0.6] | +1.2 [+0.7, +1.8] | +1.3 [+0.7, +1.9] |
| all predicted: next-area tool | all | -0.2 [-0.3, -0.0] | -0.2 [-0.5, +0.1] | +0.8 [+0.4, +1.1] | +1.2 [+0.7, +1.6] |
| all predicted: next-area tool | true post-switch | -0.0 [-0.4, +0.4] | +0.4 [-0.5, +1.3] | +2.7 [+1.5, +4.0] | +4.1 [+2.7, +5.6] |
| all predicted: next-area tool | stay | -0.2 [-0.4, -0.0] | -0.3 [-0.7, +0.1] | +0.6 [+0.1, +1.0] | +0.9 [+0.3, +1.4] |
| all predicted: next-area tool | flagged by tool | -1.1 [-1.7, -0.5] | -1.6 [-3.0, -0.2] | +1.3 [-0.3, +2.8] | +2.0 [+0.2, +3.8] |
| all predicted: next-area tool | flagged by tagger | -0.7 [-1.1, -0.3] | -1.5 [-2.7, -0.4] | +0.8 [-0.5, +2.1] | +1.6 [+0.2, +3.1] |
| all predicted: tagger on the step's goal | all | -0.1 [-0.2, -0.0] | -0.0 [-0.3, +0.2] | +0.8 [+0.5, +1.1] | +1.1 [+0.7, +1.5] |
| all predicted: tagger on the step's goal | true post-switch | -0.0 [-0.3, +0.2] | +0.4 [-0.3, +1.1] | +2.2 [+1.3, +3.3] | +3.2 [+2.0, +4.4] |
| all predicted: tagger on the step's goal | stay | -0.1 [-0.3, -0.0] | -0.1 [-0.4, +0.2] | +0.7 [+0.3, +1.1] | +1.0 [+0.5, +1.3] |
| all predicted: tagger on the step's goal | flagged by tool | -0.7 [-1.1, -0.3] | -0.2 [-1.3, +0.8] | +2.4 [+1.1, +3.7] | +2.3 [+0.8, +3.7] |
| all predicted: tagger on the step's goal | flagged by tagger | -0.5 [-0.8, -0.2] | -0.4 [-1.4, +0.5] | +2.0 [+0.9, +3.2] | +2.2 [+0.9, +3.4] |
| control: tool, permuted tables | all | -0.1 [-0.2, +0.0] | +0.0 [-0.3, +0.4] | +0.8 [+0.4, +1.2] | +0.8 [+0.3, +1.2] |
| control: tool, permuted tables | true post-switch | +0.1 [-0.4, +0.5] | +0.6 [-0.2, +1.4] | +2.3 [+1.2, +3.5] | +2.6 [+1.3, +4.0] |
| control: tool, permuted tables | stay | -0.1 [-0.3, +0.0] | -0.1 [-0.5, +0.3] | +0.7 [+0.2, +1.1] | +0.6 [+0.1, +1.0] |
| control: tool, permuted tables | flagged by tool | -0.5 [-1.1, -0.0] | -0.5 [-1.8, +0.8] | +1.4 [-0.2, +2.9] | +1.7 [-0.0, +3.5] |
| control: tool, permuted tables | flagged by tagger | -0.4 [-0.8, +0.0] | -0.6 [-1.7, +0.5] | +0.8 [-0.5, +2.1] | +1.3 [-0.1, +2.6] |
| control: tagger, permuted tables | all | -0.1 [-0.2, -0.0] | +0.1 [-0.2, +0.3] | +0.6 [+0.3, +0.9] | +0.6 [+0.2, +0.9] |
| control: tagger, permuted tables | true post-switch | +0.0 [-0.3, +0.4] | +0.4 [-0.3, +1.1] | +2.2 [+1.3, +3.2] | +2.6 [+1.5, +3.8] |
| control: tagger, permuted tables | stay | -0.2 [-0.3, -0.1] | +0.0 [-0.3, +0.3] | +0.5 [+0.1, +0.8] | +0.4 [-0.0, +0.7] |
| control: tagger, permuted tables | flagged by tool | -0.6 [-0.9, -0.2] | -0.2 [-1.1, +0.6] | +1.8 [+0.5, +2.9] | +1.8 [+0.5, +3.1] |
| control: tagger, permuted tables | flagged by tagger | -0.5 [-0.8, -0.1] | -0.2 [-1.0, +0.6] | +1.4 [+0.3, +2.5] | +1.3 [+0.1, +2.4] |

## Real tables against permuted tables (paired, same predictions and beta)

| comparison | beta tuned for | steps | recall@10 | recall@100 |
|---|---|---|---|---|
| tool minus permuted | all steps | all | +0.0 [-0.1, +0.1] | +0.1 [+0.0, +0.2] |
| tool minus permuted | all steps | true post-switch | +0.1 [-0.2, +0.3] | +0.0 [-0.3, +0.4] |
| tool minus permuted | all steps | flagged by tool | +0.1 [-0.2, +0.4] | +0.3 [-0.1, +0.7] |
| tool minus permuted | all steps | flagged by tagger | +0.0 [-0.2, +0.3] | +0.0 [-0.3, +0.4] |
| tool minus permuted | post-switch steps | all | -0.2 [-0.4, -0.0] | +0.4 [+0.1, +0.7] |
| tool minus permuted | post-switch steps | true post-switch | -0.2 [-0.9, +0.4] | +1.5 [+0.6, +2.5] |
| tool minus permuted | post-switch steps | flagged by tool | -1.1 [-2.0, -0.3] | +0.3 [-0.8, +1.4] |
| tool minus permuted | post-switch steps | flagged by tagger | -0.9 [-1.6, -0.3] | +0.4 [-0.6, +1.2] |
| tagger, own goal minus permuted | all steps | all | +0.0 [-0.0, +0.1] | +0.1 [-0.1, +0.2] |
| tagger, own goal minus permuted | all steps | true post-switch | +0.3 [-0.0, +0.6] | +0.1 [-0.3, +0.7] |
| tagger, own goal minus permuted | all steps | flagged by tool | +0.1 [-0.2, +0.5] | +0.6 [+0.2, +1.0] |
| tagger, own goal minus permuted | all steps | flagged by tagger | +0.1 [-0.2, +0.4] | +0.3 [-0.2, +0.7] |
| tagger, own goal minus permuted | post-switch steps | all | -0.1 [-0.2, +0.1] | +0.5 [+0.3, +0.7] |
| tagger, own goal minus permuted | post-switch steps | true post-switch | +0.0 [-0.5, +0.6] | +0.6 [-0.2, +1.4] |
| tagger, own goal minus permuted | post-switch steps | flagged by tool | -0.0 [-0.8, +0.7] | +0.4 [-0.4, +1.4] |
| tagger, own goal minus permuted | post-switch steps | flagged by tagger | -0.2 [-0.9, +0.4] | +0.9 [+0.1, +1.7] |

## Recall levels

| method | steps | recall@10 | recall@100 |
|---|---|---|---|
| BM25 + popularity, no bonus | all | 28.6% [27.6, 29.6] | 53.9% [52.7, 55.0] |
| BM25 + popularity, no bonus | true post-switch | 19.0% [17.1, 20.7] | 39.7% [37.3, 42.0] |
| plain bm25 | all | 26.9% [26.0, 27.9] | 47.5% [46.3, 48.6] |
| plain bm25 | true post-switch | 18.3% [16.6, 20.0] | 32.6% [30.4, 35.0] |
| plain bm25 + judged bonus | all | 27.0% [26.1, 28.0] | 48.1% [47.0, 49.2] |
| plain bm25 + judged bonus | true post-switch | 19.6% [17.8, 21.4] | 38.0% [35.6, 40.4] |
| judged, beta tuned for all | all | 28.8% [27.9, 29.8] | 55.0% [53.9, 56.1] |
| judged, beta tuned for all | true post-switch | 21.3% [19.4, 23.1] | 49.5% [47.2, 51.9] |
| judged timing, predicted B, beta tuned for all | all | 28.7% [27.7, 29.7] | 54.6% [53.5, 55.7] |
| judged timing, predicted B, beta tuned for all | true post-switch | 19.9% [18.2, 21.8] | 46.3% [43.8, 48.7] |
| tool, beta tuned for all | all | 28.6% [27.7, 29.6] | 54.3% [53.1, 55.4] |
| tool, beta tuned for all | true post-switch | 19.0% [17.2, 20.8] | 40.6% [38.1, 43.0] |
| tagger, own goal, beta tuned for all | all | 28.6% [27.7, 29.6] | 54.3% [53.2, 55.4] |
| tagger, own goal, beta tuned for all | true post-switch | 19.1% [17.3, 20.9] | 40.7% [38.3, 43.1] |
| tool, permuted tables, beta tuned for all | all | 28.6% [27.7, 29.6] | 54.2% [53.0, 55.3] |
| tool, permuted tables, beta tuned for all | true post-switch | 18.9% [17.1, 20.7] | 40.6% [38.1, 43.0] |
| tagger, own goal, permuted tables, beta tuned for all | all | 28.6% [27.7, 29.6] | 54.2% [53.1, 55.3] |
| tagger, own goal, permuted tables, beta tuned for all | true post-switch | 18.9% [17.0, 20.6] | 40.5% [38.2, 43.0] |

## Reproduction on plain BM25

The judged bonus on plain BM25 (weight 0.2 tuned on fold 0 post-switch steps), on true post-switch steps: recall@10 change +1.2 [+0.3, +2.2], recall@100 change +5.4 [+4.2, +6.6] points (suggest_eval reports +1.2 [0.4, 2.1] and +5.4 [4.2, 6.5] on its 1,801 steps).

# Judge agreement across model families

Judges: `claude-haiku-5-5`, `claude-sonnet-5-5`, `ollama/qwen2.5:7b-instruct`. Intervals: 95% bootstrap over proofs (1000 resamples, seed 0).

## Step labels

Items labelled by every judge: 428 (29 proofs).

Fleiss' kappa (3 judges): **0.437** [0.296, 0.563]; all judges agree on 0.301 [0.153, 0.470] of items.

| pair | items | Cohen's kappa [95% CI] | raw agreement [95% CI] | kappa on the pair's full overlap (items) |
|---|---|---|---|---|
| claude-haiku-5-5 vs claude-sonnet-5-5 | 428 | 0.716 [0.580, 0.819] | 0.734 [0.612, 0.836] | 0.709 (125469) |
| claude-haiku-5-5 vs ollama/qwen2.5:7b-instruct | 428 | 0.301 [0.140, 0.470] | 0.348 [0.194, 0.525] | 0.301 (428) |
| claude-sonnet-5-5 vs ollama/qwen2.5:7b-instruct | 428 | 0.317 [0.154, 0.490] | 0.360 [0.203, 0.541] | 0.317 (428) |

## Proof labels

Items labelled by every judge: 33 (33 proofs).

Fleiss' kappa (3 judges): **0.542** [0.389, 0.673]; all judges agree on 0.424 [0.242, 0.606] of items.

| pair | items | Cohen's kappa [95% CI] | raw agreement [95% CI] | kappa on the pair's full overlap (items) |
|---|---|---|---|---|
| claude-haiku-5-5 vs claude-sonnet-5-5 | 33 | 0.775 [0.615, 0.900] | 0.788 [0.636, 0.909] | 0.808 (8423) |
| claude-haiku-5-5 vs ollama/qwen2.5:7b-instruct | 33 | 0.419 [0.245, 0.577] | 0.455 [0.273, 0.636] | 0.419 (33) |
| claude-sonnet-5-5 vs ollama/qwen2.5:7b-instruct | 33 | 0.450 [0.271, 0.635] | 0.485 [0.303, 0.667] | 0.450 (33) |

## NMI with the gate macrostates (k = 10)

Whole-proof labels count for the proof's unlabelled steps, as in the gate.

| labels | steps (all judges) | NMI [95% CI] | ARI [95% CI] | own steps | NMI on own steps [95% CI] | folder NMI on own steps |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 502 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 126661 | 0.050 [0.042, 0.060] | 0.448 |
| claude-sonnet-5-5 | 502 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 126661 | 0.050 [0.042, 0.060] | 0.493 |
| ollama/qwen2.5:7b-instruct | 502 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 502 | 0.000 [0.000, 0.000] | 0.762 |
| Mathlib folder (baseline) | 502 | 0.795 [0.753, 0.872] | 0.556 [0.519, 0.806] | | | |

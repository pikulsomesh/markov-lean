# Gate 1 significance

Run `results/pilot3`, labels `results/pilot3/judge/labels.parquet`. 7871 proofs, 112289 labelled steps, 39 labels. Resampling unit: proof. 2000 bootstrap resamples, 1000 permutations, seed 0.

**Gate 1 (k = 10)**: MSM minus folder NMI = -0.510 [-0.525, -0.500], one-sided p = 1.0000; not significant at alpha = 0.05.

## Agreement with the labels, and the difference from the folder baseline

| partition | NMI [95% CI] | ARI [95% CI] | ΔNMI vs folder [95% CI] | p (Δ>0) | ΔARI vs folder [95% CI] | p (Δ>0) |
|---|---|---|---|---|---|---|
| MSM, gate k = 10 | 0.051 [0.041, 0.062] | -0.000 [-0.002, 0.001] | -0.510 [-0.525, -0.500] | 1.0000 | -0.408 [-0.426, -0.392] | 1.0000 |
| Mathlib folder | 0.560 [0.555, 0.572] | 0.408 [0.391, 0.426] |  |  |  |  |
| MSM, k=2 | 0.004 [0.003, 0.007] | -0.000 [-0.000, 0.000] | -0.556 [-0.568, -0.550] | 1.0000 | -0.408 [-0.426, -0.392] | 1.0000 |
| MSM, k=4 | 0.011 [0.009, 0.015] | -0.001 [-0.002, -0.001] | -0.549 [-0.561, -0.542] | 1.0000 | -0.409 [-0.427, -0.393] | 1.0000 |
| MSM, k=6 | 0.034 [0.025, 0.045] | 0.000 [-0.001, 0.001] | -0.526 [-0.542, -0.517] | 1.0000 | -0.407 [-0.425, -0.391] | 1.0000 |
| MSM, k=8 | 0.042 [0.033, 0.054] | -0.000 [-0.001, 0.001] | -0.518 [-0.534, -0.509] | 1.0000 | -0.408 [-0.426, -0.392] | 1.0000 |
| MSM, k=10 | 0.051 [0.041, 0.062] | -0.000 [-0.002, 0.001] | -0.510 [-0.525, -0.500] | 1.0000 | -0.408 [-0.426, -0.392] | 1.0000 |
| MSM, k=12 | 0.062 [0.054, 0.074] | -0.002 [-0.003, -0.000] | -0.498 [-0.513, -0.488] | 1.0000 | -0.409 [-0.428, -0.393] | 1.0000 |

## Shuffle nulls (NMI)

Within-proof: macrostates permuted among the steps of each proof. Global: permuted across all steps.

| partition | NMI | within-proof null mean ± sd | p | global null mean ± sd | p |
|---|---|---|---|---|---|
| msm | 0.051 | 0.051 ± 0.000 | 0.9181 | 0.001 ± 0.000 | 0.0010 |
| k=2 | 0.004 | 0.004 ± 0.000 | 0.3906 | 0.000 ± 0.000 | 0.0010 |
| k=4 | 0.011 | 0.011 ± 0.000 | 0.8831 | 0.000 ± 0.000 | 0.0010 |
| k=6 | 0.034 | 0.034 ± 0.000 | 0.8831 | 0.000 ± 0.000 | 0.0010 |
| k=8 | 0.042 | 0.042 ± 0.000 | 0.9451 | 0.001 ± 0.000 | 0.0010 |
| k=10 | 0.051 | 0.051 ± 0.000 | 0.9181 | 0.001 ± 0.000 | 0.0010 |
| k=12 | 0.062 | 0.062 ± 0.000 | 0.7812 | 0.001 ± 0.000 | 0.0010 |

## Corrected across macrostate counts (k=2, k=4, k=6, k=8, k=10, k=12)

| test | k=2 | k=4 | k=6 | k=8 | k=10 | k=12 |
|---|---|---|---|---|---|---|
| nmi_beats_folder (raw p) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| nmi_beats_folder (Holm) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| nmi_beats_folder (BH) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| ari_beats_folder (raw p) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| ari_beats_folder (Holm) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| ari_beats_folder (BH) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| nmi_within_proof_null (raw p) | 0.3906 | 0.8831 | 0.8831 | 0.9451 | 0.9181 | 0.7812 |
| nmi_within_proof_null (Holm) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| nmi_within_proof_null (BH) | 0.9451 | 0.9451 | 0.9451 | 0.9451 | 0.9451 | 0.9451 |

## Judge agreement (claude-haiku-5-5 vs claude-sonnet-5-5)

| level | pairs | proofs | Cohen's kappa [95% CI] | raw agreement [95% CI] |
|---|---|---|---|---|
| step | 125469 | 8423 | 0.709 [0.702, 0.716] | 0.727 [0.720, 0.734] |
| proof | 8423 | 8423 | 0.808 [0.799, 0.816] | 0.819 [0.810, 0.827] |

## Judge agreement across model families

Judges: `claude-haiku-5-5`, `claude-sonnet-5-5`, `ollama/qwen2.5:7b-instruct`. Intervals: 95% bootstrap over proofs (2000 resamples, seed 0).

### Step labels

Items labelled by every judge: 428 (29 proofs).

Fleiss' kappa (3 judges): **0.437** [0.294, 0.567]; all judges agree on 0.301 [0.153, 0.481] of items.

| pair | items | Cohen's kappa [95% CI] | raw agreement [95% CI] | kappa on the pair's full overlap (items) |
|---|---|---|---|---|
| claude-haiku-5-5 vs claude-sonnet-5-5 | 428 | 0.716 [0.582, 0.816] | 0.734 [0.612, 0.835] | 0.709 (125469) |
| claude-haiku-5-5 vs ollama/qwen2.5:7b-instruct | 428 | 0.301 [0.139, 0.461] | 0.348 [0.195, 0.522] | 0.301 (428) |
| claude-sonnet-5-5 vs ollama/qwen2.5:7b-instruct | 428 | 0.317 [0.155, 0.488] | 0.360 [0.204, 0.540] | 0.317 (428) |

### Proof labels

Items labelled by every judge: 33 (33 proofs).

Fleiss' kappa (3 judges): **0.542** [0.393, 0.669]; all judges agree on 0.424 [0.242, 0.577] of items.

| pair | items | Cohen's kappa [95% CI] | raw agreement [95% CI] | kappa on the pair's full overlap (items) |
|---|---|---|---|---|
| claude-haiku-5-5 vs claude-sonnet-5-5 | 33 | 0.775 [0.613, 0.901] | 0.788 [0.636, 0.909] | 0.808 (8423) |
| claude-haiku-5-5 vs ollama/qwen2.5:7b-instruct | 33 | 0.419 [0.246, 0.575] | 0.455 [0.302, 0.606] | 0.419 (33) |
| claude-sonnet-5-5 vs ollama/qwen2.5:7b-instruct | 33 | 0.450 [0.273, 0.633] | 0.485 [0.303, 0.667] | 0.450 (33) |

### NMI with the gate macrostates (k = 10)

Whole-proof labels count for the proof's unlabelled steps, as in the gate.

| labels | steps (all judges) | NMI [95% CI] | ARI [95% CI] | own steps | NMI on own steps [95% CI] | folder NMI on own steps |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | 502 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 126661 | 0.050 [0.042, 0.061] | 0.448 |
| claude-sonnet-5-5 | 502 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 126661 | 0.050 [0.042, 0.060] | 0.493 |
| ollama/qwen2.5:7b-instruct | 502 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 502 | 0.000 [0.000, 0.000] | 0.762 |
| Mathlib folder (baseline) | 502 | 0.795 [0.754, 0.870] | 0.556 [0.522, 0.803] | | | |


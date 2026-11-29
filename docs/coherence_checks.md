# Robustness of area coherence (`markov_lean.coherence_checks`)

`markov-lean switches` reports that judge-consensus area sequences switch area less often than each proof's own labels shuffled (pilot: 0.115 vs 0.162 switches per move, ratio 0.71, 7,781 proofs). This module asks whether that ratio survives the choices a reviewer would push on. It makes no API call. It reads the raw two-judge labels and the steps table, and it reuses `switches` (`Sequences`, `per_proof_stats`, `expected_shuffle_rate`, `simulate_shuffle`, `analyse_source`) and `bridges.judge_areas`.

```
PYTHONPATH=src python -m markov_lean.coherence_checks \
    --labels data/pilot3/judge_labels.parquet \
    --steps  data/pilot3/sample_steps.parquet \
    --out    results/review2/coherence_checks \
    --n-perm 1000 --n-boot 1000 --seed 0
```

This takes about 2 minutes on 4 cores. Options: `--figure-dir` (default `paper/figures`, `''` to skip), `--reference` (a `switches.json` to compare the reproduction with), `--significance` (the pilot `significance.json`, quoted only), `--min-folder 100`, `--max-lag 16`, `--no-reproduce`, `--no-figures`.

## Main summary

For proof `p` with `L_p` labelled steps, per-proof switch rate `r_p = (#switches) / (L_p - 1)`, and area counts `n_{p,i}`, the exact expected switch rate under a within-proof shuffle is

    e_p = 1 - sum_i n_{p,i} (n_{p,i} - 1) / (L_p (L_p - 1)).

The **coherence ratio** of a set of proofs is `rho = mean_p r_p / mean_p e_p`. A value of `rho = 1` means the order of areas inside a proof is exchangeable. A value of `rho < 1` means a proof's steps in one area come in runs. The 95% intervals are percentile bootstraps over proofs: each resample reweights proofs, and `rho` is recomputed as a ratio of the resampled means. The p-values compare the observed mean switch rate with `n_perm` within-proof shuffles. They are two-sided, `2 min(p_less, p_greater)`, as in `switches._pvals`. With 1000 draws the floor is 0.002. A z-score `(observed - shuffle mean) / shuffle sd` is also reported. A proof with `L_p = 2` has `r_p = e_p` exactly, so very short sequences pull `rho` toward 1 mechanically.

## Checks

| # | check | what varies |
|---|---|---|
| 0 | reproduction | `switches.analyse_source` on `bridges.judge_areas` labels, all four nulls, seed 0, compared with `--reference` |
| 1 | label source | consensus (agreed steps; the headline), Haiku alone, Sonnet alone, tie-break (every paired step; on disagreement the more confident judge wins, ties go to Sonnet); agreed steps with both judges' confidence at least 0.5 / 0.7 / 0.8. In this data "agreed steps only" *is* the consensus, because there is no separate consensus judge. |
| 2 | MSC granularity | Codes are merged *before* the consensus is formed, so steps whose judges differ only inside a merged group become agreed. The merges cover the 3 and the 10 most frequent unordered Haiku-vs-Sonnet disagreement pairs (union-find), and the six-group map below. The coarse map is also applied to the headline's own steps, and to Sonnet alone. |
| 3 | length | consensus `rho` by labelled-length bin (2-3, 4-7, 8-15, 16-31, 32+) and by tactic-length threshold (8, 12, 16, 24, 32, 49+; long proofs are labelled on a 48-step sample) |
| 4 | lag-k | `P(a_t = a_{t+k})` for k = 1..16 on proofs with at least 17 labelled steps, against the shuffle `1 - e_p`, which is the same for every k. The curve is shown as the excess over the shuffle. k counts *labelled* steps: the judges see an even sample of at most 48 steps, and the consensus drops disagreements. A second curve uses Sonnet alone on proofs where Sonnet labelled every tactic, so there k counts tactics. **Coherence length** is the k at which the excess has halved from k = 1 (interpolated). An exponential-fit `xi` is also reported. Per proof, `sum_k (L - k) excess(k) = 0` exactly, so an excess that is positive at short lags must turn negative at long ones. |
| 5 | multi-goal | The number of goals in a `state_before` is the number of lines starting with `⊢`. LeanDojo prints one turnstile per goal; `case` tags are optional and miss some goals. The check reruns on single-goal steps only and on proofs that never have more than one goal, and it pools moves by whether either end is multi-goal. |
| 6 | gate anchor | step-level NMI (arithmetic normalisation, as in `evaluate.agreement`) and Cohen's kappa of Haiku vs Sonnet (MSC and coarse); NMI of the top Mathlib folder vs the consensus and vs each judge; Sonnet's proof-level label (step -1) vs the consensus step labels; the pilot's macrostate NMI and gate quoted from `significance.json`. CIs bootstrap over proofs. |
| 7 | per folder | `rho` per top-level Mathlib folder with at least 100 consensus proofs; Holm over folders on the permutation p (floor 0.002 x m) and on the z-based p |
| 8 | near-duplicate inputs | Consensus moves are binned by the token Jaccard similarity of the two goal *targets* (from the turnstile line to the end of the goal). Each bin's pooled switch share is compared with the mean `e_p` of its moves. The two thinned variants recompute `rho` after dropping a labelled step whose target repeats the last kept one (Jaccard = 1), or is near it (Jaccard >= 0.5). |

### Six coarse groups (MSC 2020 two-digit codes)

| group | codes |
|---|---|
| algebra & number theory | 06 08 11 12 13 14 15 16 17 18 19 20 22 |
| analysis | 26 28 30 31 32 33 34 35 37 39 40 41 42 43 44 45 46 47 49 65 |
| geometry & topology | 51 52 53 54 55 57 58 |
| discrete / combinatorics | 05 68 90 91 94 |
| probability & statistics | 60 62 |
| logic, foundations, other | 00 01 03 70 74 76 78 80 81 82 83 85 86 92 93 97 (and any unknown code) |

Some placements are judgement calls: 14 (algebraic geometry), 18 (category theory) and 22 (topological groups) go with algebra, and 65 (numerical analysis) goes with analysis.

## Outputs (`--out`)

| file | contents |
|---|---|
| `summary.json` | settings, reproduction, every variant (n, rates, ratio with CI, p, z), lag curves, multi-goal, gate anchor, per folder, near-duplicate bins |
| `REPORT.md` | readable tables of all of the above |
| `variants.csv`, `lag.csv` | the variant table and the lag curves |
| `coherence_checks.pdf` / `.png` | (A) `rho` with CIs across variants, (B) lag-k excess over shuffle, (C) `rho` per folder; the PDF is also copied to `--figure-dir` |

Tests: `python -m pytest tests/test_coherence_checks.py -q`. They plant segment, Markov and i.i.d. sequences, and they cover NMI/kappa against scikit-learn, consensus against `bridges.judge_areas`, and an end-to-end run on tiny synthetic tables.

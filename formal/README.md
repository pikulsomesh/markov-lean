# A Lean companion to the paper

This folder is a Lean 4 project (`ProofAreas`, on Mathlib) that states the paper's coherence
statistics as definitions and proves the results the analysis relies on. It also certifies the
raw coherence ratio of three case studies: the Lean kernel itself evaluates the statistic on the
consensus area labels and checks bounds on it.

It builds with no `sorry` and depends only on Lean's three standard axioms (`propext`,
`Classical.choice`, `Quot.sound`).

## Build

```
cd formal
lake exe cache get   # Mathlib build cache
lake build
```

Lean `v4.36.0`, Mathlib `v4.36.0` (pinned in `lean-toolchain` and `lake-manifest.json`).
Without the Mathlib cache, `lake build` compiles the Mathlib modules it needs from source, which
takes much longer. The case-study certificates take under a minute to check. The workflow
`.github/workflows/lean-formal.yml` runs the same build and also checks the axioms.

## What is proved

The paper's notation is in brackets. A proof's labelled steps, in order, are a sequence
`y : Fin n → α` over any type of areas with decidable equality; `n` is the proof's number of
labelled steps `L_p`.

| Paper | Lean | File |
|---|---|---|
| Switches `S_p`, switch rate `s_p = S_p / (L_p − 1)`, area counts `n_{p,a}`, `h_p = 1[S_p > 0]` (eq:switch, eq:offmode) | `switches`, `switchRate`, `count`, `hasSwitch` | `Basic` |
| `S_p` plus stays equals `L_p − 1`; `S_p = 0` exactly when the proof stays in one area | `switches_add_lagStays`, `switches_eq_zero_iff` | `Basic` |
| The shuffle keeps the area counts and `h_p` | `count_comp_perm`, `samePairs_comp_perm`, `hasSwitch_comp_perm` | `Basic` |
| Exact shuffle expectation (eq:shuffle): `E_shuf[s_p] = 1 − Σ_a n_{p,a}(n_{p,a} − 1) / (L_p(L_p − 1))`, as the average over all `L_p!` orderings | `shuffleMean_switchRate`, `samePairs_eq_sum_areas` | `Shuffle` |
| Same in counts: `E_shuf[S_p] = (L_p − 1)(1 − Σ_a n_{p,a}(n_{p,a} − 1) / (L_p(L_p − 1)))` | `shuffleMean_switches` | `Shuffle` |
| Lag-`k` exchangeability: for every lag `k ≥ 1`, the shuffle's share of same-area pairs `(t, t + k)` is `Σ_a n_{p,a}(n_{p,a} − 1) / (L_p(L_p − 1))`, whatever `k` is | `shuffleMean_lagStays` | `Shuffle` |
| Noise model: per-step label noise with error rate `ε` over `K` areas gives `q₌ = (1 − ε)² + ε²/(K − 1)` and `q≠ = 2ε(1 − ε)/(K − 1) + ε²(K − 2)/(K − 1)²` | `agree_same`, `agree_diff` | `Noise` |
| `γ = q₌ − q≠ = (1 − εK/(K − 1))²`, so `γ ≥ 0`, and `γ > 0` when `ε < (K − 1)/K` | `gamma_eq_sq`, `gamma_nonneg`, `gamma_pos` | `Noise` |
| Affine law (eq:affine): `E[s̃_p] = c + γ s_p` with `c = 1 − q₌`, for every true sequence, and the same map for the shuffle | `expObsRate_eq`, `shuffleMean_expObsRate` | `Noise` |
| Proposition prop:noise (eq:deatten): `s̄ / s̄_shuf = (s̄̃ − c)/(s̄̃_shuf − c)` | `deattenuate` | `Noise` |
| Noise pulls the observed ratio toward 1: `ρ̃ − 1 = κ(ρ − 1)` with `0 < κ ≤ 1`, so noise cannot create runs | `noise_pulls_toward_one`, `observed_ratio_sub_one` | `Noise` |
| With `ε = 0.147`, the noise-only switch rate `c` exceeds 0.25 for every `K ≥ 2` | `noise_floor_c_gt` | `Noise` |
| Within-proof matched ratio `ρ_wp` (eq:within-proof), over strata with adjacent and far pairs | `matchedRatio` | `Matched` |
| `ρ_wp` is a weighted mean of the strata ratios: if every stratum is at most (at least) `r`, so is `ρ_wp`; if every stratum is 1, `ρ_wp = 1` | `matchedRatio_le_of_forall`, `le_matchedRatio_of_forall`, `matchedRatio_eq_one` | `Matched` |
| Stratified permutation null: in a stratum of `N` pairs with `K` switches, numerator and denominator both average `n_adj K / N` over all orders | `null_numerator_mean`, `null_denominator_mean` | `Matched` |
| Decay of lag-`k` coherence for a stay chain: `(Pᵏ)_ab = 1/K + (1[a = b] − 1/K)λᵏ` with `λ = θ − (1 − θ)/(K − 1)`, so the excess over `1/K` is `(1 − 1/K)λᵏ` | `stayChain_pow_apply`, `stayChain_lag_same` | `Markov` |

## Certified case-study values

`ProofAreas/Data` holds the consensus area sequences of three human-written case studies, one list
of two-digit MSC 2020 codes per proof, with proofs of fewer than two labelled steps dropped as in
the analysis. `Certify` defines list versions of the statistics that the kernel can run and proves
that they equal the definitions above (`switches_get`, `samePairs_get`, `rawRatio_eq`).
`Certificates` then checks, by `decide +kernel`:

| Case | Proofs | Steps | Mean switch rate | Mean shuffle rate | Raw ratio `ρ` |
|---|---|---|---|---|---|
| Sphere packing | 495 | 3950 | (0.1774, 0.1775) | (0.2400, 0.2401) | (0.7390, 0.7391) |
| Prime number theorem and more | 1311 | 15413 | (0.1731, 0.1732) | (0.2518, 0.2519) | (0.6876, 0.6877) |
| Carleson's theorem | 1562 | 16310 | (0.1663, 0.1664) | (0.2489, 0.2490) | (0.6682, 0.6683) |

`cases_below_shuffle` restates the three ratios through the specification: the mean switch rate
over the mean shuffle expectation is below `3/4` in each case. The values agree with the Python
pipeline to every printed digit. The data files are regenerated from a run's label table with

```
PYTHONPATH=src python formal/scripts/export_certificates.py LABELS.parquet NAME OUT.lean
```

which also prints the ratio computed with exact fractions and the pipeline's own value.

## What is not formalized, and why

* **The labels themselves.** That a step belongs to an area is a judgement made by language-model
  judges; Lean takes the labels as given. The certificates are about the statistic on those labels.
* **Markov state models, PCCA+, VAMP and the embedding analyses.** They are numerical estimates
  (eigen-decompositions, optimisation, floating point); there is no exact statement to prove.
* **Confidence intervals and p-values.** Bootstrap intervals and Monte Carlo p-values depend on
  random draws. What is proved is the expectation of each null in closed form (shuffle, stratified
  permutation null), which is the quantity the draws estimate.
* **The independence assumption of the noise model.** It is built into the model (two steps are
  read independently, so agreement is a product); the theorems hold under that model and say
  nothing about whether real judges err independently.
* **The cross-proof and calibrated ratios, and the matched cells' construction.** Cell assignment
  uses text similarity on the data; the weighted-mean and null theorems hold for any cells.
* **The AI and mixed case studies.** The certificate machinery applies to any label table; three
  human-written cases are included to keep the build short.

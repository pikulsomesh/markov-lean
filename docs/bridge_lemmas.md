# Bridge lemmas and premise retrieval

`src/markov_lean/bridge_lemmas.py` tests the paper's reading of the judge/premise
contrast: goal areas (judge labels) switch less often than a shuffle while the
areas of cited lemmas (premise labels) switch about as often as one, which the
paper explains as "Mathlib compiles cross-area jumps into bridge lemmas, so
cross-area knowledge lives in premise retrieval, not in the goal state". It runs
on the 8,423 judge-labelled LeanDojo proofs, makes no API call and takes about a
minute on 4 cores.

## Inputs

| flag | default | what |
|---|---|---|
| `--premise` | `results/premise-switches/all_proofs/labels.parquet` | per-step table of `markov-lean premise-labels` (cited names per step) |
| `--labels` | `data/pilot3/judge_labels.parquet` | judge labels; consensus of the two judges (`bridges.judge_areas`), `step == -1` for the proof label |
| `--steps` | `data/pilot3/sample_steps.parquet` | the steps the judges saw (the step universe) |
| `--out` | `results/review2/bridge_lemmas` | outputs |
| `--figures-dir` | `paper/figures` | also writes `bridge_lemmas.pdf` here (`''` to skip) |

Each cited name is re-resolved with `premise_areas.Resolver` over the theorem index of
`--premise`, so every lemma gets its own area, tier and identity (the full indexed name when
the name resolves to a file). The run checks that this reproduces the stored
`premise_areas` column exactly (`summary.json: data.premise_areas_reproduced`).

Variants: `main` (all resolver tiers, glue folders give no area), `strict` (`exact` and
`namespace_open` only), `no_suffix` (all tiers but `suffix`), `glue` (glue folders keep
their code).

## Analyses

95% intervals are percentile bootstraps over whole proofs (2,000 resamples, seed 0).

1. **Step-level judge validation.** On steps with 2+ resolved premises in one area, the
   share whose judge consensus label equals that area, Cohen's kappa, a confusion of the top
   areas, by consensus confidence; also judge vs the theorem file's area.
2. **Cross-area citation.** Share of steps citing a lemma whose area differs from the goal
   area, split by whether the move to the next step stays or switches (judge); a
   conservative count (lemma area also differs from the file area and the proof label), a
   same-taxonomy control (lemma vs file area) and the cross-area share by resolver tier.
3. **Coupling.** Over consecutive steps carrying both labels: P(judge switch | premise
   majority changes) vs P(judge switch | it does not), odds ratio; both switch rates against
   the exact within-proof shuffle expectation on the same pairs. **Destination**: at judge
   switches a→b, the share whose tactic cites a lemma from b, against the rate of citing b at
   moves that stay in a.
4. **Concentration.** Per lemma, cross-area and same-area citations; Gini and lemmas
   needed for 50% / 80%, against a null that thins each lemma's citations with one common
   cross-area rate; held-out split-half shares (rank lemmas on half of the proofs, count the
   other half); goal-area entropy per lemma; top 25 bridge lemmas (cross-area citations from
   2+ proofs).
5. **Retrieval.** A retriever allowed only the anchor area plus its k most co-cited areas
   (ranked on the other half of the proofs): share of steps losing at least one cited
   premise and share of citations outside, anchored on the judge goal, the file area and the
   proof label.

Gini and cover counts have no bootstrap interval: resampling proofs zeroes rare lemmas and
biases them upward. Use the thinning null and the held-out shares instead.

## Commands

```
# tests (synthetic tables, a few seconds)
PYTHONPATH=src python3 -m pytest tests/test_bridge_lemmas.py -q

# the full run (about 1 minute)
PYTHONPATH=src python3 -m markov_lean.bridge_lemmas \
  --premise results/premise-switches/all_proofs/labels.parquet \
  --labels data/pilot3/judge_labels.parquet \
  --steps data/pilot3/sample_steps.parquet \
  --out results/review2/bridge_lemmas \
  --figures-dir paper/figures
```

Other flags: `--n-boot 2000`, `--n-null 200`, `--seed 0`, `--variants main strict no_suffix glue`,
`--no-figures`.

## Outputs

| file | what |
|---|---|
| `summary.json` | every number, per variant (about 120 KB) |
| `REPORT.md` | the tables, per variant |
| `top_bridge_lemmas.csv` | top 25 bridge lemmas per variant: area, citations, cross-area citations and share, proofs, goal-area entropy, top citing areas, tier, defining file |
| `bridge_lemmas.{pdf,png}` | (a) share of citations carried by the top lemmas, `strict` variant: cross-area, same-area and the thinning null; (b) steps losing a cited premise under area-restricted retrieval for k = 0..3 |

## Caveats

- Premise areas come from the Mathlib folder a lemma is filed in, not what it is about.
  `smul_sub` is filed under `GroupTheory/GroupAction` (20) and counts as cross-area in every
  analysis proof that uses it.
- The `suffix` tier places bare root-namespace lemmas that LeanDojo does not index (they are
  proved by terms) in an unrelated namespace: `smul_eq_mul` becomes `Ordinal.smul_eq_mul`
  (03), `le_refl` becomes `ManyOneDegree.le_refl` (03). Fifteen of the top 25 `main` bridge
  lemmas are such artefacts. Read `strict` (or `no_suffix`) for lemma-level claims.
- Text parsing misses term-mode and `simp`-set premises; only about 30% (strict 16%) of
  judged steps have a resolved premise.
- The judge consensus keeps only steps where the two judges agree, which removes
  disagreement-heavy steps and lowers the switch rate (0.079 per move here).

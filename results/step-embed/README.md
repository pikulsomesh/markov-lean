# Step embeddings and UMAP maps

Does each line of a proof land in a region of its own area? Each tactic step is embedded by
the goal it acts on (full goal state + first goal's target, 256-d TF-IDF/SVD each, fitted on
the sample, no download), and laid out with UMAP. Labels: the MSC area of the theorem's
Mathlib file (`configs/premise_msc.yaml`), so no label comes from the step's own text.
kNN scores count only neighbours from other files.

Sample: 60,601 steps, 4,000 random LeanDojo train proofs with 8+ steps (the full-fit MSM
steps), 1,609 files, 29 areas. Numbers in `metrics.json`.

| text embedded | kNN area purity (k=10) | shuffle | lift | NMI, 100 k-means |
|---|---|---|---|---|
| full goal state | 0.677 | 0.064 | 10.5 | 0.508 |
| goal target only | 0.352 | 0.065 | 5.5 | 0.213 |
| goal state + target (maps) | 0.551 | 0.064 | 8.6 | 0.336 |
| tactic text | 0.149 | 0.064 | 2.3 | 0.063 |
| tactic text, lemma names masked | 0.102 | 0.064 | 1.6 | 0.048 |
| MSM microstates (same steps) | | | | 0.433 |

- **Subfields** (same-area neighbours in the same second-level Mathlib folder, vs chance):
  28 measure 0.47 vs 0.18; 26 real functions 0.65 vs 0.25; 13 comm. algebra 0.26 vs 0.05;
  11 number theory 0.37 vs 0.05; 18 category theory 0.45 vs 0.11; 05 combinatorics 0.64 vs 0.13.
- **Step-level premise areas**: 0.41 of a labelled step's neighbours share its premise area,
  vs 0.08 after a shuffle and 0.24 after a shuffle within the file's area.
- **Proofs barely move**: consecutive steps 0.14 apart (cosine), random pairs 0.90; when the
  cited area switches 0.13, when it stays 0.11.
- **Traced proof**: `spectrum.exp_mem_exp` (18 steps, premises in 7 areas). It jumps once, at
  step 8, when it turns to the side goal that a series is summable, and otherwise stays put.

Run (about 15 minutes on 4 CPU cores, 3 GB memory; needs `umap-learn`, not in the package
extras):

```
pip install umap-learn
python -m markov_lean.step_embed --steps data/processed/leandojo_train.parquet \
  --labels results/premise-switches/all_proofs/labels.parquet \
  --assignments results/full_jump/msm/assignments.parquet \
  --out results/step-embed --figures paper/figures
python -m markov_lean.step_embed --out results/step-embed --figures paper/figures --redraw   # figures only
```

`--model all-MiniLM-L6-v2` swaps in a sentence-transformers model (needs
`sentence-transformers` and a Hugging Face download, which the cloud sessions can't reach).

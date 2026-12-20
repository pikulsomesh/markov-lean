# Matched ratio with sentence-embedding cells

Free, no API call. Command: `python -m markov_lean.embedding_cells --out results/rebuild/embedding_cells`. Encoder sentence-transformers/all-MiniLM-L6-v2 (211,391 distinct texts); 1000 paired bootstrap resamples of proofs; run time 5177 s. Cells: Jaccard bins of the targets crossed with cosine-distance quantiles of the full goals and the targets, from TF-IDF vectors (as in the paper) or from the encoder.

| a | b | proofs | cells | rho_wp a | rho_wp b | a / b |
|---|---|---|---|---|---|---|
| Haiku, whole proof | Haiku, goal only | 8,423 | TF-IDF | 0.845 [0.831, 0.859] | 0.986 [0.966, 1.004] | 0.857 [0.837, 0.879] |
| Haiku, whole proof | Haiku, goal only | 8,423 | embedding | 0.842 [0.828, 0.858] | 0.996 [0.977, 1.014] | 0.846 [0.826, 0.865] |
| consensus, whole proof | Haiku, goal only | 7,781 | TF-IDF | 0.892 [0.869, 0.915] | 0.989 [0.963, 1.016] | 0.902 [0.871, 0.936] |
| consensus, whole proof | Haiku, goal only | 7,781 | embedding | 0.871 [0.847, 0.894] | 1.009 [0.983, 1.038] | 0.863 [0.832, 0.892] |
| Haiku, one step per request | Haiku, whole proof | 2,000 | TF-IDF | 0.915 [0.884, 0.951] | 0.828 [0.800, 0.857] | 1.104 [1.057, 1.159] |
| Haiku, one step per request | Haiku, whole proof | 2,000 | embedding | 0.927 [0.895, 0.964] | 0.847 [0.820, 0.877] | 1.094 [1.044, 1.150] |
| Haiku, one step per request | Haiku, goal only | 2,000 | TF-IDF | 0.915 [0.884, 0.951] | 0.960 [0.926, 0.998] | 0.952 [0.905, 1.007] |
| Haiku, one step per request | Haiku, goal only | 2,000 | embedding | 0.927 [0.895, 0.964] | 0.997 [0.963, 1.033] | 0.929 [0.884, 0.974] |

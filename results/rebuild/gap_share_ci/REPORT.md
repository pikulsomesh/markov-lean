# Share of the whole-proof to goal-only gap closed by one step per request

Command: `PYTHONPATH=src python -m markov_lean.gap_share_ci --out results/rebuild/gap_share_ci --n-boot 2000 --seed 0`. No API call. One percentile bootstrap over proofs for all three labellings; steps all three label; all three goal-similarity cells.

| sample | proofs | steps | whole proof, one answer | one step per request | goal only | gap | share |
|---|---|---|---|---|---|---|---|
| random_2000 | 2,000 | 29,237 | 0.828 [0.800, 0.857] | 0.915 [0.883, 0.949] | 0.960 [0.924, 0.997] | 0.132 [0.087, 0.174] | 0.65 [0.37, 1.06] |
| stratified_1826 | 1,826 | 27,869 | 0.857 [0.827, 0.888] | 0.907 [0.869, 0.951] | 1.022 [0.982, 1.066] | 0.165 [0.117, 0.215] | 0.31 [0.01, 0.61] |

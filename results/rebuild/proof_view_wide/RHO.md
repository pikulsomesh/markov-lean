# Whole proof in view, one step per request, on 2,000 random Mathlib proofs

Free, no API call. Command: `python -m markov_lean.proof_view_wide_rho --out results/rebuild/proof_view_wide`. Run time 27 s; 1000 paired bootstrap resamples of proofs; cells: all three similarity measures. Labels: data/repro/claude_proof_view_wide (29,237 requests, $15.10).

| a | b | steps | proofs | rho_wp a | rho_wp b | a / b |
|---|---|---|---|---|---|---|
| whole proof, one step per request | whole proof, one answer | 29,237 | 2,000 | 0.915 [0.884, 0.951] | 0.828 [0.800, 0.857] | 1.104 [1.057, 1.159] |
| whole proof, one step per request | goal only | 29,237 | 2,000 | 0.915 [0.884, 0.951] | 0.960 [0.926, 0.998] | 0.952 [0.905, 1.007] |
| whole proof, one answer | goal only | 122,998 | 8,423 | 0.845 [0.831, 0.859] | 0.986 [0.966, 1.004] | 0.857 [0.837, 0.879] |

Share of the whole-proof to goal-only gap closed by asking one step per request: 0.65.

# Full-scale run

Model: 8,423 training proofs, 128,559 steps; 100 microstates, lag 1, 10 macrostates. Checks failed: its_converged, spectral_gap, pcca_crisp.

Switch rate is the share of a proof's moves (step t to t + lag) that change macrostate. Brackets are 95% bootstrap intervals over whole proofs.

| dataset | proofs | steps | pooled switch rate | mean per-proof switch rate | mean dwell (steps) |
|---|---:|---:|---|---|---|
| leandojo_train | 8,423 | 128,559 | 0.011 [0.010, 0.012] | 0.012 [0.011, 0.013] | 13.25 [13.00, 13.51] |
| leandojo_val | 145 | 2,197 | 0.015 [0.006, 0.026] | 0.015 [0.006, 0.025] | 12.55 [10.54, 14.61] |
| leandojo_test | 135 | 2,509 | 0.012 [0.005, 0.020] | 0.014 [0.006, 0.023] | 15.39 [13.03, 18.41] |
| leandojo_test_all | 651 | 4,165 | 0.013 [0.008, 0.019] | 0.022 [0.012, 0.033] | 5.98 [5.34, 6.74] |
| leandojo_train_short | 30,332 | 101,453 | 0.016 [0.015, 0.017] | 0.018 [0.017, 0.019] | 3.22 [3.21, 3.24] |

Skipped: minif2f_val (data/processed/minif2f_val.parquet not found); minif2f_test (data/processed/minif2f_test.parquet not found); proofnet_val (data/processed/proofnet_val.parquet not found); proofnet_test (data/processed/proofnet_test.parquet not found); putnam (data/processed/putnam_test.parquet not found); workbook (data/processed/workbook_train.parquet not found); workbook_statements (data/processed/workbook_statements_train.parquet not found); minif2f_search (results/search_eval/minif2f/*/*/steps.parquet not found); putnam_search (results/search_eval/putnam/*/*/steps.parquet not found).

Statement-only datasets have one goal state per theorem, so they show occupancy only. See results/README.md for every file.

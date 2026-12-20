# Mathlib's switch matrix against human-written repositories only

Free, no API call. Command: `python -m markov_lean.transfer_human_only --out results/rebuild/transfer_human_only`. 1000 joint bootstrap resamples of proofs; alpha 1.0. Run time 46 s.

Mathlib log loss minus leave-one-out log loss, bits per switch (below 0: Mathlib predicts better); the leave-one-out matrix of each repository is estimated on the other human-written repositories only.

| unit | all switches | areas Mathlib uses |
|---|---|---|
| pnt | -0.19 [-0.37, -0.01] | -0.17 [-0.36, +0.02] |
| carleson | -0.19 [-0.46, +0.10] | -0.11 [-0.41, +0.20] |
| sphere_packing | -0.21 [-0.54, +0.10] | -0.19 [-0.52, +0.14] |
| pfr | -1.24 [-1.52, -0.97] | -2.70 [-3.06, -2.33] |
| human | -0.43 [-0.57, -0.27] | -0.54 [-0.71, -0.36] |

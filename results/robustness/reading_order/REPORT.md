# Reading-order test on the shuffled relabel

300 proofs, 5166 shown steps, 59279 pairs of shown steps in the same proof. Reading distance = positions apart in the order the judge read the steps (random); proof distance = positions apart in the proof. Ratios use Equation 3 (adjacent = distance 1, far = distance 3 to 10) within proof x all-three goal-similarity cells, plus bands of the other distance (1, 2, 3-4, 5-8, 9-16, 17+). 95% intervals: bootstrap over proofs (2000 resamples, shared).

| labeller | proofs | labelled steps | rho_read [95% CI] | rho_read, 3+ apart in proof | rho_proof at fixed reading distance | rho_read - rho_proof | in-order labels, rho_proof | shuffled - in-order rho_proof |
|---|---|---|---|---|---|---|---|---|
| Consensus (both Claude judges agree) | 271 | 3448 | 1.01 [0.91, 1.11] (1448 pairs) | 1.00 [0.91, 1.10] | 0.99 [0.78, 1.21] | 0.013 [-0.207, 0.242] | 0.82 [0.72, 0.94] | 0.169 [-0.048, 0.390] |
| Claude Haiku 5.5 | 280 | 4573 | 1.03 [0.99, 1.08] (2661 pairs) | 1.03 [0.98, 1.07] | 0.98 [0.89, 1.08] | 0.055 [-0.048, 0.154] | 0.83 [0.77, 0.88] | 0.153 [0.052, 0.252] |
| Claude Sonnet 5.5 | 300 | 5165 | 0.98 [0.94, 1.02] (3087 pairs) | 0.98 [0.94, 1.02] | 0.91 [0.83, 0.99] | 0.069 [-0.023, 0.163] | 0.91 [0.84, 0.98] | 0.001 [-0.070, 0.074] |
| Qwen 2.5 7B (local) | 222 | 4053 | 0.97 [0.89, 1.05] (2433 pairs) | 0.99 [0.91, 1.08] | 1.10 [0.89, 1.37] | -0.133 [-0.423, 0.108] | 0.89 [0.75, 1.08] | 0.218 [-0.045, 0.512] |
| Step 5 preview (NVIDIA-hosted) | 18 | 256 | 0.86 [0.75, 1.00] (154 pairs) | 0.67 [0.00, 1.00] | 2.00 [1.00, 4.00] | -1.143 [-3.111, -0.125] | 1.06 [0.34, 1.71] | 0.935 [-0.532, 2.812] |
| GLM 5.3 flash (NVIDIA-hosted) | 10 | 148 | 1.00 [0.67, 2.00] (90 pairs) | 0.80 [0.00, 2.00] | – [–, –] | – [–, –] | 0.74 [0.44, 2.00] | – [–, –] |

Proof order in the shuffled labels without the reading-distance bands (Equation 3 on these pairs):

- Consensus (both Claude judges agree): 0.97 [0.82, 1.13]
- Claude Haiku 5.5: 0.93 [0.87, 1.01]
- Claude Sonnet 5.5: 0.91 [0.84, 0.97]
- Qwen 2.5 7B (local): 0.97 [0.81, 1.17]
- Step 5 preview (NVIDIA-hosted): 0.98 [0.35, 3.00]
- GLM 5.3 flash (NVIDIA-hosted): 0.44 [0.25, 2.00]

Carry-over sensitivity (copy the area of the step read just before onto a share q of steps, along the reading order, in the observed shuffled labels; mean over replicates):

| labeller | q | rho_read | sd |
|---|---|---|---|
| Consensus (both Claude judges agree) | 0.00 | 1.005 | 0.000 |
| Consensus (both Claude judges agree) | 0.02 | 0.991 | 0.015 |
| Consensus (both Claude judges agree) | 0.05 | 0.962 | 0.018 |
| Consensus (both Claude judges agree) | 0.10 | 0.933 | 0.031 |
| Consensus (both Claude judges agree) | 0.20 | 0.845 | 0.024 |
| Claude Haiku 5.5 | 0.00 | 1.034 | 0.000 |
| Claude Haiku 5.5 | 0.02 | 1.013 | 0.008 |
| Claude Haiku 5.5 | 0.05 | 0.986 | 0.009 |
| Claude Haiku 5.5 | 0.10 | 0.933 | 0.013 |
| Claude Haiku 5.5 | 0.20 | 0.830 | 0.017 |
| Claude Sonnet 5.5 | 0.00 | 0.979 | 0.000 |
| Claude Sonnet 5.5 | 0.02 | 0.963 | 0.007 |
| Claude Sonnet 5.5 | 0.05 | 0.937 | 0.010 |
| Claude Sonnet 5.5 | 0.10 | 0.888 | 0.017 |
| Claude Sonnet 5.5 | 0.20 | 0.807 | 0.016 |

Consensus (both Claude judges agree): the interval's lower end corresponds to copying on about 12.1% of steps; lowering rho_read by a factor of 0.90 would take about 13.2% (linear interpolation over the grid).

Claude Haiku 5.5: the interval's lower end corresponds to copying on about 4.5% of steps; lowering rho_read by a factor of 0.90 would take about 10.2% (linear interpolation over the grid).

Claude Sonnet 5.5: the interval's lower end corresponds to copying on about 4.6% of steps; lowering rho_read by a factor of 0.90 would take about 10.8% (linear interpolation over the grid).

Reading: rho_read near 1 says the judge does not give steps it read one after the other the same area more often than equally similar steps it read far apart, at the same distance in the proof. rho_proof below 1 at fixed reading distance is order in the proofs that the judge's reading order cannot have made.

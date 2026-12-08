# Mathlib and the research projects under one set of rules

Every number below uses the same rules for every project. Areas are the consensus of the two Claude judges (Haiku 5.5 and Sonnet 5.5): a step keeps a two-digit code of the Mathematics Subject Classification (MSC 2020) only where both judges give the same code. Only tactic steps count (step -1, the theorem statement, is left out). The exact extractor used for the research projects records a nested tactic block twice, once as the parent step and once as each child; these *nested parents* (`case_study.nested_parents`) are dropped from every project, Mathlib included. A proof's tactic count is its number of remaining steps, and the main comparison keeps proofs with 8 or more tactics, the threshold the Mathlib sample was drawn with. Intervals are 95% intervals from 1,000 bootstrap resamples of proofs (Wilson intervals for shares of proofs). No API call.

Command: `python -m markov_lean.projects_compare --cases-root /tmp/macres/results --mathlib-premises /mnt/project-files/results/premise-switches/all_proofs/labels.parquet --out results/robustness/projects_compare --n-boot 1000`

Terms. A *switch* is a pair of consecutive labelled steps of a proof with different areas. The *switch rate* is the share of such pairs that switch, averaged over proofs; the *shuffle rate* is the same share expected if each proof's own areas were put in random order; their quotient is the raw ratio rho (below 1 when a proof stays in an area longer than its own mix of areas implies). The *within-proof matched ratio* rho_wp compares adjacent labelled steps with far labelled steps (3 to 10 labelled positions apart) of the same proof whose goals are equally similar, so it discounts the plain fact that consecutive goals share most of their text (Equation 2 of the paper; `ai_cases.rho_wp`, which calls `confound.matched_ratio`). It is reported with cells on all three similarity measures (the paper's headline) and with cosine cells only. *Switching proofs* is the share of proofs with two or more labelled steps that switch at least once. A switch from area A is a *detour* when the proof later comes back to A, and a *lasting move* when it never does.

Projects without Claude labels (left out): Riemann hypothesis. The Riemann hypothesis project was labelled only by the Step judge, on a sample, so it cannot enter a comparison that uses the Claude consensus.

## Main findings

1. Under one rule, Mathlib and the six labelled projects keep their area to a similar degree. Raw ratio: Mathlib 0.71, projects 0.63 to 0.71; PNT+, Carleson, PFR are below Mathlib with the whole interval of the difference below 0 (more coherent relative to their own mix of areas). Within-proof matched ratio rho_wp (all three measures): Mathlib 0.90 [0.87, 0.92], projects 0.83 to 0.93; the intervals of Carleson do not overlap Mathlib's, the others do.
2. What differs is how many areas a proof touches. At 8 or more tactics, 36% of Mathlib proofs switch at least once against 48% to 80% in the projects; the shuffle rate (how mixed a proof's own areas are) is 0.165 in Mathlib and 0.228 to 0.453 in the projects. Research proofs mix more areas, and keep each one for about as long relative to that mix. Within tactic-count bins of 8 or more, a project switches in more proofs than Mathlib in 23 of 24 bins (the exception: Navier-Stokes 32+ tactics, 22 proofs), so the gap is not a length effect.
3. The AI-written projects' higher raw ratio in the paper is mostly proof length. AI-written minus human-written raw ratio (projects weighted equally): +0.078 [+0.050, +0.106] over all lengths, +0.031 [-0.009, +0.075] at 8 or more tactics. The AI-written projects have many more short proofs (median 6 tactics against 8, medians of the projects' medians), and proofs of 1 to 7 tactics have raw ratios of 0.88 to 0.93 in the research projects. rho_wp does not separate the two groups (AI 0.85, human 0.83 to 0.93). The AI-written projects still switch in fewer proofs (-20.5 points [-25.0, -15.8] at 8 or more tactics).
4. The '67-73% of proofs never switch (PFR: 38%)' sentence compares a different judge and every proof length with Mathlib's 8-or-more-tactic sample. Like for like, the projects' proofs switch more often than Mathlib's, not less (section 3 gives a replacement sentence).
5. Known bridges (section 6). Among the top three lasting-move pairs: Carleson 28-42 (rank 2), Carleson 26-42 (rank 3). Present but lower: PNT+ 11-30 (rank 4), PFR 05-60 (rank 12), PFR 05-94 (rank 12), Euler 35-46 (rank 6). Rare or absent: Sphere packing 42-52 (0 lasting, 0 detours), Sphere packing 33-52 (0 lasting, 0 detours), Sphere packing 11-52 (2 lasting, 6 detours), Navier-Stokes 35-46 (7 lasting, 1 detours). Where an expected pair is rare, section 6 shows which two-digit codes carry that mathematics instead (for sphere packing, complex functions and number theory carry the modular forms and the Fourier work; for Navier-Stokes, real functions carry the estimates).

## 1. Like-for-like comparison (8 or more tactics)

| project | authorship | proofs | median tactics | consensus share | switch rate [95% CI] | shuffle rate | raw ratio [95% CI] | rho_wp, all three [95% CI] | rho_wp, cosine [95% CI] | switching proofs [95% CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| Mathlib | human (library) | 7,578 | 12 | 72.6% | 0.117 [0.113, 0.122] | 0.165 | 0.71 [0.70, 0.72] | 0.90 [0.87, 0.92] | 0.84 [0.82, 0.86] | 36.3% [35.3, 37.4] |
| PNT+ | human | 668 | 16 | 74.3% | 0.217 [0.202, 0.232] | 0.334 | 0.65 [0.63, 0.68] | 0.91 [0.86, 0.95] | 0.88 [0.83, 0.92] | 71.1% [67.6, 74.4] |
| Carleson | human | 855 | 18 | 60.5% | 0.205 [0.191, 0.218] | 0.327 | 0.63 [0.60, 0.65] | 0.83 [0.80, 0.87] | 0.79 [0.75, 0.82] | 69.1% [65.9, 72.1] |
| Sphere packing | human | 221 | 14 | 69.5% | 0.222 [0.195, 0.250] | 0.311 | 0.71 [0.67, 0.77] | 0.93 [0.85, 1.03] | 0.87 [0.79, 0.98] | 67.4% [61.0, 73.3] |
| PFR | human | 352 | 20 | 62.0% | 0.300 [0.277, 0.324] | 0.453 | 0.66 [0.63, 0.69] | 0.87 [0.83, 0.91] | 0.82 [0.77, 0.86] | 80.4% [75.9, 84.2] |
| Navier-Stokes | AI | 529 | 12 | 63.2% | 0.158 [0.141, 0.178] | 0.228 | 0.69 [0.65, 0.73] | 0.85 [0.78, 0.93] | 0.85 [0.77, 0.94] | 48.4% [44.2, 52.6] |
| Euler | AI | 205 | 12 | 59.0% | 0.190 [0.158, 0.224] | 0.272 | 0.70 [0.63, 0.76] | 0.85 [0.74, 0.97] | 0.84 [0.71, 0.99] | 54.6% [47.8, 61.3] |

With the same judge, the same steps and the same length filter, Mathlib's raw ratio is 0.71 [0.70, 0.72] and its rho_wp (all three measures) 0.90 [0.87, 0.92]. The human-written projects give raw ratios of 0.63 to 0.71 and rho_wp of 0.83 to 0.93; the AI-written projects (denested, as every project now is) give raw ratios of 0.69 to 0.70 and rho_wp of 0.85. Switching proofs: Mathlib 36.3% [35.3, 37.4], human-written projects 67% to 80%, AI-written 48% to 55%.
Read for a mathematician: rho_wp below 1 means that, among pairs of goals in one proof that look equally alike, the two that sit next to each other are less likely to be put in different areas than two that sit far apart; the proof keeps its area beyond what goal similarity explains. rho_wp is below 1 with its whole interval in PNT+, Carleson, PFR, Navier-Stokes, Euler; its interval includes 1 in Sphere packing.

## 2. The same without the length filter

All proofs with two or more consensus-labelled steps. The Mathlib sample has 8 or more tactics per proof by construction (before nested parents are dropped), so its row changes little; the projects' rows change because their many short proofs come back in.

| project | authorship | proofs | median tactics | consensus share | switch rate [95% CI] | shuffle rate | raw ratio [95% CI] | rho_wp, all three [95% CI] | rho_wp, cosine [95% CI] | switching proofs [95% CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| Mathlib | human (library) | 7,779 | 12 | 72.6% | 0.116 [0.112, 0.120] | 0.163 | 0.71 [0.70, 0.72] | 0.90 [0.87, 0.92] | 0.83 [0.81, 0.86] | 35.8% [34.7, 36.9] |
| PNT+ | human | 1,277 | 8 | 74.5% | 0.191 [0.178, 0.204] | 0.260 | 0.73 [0.71, 0.76] | 0.92 [0.87, 0.97] | 0.88 [0.83, 0.93] | 50.4% [47.6, 53.1] |
| Carleson | human | 1,532 | 9 | 60.8% | 0.176 [0.163, 0.188] | 0.252 | 0.70 [0.67, 0.72] | 0.84 [0.80, 0.88] | 0.77 [0.74, 0.81] | 48.9% [46.4, 51.4] |
| Sphere packing | human | 482 | 6 | 69.0% | 0.194 [0.171, 0.218] | 0.246 | 0.79 [0.75, 0.82] | 0.94 [0.87, 1.03] | 0.84 [0.77, 0.93] | 45.9% [41.5, 50.3] |
| PFR | human | 629 | 9 | 63.6% | 0.257 [0.237, 0.279] | 0.355 | 0.72 [0.70, 0.76] | 0.87 [0.83, 0.91] | 0.83 [0.78, 0.87] | 60.7% [56.9, 64.5] |
| Navier-Stokes | AI | 1,505 | 6 | 61.5% | 0.151 [0.137, 0.165] | 0.188 | 0.80 [0.77, 0.83] | 0.86 [0.79, 0.93] | 0.81 [0.74, 0.90] | 32.6% [30.3, 35.0] |
| Euler | AI | 585 | 6 | 56.6% | 0.178 [0.155, 0.203] | 0.216 | 0.83 [0.78, 0.87] | 0.88 [0.76, 1.03] | 0.83 [0.70, 0.98] | 36.1% [32.3, 40.0] |

The length filter matters most for prevalence, because a short proof has few chances to switch. Switching proofs, all lengths to 8 or more tactics: PNT+ 50.4% to 71.1%; Carleson 48.9% to 69.1%; Sphere packing 45.9% to 67.4%; PFR 60.7% to 80.4%; Navier-Stokes 32.6% to 48.4%; Euler 36.1% to 54.6%. Mathlib: 35.8% to 36.3%.

Differences with 95% intervals (independent proof bootstraps per project). For the raw ratio a negative difference means a project keeps its area more than Mathlib (relative to its own mix of areas); for switching proofs a positive difference means more of its proofs switch at all.

| comparison | statistic | 8+ tactics [95% CI] | all lengths [95% CI] |
|---|---|---|---|
| PNT+ - Mathlib | raw ratio | -0.064 [-0.090, -0.035] | +0.021 [-0.006, +0.048] |
| Carleson - Mathlib | raw ratio | -0.086 [-0.112, -0.060] | -0.016 [-0.042, +0.012] |
| Sphere packing - Mathlib | raw ratio | +0.001 [-0.046, +0.052] | +0.072 [+0.031, +0.113] |
| PFR - Mathlib | raw ratio | -0.052 [-0.084, -0.020] | +0.011 [-0.018, +0.043] |
| Navier-Stokes - Mathlib | raw ratio | -0.021 [-0.066, +0.024] | +0.088 [+0.060, +0.117] |
| Euler - Mathlib | raw ratio | -0.017 [-0.081, +0.048] | +0.112 [+0.067, +0.155] |
| AI-written mean - human-written mean (projects) | raw ratio | +0.031 [-0.009, +0.075] | +0.078 [+0.050, +0.106] |
| PNT+ - Mathlib | switching proofs | +34.8 pts [+31.2, +38.5] | +14.6 pts [+11.8, +17.5] |
| Carleson - Mathlib | switching proofs | +32.8 pts [+29.4, +36.0] | +13.1 pts [+10.5, +15.7] |
| Sphere packing - Mathlib | switching proofs | +31.1 pts [+24.8, +36.6] | +10.1 pts [+5.5, +14.3] |
| PFR - Mathlib | switching proofs | +44.1 pts [+39.8, +48.3] | +24.9 pts [+21.3, +29.2] |
| Navier-Stokes - Mathlib | switching proofs | +12.1 pts [+8.0, +16.7] | -3.2 pts [-5.9, -0.6] |
| Euler - Mathlib | switching proofs | +18.3 pts [+11.0, +25.3] | +0.3 pts [-3.8, +4.6] |
| AI-written mean - human-written mean (projects) | switching proofs | -20.5 pts [-25.0, -15.8] | -17.1 pts [-19.9, -14.4] |

## 3. The '67-73% vs 38%' sentence

The case-study paragraph says that in six of the seven projects 67-73% of proofs never switch (PFR: 38%). Those figures use the Step judge and every proof length, while Mathlib's 36% (Claude consensus) comes from a sample of proofs of 8 or more tactics, so the two are not comparable. Under one rule (Claude consensus, nested parents dropped everywhere):

| project | never switch, all lengths | never switch, 8+ tactics |
|---|---|---|
| Mathlib | 64.2% [63.1, 65.3] | 63.7% [62.6, 64.7] |
| PNT+ | 49.6% [46.9, 52.4] | 28.9% [25.6, 32.4] |
| Carleson | 51.1% [48.6, 53.6] | 30.9% [27.9, 34.1] |
| Sphere packing | 54.1% [49.7, 58.5] | 32.6% [26.7, 39.0] |
| PFR | 39.3% [35.5, 43.1] | 19.6% [15.8, 24.1] |
| Navier-Stokes | 67.4% [65.0, 69.7] | 51.6% [47.4, 55.8] |
| Euler | 63.9% [60.0, 67.7] | 45.4% [38.7, 52.2] |

Suggested replacement, with the Claude consensus and proofs of 8 or more tactics as for Mathlib: "Among proofs of 8 or more tactics, 29% to 52% of proofs never switch area in PNT+, Carleson, Sphere packing, Navier-Stokes, Euler, against 64% in Mathlib and 20% in PFR." With every proof length, the projects' share is 50% to 67% (PFR 39%). The Riemann hypothesis project has no Claude labels, so it leaves the sentence or keeps its Step-judge figure with that caveat.

## 4. Detours and lasting moves (8 or more tactics)

| project | switches | detours [95% CI] | detours, shuffle | immediate returns | immediate, shuffle | lasting moves | lasting, shuffle |
|---|---|---|---|---|---|---|---|
| Mathlib | 8,942 | 59.6% [58.7, 60.5] | 73.4% | 25.7% | 39.5% | 40.4% | 26.6% |
| PNT+ | 1,943 | 61.9% [59.8, 63.8] | 76.5% | 24.9% | 38.2% | 38.1% | 23.5% |
| Carleson | 2,279 | 60.9% [58.7, 62.8] | 77.3% | 23.1% | 38.4% | 39.1% | 22.7% |
| Sphere packing | 519 | 58.2% [54.2, 61.7] | 72.9% | 25.6% | 37.1% | 41.8% | 27.1% |
| PFR | 1,369 | 60.8% [57.7, 63.3] | 75.7% | 21.2% | 33.1% | 39.2% | 24.3% |
| Navier-Stokes | 646 | 52.0% [48.4, 55.2] | 70.6% | 24.5% | 40.4% | 48.0% | 29.4% |
| Euler | 333 | 55.0% [48.9, 60.1] | 72.1% | 24.0% | 39.4% | 45.0% | 27.9% |

Detours are rarer than under a shuffle of each proof's own areas, with the whole interval below the shuffle value, in 7 of 7 corpora (Mathlib, PNT+, Carleson, Sphere packing, PFR, Navier-Stokes, Euler). Mathlib: 59.6% detours against 73.4% under the shuffle; the projects: 52% to 62%. For a mathematician: when a proof leaves an area it stays away more often than random order would give, so a switch is more often a change of subject than a side trip; still, more than half of all switches come back.

## 5. Is any gap a matter of proof length?

Raw ratio, switching proofs and rho_wp (all three measures) within bins of the tactic count, all proofs. Bins with fewer than 10 proofs (20 for rho_wp) are left out.

| project | tactics | proofs | raw ratio [95% CI] | switching proofs [95% CI] | rho_wp [95% CI] |
|---|---|---|---|---|---|
| Mathlib | 1-7 | 201 | 0.71 [0.63, 0.80] | 15.4% [11.1, 21.1] | 0.86 [0.43, 1.39] |
| Mathlib | 8-11 | 3,569 | 0.78 [0.76, 0.80] | 27.1% [25.7, 28.6] | 0.87 [0.82, 0.93] |
| Mathlib | 12-15 | 1,614 | 0.73 [0.70, 0.75] | 34.4% [32.2, 36.8] | 0.92 [0.85, 0.99] |
| Mathlib | 16-31 | 1,912 | 0.66 [0.65, 0.68] | 48.5% [46.2, 50.7] | 0.89 [0.86, 0.93] |
| Mathlib | 32+ | 483 | 0.59 [0.56, 0.62] | 62.5% [58.1, 66.7] | 0.90 [0.86, 0.95] |
| PNT+ | 1-7 | 609 | 0.91 [0.87, 0.95] | 27.6% [24.2, 31.3] | 1.10 [0.81, 1.53] |
| PNT+ | 8-11 | 203 | 0.71 [0.65, 0.77] | 53.7% [46.8, 60.4] | 0.79 [0.66, 0.96] |
| PNT+ | 12-15 | 110 | 0.73 [0.65, 0.80] | 68.2% [59.0, 76.1] | 0.94 [0.77, 1.15] |
| PNT+ | 16-31 | 215 | 0.60 [0.56, 0.64] | 78.1% [72.1, 83.1] | 0.90 [0.83, 0.98] |
| PNT+ | 32+ | 140 | 0.62 [0.59, 0.66] | 87.9% [81.4, 92.3] | 0.93 [0.87, 1.00] |
| Carleson | 1-7 | 677 | 0.88 [0.84, 0.92] | 23.3% [20.3, 26.7] | 0.95 [0.64, 1.32] |
| Carleson | 8-11 | 207 | 0.77 [0.71, 0.84] | 50.7% [44.0, 57.5] | 0.90 [0.72, 1.09] |
| Carleson | 12-15 | 150 | 0.69 [0.62, 0.75] | 58.0% [50.0, 65.6] | 0.76 [0.63, 0.92] |
| Carleson | 16-31 | 266 | 0.57 [0.54, 0.61] | 72.2% [66.5, 77.2] | 0.82 [0.76, 0.90] |
| Carleson | 32+ | 232 | 0.57 [0.54, 0.60] | 89.2% [84.6, 92.6] | 0.85 [0.80, 0.90] |
| Sphere packing | 1-7 | 261 | 0.88 [0.82, 0.94] | 27.6% [22.5, 33.3] | 0.67 [0.34, 1.07] |
| Sphere packing | 8-11 | 84 | 0.80 [0.72, 0.87] | 54.8% [44.1, 65.0] | 1.01 [0.82, 1.26] |
| Sphere packing | 12-15 | 48 | 0.76 [0.65, 0.86] | 64.6% [50.4, 76.6] | 0.99 [0.80, 1.24] |
| Sphere packing | 16-31 | 70 | 0.66 [0.57, 0.75] | 78.6% [67.6, 86.6] | 0.89 [0.79, 1.00] |
| Sphere packing | 32+ | 19 | 0.58 [0.51, 0.66] | 89.5% [68.6, 97.1] | n/a  |
| PFR | 1-7 | 277 | 0.88 [0.82, 0.93] | 35.7% [30.3, 41.5] | 0.72 [0.43, 1.02] |
| PFR | 8-11 | 87 | 0.81 [0.74, 0.88] | 78.2% [68.4, 85.5] | 1.05 [0.88, 1.29] |
| PFR | 12-15 | 52 | 0.67 [0.62, 0.73] | 82.7% [70.3, 90.6] | 0.81 [0.69, 0.92] |
| PFR | 16-31 | 123 | 0.60 [0.55, 0.65] | 69.9% [61.3, 77.3] | 0.84 [0.77, 0.91] |
| PFR | 32+ | 90 | 0.60 [0.55, 0.65] | 95.6% [89.1, 98.3] | 0.88 [0.83, 0.95] |
| Navier-Stokes | 1-7 | 976 | 0.88 [0.85, 0.91] | 24.1% [21.5, 26.9] | 0.81 [0.65, 0.97] |
| Navier-Stokes | 8-11 | 257 | 0.79 [0.72, 0.87] | 39.3% [33.5, 45.4] | 0.87 [0.65, 1.10] |
| Navier-Stokes | 12-15 | 124 | 0.61 [0.53, 0.68] | 50.8% [42.1, 59.4] | 0.81 [0.68, 0.96] |
| Navier-Stokes | 16-31 | 126 | 0.65 [0.58, 0.71] | 62.7% [54.0, 70.6] | 0.90 [0.78, 1.03] |
| Navier-Stokes | 32+ | 22 | 0.50 [0.37, 0.62] | 59.1% [38.7, 76.7] | 0.82 [0.70, 0.95] |
| Euler | 1-7 | 380 | 0.93 [0.88, 0.98] | 26.1% [21.9, 30.7] | 0.85 [0.48, 1.50] |
| Euler | 8-11 | 98 | 0.78 [0.68, 0.87] | 45.9% [36.4, 55.8] | 0.59 [0.35, 0.85] |
| Euler | 12-15 | 42 | 0.62 [0.54, 0.72] | 54.8% [39.9, 68.8] | 0.95 [0.62, 1.37] |
| Euler | 16-31 | 47 | 0.68 [0.56, 0.81] | 66.0% [51.7, 77.8] | 0.93 [0.73, 1.22] |
| Euler | 32+ | 18 | 0.53 [0.40, 0.65] | 72.2% [49.1, 87.5] | n/a  |

Each judge alone, the view that keeps nested parents, and each project standardised to Mathlib's mix of tactic-count bins (8-11, 12-15, 16-31, 32+), all with 8 or more tactics:

| project | variant | proofs | raw ratio [95% CI] | switching proofs [95% CI] |
|---|---|---|---|---|
| Mathlib | consensus (main) | 7,578 | 0.71 [0.70, 0.72] | 36.3% [35.3, 37.4] |
| Mathlib | haiku | 8,191 | 0.72 [0.72, 0.73] | 60.7% [59.6, 61.7] |
| Mathlib | sonnet | 8,191 | 0.71 [0.71, 0.72] | 55.0% [53.9, 56.0] |
| Mathlib | nested_kept | 7,781 | 0.71 [0.70, 0.72] | 35.9% [34.8, 36.9] |
| Mathlib | consensus, standardised to Mathlib's length mix |  | 0.71 [0.70, 0.72] | 36.3% [35.3, 37.3] |
| PNT+ | consensus (main) | 668 | 0.65 [0.63, 0.68] | 71.1% [67.6, 74.4] |
| PNT+ | haiku | 678 | 0.66 [0.64, 0.67] | 86.3% [83.5, 88.7] |
| PNT+ | sonnet | 678 | 0.66 [0.64, 0.68] | 81.6% [78.5, 84.3] |
| PNT+ | nested_kept | 770 | 0.60 [0.57, 0.62] | 68.4% [65.1, 71.6] |
| PNT+ | consensus, standardised to Mathlib's length mix |  | 0.67 [0.64, 0.70] | 65.1% [61.1, 68.8] |
| Carleson | consensus (main) | 855 | 0.63 [0.60, 0.65] | 69.1% [65.9, 72.1] |
| Carleson | haiku | 901 | 0.63 [0.61, 0.65] | 90.6% [88.5, 92.3] |
| Carleson | sonnet | 901 | 0.62 [0.60, 0.64] | 86.3% [84.0, 88.4] |
| Carleson | nested_kept | 921 | 0.60 [0.58, 0.62] | 69.1% [66.0, 72.0] |
| Carleson | consensus, standardised to Mathlib's length mix |  | 0.68 [0.65, 0.71] | 60.1% [56.3, 63.8] |
| Sphere packing | consensus (main) | 221 | 0.71 [0.67, 0.77] | 67.4% [61.0, 73.3] |
| Sphere packing | haiku | 224 | 0.70 [0.67, 0.74] | 89.7% [85.1, 93.1] |
| Sphere packing | sonnet | 224 | 0.69 [0.64, 0.73] | 86.6% [81.5, 90.5] |
| Sphere packing | nested_kept | 241 | 0.67 [0.63, 0.72] | 67.6% [61.5, 73.2] |
| Sphere packing | consensus, standardised to Mathlib's length mix |  | 0.73 [0.68, 0.78] | 65.1% [58.8, 70.6] |
| PFR | consensus (main) | 352 | 0.66 [0.63, 0.69] | 80.4% [75.9, 84.2] |
| PFR | haiku | 364 | 0.64 [0.61, 0.66] | 91.5% [88.2, 93.9] |
| PFR | sonnet | 364 | 0.64 [0.61, 0.66] | 92.9% [89.7, 95.1] |
| PFR | nested_kept | 385 | 0.64 [0.61, 0.67] | 80.0% [75.7, 83.7] |
| PFR | consensus, standardised to Mathlib's length mix |  | 0.72 [0.68, 0.75] | 78.2% [72.8, 83.1] |
| Navier-Stokes | consensus (main) | 529 | 0.69 [0.65, 0.73] | 48.4% [44.2, 52.6] |
| Navier-Stokes | haiku | 582 | 0.66 [0.64, 0.69] | 77.7% [74.1, 80.9] |
| Navier-Stokes | sonnet | 582 | 0.70 [0.68, 0.73] | 73.5% [69.8, 77.0] |
| Navier-Stokes | nested_kept | 628 | 0.70 [0.67, 0.74] | 46.7% [42.8, 50.6] |
| Navier-Stokes | consensus, standardised to Mathlib's length mix |  | 0.69 [0.65, 0.73] | 48.9% [44.7, 53.4] |
| Euler | consensus (main) | 205 | 0.70 [0.63, 0.76] | 54.6% [47.8, 61.3] |
| Euler | haiku | 238 | 0.65 [0.61, 0.68] | 81.9% [76.6, 86.3] |
| Euler | sonnet | 238 | 0.69 [0.66, 0.73] | 80.3% [74.7, 84.8] |
| Euler | nested_kept | 254 | 0.70 [0.65, 0.76] | 52.0% [45.8, 58.0] |
| Euler | consensus, standardised to Mathlib's length mix |  | 0.70 [0.64, 0.76] | 54.5% [47.4, 61.6] |

Raw ratio after standardising each project to Mathlib's mix of tactic-count bins: PNT+ 0.67 [0.64, 0.70]; Carleson 0.68 [0.65, 0.71]; Sphere packing 0.73 [0.68, 0.78]; PFR 0.72 [0.68, 0.75]; Navier-Stokes 0.69 [0.65, 0.73]; Euler 0.70 [0.64, 0.76] (Mathlib 0.71). Where this moves a project little, its gap to Mathlib is not a matter of proof length.

## 6. Known bridges in the case studies

Each project has field moves that mathematicians know it must make. For each project, the area pairs (unordered, so 11-30 counts moves from 11 to 30 and from 30 to 11) of its lasting moves and of its detours, all proofs with two or more consensus-labelled steps; the share is of that project's lasting moves (or detours); *lift* is that share over the same pair's share of Mathlib's lasting moves (above 1: the project crosses this pair more often than Mathlib does). Rank 0 means the pair never occurs.

### PNT+ (2,191 switches: 921 lasting moves, 1,270 detours)

Area mix of its 12,244 consensus-labelled steps: 26 Real functions 41.7%; 30 Complex functions 24.1%; 11 Number theory 16.4%; 28 Measure, integration 7.1%; 54 General topology 3.4%; 40 Sequences, series 2.6%; 42 Harmonic analysis 1.3%; 33 Special functions 0.7%.

| pair | lasting moves | share | lift vs Mathlib | detours | share |
|---|---|---|---|---|---|
| 26 Real functions / 30 Complex functions | 178 | 19.3% | 7.7 | 355 | 28.0% |
| 11 Number theory / 26 Real functions | 146 | 15.9% | 6.2 | 219 | 17.2% |
| 26 Real functions / 28 Measure, integration | 106 | 11.5% | 1.6 | 187 | 14.7% |
| 11 Number theory / 30 Complex functions | 55 | 6.0% | 9.5 | 45 | 3.5% |
| 26 Real functions / 54 General topology | 54 | 5.9% | 1.2 | 57 | 4.5% |
| 30 Complex functions / 54 General topology | 52 | 5.6% | 5.3 | 85 | 6.7% |
| 26 Real functions / 40 Sequences, series | 32 | 3.5% | 1.7 | 69 | 5.4% |
| 28 Measure, integration / 30 Complex functions | 30 | 3.3% | 4.8 | 30 | 2.4% |

Top detour pairs: 26 Real functions / 30 Complex functions 355 (28.0%); 11 Number theory / 26 Real functions 219 (17.2%); 26 Real functions / 28 Measure, integration 187 (14.7%); 30 Complex functions / 54 General topology 85 (6.7%); 26 Real functions / 40 Sequences, series 69 (5.4%).

Expected bridges:

* 11 Number theory / 30 Complex functions (number theory and complex analysis (the analytic route to the prime number theorem)): 55 lasting moves (6.0%, rank 4 of 63 pairs, lift 9.5), 45 detours (3.5%, rank 7 of 49).

Examples of the top three lasting-move pairs (one each, by a fixed rule: a move whose step cites a lemma, in a proof of 8 or more tactics if there is one, the shortest such proof). The tactic is the one applied at the last step in the old area; the next labelled goal is in the new area:

* 26 Real functions / 30 Complex functions: `Complex.Hadamard.norm_div_le_half_of_norm_le_of_two_mul_lt` (PrimeNumberTheoremAnd/Mathlib/Analysis/Complex/DivisorConvergence.lean, 9 tactics), step 12, 30 -> 26: tactic `simp [div_eq_mul_inv]`; cited: `div_eq_mul_inv`.
* 11 Number theory / 26 Real functions: `BrunTitchmarsh.card_range_filter_prime_isBigO` (PrimeNumberTheoremAnd/BrunTitchmarsh.lean, 8 tactics), step 2, 11 -> 26: tactic `simp only [RCLike.norm_natCast, one_div, Real.norm_eq_abs]`; cited: `RCLike.norm_natCast`, `one_div`, `Real.norm_eq_abs`.
* 26 Real functions / 28 Measure, integration: `Complex.CartanBound.intervalIntegrable_phi_dyadic_small` (PrimeNumberTheoremAnd/Mathlib/Analysis/Complex/CartanBound.lean, 8 tactics), step 9, 26 -> 28: tactic `exact phi_le_log_two_on_dyadic_of_le_quarter hA ht`; cited: `Complex.CartanBound.phi_le_log_two_on_dyadic_of_le_quarter`.

The expected 11-30 bridge is present but not dominant: rank 4 among lasting moves, rank 7 among detours.

Reading: the analytic number theory of PNT+ shows up mostly through real and complex analysis. The top pairs are real functions with complex functions (contour integrals and bounds on the zeta function), number theory with real functions (prime-counting estimates written as real inequalities) and real functions with measure and integration. The textbook bridge, number theory with complex analysis, is present and crossed many times more often than in Mathlib, but it is not the most frequent pair, because the judges put many analytic estimates in real functions (26) rather than complex functions (30).

### Carleson (2,500 switches: 1,059 lasting moves, 1,441 detours)

Area mix of its 14,440 consensus-labelled steps: 28 Measure, integration 41.9%; 26 Real functions 26.2%; 42 Harmonic analysis 11.1%; 54 General topology 6.9%; 06 Order, lattices 3.1%; 11 Number theory 2.8%; 03 Logic 2.2%; 46 Functional analysis 2.2%.

| pair | lasting moves | share | lift vs Mathlib | detours | share |
|---|---|---|---|---|---|
| 26 Real functions / 28 Measure, integration | 233 | 22.0% | 3.0 | 452 | 31.4% |
| 28 Measure, integration / 42 Harmonic analysis | 171 | 16.1% | 73.7 | 274 | 19.0% |
| 26 Real functions / 42 Harmonic analysis | 99 | 9.3% | 56.9 | 117 | 8.1% |
| 26 Real functions / 54 General topology | 87 | 8.2% | 1.6 | 139 | 9.6% |
| 28 Measure, integration / 54 General topology | 61 | 5.8% | 1.1 | 76 | 5.3% |
| 11 Number theory / 26 Real functions | 43 | 4.1% | 1.6 | 30 | 2.1% |
| 28 Measure, integration / 46 Functional analysis | 32 | 3.0% | 2.1 | 30 | 2.1% |
| 06 Order, lattices / 28 Measure, integration | 29 | 2.7% | 3.7 | 51 | 3.5% |

Top detour pairs: 26 Real functions / 28 Measure, integration 452 (31.4%); 28 Measure, integration / 42 Harmonic analysis 274 (19.0%); 26 Real functions / 54 General topology 139 (9.6%); 26 Real functions / 42 Harmonic analysis 117 (8.1%); 28 Measure, integration / 54 General topology 76 (5.3%).

Expected bridges:

* 28 Measure, integration / 42 Harmonic analysis (measure and integration and harmonic analysis): 171 lasting moves (16.1%, rank 2 of 51 pairs, lift 73.7), 274 detours (19.0%, rank 2 of 46).
* 26 Real functions / 42 Harmonic analysis (real functions and harmonic analysis): 99 lasting moves (9.3%, rank 3 of 51 pairs, lift 56.9), 117 detours (8.1%, rank 4 of 46).

Examples of the top three lasting-move pairs (one each, by a fixed rule: a move whose step cites a lemma, in a proof of 8 or more tactics if there is one, the shortest such proof). The tactic is the one applied at the last step in the old area; the next labelled goal is in the new area:

* 26 Real functions / 28 Measure, integration: `MeasureTheory.IsDoubling.measure_ball_lt_top` (Carleson/ToMathlib/MeasureTheory/Measure/IsDoubling.lean, 8 tactics), step 8, 26 -> 28: tactic `rw [div_mul_cancel₀ _ hε.ne']`; cited: `div_mul_cancel₀`.
* 28 Measure, integration / 42 Harmonic analysis: `Bornology.IsBounded.exists_bound_of_norm_Ks` (Carleson/Psi.lean, 8 tactics), step 7, 42 -> 28: tactic `convert norm_Ks_le_of_dist_le hr₀ (h hx) s`; cited: `_private.Carleson.Psi.0.norm_Ks_le_of_dist_le`.
* 26 Real functions / 42 Harmonic analysis: `wiggle_order_11_10` (Carleson/TileStructure.lean, 8 tactics), step 5, 42 -> 26: tactic `apply smul_mono_left`; cited: `smul_mono_left`.

The expected 28-42 bridge is among the top three lasting-move pairs (rank 2).
The expected 26-42 bridge is among the top three lasting-move pairs (rank 3).

Reading: Carleson's theorem behaves as expected. Harmonic analysis paired with measure and integration and with real functions are two of the top three lasting-move pairs, crossed tens of times more often than in Mathlib, where harmonic analysis is nearly absent.

### Sphere packing (617 switches: 294 lasting moves, 323 detours)

Area mix of its 3,588 consensus-labelled steps: 30 Complex functions 25.4%; 11 Number theory 23.2%; 26 Real functions 16.3%; 52 Convex geometry 8.3%; 28 Measure, integration 7.9%; 15 Linear algebra 5.3%; 40 Sequences, series 4.9%; 42 Harmonic analysis 2.0%; 33 Special functions 0.5%.

| pair | lasting moves | share | lift vs Mathlib | detours | share |
|---|---|---|---|---|---|
| 26 Real functions / 30 Complex functions | 48 | 16.3% | 6.5 | 70 | 21.7% |
| 11 Number theory / 30 Complex functions | 43 | 14.6% | 23.2 | 41 | 12.7% |
| 26 Real functions / 28 Measure, integration | 30 | 10.2% | 1.4 | 24 | 7.4% |
| 30 Complex functions / 40 Sequences, series | 17 | 5.8% | 8.4 | 21 | 6.5% |
| 26 Real functions / 40 Sequences, series | 15 | 5.1% | 2.6 | 14 | 4.3% |
| 11 Number theory / 26 Real functions | 14 | 4.8% | 1.9 | 9 | 2.8% |
| 28 Measure, integration / 52 Convex geometry | 12 | 4.1% | 49.7 | 14 | 4.3% |
| 11 Number theory / 20 Group theory | 7 | 2.4% | 1.2 | 15 | 4.6% |

Top detour pairs: 26 Real functions / 30 Complex functions 70 (21.7%); 11 Number theory / 30 Complex functions 41 (12.7%); 26 Real functions / 28 Measure, integration 24 (7.4%); 30 Complex functions / 40 Sequences, series 21 (6.5%); 11 Number theory / 20 Group theory 15 (4.6%).

Expected bridges:

* 42 Harmonic analysis / 52 Convex geometry (harmonic analysis and convex and discrete geometry (Fourier side of the linear programming bound)): 0 lasting moves (0.0%, rank none of 55 pairs, lift n/a (not in Mathlib)), 0 detours (0.0%, rank none of 39).
* 33 Special functions / 52 Convex geometry (special functions and convex and discrete geometry): 0 lasting moves (0.0%, rank none of 55 pairs, lift n/a (not in Mathlib)), 0 detours (0.0%, rank none of 39).
* 11 Number theory / 52 Convex geometry (number theory (modular forms) and convex and discrete geometry): 2 lasting moves (0.7%, rank 25 of 55 pairs, lift 24.8), 6 detours (1.9%, rank 13 of 39).

Examples of the top three lasting-move pairs (one each, by a fixed rule: a move whose step cites a lemma, in a proof of 8 or more tactics if there is one, the shortest such proof). The tactic is the one applied at the last step in the old area; the next labelled goal is in the new area:

* 26 Real functions / 30 Complex functions: `MagicFunction.a.IntegralEstimates.I₁.I₁'_bounding_aux_1` (SpherePacking/MagicFunction/a/IntegralEstimates/I1.lean, 8 tactics), step 2, 30 -> 26: tactic `simp only [g, neg_mul, Int.reduceNeg, zpow_neg, norm_neg, norm_mul, norm_I, one_mul, norm_inv, norm_zpow, norm_real, norm_eq_abs, norm_exp, neg_re, mul_re, ofRe...`; cited: `neg_mul`, `zpow_neg`, `norm_neg`, `norm_mul`.
* 11 Number theory / 30 Complex functions: `neg_one_zpow_im_eq_zero` (SpherePacking/ModularForms/JacobiTheta/Basic.lean, 8 tactics), step 1, 11 -> 30: tactic `rcases Int.even_or_odd n with hn | hn`; cited: `Int.even_or_odd`.
* 26 Real functions / 28 Measure, integration: `MagicFunction.a.IntegralEstimates.I₅.Bound_integrableOn` (SpherePacking/MagicFunction/a/IntegralEstimates/I5.lean, 8 tactics), step 10, 26 -> 28: tactic `simp [abs_div, abs_neg, abs_mul, abs_of_nonneg Real.pi_pos.le, abs_of_nonneg (zero_le_one.trans hs)]`; cited: `abs_div`, `abs_neg`, `abs_mul`, `abs_of_nonneg`.

The expected 42-52 bridge does not occur at all among consensus-labelled switches.
The expected 33-52 bridge does not occur at all among consensus-labelled switches.
The expected 11-52 bridge is rare: 2 lasting moves and 6 detours.

Reading: the expected Fourier-to-geometry bridges are absent at the two-digit level, because harmonic analysis (42) and special functions (33) are almost never the consensus area of a step. The Fourier and modular-form work is labelled complex functions (30), number theory (11, which holds modular forms as 11F) and real functions (26), and the top pairs 26-30 and 11-30 are that work. Convex and discrete geometry (52) is a real share of the steps, and its most frequent partner is measure and integration (28), which fits the lattice-sum and volume side of the linear programming bound rather than its Fourier side. This is an honest miss: a mathematician would name 42-52 first, and the labels do not show it.

### PFR (1,514 switches: 642 lasting moves, 872 detours)

Area mix of its 5,877 consensus-labelled steps: 60 Probability 31.0%; 28 Measure, integration 24.8%; 94 Information theory 22.3%; 26 Real functions 5.8%; 05 Combinatorics 4.8%; 20 Group theory 4.6%; 03 Logic 4.5%; 15 Linear algebra 1.1%.

| pair | lasting moves | share | lift vs Mathlib | detours | share |
|---|---|---|---|---|---|
| 28 Measure, integration / 60 Probability | 154 | 24.0% | 7.5 | 198 | 22.7% |
| 28 Measure, integration / 94 Information theory | 95 | 14.8% | not in Mathlib's lasting moves | 146 | 16.7% |
| 60 Probability / 94 Information theory | 86 | 13.4% | not in Mathlib's lasting moves | 164 | 18.8% |
| 03 Logic / 28 Measure, integration | 30 | 4.7% | 2.2 | 21 | 2.4% |
| 03 Logic / 60 Probability | 29 | 4.5% | 10.3 | 51 | 5.8% |
| 20 Group theory / 94 Information theory | 28 | 4.4% | not in Mathlib's lasting moves | 53 | 6.1% |
| 26 Real functions / 94 Information theory | 21 | 3.3% | not in Mathlib's lasting moves | 18 | 2.1% |
| 20 Group theory / 60 Probability | 19 | 3.0% | not in Mathlib's lasting moves | 22 | 2.5% |

Top detour pairs: 28 Measure, integration / 60 Probability 198 (22.7%); 60 Probability / 94 Information theory 164 (18.8%); 28 Measure, integration / 94 Information theory 146 (16.7%); 20 Group theory / 94 Information theory 53 (6.1%); 03 Logic / 60 Probability 51 (5.8%).

Expected bridges:

* 05 Combinatorics / 60 Probability (combinatorics and probability (entropy of random variables)): 13 lasting moves (2.0%, rank 12 of 38 pairs, lift 74.0), 33 detours (3.8%, rank 6 of 31).
* 05 Combinatorics / 94 Information theory (combinatorics and information theory (entropy)): 13 lasting moves (2.0%, rank 12 of 38 pairs, lift n/a (not in Mathlib)), 16 detours (1.8%, rank 13 of 31).

Examples of the top three lasting-move pairs (one each, by a fixed rule: a move whose step cites a lemma, in a proof of 8 or more tactics if there is one, the shortest such proof). The tactic is the one applied at the last step in the old area; the next labelled goal is in the new area:

* 28 Measure, integration / 60 Probability: `ProbabilityTheory.IsUniform.restrict` (PFR/ForMathlib/Uniform.lean, 8 tactics), step 7, 60 -> 28: tactic `simp only [cond, smul_apply, smul_eq_mul]`; cited: `smul_apply`, `smul_eq_mul`, `ProbabilityTheory.cond`.
* 28 Measure, integration / 94 Information theory: `ProbabilityTheory.condEntropy_eq_kernel_entropy` (PFR/ForMathlib/Entropy/Basic.lean, 8 tactics), step 0, 94 -> 28: tactic `rw [condEntropy_def, Kernel.entropy]`; cited: `ProbabilityTheory.condEntropy_def`, `ProbabilityTheory.Kernel.entropy.eq_1`, `ProbabilityTheory.Kernel.entropy`.
* 60 Probability / 94 Information theory: `condRho_prod_le` (PFR/RhoFunctional.lean, 10 tactics), step 7, 60 -> 94: tactic `have hμ : IsProbabilityMeasure (μ[|T ⁻¹' {g}]) := cond_isProbabilityMeasure_of_real hpg`; cited: `ProbabilityTheory.cond_isProbabilityMeasure_of_real`, `MeasureTheory.IsProbabilityMeasure`, `ProbabilityTheory.cond`, `Set.preimage`.

The expected 05-60 bridge is present but not dominant: rank 12 among lasting moves, rank 6 among detours.
The expected 05-94 bridge is present but not dominant: rank 12 among lasting moves, rank 13 among detours.

Reading: PFR's entropy method is visible, but through probability, measure and information theory rather than combinatorics. The top three pairs are 28-60, 28-94 and 60-94 (the entropy of random variables and its measure-theoretic plumbing). Combinatorics (05) is about one step in twenty, and part of the additive-combinatorics content is labelled group theory (20). The expected 05-60 and 05-94 bridges are crossed far more often than in Mathlib but rank around twelfth among lasting moves.

### Navier-Stokes (951 switches: 556 lasting moves, 395 detours)

Area mix of its 8,637 consensus-labelled steps: 26 Real functions 49.5%; 35 PDEs 30.5%; 28 Measure, integration 5.0%; 54 General topology 3.2%; 76 Fluid mechanics 3.2%; 46 Functional analysis 1.7%; 30 Complex functions 1.1%; 42 Harmonic analysis 1.1%.

| pair | lasting moves | share | lift vs Mathlib | detours | share |
|---|---|---|---|---|---|
| 26 Real functions / 35 PDEs | 202 | 36.3% | not in Mathlib's lasting moves | 167 | 42.3% |
| 26 Real functions / 28 Measure, integration | 69 | 12.4% | 1.7 | 58 | 14.7% |
| 26 Real functions / 54 General topology | 62 | 11.2% | 2.2 | 62 | 15.7% |
| 26 Real functions / 46 Functional analysis | 21 | 3.8% | 1.2 | 17 | 4.3% |
| 28 Measure, integration / 35 PDEs | 20 | 3.6% | not in Mathlib's lasting moves | 12 | 3.0% |
| 35 PDEs / 54 General topology | 20 | 3.6% | not in Mathlib's lasting moves | 4 | 1.0% |
| 26 Real functions / 76 Fluid mechanics | 14 | 2.5% | not in Mathlib's lasting moves | 6 | 1.5% |
| 26 Real functions / 34 ODEs | 10 | 1.8% | 13.1 | 9 | 2.3% |

Top detour pairs: 26 Real functions / 35 PDEs 167 (42.3%); 26 Real functions / 54 General topology 62 (15.7%); 26 Real functions / 28 Measure, integration 58 (14.7%); 26 Real functions / 46 Functional analysis 17 (4.3%); 28 Measure, integration / 35 PDEs 12 (3.0%).

Expected bridges:

* 35 PDEs / 46 Functional analysis (partial differential equations and functional analysis): 7 lasting moves (1.3%, rank 11 of 64 pairs, lift n/a (not in Mathlib)), 1 detours (0.3%, rank 22 of 37).

Examples of the top three lasting-move pairs (one each, by a fixed rule: a move whose step cites a lemma, in a proof of 8 or more tactics if there is one, the shortest such proof). The tactic is the one applied at the last step in the old area; the next labelled goal is in the new area:

* 26 Real functions / 35 PDEs: `NavierStokes.ActualMeanStageData.coefficient_vanishes` (NavierStokes/ActualMeanStageData.lean, 8 tactics), step 7, 35 -> 26: tactic `rw [radialSection_slow, radialSection_radius hr] at hb`; cited: `NavierStokes.ActualMeanStageData.radialSection_slow`, `NavierStokes.ActualMeanStageData.radialSection_radius`.
* 26 Real functions / 28 Measure, integration: `NavierStokes.CorrectionStep.streamPotential_const_mul` (NavierStokes/CorrectionStep.lean, 8 tactics), step 6, 28 -> 26: tactic `rw [TransportPrimitive.compactIntegral_smul]`; cited: `NavierStokes.TransportPrimitive.compactIntegral_smul`.
* 26 Real functions / 54 General topology: `NavierStokes.ActivationContinuation.expJet_uniform` (NavierStokes/ActivationContinuation.lean, 8 tactics), step 1, 54 -> 26: tactic `have hc : Continuous (fun q : Metric.closedBall (0 : ℝ × ℝ) B × (ℝ × ℝ) => expJet (q.1.val + q.2)) := expJet_continuous.comp ((continuous_subtype_val.comp conti...`; cited: `NavierStokes.ActivationContinuation.expJet_continuous`, `continuous_subtype_val`, `continuous_fst`, `continuous_snd`.

The expected 35-46 bridge is rare: 7 lasting moves and 1 detours.

Reading: the AI-written Navier-Stokes project moves mostly between real functions (26) and partial differential equations (35): its proofs are dominated by real-variable estimates on explicit fields. Functional analysis (46) is under one step in fifty, so the expected 35-46 bridge is rare; the project argues with explicit functions more than with function spaces.

### Euler (464 switches: 258 lasting moves, 206 detours)

Area mix of its 3,365 consensus-labelled steps: 26 Real functions 42.6%; 46 Functional analysis 17.0%; 35 PDEs 17.0%; 28 Measure, integration 7.4%; 34 ODEs 4.5%; 15 Linear algebra 2.6%; 47 Operator theory 2.4%; 11 Number theory 1.6%.

| pair | lasting moves | share | lift vs Mathlib | detours | share |
|---|---|---|---|---|---|
| 26 Real functions / 35 PDEs | 44 | 17.1% | not in Mathlib's lasting moves | 35 | 17.0% |
| 28 Measure, integration / 46 Functional analysis | 38 | 14.7% | 10.1 | 15 | 7.3% |
| 26 Real functions / 46 Functional analysis | 29 | 11.2% | 3.6 | 16 | 7.8% |
| 26 Real functions / 28 Measure, integration | 27 | 10.5% | 1.4 | 19 | 9.2% |
| 26 Real functions / 34 ODEs | 18 | 7.0% | 51.0 | 51 | 24.8% |
| 35 PDEs / 46 Functional analysis | 16 | 6.2% | not in Mathlib's lasting moves | 12 | 5.8% |
| 11 Number theory / 26 Real functions | 11 | 4.3% | 1.7 | 9 | 4.4% |
| 28 Measure, integration / 35 PDEs | 7 | 2.7% | not in Mathlib's lasting moves | 3 | 1.5% |

Top detour pairs: 26 Real functions / 34 ODEs 51 (24.8%); 26 Real functions / 35 PDEs 35 (17.0%); 26 Real functions / 28 Measure, integration 19 (9.2%); 26 Real functions / 46 Functional analysis 16 (7.8%); 28 Measure, integration / 46 Functional analysis 15 (7.3%).

Expected bridges:

* 35 PDEs / 46 Functional analysis (partial differential equations and functional analysis): 16 lasting moves (6.2%, rank 6 of 43 pairs, lift n/a (not in Mathlib)), 12 detours (5.8%, rank 6 of 26).

Examples of the top three lasting-move pairs (one each, by a fixed rule: a move whose step cites a lemma, in a proof of 8 or more tactics if there is one, the shortest such proof). The tactic is the one applied at the last step in the old area; the next labelled goal is in the new area:

* 26 Real functions / 35 PDEs: `EulerPacketInitial.high_scaled_support` (Euler/PacketInitialSupport.lean, 8 tactics), step 3, 35 -> 26: tactic `apply high_zero_outside G t κ t x _ (k*inner ℝ m x)`; cited: `EulerPacketInitial.high_zero_outside`, `Inner.inner`, `Real`.
* 28 Measure, integration / 46 Functional analysis: `EulerLpOperatorField.supported_quadratic_upper` (Euler/LpOperatorFieldPath.lean, 8 tactics), step 3, 28 -> 46: tactic `filter_upwards [full_ae μ A (u : Lp E 2 μ), (mem_supportedSpace_ae μ S hS (u : Lp E 2 μ)).1 u.property] with x hx hu`; cited: `Filter.mp_mem`, `EulerLpSupportedSubspace.mem_supportedSpace_ae`, `EulerLpOperatorField.full_ae`, `Set.mem_ofPred_eq`.
* 26 Real functions / 46 Functional analysis: `EulerSpatialCutoffs.tensorCutoff_gevrey` (Euler/EulerProof.lean, 8 tactics), step 3, 46 -> 26: tactic `simpa [Real.norm_eq_abs, abs_of_nonneg ha] using mul_le_mul_of_nonneg_left (PiLp.norm_apply_le y i) ha`; cited: `Real.norm_eq_abs`, `abs_of_nonneg`, `mul_le_mul_of_nonneg_left`, `PiLp.norm_apply_le`.

The expected 35-46 bridge is present but not dominant: rank 6 among lasting moves, rank 6 among detours.

Reading: the AI-written Euler project does use function spaces (functional analysis is about a sixth of its steps), and 35-46 ranks sixth among lasting moves. Its top pairs are real functions with PDEs and measure and integration with functional analysis (Lp spaces).

## What this does not show

The comparison has one judge pair, the Claude consensus. Consensus keeps only steps where the two judges agree, and that share differs between projects (table 1), so projects whose goals are harder to place keep fewer, easier steps.
Two AI-written projects come from one repository and one generation process; they are not a sample of AI-written mathematics.
Nested parents are found by a text heuristic on the tactic. The projects were extracted exactly (every elaborated tactic), Mathlib by LeanDojo, so even after the same rule the step granularity can differ.
Expected bridges are coarse: an MSC code at two digits cannot tell, for instance, the modular forms of sphere packing (11F) from other number theory, so a missing bridge can be a labelling limit rather than a missing move.

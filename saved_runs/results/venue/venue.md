# Venue call: **ICLR 2027 workshop (analysis paper)**

1 of 3 criteria pass, 0 pending, 2 needed. Thresholds: `configs/venue.yaml` (approved).

## case judges: PASS

Rule: at least 2 of 3 cases with judge-label ratio <= 0.9 and switch rate below its shuffle at one-sided p < 0.05; judged once per qualifying judge, passing when more than half pass (tie fails), rule of Dec 4 2026.
Judges passing: 2 of 2.
- Claude (Haiku + Sonnet): pass
  - sphere_packing: pass, ratio 0.739 (0.177 vs 0.240), p = 0.001, 495 proofs
  - pnt: pass, ratio 0.687 (0.173 vs 0.252), p = 0.001, 1311 proofs
  - carleson: pass, ratio 0.668 (0.166 vs 0.249), p = 0.001, 1562 proofs
- nvidia/nemotron-3.5-super-vl-120b-a12b: pass
  - sphere_packing: pass, ratio 0.803 (0.181 vs 0.225), p = 0.001, 246 proofs
  - pnt: pass, ratio 0.759 (0.192 vs 0.253), p = 0.001, 610 proofs
  - carleson: pass, ratio 0.743 (0.179 vs 0.240), p = 0.001, 820 proofs

## ai human: FAIL

Rule: length-adjusted AI − human ratio difference with a 95% two-level interval excluding 0, or a 90% interval inside ±margin (equivalence); judged once per qualifying judge, passing when more than half pass (tie fails), rule of Dec 4 2026.
Judges passing: 0 of 2.
- Claude (Haiku + Sonnet), on judge labels: fail; AI − human ratio difference 0.031 [-0.001, 0.065] (90%: [0.004, 0.060]), margin ±0.05; difference found: False, equivalent: False; project permutation p = 0.067.
- nvidia/nemotron-3.5-super-vl-120b-a12b, on judge labels: fail; AI − human ratio difference 0.028 [-0.005, 0.064] (90%: [0.001, 0.058]), margin ±0.05; difference found: False, equivalent: False; project permutation p = 0.200; AI navier_stokes, euler vs human carleson, pnt, sphere_packing.

## classifier search: FAIL

Rule: classifier_l0.3 solves more minif2f problems than lm at the same budget: Holm-adjusted McNemar p < 0.05 and a positive paired difference.
- 244 problems: 41.0% vs 40.6% solved, difference +0.4 points [+0.0, +1.2], McNemar p = 1.000, Holm p = 1.000.

## Judges counted (most-judges rule)

- Claude (Haiku + Sonnet): counts (Haiku and Sonnet (consensus), always counted)
- minimaxai/minimax-m3.1-flash: not counted (gold gap 0.097 (max 0.05), kappa vs consensus nan (min 0.6))
- mistralai/mistral-large-4-1t-a52b: not counted (gold gap -0.019 (max 0.05), kappa vs consensus nan (min 0.6); one measure missing)
- nvidia/nemotron-3.5-super-vl-120b-a12b: counts (gold gap 0.045 (max 0.05), kappa vs consensus 0.671 (min 0.6))
- stepfun-ai/step-5-preview: counts (gold gap 0.000 (max 0.05), kappa vs consensus 0.847 (min 0.6))
- z-ai/glm-5.3-flash: counts (gold gap -0.006 (max 0.05), kappa vs consensus 0.814 (min 0.6))

Rule note: The Claude consensus counts as one judge; a NIM judge counts when it clears the third_judge bar with both measures. A judge with no labels for a criterion sits it out. Chosen after Nemotron's case and AI-vs-human results were on disk (AI side: Navier–Stokes 0.83, Euler 0.85; human: Carleson 0.74, PNT+ 0.76, sphere packing 0.80; length-adjusted AI − human +0.028 [−0.005, +0.064]) and after the classifier search failed.

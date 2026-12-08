<!-- DRAFT for the author's wording. Numbers from results/goal-constants/REPORT.md. -->

# DRAFT: A labeller that uses no language model

**DRAFT, for the author's wording.**

Every area label in the main text comes from language-model judges. To see how much of the result depends on
them, we built a second labeller that reads only the goal. For each step we take the goal state before the
tactic (the hypotheses and the target Lean displays), find the Mathlib *definitions* it mentions (structures,
classes and defined functions such as `Finset.sum`, `MeasureTheory.Measure` or `Filter.Tendsto`; theorems and
local variables are ignored), and give each definition the Mathematics Subject Classification (MSC) top-level
code of the Mathlib folder that defines it, using the same folder-to-code table as the premise labels. The step
takes the code held by most of its distinct definitions. Definitions from logic, sets, orders and coercions, which
appear in nearly every goal, carry no code. The table and the ten rows we had to decide by hand (for example,
whether interval integrals belong to real functions or to measure theory) are listed in the code release.

This labeller covers 93% of the 128,559 pilot steps. It agrees with the judge consensus on 64.5% of steps
[63.5, 65.6] (Cohen's kappa 0.62), against 72.7% between the two judges themselves, and with the expert labels on
73% of the steps the expert was sure about [66, 80], against 82% [76, 87] for the judges. Its within-proof matched
ratio is 0.97 [0.94, 1.00], against 0.90 [0.87, 0.92] for the judges; on the same bootstrap resamples the judge
ratio is 0.93 [0.89, 0.97] of the constant ratio. Across 25 variants of the labeller (dropping one Mathlib folder at
a time, reading only the target, other tie-breaks) its matched ratio stays between 0.93 and 0.98.

We read this as follows. The constant labels are a function of one goal at a time, and consecutive goals share
most of their definitions, so their persistence is what goal content alone produces; the matched ratio near 1 is
what the matching should return for such a labeller. The judges sit about 7% below it on the same resamples, so
part of the persistence the judges report is not explained by which definitions the goals mention. The two
labellers disagree on a third of steps, mostly where real analysis is written through topology, measure theory or
normed spaces, so the constant labels are a rough check, not a replacement.

On the case studies the constant labels give shuffle ratios of 0.65 (Carleson), 0.65 (prime number theorem),
0.73 (sphere packing), 0.73 (Navier-Stokes), 0.76 (Euler equations) and 0.67 (Riemann hypothesis), close to the
Step judge on the same proofs. The length-adjusted difference between AI-written and human-written projects is
-0.004 [-0.038, +0.030], against +0.016 [-0.033, +0.066] for the Step judge. On these projects the constant labels
agree with the judges on only 19% to 45% of steps, because the projects' own definitions (a Navier-Stokes solution,
a Carleson operator) are not in Mathlib and carry no area: the labeller sees the analysis and topology a project
is written in, not the subject (partial differential equations, fluid mechanics) the judges name.

# Judge-free step labels from the constants in each goal

`src/markov_lean/goal_constants.py` gives every proof step an area of mathematics without any language-model
judge. It reads the goal state before the step, finds the Mathlib definitions the goal mentions, and labels the
step with the area of the Mathlib folder where most of those definitions live. The result is a second labeller,
built on a different kind of evidence, to set beside the judge labels.

## Terms

* **Goal state**: the pretty-printed Lean goal before a tactic runs (`state_before`): hypotheses above the
  turnstile `⊢`, the target below it.
* **Constant**: a named Lean declaration. Here only *definitions* count (`def`, `abbrev`, `structure`, `class`,
  `inductive`, `opaque`, `irreducible_def`, plus structure fields and inductive constructors). Theorems, lemmas
  and instances are left out, because a goal mentions what things *are*, not which lemmas prove them.
* **MSC**: the Mathematics Subject Classification 2020; an *area* is its two-digit top-level code (for example
  26 real functions, 28 measure and integration, 54 general topology).
* **Folder table**: `configs/premise_msc.yaml`, the reviewed map from Mathlib folders and files to MSC codes that
  the premise labels already use. Its *glue* folders (logic, sets, orders, coercions and similar plumbing) and
  its null folders give no area.
* **Within-proof matched ratio** (`rho`): the paper's headline statistic (`confound.matched_ratio`), the switch
  rate of adjacent step pairs over the switch rate of far pairs in the same proof that are as similar as the
  adjacent pairs on all three similarity measures. Below 1 means areas persist beyond what goal similarity
  explains.
* **Shuffle ratio**: switch rate over its exact expectation when a proof's labels are shuffled within the proof
  (`context_free.switch_summary`), the statistic of the case-study tables.
* **Agreement** is exact agreement on the two-digit code; **kappa** is Cohen's kappa. Intervals are 95%
  bootstrap intervals over proofs.

## Method

1. **Index.** `python -m markov_lean.goal_constants index` parses Mathlib source with a light parser (namespace
   and section stack, comments skipped, `@[to_additive]` names added) and writes
   `data/goal_constants/decls.parquet` (name, kind, file). Two checkouts are indexed: v4.16.0 (commit
   a6276f4c6097, the version the LeanDojo pilot was traced with) first, then master (6ac5f8c0c080) for names
   v4.16.0 lacks, which the newer case projects use.
2. **Read a goal.** Hypothesis names and bound variables are treated as local and skipped. Each remaining
   identifier is resolved in tiers: the theorem's own namespaces (`open`), exact name, then unique suffix
   (`Tendsto` → `Filter.Tendsto`); a suffix shared by several definitions resolves only when at least 60% of them
   share an area. Notation is mapped to its constant (`∑` → `Finset.sum`, `∫` → `MeasureTheory.integral`,
   `‖·‖` → `Norm.norm`, `𝓝` → `nhds`, `ℝ` → `Real`, `⟶` → `Quiver.Hom`, and so on), and dot fields
   (`s.Finite`) are resolved as structure fields.
3. **Area of a constant.** The majority area over the files that define it, from the folder table plus the
   overrides below.
4. **Area of a step.** Majority over the *distinct* resolved constants in the goal (each counted once). A tie
   goes to the area of the tied constant that appears in the fewest steps (variant `first` gives it to the
   first-printed constant instead). A step with
   no area-bearing constant gets no label.

## Ambiguous rows (the reviewed choices)

The folder table is used as it is, except for these rows, where a folder mixes areas or a namespace is a better
guide than its file:

| row | choice | why |
|---|---|---|
| `Data/Complex/Exponential`, `ExponentialBounds` | 26 | `Real.exp`, `Real.cos` live here; complex versions are overridden by namespace |
| `Analysis/SpecialFunctions/Complex` | 30 | complex logarithm and arguments |
| `Topology/Instances/Real`, `Topology/Instances/ENNReal` | 26, 28 | the real line; extended nonnegative reals are measure plumbing |
| `MeasureTheory/Integral/IntervalIntegral` | 26 | `∫ x in a..b` is real calculus |
| `Analysis/Calculus` | 26 | derivatives of real functions |
| `Analysis/Calculus/FDeriv` | 46 | Fréchet derivatives on normed spaces |
| `Combinatorics/Quiver` | 18 | quivers are category-theory plumbing (`⟶`) |
| namespaces `Complex.`, `Real.`, `NNReal.`, `ENNReal.` | 30, 26, 26, 28 | override the file of the definition |
| namespaces `Polynomial.`, `Matrix.`, `ZMod.`, `ArithmeticFunction` | 12, 15, 11, 11 | |
| namespaces `CategoryTheory.`, `ProbabilityTheory.` | 18, 60 | |

Other judgement calls, kept from the folder table: big operators (`∑`, `∏`) are 05 combinatorics; `Analysis/`
defaults to 26; `Topology/Algebra` is 22 (topological groups); typeclass hypotheses `inst✝ : …` are read like any
hypothesis (variant `no_inst` drops them). `results/goal-constants/mapping_rows.csv` lists every folder with its
code, how often its constants appear in the pilot goals and its commonest constants, so each row can be checked.

## Variants (sensitivity)

`no_inst` drops `inst✝` hypotheses; `target` reads only the target; `glue` gives glue folders their table code;
`first` breaks ties by the first-printed constant; `idf` weights each constant by the log of (steps / steps that mention it), so common constants count less;
`strict` drops suffix resolution; `no_overrides` drops the overrides above; `drop:<folder>` leaves one top-level
folder out (17 folders).

## What the labels can and cannot show

The label is a function of one goal at a time. Consecutive goals share most of their constants, so the labels
persist across steps for that reason alone, and their matched ratio near 1 shows what goal content by itself
produces under the matching. They see only Mathlib definitions: definitions local to a project (a Navier-Stokes
solution, a Carleson operator) carry no area, so a project whose subject Mathlib does not have (PDE 35, fluid
mechanics 76) is labelled by the analysis and topology it is written in. They record what a goal *mentions*,
which is not always what it is *about*.

## Rerun

```
python -m markov_lean.goal_constants index --mathlib <mathlib@v4.16.0>=v4.16.0 --mathlib <mathlib@master>=master
python -m markov_lean.goal_constants analyse --case-steps <cases/nim> --case-judges <results/ai_vs_human_nim> \
    --out results/goal-constants
python -m markov_lean.goal_constants contrast --out results/goal-constants   # AI minus human only
python -m markov_lean.goal_constants report --out results/goal-constants     # REPORT.md from summary.json
```

The full run takes about 15 minutes on one CPU (pilot 128,559 steps; cases 54,297 human, 187,915 AI and 118,692
mixed denested steps) and calls no API. Results: `results/goal-constants/REPORT.md` and `summary.json`.

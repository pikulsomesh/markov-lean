# Placeholder words in the traced tactics of the research projects

Command: `PYTHONPATH=src python -m markov_lean.sorry_scan --out results/reframe/sorry_scan`. Input: `results/cases/<project>/csv/steps_compact.csv`. A whole-word match anywhere in a step's tactic text. The projects' Lean sources are not in the repository, so term-mode proofs, untraced declarations and axioms are not checked.

| project | steps | proofs | files | `sorry` steps | `admit` steps | `native_decide` steps | `axiom` steps |
|---|---|---|---|---|---|---|---|
| rh | 153844 | 16175 | 798 | 0 | 0 | 0 | 0 |
| navier_stokes | 155018 | 21653 | 810 | 0 | 0 | 0 | 0 |
| euler | 67714 | 9093 | 1796 | 0 | 0 | 0 | 0 |

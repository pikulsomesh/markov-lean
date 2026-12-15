# Where LeanDojo lists the tactics of a nested `have ... := by` block

Steps: data/repro/pilot_steps.parquet (8423 proofs). A body step is the first step whose tactic equals the block's first tactic and whose state does not yet hold the new hypothesis.

| have steps | body right after | body later | body before | no body step found |
|---|---|---|---|---|
| inline | 2 | 682 | 0 | 186 |
| multiline | 5 | 2044 | 0 | 383 |
| all | 7 | 2726 | 0 | 569 |

Of the 2733 `have` steps with a body step, 99.7% have it later in the trace with other steps in between (median 6 steps later).

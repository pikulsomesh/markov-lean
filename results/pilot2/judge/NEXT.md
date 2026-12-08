# Judge the pilot sample

1000 proofs, 15038 steps.

Estimate:

```
Estimated cost (Message Batches, 50% off standard rates):
  claude-haiku-5-5: 1000 requests, ~4,310,429 input + ~905,800 output tokens = $0.44
  claude-sonnet-5-5: 1000 requests, ~4,310,429 input + ~905,800 output tokens = $8.84
  total: $9.28 (heuristic token counts; real usage can differ)
```

Set ANTHROPIC_API_KEY in your shell first (never in a file in this repo), then:

```
python -m markov_lean.judge --config /Users/someshmohapatra/markov-lean/configs/judge.yaml estimate --steps results/pilot2/judge/sample_steps.parquet
python -m markov_lean.judge --config /Users/someshmohapatra/markov-lean/configs/judge.yaml submit --steps results/pilot2/judge/sample_steps.parquet --out results/pilot2/judge/run
python -m markov_lean.judge --config /Users/someshmohapatra/markov-lean/configs/judge.yaml collect --out results/pilot2/judge/run
cp results/pilot2/judge/run/labels.parquet results/pilot2/judge/labels.parquet
```

Then rerun `markov-lean pilot` to score and make the gate call.

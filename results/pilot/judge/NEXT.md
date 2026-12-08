# Judge the pilot sample

1000 proofs, 6413 steps.

Estimate:

```
Estimated cost (Message Batches, 50% off standard rates):
  claude-haiku-5-5: 1000 requests, ~2,566,472 input + ~649,660 output tokens = $0.29
  claude-sonnet-5-5: 1000 requests, ~2,566,472 input + ~649,660 output tokens = $5.81
  total: $6.11 (heuristic token counts; real usage can differ)
```

Set ANTHROPIC_API_KEY in your shell first (never in a file in this repo), then:

```
python -m markov_lean.judge --config /Users/someshmohapatra/markov-lean/configs/judge.yaml estimate --steps results/pilot/judge/sample_steps.parquet
python -m markov_lean.judge --config /Users/someshmohapatra/markov-lean/configs/judge.yaml submit --steps results/pilot/judge/sample_steps.parquet --out results/pilot/judge/run
python -m markov_lean.judge --config /Users/someshmohapatra/markov-lean/configs/judge.yaml collect --out results/pilot/judge/run
cp results/pilot/judge/run/labels.parquet results/pilot/judge/labels.parquet
```

Then rerun `markov-lean pilot` to score and make the gate call.

# Judge the pilot sample

8423 proofs, 128559 steps.

Estimate:

```
Estimated cost (Message Batches, 50% off standard rates):
  claude-haiku-5-5: 8423 requests, ~35,750,670 input + ~7,638,680 output tokens = $3.70
  claude-sonnet-5-5: 8423 requests, ~35,750,670 input + ~7,638,680 output tokens = $73.94
  total: $77.64 (heuristic token counts; real usage can differ)
```

Set ANTHROPIC_API_KEY in your shell first (never in a file in this repo), then:

```
python -m markov_lean.judge --config /Users/someshmohapatra/markov-lean/configs/judge.yaml estimate --steps results/pilot3/judge/sample_steps.parquet
python -m markov_lean.judge --config /Users/someshmohapatra/markov-lean/configs/judge.yaml submit --steps results/pilot3/judge/sample_steps.parquet --out results/pilot3/judge/run
python -m markov_lean.judge --config /Users/someshmohapatra/markov-lean/configs/judge.yaml collect --out results/pilot3/judge/run
cp results/pilot3/judge/run/labels.parquet results/pilot3/judge/labels.parquet
```

Then rerun `markov-lean pilot` to score and make the gate call.

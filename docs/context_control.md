# Judge-context control (`markov_lean.context_control`)

The API judges see a whole proof in one request, in order, and the prompt tells them that
bookkeeping goals take the area of the surrounding argument. Their step labels switch area 0.115
times per move against 0.162 for a within-proof shuffle (ratio 0.71). Part of that coherence could
be the judge smoothing along the order it reads rather than coherence in the proofs. This control
asks that question for the local Ollama judge, at no cost and with no API call.

## Design

The same proofs are labelled twice by the same judge, prompt and decoding:

| condition | what the judge sees |
|---|---|
| ordered | the proof exactly as the API judges see it |
| shuffled | the same theorem, statement, tactics, goals and final state, with the steps in a random order and random three-digit step ids, so neither the order nor the numbers give a step's position |

Answers in the shuffled condition are mapped back to the true step numbers. Switching is then
measured in the true step order, on the steps labelled in both conditions, and each condition is
compared with its own exact within-proof shuffle expectation (`switches.expected_shuffle_rate`),
so a change in the mix of areas does not pass for a change in order.

- Sample: 300 proofs of the 8,423 the API judges labelled, stratified by their proof label, in
  the interleaved order of `ollama_judge.stratified_sample` (a partial run is still spread over
  areas). The permutation is fixed per proof and seed.
- Judge: `qwen2.5:7b-instruct`, prompt v1 (the API judges' prompt, with its "surrounding argument"
  rule, which is the rule under test), temperature 0. `--prompt v2` runs the prompt tuned for 7B
  models into its own folder.

## Reading it

| result | reading |
|---|---|
| shuffled ratio near the ordered ratio (interval of the difference around 0) | for this judge, coherence is in the steps, not in the order it reads |
| shuffled ratio rises toward 1 | the judge smooths along what it reads, so part of the API judges' 0.71 may be the same effect |

The local judge agrees only weakly with the API judges (Cohen's kappa about 0.3 on the pilot
sample), so a null here is weaker evidence than the same control with Claude (next section,
about $3.19 on the same proofs). The report also gives each condition's
agreement with the API judges' labels and the API judges' own switching on the same proofs.

## Commands

On the Mac it is stage 6 of the queue (`docs/mac_queue.md`), after the 64-expansion search.
To run it by itself:

```
scripts/mac_context_control.sh            # label (resumable) under the memory guard, then compare
scripts/mac_context_control.sh --status
```

Or step by step:

```
python -m markov_lean.context_control label --run results/pilot3 --proofs 300
python -m markov_lean.context_control compare --out results/context_control/qwen2.5_7b-instruct
```

Outputs in `results/context_control/qwen2.5_7b-instruct/`: `labels.parquet` (judges
`ollama/qwen2.5:7b-instruct#ordered` and `#shuffled`, true step numbers), `progress.jsonl`,
`sample.json`, `summary.json`, `comparison.json`, `proofs.csv` and `REPORT.md`.

## Time

600 requests. At the local judge's 20 to 40 seconds per pilot proof on the M2, about 3.5 to 7
hours, plus any pauses for GitHub runner jobs. Memory: about 7 GB while Qwen is loaded; the
guard unloads it at each pause.

## With the Claude API judges (`markov_lean.claude_context_control`)

The same 300 proofs (`context_control.plan`, seed 0), in the same shuffled view (same permutation
and step ids as the Qwen run), sent to the production judges of `configs/judge.yaml` (Claude Haiku
5.5 and Sonnet 5.5) with the production system prompt, user prompt, schema, effort and max_tokens
(`judge.build_requests`), through Message Batches (`judge.submit`, `judge.wait`, `judge.collect`).
Answers are mapped back to the true step numbers, so the shuffled labels pair step for step with the
ordered production labels in `results/pilot3/judge/labels.parquet`. Two options:

| option | ordered condition | requests | estimate |
|---|---|---|---|
| A (default) | the existing production labels | 600 (300 per judge) | $3.19: Haiku $0.15, Sonnet $3.04 |
| B (`--with-ordered`) | a fresh ordered rerun, same week as the shuffled run; production vs rerun gives run-to-run noise | 1,200 | $6.37: plus Haiku $0.15, Sonnet $3.03 |

Estimates are `judge.estimate_cost` at batch price (about 1.57M input and 0.29M output tokens per
judge and condition; the 3 characters per token heuristic errs high). `submit` refuses unless
`--confirm-usd` is at least the estimate, keeps the $85 cap per submit, and never submits a folder
that already holds batch ids, so a stopped `collect` is resumed by running it again.

`compare` gives, for each judge and for their consensus, rho (mean switch rate over the mean exact
within-proof shuffle rate) for ordered and shuffled labels on the steps labelled in both, with
proof-bootstrap CIs and the paired difference, and the content-matched ratio of
`context_free.order_excess`, (1 - adjacent agreement) / (1 - far agreement) with far pairs reweighted
to the adjacent pairs' goal-state distance cells (TF-IDF over every step of the steps table, as in
`docs/context_free.md`). On these 300 proofs the production consensus labels give rho 0.72 [0.67,
0.77] and a matched ratio of 0.75. A judge that smooths along the order it reads shows a higher
shuffled rho and a higher shuffled matched ratio. `--no-content` skips the distances (rho only).

On the Mac, on or after Dec 1, with `ANTHROPIC_API_KEY` set for `submit` and `collect` only:

```
scripts/claude_context_control.sh                                  # estimate: no key, no network
scripts/claude_context_control.sh submit --confirm-usd 3.19        # option A, about $3.19
scripts/claude_context_control.sh submit --with-ordered --confirm-usd 6.38   # option B, about $6.37
scripts/claude_context_control.sh collect                          # waits (batches take up to 24 h); rerun to resume
scripts/claude_context_control.sh compare                          # REPORT.md, comparison.json; no key
scripts/claude_context_control.sh --status                         # local state; no key
```

`submit --dry-run` writes the requests without any API call. Outputs in
`results/context_control/claude/`: `sample.json`, `requests.jsonl`, `manifest.json`, `batches.json`,
`labels.parquet` (judges `<model>#shuffled`, and `#ordered` with option B), `issues.json`,
`comparison.json`, `proofs.csv`, `REPORT.md`. Elsewhere, point it at the data with `--steps` and
`--labels` (for example `data/pilot3/sample_steps.parquet` and `data/pilot3/judge_labels.parquet`).
It is not a stage of the queue, because it spends money.

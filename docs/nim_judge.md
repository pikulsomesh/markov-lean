# MSC judges on NVIDIA's hosted API (`nim-judge`)

The local Ollama judge (`docs/local_judge.md`) takes about 20 to 40 seconds per proof on the Mac Mini,
one proof at a time, so `--all` on the pilot (8,423 proofs) takes days, and 16 GB caps it at a 7B model.
NVIDIA's API catalog ([build.nvidia.com](https://build.nvidia.com)) serves much larger open models for free
for prototyping and research, behind a rate limit of roughly 40 requests a minute per key. Requests can run
in parallel up to that limit, so a batch that takes days locally can take hours.

`markov-lean nim-judge` uses the same prompt versions, schema, MSC codes, JSON repair, stratified sample,
resumable progress log and output files as `local-judge`. Only the transport differs: the OpenAI-compatible
`POST /chat/completions`, several requests in flight, and a shared rate limiter.

Code: `src/markov_lean/nim_judge.py`. Tests: `tests/test_nim_judge.py` (a scripted fake endpoint; no key,
no network).

## Rules that keep the labels usable for the paper

- **One model per label set.** Labels are written as judge `nim/<model>`. Never route proofs to whichever
  model happens to be free: a label set mixed from several models measures the models, not the proofs.
  Other models go into their own folders and enter `judge-agreement` as further judges.
- **Pin and record the model.** Hosted models can be updated or withdrawn. `sample.json` records the model
  id and endpoint; keep the `progress.jsonl` files, which hold every raw label.
- **Public data only.** Under NVIDIA's trial terms, prompts and outputs may be used to improve NVIDIA's
  products. Mathlib and the benchmarks are public; nothing else goes through this endpoint.
- **One key.** Do not create extra accounts or keys to get around the rate limit. Fan out across models,
  and use the local Ollama judge as overflow.

## Setup (Mac Mini)

```bash
export NVIDIA_API_KEY=nvapi-...      # from build.nvidia.com; keep it in your shell profile, never in the repo
cd ~/markov-lean && git pull && source .venv/bin/activate && pip install -e ".[dev,judge]"

markov-lean nim-judge models                                      # which model ids your key can use
markov-lean nim-judge check --model <id> --steps tests/fixtures/judge/steps.jsonl   # one real proof, timed
```

There is no default model: the free catalog changes (the Qwen chat models left it in late 2026), so
`--model` is required and takes an id exactly as `models` prints it. Only chat models can judge; skip
embedding, safety, reranking, translation and vision-only ids.

## Step 1: benchmark before switching

Label the same small sample with a few models and compare them with the local judge:

```bash
markov-lean nim-judge bench --run results/pilot3 \
  --models nvidia/nemotron-3.5-lightning-30b-a3b z-ai/glm-5.3-flash minimaxai/minimax-m3.1-flash \
  --sample-steps 300 --limit-proofs 40 \
  --reference results/pilot3/judge/labels.parquet \
              results/pilot3/judge/local/qwen2.5_7b-instruct/labels.parquet \
  --baseline results/pilot3/judge/local/qwen2.5_7b-instruct
```

Use ids exactly as `models` prints them; a model that is not served is reported in the table and skipped.
The benchmark writes `results/pilot3/judge/nim/bench/bench.md` and `bench.json`, with one row per model:

| column | meaning |
|---|---|
| proofs, ok | proofs labelled, and the share that came back complete |
| proofs/min | throughput with `--workers` requests in flight under the rate limit |
| s/proof (latency) | seconds one proof waited, including queueing and 429 pauses |
| × local | throughput against the local judge's seconds per proof (`--baseline`) |
| 429s / requests | how often the rate limit was hit |
| schema mode | `json_schema`, `json_object` or `none`: what the endpoint accepted |
| agreement | Cohen's kappa (steps / proofs) against each reference judge |

Each model's folder under `bench/` is an ordinary label folder, so the chosen model can carry on from there.

**What to look for.** Swap when the chosen model's ok share is near 1, its throughput clearly beats the
local judge, and its kappa against the Claude judges is at least as high as the local Qwen's. If every
model's kappa sits well below the local judge's, keep the local judge for the paper and use the API only
for exploration.

## Step 2: label

```bash
markov-lean nim-judge label --run results/pilot3 --model <chosen id> --sample-steps 2000
markov-lean nim-judge label --run results/pilot3 --model <chosen id> --all     # every proof
```

Output: `results/pilot3/judge/nim/<model>/` with `labels.parquet`, `progress.jsonl`, `sample.json`,
`issues.json`, `summary.json` (as for the local judge) and `nim_stats.json` (throughput, 429s, the rate the
limiter ended at, the schema mode). Ctrl-C and re-run the same command to resume. A larger
`--sample-steps` or `--all` in the same folder reuses every proof already labelled.

`markov-lean nim-judge estimate` takes the same data and size options and prints the requests (one per
proof), shown steps and minutes at `--rpm` and at 40/min without a key or a request; `nim-judge status --out
DIR [--check]` says how much of a folder's sample is answered.

Steps flagged `nested_parent` (exact case extractions, `case_study.nested_parents`: the parent of a nested
tactic block, which repeats its child) are skipped by default, so no request carries them; `--keep-nested`
judges them too. A steps table without that column (LeanDojo, the pilot) is used unchanged.

Options: `--workers` (requests in flight, default 8), `--rpm` (default 35, a little under the free limit),
`--structured auto|json_schema|json_object|none`, `--prompt v2`, `--base-url` for any other
OpenAI-compatible endpoint (an EC2 vLLM server, for example) with `--api-key-env` naming its key variable.

## Answer budget

The local judge's answer budget (about 128 + 48 tokens a step) was sized for a 7B model under
schema-constrained decoding. Hosted models write more, so an answer was cut off, retried with double
the budget, and only fitted on the third or fourth try: 3-4x the requests and minutes per proof.
`nim-judge` therefore asks for at least `--max-tokens` (default 2048) on every request. Every rejected
attempt is logged in `progress.jsonl` under `attempt_issues` (`max_tokens`, `bad_json`, `partial`,
`server_error`), and `bench.md` reports attempts per proof, so a model that needs retries shows up.

## Reasoning models

Many hosted models (Nemotron 3.5, GLM 5.x and others) write a long "thinking process" before the
answer. That thinking counts against the answer budget, so labels get cut off, and it is slow; an MSC
code does not need it. `nim-judge` therefore sends `chat_template_kwargs: {"enable_thinking": false}`
with every request. If an endpoint refuses that field, the run carries on without it for the rest of
the session (`thinking_switch_sent` in `nim_stats.json` shows which). `--thinking` turns it back on.

A model can appear in `models` and still answer HTTP 404 for chat (Gemma 3 did in late 2026); its
proofs end with issue `bad_request` and a "listed but not served" detail. Drop it from the run.

## How it behaves under the rate limit

- The limiter spaces requests evenly at `--rpm` across all workers.
- On HTTP 429 it lowers the rate by 20% (not below 5 a minute), pauses everyone for the server's
  `Retry-After` (or a few seconds), and retries the same request. A 429 never counts against a
  proof's own retries. After 20 successes in a row the rate rises by one a minute, back to `--rpm`.
- Server errors (5xx) and unparseable answers use the local judge's retries. A request the endpoint
  refuses outright (HTTP 400, for a prompt too long for that model, say) ends only that proof, with
  issue `bad_request`; `--retry-failed` redoes those.
- After 10 proofs in a row fail on the server side the run stops queueing and exits; re-run to resume.
- With `--structured auto` the client sends the JSON schema as `response_format` and, if the endpoint
  rejects that, steps down to JSON mode and then to the prompt alone with JSON repair. The prompt never
  changes.

## Reading the result

```bash
markov-lean judge-agreement --run results/pilot3 \
  --labels results/pilot3/judge/labels.parquet results/pilot3/judge/nim/<chosen_id>/labels.parquet

markov-lean significance --run results/pilot3 \
  --extra-labels results/pilot3/judge/nim/<chosen_id>/labels.parquet
```

As with the local judge, these labels never enter the Haiku and Sonnet consensus that gate 1 scores.

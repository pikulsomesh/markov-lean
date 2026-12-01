#!/usr/bin/env bash
# The judge-context control with an NVIDIA-hosted judge (src/markov_lean/nim_context_control.py,
# docs/context_control.md): the Qwen and Claude controls' 300 proofs, labelled by one NIM model with the
# steps in order and shuffled (600 requests), then rho and the content-matched ratio, ordered vs shuffled.
# NVIDIA's API is free (cost $0); the requests carry public Mathlib proofs only.
#
#   NIM_MODEL=<id> scripts/nim_context_control.sh           # estimate (default): no key, no network
#   NIM_MODEL=<id> scripts/nim_context_control.sh estimate --example   # also print the first request body
#   NIM_MODEL=<id> scripts/nim_context_control.sh submit    # label both conditions (resumable), under the guard
#   NIM_MODEL=<id> scripts/nim_context_control.sh collect   # rewrite labels.parquet from progress.jsonl; no network
#   NIM_MODEL=<id> scripts/nim_context_control.sh compare   # REPORT.md, comparison.json; no key, no network
#   NIM_MODEL=<id> scripts/nim_context_control.sh run       # submit, then compare once both conditions are in
#   NIM_MODEL=<id> scripts/nim_context_control.sh --status  # local state; no key, no network
#
# submit runs under the memory guard with its shared lock, the way scripts/thursday.sh does: it waits for
# the queue stage that is running now to finish and never runs next to it (one Mac job at a time); a runner
# job or memory trouble stops it and it resumes. It needs well under 1 GB (it only waits on the network),
# so NOW=1 runs it at once instead, next to the queue.
#
# Settings (environment): NIM_MODEL (required except for estimate), RUN=results/pilot3, PROOFS=300,
# PROMPT=v1, RPM=35, WORKERS=8, OUT=results/context_control/nim/<model>, STEPS=<RUN>/judge/sample_steps.parquet,
# LABELS=<RUN>/judge/labels.parquet, N_BOOT=2000, HOURS (guard limit, 72), MIN_FREE_GB (1), RESUME_FREE_GB (3),
# GUARD_LOCK, YIELD_TO_RUNNER=0 (for tests run inside a runner job), STATE=<OUT>/guard.json, PY.
# submit needs NVIDIA_API_KEY in the environment; the scripts never print it, and every other stage runs
# with it (and ANTHROPIC_API_KEY) removed from the environment.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PY:-.venv/bin/python}"
RUN="${RUN:-results/pilot3}"
PROOFS="${PROOFS:-300}"
PROMPT="${PROMPT:-v1}"
RPM="${RPM:-35}"
WORKERS="${WORKERS:-8}"
N_BOOT="${N_BOOT:-2000}"
STEPS="${STEPS:-$RUN/judge/sample_steps.parquet}"
LABELS="${LABELS:-$RUN/judge/labels.parquet}"
[ -x "$PY" ] || { echo "no $PY: run scripts/setup_mac.sh first" >&2; exit 1; }

mode="${1:-estimate}"
[ $# -gt 0 ] && shift
need_model() {
  [ -n "${NIM_MODEL:-}" ] || { echo "set NIM_MODEL to the model id (markov-lean nim-judge models)" >&2; exit 1; }
}
need_key() {
  [ -n "${NVIDIA_API_KEY:-}" ] || { echo "NVIDIA_API_KEY is not set in this shell; nothing sent" >&2; exit 1; }
}
nokeys=(env -u ANTHROPIC_API_KEY -u NVIDIA_API_KEY)
data=(--steps "$STEPS" --labels "$LABELS")
model_args() { echo --model "$NIM_MODEL" --prompt "$PROMPT" --proofs "$PROOFS" --rpm "$RPM" --workers "$WORKERS"; }
if [ -n "${NIM_MODEL:-}" ]; then
  OUT="${OUT:-$("$PY" -c 'import sys; from markov_lean.nim_context_control import default_out; print(default_out(sys.argv[1], sys.argv[2]))' "$NIM_MODEL" "$PROMPT")}"
  STATE="${STATE:-$OUT/guard.json}"
fi

estimate() {
  if [ -n "${NIM_MODEL:-}" ]; then
    "${nokeys[@]}" "$PY" -m markov_lean.nim_context_control estimate "${data[@]}" $(model_args) "$@"
  else
    "${nokeys[@]}" "$PY" -m markov_lean.nim_context_control estimate "${data[@]}" --prompt "$PROMPT" \
      --proofs "$PROOFS" --rpm "$RPM" --workers "$WORKERS" "$@"
  fi
}

submit() {
  need_model; need_key
  [ -f "$STEPS" ] || { echo "no $STEPS" >&2; exit 1; }
  mkdir -p "$OUT"
  echo "Will send (nothing yet):"
  estimate
  echo "Output: $OUT (judges nim/$NIM_MODEL#ordered and #shuffled)"
  label=("$PY" -m markov_lean.nim_context_control label "${data[@]}" $(model_args) --out "$OUT" "$@")
  if [ "${NOW:-0}" = 1 ]; then
    env -u ANTHROPIC_API_KEY PYTHONUNBUFFERED=1 "${label[@]}" || true
  else
    echo "waiting for the memory guard's lock (the running queue stage finishes first); NOW=1 skips the wait"
    env -u ANTHROPIC_API_KEY PYTHONUNBUFFERED=1 "$PY" -m markov_lean.mac_guard --hours "${HOURS:-72}" \
      --state "$STATE" --min-free-gb "${MIN_FREE_GB:-1}" --resume-free-gb "${RESUME_FREE_GB:-3}" \
      ${GUARD_LOCK+--lock "$GUARD_LOCK"} $( [ "${YIELD_TO_RUNNER:-1}" = 0 ] && echo --no-runner-yield ) \
      -- "${label[@]}" || true
  fi
  if ! "${nokeys[@]}" "$PY" -m markov_lean.nim_context_control status --out "$OUT" --check; then
    echo "labelling is not finished (time limit or repeated failures); run submit again to resume"
    return 1
  fi
}

compare() {
  need_model
  "${nokeys[@]}" "$PY" -m markov_lean.nim_context_control compare "${data[@]}" --out "$OUT" --n-boot "$N_BOOT" "$@"
}

case "$mode" in
  estimate) estimate "$@" ;;
  submit|label) submit "$@" ;;
  collect|export)
    need_model
    "${nokeys[@]}" "$PY" -m markov_lean.nim_context_control export --out "$OUT"
    "${nokeys[@]}" "$PY" -m markov_lean.nim_context_control status --out "$OUT" ;;
  compare) compare "$@" ;;
  run) submit && compare ;;
  --status|status)
    need_model
    "${nokeys[@]}" "$PY" -m markov_lean.nim_context_control status --out "$OUT"
    [ -f "$STATE" ] && "$PY" -m markov_lean.mac_guard --status --state "$STATE" || true ;;
  *)
    echo "usage: NIM_MODEL=<id> $0 [estimate [--example]|submit|collect|compare|run|--status]" >&2
    exit 2 ;;
esac

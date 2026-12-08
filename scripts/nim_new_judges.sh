#!/usr/bin/env bash
# More NIM judges for the Dec 8 venue call (most-judges rule of Dec 4, configs/venue.yaml `judges`): each
# model is gold-checked first, and only a model that passes goes on to the longer runs. All free (NVIDIA's
# API, public Lean proofs only), one model at a time, one Mac job at a time.
#
#   scripts/nim_new_judges.sh --status     # what is done per model; no key, no network
#   scripts/nim_new_judges.sh --dry-run    # print the commands, run nothing
#   scripts/nim_new_judges.sh              # everything below, under the memory guard (resumable: rerun it)
#
# Per model (MODELS, in order; a stage already done is skipped):
#   1 check   is the model served and does one proof come back (nim-judge check)
#   2 gold    label the balanced strict gold set (176 problems) -> results/gold/nim/<id>
#   3 gate    gold accuracy within 5 points of the best Claude judge on the same problems
#             (python -m markov_lean.three_judges --gate); a model that fails stops here
# Then, per model that passed the gate:
#   4 pilot   label the pilot sample (about 2,000 steps, the Claude judges' 128 proofs) -> <run>/judge/nim/<slug>,
#             for the kappa half of the bar (up to PASSES passes; an unfinished pilot does not hold up stage 5)
#   5 cases   scripts/nim_cases.sh submit + report: AI (Navier–Stokes, Euler) and human (Carleson, PNT+,
#             sphere packing, PFR) samples -> results/ai_vs_human_nim/<id>, which the venue call reads
#   6 analyse bash scripts/thursday.sh --analyse (three_judges, ai_human, venue, paper), so
#             results/venue/venue.md is current after every model
# Last, per model whose case labels are in (CONTEXT=0 skips it; not a venue criterion):
#   7 context scripts/nim_context_control.sh submit + compare (600 requests)
#
# Time at about 35 requests/minute: gold ~5 min, pilot ~4 min, cases ~2.5 h per model. Mistral Large 4
# answers about 2-3 proofs a minute, so it is last in MODELS and by default (GOLD_ONLY) only finishes its
# gold set and gate; `GOLD_ONLY= scripts/nim_new_judges.sh` later gives it the long runs (over a day). A model id that NVIDIA does not serve is skipped with a message (see
# `markov-lean nim-judge models`).
#
# Settings (environment): MODELS, RUN (results/pilot3), GOLD_STEPS (results/gold/steps_strict25.parquet),
# PILOT_STEPS (2000), GOLD_ONLY (Mistral), CONTEXT (1), PASSES (3), RPM (35), WORKERS (8), STATE_DIR (results/nim_new_judges), HOURS (guard
# limit, 72), MIN_FREE_GB (1), RESUME_FREE_GB (3), GUARD_LOCK, YIELD_TO_RUNNER, NOW=1 (no guard wait), PY.
# Needs NVIDIA_API_KEY in the environment for stages 1, 2, 4, 5 and 7; the scripts never print it, and
# ANTHROPIC_API_KEY is removed from every stage.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PY:-.venv/bin/python}"
MODELS="${MODELS:-z-ai/glm-5.3-flash minimaxai/minimax-m3.1-flash stepfun-ai/step-5-preview mistralai/mistral-large-4-1t-a52b}"
RUN="${RUN:-results/pilot3}"
GOLD_STEPS="${GOLD_STEPS:-results/gold/steps_strict25.parquet}"
PILOT_STEPS="${PILOT_STEPS:-2000}"
CONTEXT="${CONTEXT:-1}"
# models that get only stages 1-3 this run: Mistral Large 4 is slow (2-3 proofs a minute, over a day for its
# cases), so by default it only finishes its gold set; GOLD_ONLY= (empty) gives it the long runs too
GOLD_ONLY="${GOLD_ONLY-mistralai/mistral-large-4-1t-a52b}"
RPM="${RPM:-35}"
WORKERS="${WORKERS:-8}"
PASSES="${PASSES:-3}"   # label passes per stage before giving up (each retries server errors)
STATE_DIR="${STATE_DIR:-results/nim_new_judges}"
[ -x "$PY" ] || { echo "no $PY: run scripts/setup_mac.sh first" >&2; exit 1; }
nokeys=(env -u ANTHROPIC_API_KEY -u NVIDIA_API_KEY)
say() { printf '[new judges %s] %s\n' "$(date '+%H:%M')" "$*"; }
slug() { printf '%s\n' "$1" | sed -E 's/[^A-Za-z0-9._-]+/_/g; s/^_+//; s/_+$//'; }   # = nim_judge.slug
sdir() { echo "$STATE_DIR/$(slug "$1")"; }
is_done() { [ -f "$(sdir "$1")/$2" ]; }
mark() { mkdir -p "$(sdir "$1")"; date '+%Y-%m-%d %H:%M' > "$(sdir "$1")/$2"; }
NIMCMD=("$PY" -m markov_lean.nim_judge)
DRY=0
run() { if [ "$DRY" = 1 ]; then echo "  $*"; else "$@"; fi; }

stage_check() {   # $1 model; 0 = served
  is_done "$1" check.ok && return 0
  is_done "$1" check.skip && return 1
  if [ "$DRY" = 1 ]; then run "${NIMCMD[@]}" check --model "$1" --steps "$GOLD_STEPS"; return 0; fi
  if "${NIMCMD[@]}" check --model "$1" --steps "$GOLD_STEPS"; then mark "$1" check.ok; return 0; fi
  say "$1: not served or not answering (check failed); skipped. Rerun after fixing MODELS, or rm $(sdir "$1")/check.skip"
  mark "$1" check.skip; return 1
}

stage_gold() {
  is_done "$1" gold.done && return 0
  local out="results/gold/nim/$1" pass
  say "$1: gold set -> $out"
  for pass in $(seq 1 "$PASSES"); do   # a rerun retries proofs that ended with a server error
    run "${NIMCMD[@]}" label --steps "$GOLD_STEPS" --all --stratify-by none --model "$1" --out "$out" \
      --rpm "$RPM" --workers "$WORKERS" || true
    [ "$DRY" = 1 ] && return 0
    if "${nokeys[@]}" "$PY" -m markov_lean.nim_judge status --out "$out" --check; then mark "$1" gold.done; return 0; fi
    say "$1: gold set not finished after pass $pass of $PASSES"
  done
  say "$1: gold set not finished; rerun to resume"; return 1
}

stage_gate() {   # 0 = passed
  is_done "$1" gate.pass && return 0
  is_done "$1" gate.fail && return 1
  if [ "$DRY" = 1 ]; then run "$PY" -m markov_lean.three_judges --gate "$1"; return 0; fi
  local rc=0 line
  line=$("${nokeys[@]}" "$PY" -m markov_lean.three_judges --gate "$1") || rc=$?
  say "$line"
  mkdir -p "$(sdir "$1")"
  case $rc in
    0) echo "$line" > "$(sdir "$1")/gate.pass"; return 0 ;;
    1) echo "$line" > "$(sdir "$1")/gate.fail"; return 1 ;;
    *) say "$1: gate could not score; rerun later"; return 1 ;;
  esac
}

stage_pilot() {   # 0 = every proof answered; the cases run either way (the pilot only feeds the kappa)
  is_done "$1" pilot.done && return 0
  # label writes to <run>/judge/nim/<slug> (slashes become _), so name that folder for both label and status
  local out="$RUN/judge/nim/$(slug "$1")" pass
  say "$1: pilot sample -> $out"
  for pass in $(seq 1 "$PASSES"); do
    run "${NIMCMD[@]}" label --run "$RUN" --model "$1" --out "$out" --sample-steps "$PILOT_STEPS" \
      --rpm "$RPM" --workers "$WORKERS" || true
    [ "$DRY" = 1 ] && return 0
    if "${nokeys[@]}" "$PY" -m markov_lean.nim_judge status --out "$out" --check; then mark "$1" pilot.done; return 0; fi
    say "$1: pilot sample not finished after pass $pass of $PASSES"
  done
  say "$1: pilot sample not finished (the kappa uses the proofs answered so far); rerun later to fill it in"
  return 1
}

stage_cases() {
  is_done "$1" cases.done && return 0
  say "$1: AI and human case samples (scripts/nim_cases.sh)"
  local cdir="results/ai_vs_human_nim/$(slug "$1")"
  if [ "$DRY" != 1 ] && "${nokeys[@]}" "$PY" -m markov_lean.nim_judge status --out "$cdir/ai" --check >/dev/null 2>&1 \
     && "${nokeys[@]}" "$PY" -m markov_lean.nim_judge status --out "$cdir/human" --check >/dev/null 2>&1; then
    say "$1: case labels already in $cdir (labelled by hand); report only"
  else
    run env NIM_MODEL="$1" NOW=1 RPM="$RPM" WORKERS="$WORKERS" bash scripts/nim_cases.sh submit || {
      [ "$DRY" = 1 ] || { say "$1: case labels not finished; rerun to resume"; return 1; }; }
  fi
  run env NIM_MODEL="$1" NOW=1 bash scripts/nim_cases.sh report || {
    [ "$DRY" = 1 ] || { say "$1: case report failed; see above"; return 1; }; }
  [ "$DRY" = 1 ] || mark "$1" cases.done
}

stage_context() {
  is_done "$1" context.done && return 0
  say "$1: judge-context control (scripts/nim_context_control.sh)"
  run env NIM_MODEL="$1" NOW=1 RPM="$RPM" WORKERS="$WORKERS" bash scripts/nim_context_control.sh submit || {
    [ "$DRY" = 1 ] || { say "$1: context control not finished; rerun to resume"; return 1; }; }
  run env NIM_MODEL="$1" NOW=1 bash scripts/nim_context_control.sh compare || true
  [ "$DRY" = 1 ] || mark "$1" context.done
}

analyse() {
  say "analyses: three_judges, ai_human, venue, paper"
  run "${nokeys[@]}" bash scripts/thursday.sh --analyse || say "analyses failed; see above"
}

all_stages() {
  local m passed=()
  for m in $MODELS; do
    stage_check "$m" || continue
    stage_gold "$m" || continue
    stage_gate "$m" || continue
    if [[ " $GOLD_ONLY " == *" $m "* ]]; then say "$m: passed the gate; its long runs wait (GOLD_ONLY)"; continue; fi
    passed+=("$m")
  done
  say "passed the gold gate: ${passed[*]:-none}"
  for m in ${passed[@]+"${passed[@]}"}; do
    stage_pilot "$m" || true     # a few unanswered pilot proofs must not hold up the venue's case labels
    stage_cases "$m" || continue
    analyse
  done
  if [ "$CONTEXT" = 1 ]; then   # last, and only for models whose case labels are in
    for m in ${passed[@]+"${passed[@]}"}; do
      if [ "$DRY" = 1 ] || is_done "$m" cases.done; then stage_context "$m" || true; fi
    done
  fi
  [ "$DRY" = 1 ] || date '+%Y-%m-%d %H:%M' > "$STATE_DIR/run.done"
  say "done. Send Claude: results/venue/venue.md and results/three_judges/three_judges.md"
}

case "${1:-}" in
  --status)
    for m in $MODELS; do
      d=$(sdir "$m"); s=""
      for st in check.ok check.skip gold.done gate.pass gate.fail pilot.done cases.done context.done; do
        [ -f "$d/$st" ] && s="$s $st"
      done
      printf '%s:%s\n' "$m" "${s:- nothing yet}"
      [ -f "$d/gate.pass" ] && sed 's/^/  /' "$d/gate.pass"
      [ -f "$d/gate.fail" ] && sed 's/^/  /' "$d/gate.fail"
    done
    [ -f "$STATE_DIR/guard.json" ] && "$PY" -m markov_lean.mac_guard --status --state "$STATE_DIR/guard.json" || true
    exit 0 ;;
  --dry-run) DRY=1; all_stages; exit 0 ;;
  --stages) all_stages; exit 0 ;;   # run by the guard (or at once with NOW=1)
  "") ;;
  *) echo "usage: $0 [--status|--dry-run]" >&2; exit 2 ;;
esac

[ -n "${NVIDIA_API_KEY:-}" ] || { echo "NVIDIA_API_KEY is not set (export it, or open a new terminal so your shell profile sets it)" >&2; exit 1; }
mkdir -p "$STATE_DIR"
rm -f "$STATE_DIR/run.done"
if [ "${NOW:-0}" = 1 ]; then
  env -u ANTHROPIC_API_KEY PYTHONUNBUFFERED=1 bash "$0" --stages
else
  say "waiting for the memory guard's lock (the running queue stage finishes first); NOW=1 skips the wait"
  env -u ANTHROPIC_API_KEY PYTHONUNBUFFERED=1 "$PY" -m markov_lean.mac_guard --hours "${HOURS:-72}" \
    --state "$STATE_DIR/guard.json" --min-free-gb "${MIN_FREE_GB:-1}" --resume-free-gb "${RESUME_FREE_GB:-3}" \
    ${GUARD_LOCK+--lock "$GUARD_LOCK"} $( [ "${YIELD_TO_RUNNER:-1}" = 0 ] && echo --no-runner-yield ) \
    -- bash "$0" --stages
fi
[ -f "$STATE_DIR/run.done" ] || { say "stopped before the end (guard limit or a stage to resume); rerun to resume"; exit 1; }

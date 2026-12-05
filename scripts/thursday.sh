#!/usr/bin/env bash
# Thursday's drop-in analyses (docs/thursday.md): three-judge agreement, AI-written vs human-written,
# and the Dec 8 venue call, then the paper PDF. One command; each step skips itself when its inputs
# are not on disk yet, so run it again whenever more results land.
#
#   bash scripts/thursday.sh            # all steps (waits its turn behind a running queue stage)
#   bash scripts/thursday.sh --status   # which inputs are on disk
#   bash scripts/thursday.sh --dry-run  # print the commands, run nothing
#
# Steps (all free: no API call, nothing submitted; API keys are removed from the analysis's environment):
# 1 python -m markov_lean.three_judges: Haiku + Sonnet labels (<pilot>/judge/labels.parquet) and every NIM
#   label set (<pilot>/judge/nim/), plus gold-set labels (GOLD_LABELS) -> results/three_judges,
#   paper/figures/table_three_judges.tex and three_judges.pdf
# 2 python -m markov_lean.ai_human: every case folder under results/cases (judge switches, exact free
#   labels, source proxy) -> results/ai_human, paper/figures/table_ai_human.tex and ai_human.pdf
# 3 python -m markov_lean.venue -> results/venue/venue.md (the verdict) and venue.json
# 4 markov-lean paper (numbers, tables, figures), then make -C paper (SKIP_PDF=1 skips both)
#
# By default steps 1-4 run under the memory guard with its shared lock, so they wait for the queue
# stage that is running now to finish and never run next to it (one Mac job at a time). They take a
# few minutes and under 1 GB. NOW=1 runs them at once instead, next to the queue.
#
# Settings (environment): PILOT (results/pilot3), GOLD_LABELS (default "results/gold/api/labels.parquet
# results/gold/nim"; files or folders), NIM_MODEL (which NIM label set; default best gold accuracy),
# RESULTS (results), PAPER (paper), N_BOOT (2000), HOURS (guard limit, 72), MIN_FREE_GB (1),
# RESUME_FREE_GB (3), GUARD_LOCK, YIELD_TO_RUNNER=0 (for tests run inside a runner job), PY.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
PY=${PY:-$ROOT/.venv/bin/python}
PILOT=${PILOT:-results/pilot3}
GOLD_LABELS=${GOLD_LABELS:-"results/gold/api/labels.parquet results/gold/nim"}
RESULTS=${RESULTS:-results}
PAPER=${PAPER:-paper}
N_BOOT=${N_BOOT:-2000}
STATE=$RESULTS/thursday
say() { printf '[thursday %s] %s\n' "$(date '+%H:%M')" "$*"; }

gold_args=()
for g in $GOLD_LABELS; do [ -e "$g" ] && gold_args+=("$g"); done
nim_args=()
[ -n "${NIM_MODEL:-}" ] && nim_args=(--nim-model "$NIM_MODEL")

cmd_three=("$PY" -m markov_lean.three_judges --run "$PILOT" --out "$RESULTS/three_judges"
           --paper "$PAPER/figures" --n-boot "$N_BOOT" ${nim_args[@]+"${nim_args[@]}"})
[ ${#gold_args[@]} -gt 0 ] && cmd_three+=(--gold-labels "${gold_args[@]}")
cmd_aih=("$PY" -m markov_lean.ai_human --cases "$RESULTS/cases" --case-dir "pfr=$RESULTS/pfr"
         --out "$RESULTS/ai_human" --paper "$PAPER/figures" --n-boot "$N_BOOT" --n-perm "$N_BOOT")
cmd_venue=("$PY" -m markov_lean.venue --results "$RESULTS" --out "$RESULTS/venue")
# the paper's numbers (figures/results_macros.tex) and tables first, so the text never meets a stale macros file
cmd_paper=("$PY" -m markov_lean.cli paper --results "$RESULTS" --paper "$PAPER" --pilot "$PILOT")
[ -d "$RESULTS/gold/accuracy" ] && cmd_paper+=(--accuracy "$RESULTS/gold/accuracy")
# the 64-expansion miniF2F run holds the classifier-prior condition; default discovery would take the
# 12-expansion mac_overnight folder first (sorted names) and leave the classifier numbers empty
[ -d "$RESULTS/mac_overnight_b64" ] && cmd_paper+=(--search "$RESULTS/mac_overnight_b64")

if [ "${1:-}" = "--status" ]; then
  n=$(ls "$PILOT"/judge/nim/*/labels.parquet "$PILOT"/judge/nim/*/*/labels.parquet 2>/dev/null | grep -vc /bench/ || true)
  echo "Claude judge labels: $( [ -f "$PILOT/judge/labels.parquet" ] && echo yes || echo no ); NIM label sets: $n"
  echo "gold labels: ${gold_args[*]:-none}"
  for c in sphere_packing pnt carleson rh navier_stokes euler; do
    d=$RESULTS/cases/$c
    printf '%s: steps %s, free labels %s, judge switches %s\n' "$c" \
      "$( [ -f "$d/steps.parquet" ] && echo yes || echo no )" \
      "$( [ -f "$d/free_labels.parquet" ] && echo yes || echo no )" \
      "$( [ -f "$d/switches/proofs.csv" ] && echo yes || echo no )"
  done
  echo "source proxy: $(ls -d "$RESULTS"/cases/source/*/ 2>/dev/null | wc -l | tr -d ' ') projects"
  n=$(ls "$RESULTS"/mac_overnight_b64/minif2f/classifier_l0.3/seed*/summary.jsonl 2>/dev/null | head -1)
  echo "classifier search: $( [ -n "$n" ] && wc -l < "$n" | tr -d ' ' || echo 0 ) of 244 problems"
  [ -f "$RESULTS/venue/venue.md" ] && echo "last verdict: $(head -1 "$RESULTS/venue/venue.md")"
  exit 0
fi

if [ "${1:-}" = "--dry-run" ]; then
  echo "${cmd_three[*]}"; echo "${cmd_aih[*]}"; echo "${cmd_venue[*]}"
  [ "${SKIP_PDF:-0}" = 1 ] || { echo "${cmd_paper[*]}"; echo "make -C $PAPER"; }
  exit 0
fi

if [ "${1:-}" = "--analyse" ]; then   # run by the guard (or at once with NOW=1)
  if [ -f "$PILOT/judge/labels.parquet" ] || ls "$PILOT"/judge/nim >/dev/null 2>&1; then
    say "1/4 three-judge agreement"; "${cmd_three[@]}" || say "three-judge agreement failed; see above"
  else say "1/4 no judge labels under $PILOT/judge; skipped"; fi
  say "2/4 AI-written vs human-written"; "${cmd_aih[@]}" || say "AI vs human found no case data; skipped"
  say "3/4 venue call"; "${cmd_venue[@]}"
  if [ "${SKIP_PDF:-0}" != 1 ]; then
    say "4/4 paper numbers and PDF"
    "${cmd_paper[@]}" || say "markov-lean paper failed; building the PDF from the numbers already written"
    make -C "$PAPER" || say "make failed; the tables are still written"
  fi
  mkdir -p "$STATE"; date '+%Y-%m-%d %H:%M' > "$STATE/analyse.done"
  exit 0
fi

mkdir -p "$STATE"
rm -f "$STATE/analyse.done"
if [ "${NOW:-0}" = 1 ]; then
  env -u ANTHROPIC_API_KEY -u NVIDIA_API_KEY bash "$0" --analyse
else
  say "waiting for the memory guard's lock (the running queue stage finishes first); NOW=1 skips the wait"
  env -u ANTHROPIC_API_KEY -u NVIDIA_API_KEY PYTHONUNBUFFERED=1 "$PY" -m markov_lean.mac_guard --hours "${HOURS:-72}" \
    --state "$STATE/guard.json" --min-free-gb "${MIN_FREE_GB:-1}" --resume-free-gb "${RESUME_FREE_GB:-3}" \
    ${GUARD_LOCK+--lock "$GUARD_LOCK"} $( [ "${YIELD_TO_RUNNER:-1}" = 0 ] && echo --no-runner-yield ) \
    -- bash "$0" --analyse
fi
[ -f "$STATE/analyse.done" ] || { say "stopped before the end (guard limit HOURS=${HOURS:-72}); rerun to resume"; exit 1; }
say "done. Send Claude: $RESULTS/venue/venue.md, $RESULTS/ai_human/ai_human.md, $RESULTS/three_judges/three_judges.md"

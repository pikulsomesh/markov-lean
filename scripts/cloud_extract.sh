#!/usr/bin/env bash
# Whole-project step extraction on a Linux cloud machine (4 vCPU, ~15 GB RAM, ~30 GB free disk),
# for the case studies (configs/cases/<name>.yaml): the same stage commands as
# scripts/case_extract.sh and docs/archive/workflows/case-extract-smoke.yml, without the Mac's memory
# guard (Mac machinery) and without GitHub runners. Resumable: rerun the same command after a stop.
# Spends nothing; no API key is read.
#
#   bash scripts/cloud_extract.sh rh                      # every included file of RH
#   SHARDS=2 SHARD=1 bash scripts/cloud_extract.sh rh     # every 2nd file, starting at the 2nd
#   bash scripts/cloud_extract.sh navier_stokes --status
#
# Stages: 1 clone at the pinned rev + the project's `lake exe cache get` (RH brings prebuilt project
# files; Navier-Stokes/Euler bring Mathlib only); 2 `lake build` of the files to extract (modules
# that fail are left out, as in case_extract.sh); 3 ExtractSteps.lean per file with a per-file time
# limit, FILE_JOBS at a time, one .jsonl per module (skipped once written); 4 case_study convert;
# 5 export to CSV/text (scripts/export_case_csv.py). The build is kept (KEEP_BUILD=0 deletes it).
#
# Settings: WORK (default ~/cases), OUT (default results/cases/<name>), FILE_JOBS (default 3),
# FILE_TIMEOUT (default 90m), SHARDS/SHARD (default 1/0), PY (default: the repo's .venv, made on first run).
# Needs network access to github.com, releases.lean-lang.org and the project's Lean cache hosts.
# See docs/cloud_extract.md for running it in a Claude Code web session.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
NAME=${1:?usage: bash scripts/cloud_extract.sh <case> [--status]}
CONFIG=$ROOT/configs/cases/$NAME.yaml
[ -f "$CONFIG" ] || { echo "no such config: $CONFIG"; exit 1; }
if [ -z "${PY:-}" ]; then   # a fresh machine: make the repo's venv once (pandas, pyarrow, deeptime, ...)
  [ -x "$ROOT/.venv/bin/python" ] || { python3 -m venv "$ROOT/.venv" && "$ROOT/.venv/bin/pip" install -q -e "$ROOT"; }
  PY=$ROOT/.venv/bin/python
fi
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
WORK=${WORK:-$HOME/cases}
SHARDS=${SHARDS:-1}; SHARD=${SHARD:-0}
CASE_DIR=$WORK/$NAME
OUT=${OUT:-$ROOT/results/cases/$NAME}
[ "$SHARDS" -gt 1 ] && OUT=$OUT/shard${SHARD}of$SHARDS
FILE_JOBS=${FILE_JOBS:-3}; FILE_TIMEOUT=${FILE_TIMEOUT:-90m}
EXTRACT=$ROOT/scripts/pfr/ExtractSteps.lean
STATE=$OUT/state; LOGS=$OUT/logs
export PATH="$HOME/.elan/bin:$PATH"
mkdir -p "$STATE" "$LOGS" "$OUT/raw"

say() { printf '[%s %s] %s\n' "$NAME" "$(date -u '+%m-%d %H:%MZ')" "$*" | tee -a "$LOGS/run.log"; }
f() { "$PY" -m markov_lean.case_study field "$CONFIG" "$1"; }
REPO=$(f repo); REV=$(f rev); SRC_DIR=$(f src_dir); EXPECTED_TC=$(f toolchain)
modules() { sed -e 's#\.lean$##' ${SRC_DIR:+-e "s#^$SRC_DIR/##"} -e 's#/#.#g'; }
done_mark() { date -u '+%Y-%m-%d %H:%MZ' > "$STATE/stage$1.done"; }
is_done() { [ -f "$STATE/stage$1.done" ]; }
pick() { "$PY" "$ROOT/scripts/ci/case_smoke.py" pick --config "$CONFIG" --checkout "$CASE_DIR" \
  --limit 0 --shards "$SHARDS" --shard "$SHARD" ${1:+--skip "$1"}; }

if [ "${2:-}" = "--status" ]; then
  for i in 1 2 3 4 5; do is_done $i && echo "stage $i done $(cat "$STATE/stage$i.done")" || echo "stage $i not done"; done
  [ -f "$STATE/files.txt" ] && echo "extracted $(find "$OUT/raw" -maxdepth 1 -name '*.jsonl' | wc -l) of $(wc -l < "$STATE/files.txt") files;" \
    "failed $(wc -l < "$OUT/raw/failed.txt" 2>/dev/null || echo 0)"
  df -h / | tail -1; free -g | sed -n 2p
  exit 0
fi

command -v elan > /dev/null || {
  say "installing elan (Lean's toolchain manager, from leanprover/elan) with no default toolchain"
  curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh | sh -s -- -y --default-toolchain none
}

if ! is_done 1; then
  say "stage 1: $REPO at ${REV:0:7}"
  if [ ! -d "$CASE_DIR/.git" ]; then
    mkdir -p "$CASE_DIR"; git -C "$CASE_DIR" init -q; git -C "$CASE_DIR" remote add origin "$REPO"
  fi
  (cd "$CASE_DIR" && { git fetch -q --depth 1 origin "$REV" || git fetch -q origin; } && git checkout -q "$REV")
  TC=$(tr -d '[:space:]' < "$CASE_DIR/lean-toolchain")
  [ "$TC" = "$EXPECTED_TC" ] || say "warning: lean-toolchain is $TC, the config says $EXPECTED_TC"
  (cd "$CASE_DIR" && lean --version && lake exe cache get) 2>&1 | tail -5 | tee -a "$LOGS/run.log"
  (cd "$CASE_DIR" && lake env lean "$EXTRACT") > "$LOGS/preflight.log" 2>&1 \
    || { say "ExtractSteps.lean does not compile here; see $LOGS/preflight.log"; exit 1; }
  df -h / | tail -1 | tee -a "$LOGS/run.log"
  done_mark 1
fi

if ! is_done 2; then
  pick > "$STATE/picked.txt"
  say "stage 2: lake build of $(wc -l < "$STATE/picked.txt") modules"
  mapfile -t mods < <(modules < "$STATE/picked.txt")
  if ! (cd "$CASE_DIR" && printf '%s\n' "${mods[@]}" | xargs lake build) > "$LOGS/build.log" 2>&1; then
    bad=$("$PY" -m markov_lean.case_study build-failures "$LOGS/build.log")
    [ -n "$bad" ] || { say "lake build failed without naming a module; see $LOGS/build.log"; exit 1; }
    printf '%s\n' "$bad" >> "$STATE/build_failed.txt"
    say "$(printf '%s\n' "$bad" | wc -l) module(s) failed to build and are left out (state/build_failed.txt)"
  fi
  tail -2 "$LOGS/build.log" | tee -a "$LOGS/run.log"
  pick "$STATE/build_failed.txt" > "$STATE/files.txt"
  done_mark 2
fi

if ! is_done 3; then
  say "stage 3: extracting $(wc -l < "$STATE/files.txt") files, $FILE_JOBS at a time, $FILE_TIMEOUT each"
  rm -f "$OUT/raw/failed.txt"
  one() {
    local f=$1 mod rc
    mod=$(printf '%s\n' "$f" | modules)
    [ -f "$OUT/raw/$mod.jsonl" ] && return 0
    if (cd "$CASE_DIR" && timeout -k 60 "$FILE_TIMEOUT" lake env lean --run "$EXTRACT" "$f" "$mod" "$OUT/raw/$mod.jsonl.tmp") \
        > "$LOGS/extract_$mod.log" 2>&1; then
      mv "$OUT/raw/$mod.jsonl.tmp" "$OUT/raw/$mod.jsonl"; rm -f "$LOGS/extract_$mod.log"
    else
      rc=$?; echo "exit code $rc" >> "$LOGS/extract_$mod.log"
      rm -f "$OUT/raw/$mod.jsonl.tmp"; echo "$f" >> "$OUT/raw/failed.txt"
    fi
    return 0
  }
  export -f one modules; export OUT EXTRACT SRC_DIR FILE_TIMEOUT CASE_DIR LOGS
  xargs -P "$FILE_JOBS" -I{} bash -c 'one "$@"' _ {} < "$STATE/files.txt"
  got=$(find "$OUT/raw" -maxdepth 1 -name '*.jsonl' | wc -l)
  [ "$got" -gt 0 ] || { say "no module was extracted"; exit 1; }
  say "stage 3: $got of $(wc -l < "$STATE/files.txt") files extracted; failed: $(wc -l < "$OUT/raw/failed.txt" 2>/dev/null || echo 0)"
  done_mark 3
fi

if ! is_done 4; then
  say "stage 4: steps table and free labels"
  "$PY" -m markov_lean.case_study convert --config "$CONFIG" --raw "$OUT/raw" --out "$OUT" 2>&1 | tail -20 | tee -a "$LOGS/run.log"
  done_mark 4
fi

if ! is_done 5; then
  say "stage 5: CSV and text export"
  "$PY" "$ROOT/scripts/export_case_csv.py" --case "$NAME" --out "$OUT" 2>&1 | tee -a "$LOGS/run.log"
  done_mark 5
fi

if [ "${KEEP_BUILD:-1}" = 0 ]; then say "removing the build"; rm -rf "$CASE_DIR/.lake"; fi
say "done: $OUT"

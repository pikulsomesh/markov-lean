#!/usr/bin/env bash
# Build the anonymous code archive for the double-blind submission (supplementary material, or an
# upload to anonymous.4open.science). The work is done by scripts/anon_export.py; read its docstring.
#
#   bash scripts/anon_export.sh                                   # HEAD -> dist/code-anon.zip
#   bash scripts/anon_export.sh --results-ref archive/mac-results  # also that ref's results/, scrubbed
#   REF=v0.1 OUT=dist/code.zip bash scripts/anon_export.sh
#   ANON_STRINGS="Full Name,username" bash scripts/anon_export.sh # more identity strings to scrub
#   KEEP=1 bash scripts/anon_export.sh                            # keep the unpacked tree (printed)
#
# Steps: `git archive` (committed files only, no history); drop paper/main.pdf, MAC_*.md, patches
# and this tooling; scrub names, accounts, repo URLs, the named author block, home and workspace
# paths, batch ids, commit hashes, PR numbers, claude.ai links and time-zone offsets; then check the
# tree and refuse to write the zip on any finding, a symlink, a changed data/repro checksum, or a
# missing input of scripts/rebuild.py or the reproduce workflow. Nothing is uploaded.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python3}
args=()
if [ "${KEEP:-0}" = 1 ]; then
  tree=$(mktemp -d "${TMPDIR:-/tmp}/anon_export.XXXXXX")/code
  echo "tree kept at $tree"
  args+=(--tree "$tree")
fi
exec "$PY" scripts/anon_export.py "${args[@]}" "$@"

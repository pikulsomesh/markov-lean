#!/usr/bin/env python3
"""Compare rebuilt numbers with the values the paper prints.

    python scripts/check_numbers.py --rebuilt rebuild --out rebuild/CHECK.md [--fast]
    python scripts/check_numbers.py --rebuilt results          # check the committed results/ instead

Reads ``repro/expected.json``: one entry per checked number, with the file it lives in (relative to
``--rebuilt``, the same layout as ``results/``), how to find it (a JSON key path, or a CSV row
selector and column), the reference value, a tolerance and where the paper prints it.  Point
estimates do not depend on the number of bootstrap or permutation draws, so they are checked in
``--fast`` runs too; interval ends are checked only in full runs (``"fast": false``).  Entries whose
stage did not run (its file is missing) are reported as ``skipped`` and do not fail the check;
Entries marked ``optional`` (stages that need LeanDojo itself) are skipped when their key is
absent too.  ``--require`` makes anything missing a failure.

Writes a Markdown table (``--out``) and, under GitHub Actions, appends it to the job summary.
Entries with ``known_drift`` (a note saying why the committed number no longer matches the current
code) are reported as ``drift`` and do not fail the check.  Exit status 1 if any other checked number
is outside its tolerance.  Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SPEC = ROOT / "repro" / "expected.json"


def lookup_json(path: Path, keys: list):
    v = json.loads(path.read_text())
    for k in keys:
        if isinstance(v, list) and isinstance(k, int):
            v = v[k]
        elif isinstance(v, dict) and k in v:
            v = v[k]
        elif isinstance(v, list) and isinstance(k, dict):     # first list item matching all fields
            v = next(x for x in v if all(str(x.get(f)) == str(val) for f, val in k.items()))
        else:
            raise KeyError(f"{k!r} not found")
    return v


def lookup_csv(path: Path, where: dict, column: str):
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            if all(row.get(f) == str(val) for f, val in where.items()):
                return row[column]
    raise KeyError(f"no row with {where}")


def value_of(entry: dict, root: Path):
    f = root / entry["file"]
    if not f.exists():
        return None, "missing"
    try:
        if "csv" in entry:
            v = lookup_csv(f, entry["csv"], entry["column"])
        else:
            v = lookup_json(f, entry["path"])
        return float(v), None
    except (KeyError, StopIteration, ValueError, TypeError, IndexError) as e:
        return None, f"not found: {e}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rebuilt", default=str(ROOT / "rebuild"), help="folder in the results/ layout")
    ap.add_argument("--spec", default=str(DEFAULT_SPEC))
    ap.add_argument("--out", help="write the Markdown report here")
    ap.add_argument("--fast", action="store_true", help="point estimates only (fast rebuild)")
    ap.add_argument("--require", action="store_true", help="a missing file counts as a failure")
    a = ap.parse_args(argv)

    spec = json.loads(Path(a.spec).read_text())
    root = Path(a.rebuilt)
    rows, n_fail, n_ok, n_skip, n_drift = [], 0, 0, 0, 0
    for e in spec["checks"]:
        if a.fast and not e.get("fast", True):
            continue
        got, err = value_of(e, root)
        exp, tol = float(e["value"]), float(e.get("tol", 1e-3))
        if got is None:
            soft = err == "missing" or e.get("optional", False)
            status = "FAIL" if (a.require or not soft) else "skipped"
        elif math.isfinite(got) and abs(got - exp) <= tol:
            status = "ok"
        else:
            status = "drift" if e.get("known_drift") else "FAIL"
        n_fail += status == "FAIL"
        n_ok += status == "ok"
        n_skip += status == "skipped"
        n_drift += status == "drift"
        rows.append((status, e["id"], e.get("paper", ""), e.get("where", ""), exp,
                     "" if got is None else f"{got:.4f}", tol, e["file"], err or ""))

    head = (f"# Rebuilt numbers against the paper\n\n"
            f"{n_ok} ok, {n_fail} failed, {n_drift} known drift, {n_skip} skipped (stage not run) of {len(rows)} checks"
            f" ({'fast run: point estimates only' if a.fast else 'full run'}). Reference values: `{Path(a.spec).name}`;"
            f" rebuilt folder: `{root.name}`.\n\n")
    lines = ["| status | check | paper prints | where | reference | rebuilt | tol | file |",
             "|---|---|---|---|---|---|---|---|"]
    for st, cid, paper, where, exp, got, tol, f, err in rows:
        mark = {"ok": "ok", "FAIL": "**FAIL**", "skipped": "skipped", "drift": "drift"}[st]
        lines.append(f"| {mark} | {cid} | {paper} | {where} | {exp:.4f} | {got or err} | {tol:g} | `{f}` |")
    notes = [f"- `{e['id']}`: {e['known_drift']}" for e in spec["checks"] if e.get("known_drift")]
    if notes:
        lines += ["", "Known drift (reported, does not fail the check):", ""] + notes
    report = head + "\n".join(lines) + "\n"
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write(report + "\n")
    print(head.strip())
    for st, cid, paper, _, exp, got, tol, f, err in rows:
        if st != "skipped":
            print(f"  {st:4} {cid:42} paper {paper:22} ref {exp:.4f} rebuilt {got or err}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())

"""Where LeanDojo lists the tactics of a nested ``have ... := by`` block.

    PYTHONPATH=src python -I scripts/have_trace_order.py --steps data/repro/pilot_steps.parquet \\
        --out results/robustness/have_trace_order

LeanDojo Benchmark 4 records, for each theorem, a list of traced tactics; ``markov_lean.data`` keeps that list in
the order given.  This check reads that order for steps whose tactic is a named ``have`` proved by a tactic block
(``have h : T := by tac ...``, on one line or several).  The step is recorded with its whole text.  For each such
step we look for the first *body step*: a later or earlier step of the same proof whose tactic text equals the
first tactic of the block and whose goal state does not yet hold the hypothesis ``h`` (inside the block ``h`` is
not yet in scope).  We count body steps that come right after the ``have``, later with other steps in between, or
before it, and ``have`` steps with no such body step (the first tactic may be printed differently, or the block
may not be traced).  No API call; the data are the pilot steps.

Outputs in ``--out``: ``summary.json`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

HAVE = re.compile(r"have\s+([^\s:(]+)[^\n]*?:=\s*by\b(.*)$", re.S)


def _norm(s: str) -> str:
    return " ".join(str(s).split())


def classify(steps: pd.DataFrame) -> dict:
    st = steps[steps["step"] >= 0].sort_values(["proof_id", "step"])
    out = {"inline": Counter(), "multiline": Counter()}
    gaps: list[int] = []
    for _, g in st.groupby("proof_id", sort=False):
        rows = g.to_dict("records")
        tacs = [_norm(r["tactic"]) for r in rows]
        for i, r in enumerate(rows):
            text = str(r["tactic"]).strip()
            m = HAVE.match(text)
            if not m:
                continue
            name, body = m.group(1), m.group(2)
            lines = [ln for ln in body.split("\n") if ln.strip()]
            if not lines:
                continue
            first = _norm(lines[0])
            kind = "multiline" if "\n" in text else "inline"
            hyp = re.compile(r"(^|\n)%s :" % re.escape(name))
            hits = [j for j in range(len(rows))
                    if j != i and tacs[j] == first and not hyp.search(str(rows[j]["state_before"]))]
            if not hits:
                out[kind]["no_body_step"] += 1
                continue
            after = [j for j in hits if j > i]
            if after and after[0] == i + 1:
                out[kind]["right_after"] += 1
            elif after:
                out[kind]["later"] += 1
                gaps.append(after[0] - i)
            else:
                out[kind]["before"] += 1
    s = {k: dict(v) for k, v in out.items()}
    tot = Counter()
    for v in out.values():
        tot.update(v)
    s["all"] = dict(tot)
    found = sum(tot[k] for k in ("right_after", "later", "before"))
    s["found"] = found
    s["share_later_of_found"] = tot["later"] / found if found else None
    s["median_gap_later"] = float(pd.Series(gaps).median()) if gaps else None
    return s


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--steps", type=Path, default=Path("data/repro/pilot_steps.parquet"))
    ap.add_argument("--out", type=Path, default=Path("results/robustness/have_trace_order"))
    a = ap.parse_args(argv)
    steps = pd.read_parquet(a.steps)
    s = classify(steps)
    s["steps"] = str(a.steps)
    s["proofs"] = int(steps.loc[steps["step"] >= 0, "proof_id"].nunique())
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "summary.json").write_text(json.dumps(s, indent=1) + "\n")
    al = s["all"]
    rep = ["# Where LeanDojo lists the tactics of a nested `have ... := by` block", "",
           f"Steps: {a.steps} ({s['proofs']} proofs). A body step is the first step whose tactic equals the block's first tactic and whose "
           "state does not yet hold the new hypothesis.", "",
           "| have steps | body right after | body later | body before | no body step found |", "|---|---|---|---|---|"]
    for k in ("inline", "multiline", "all"):
        v = s[k]
        rep.append(f"| {k} | {v.get('right_after', 0)} | {v.get('later', 0)} | {v.get('before', 0)} | "
                   f"{v.get('no_body_step', 0)} |")
    rep += ["", f"Of the {s['found']} `have` steps with a body step, {s['share_later_of_found']:.1%} have it later in "
            f"the trace with other steps in between (median {s['median_gap_later']:.0f} steps later).", ""]
    (a.out / "REPORT.md").write_text("\n".join(rep))
    print("\n".join(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())

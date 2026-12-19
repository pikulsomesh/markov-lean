"""Within-proof matched ratio of Haiku's whole-proof and goal-only labels on every Mathlib proof.

    PYTHONPATH=src python -m markov_lean.one_goal_wide_rho --out results/rebuild/one_goal_wide

Free: no API call, CPU only. Extends ``one_goal_wide_compare`` (transition structure) with the order measure of
Section 5: ``annotation_matrix.pair`` on the steps both labellings labelled, all 8,423 proofs of the pilot universe
(goal-text cells built once over every pilot step), paired percentile bootstrap over proofs. Goal-only labels are
Claude Haiku 5.5's ``#one_goal_bare`` requests (theorem name and statement hidden, one goal per request) from
``data/repro/claude_one_goal`` (2,114 proofs) and ``data/repro/claude_one_goal_wide`` (the other 6,309).

Rows: Haiku whole proof vs Haiku goal only; Sonnet whole proof vs Haiku goal only; consensus vs Haiku goal only;
Haiku whole proof vs Sonnet whole proof (yardstick: a second judge, same context). Writes ``rho.json`` and
``RHO.md`` in ``--out``.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd

from . import annotation_matrix as am

HAIKU = am.HAIKU
FILES = [Path("claude_one_goal") / "labels.parquet", Path("claude_one_goal_wide") / "labels.parquet"]


def goal_only_rows(paths: dict) -> pd.DataFrame | None:
    parts = [am.judge_rows(Path(paths["repro"]) / f, f"{HAIKU}#one_goal_bare") for f in FILES]
    parts = [p for p in parts if p is not None and not p.empty]
    return pd.concat(parts, ignore_index=True).drop_duplicates(am.KEY) if parts else None


def run(out: Path, B: int = 1000, seed: int = 0) -> list[dict]:
    t0 = time.time()
    paths = am.default_paths()
    pil = "pilot_judge_labels.parquet"
    sets = [
        am.LabelSet("haiku/A", "Haiku", "A", "pilot", am._pilot_col("haiku"), pil),
        am.LabelSet("sonnet/A", "Sonnet", "A", "pilot", am._pilot_col("sonnet"), pil),
        am.LabelSet("consensus/A", "Claude consensus", "A", "pilot", am._pilot_col("consensus"), pil),
        am.LabelSet("haiku/C-all", "Haiku", "C", "pilot", goal_only_rows, "claude_one_goal(_wide)/labels.parquet"),
    ]
    data = am.load_data(paths, sets)
    by = {s.key: s for s in data.sets}
    jobs = [("haiku/A", "haiku/C-all"), ("sonnet/A", "haiku/C-all"), ("consensus/A", "haiku/C-all"),
            ("haiku/A", "sonnet/A")]
    rows = []
    for a, b in jobs:
        r = am.pair(data, by[a], by[b], B, seed)
        rows.append(r)
        print(f"  {a} vs {b}: rho {r.get('rho_a'):.3f} / {r.get('rho_b'):.3f}, ratio {r.get('rho_ratio'):.3f} "
              f"{r.get('rho_ratio_ci')}, proofs {r.get('rho_proofs')}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "rho.json").write_text(json.dumps(rows, indent=1, default=float))

    def ci(v, c, d=3):
        return f"{v:.{d}f} [{c[0]:.{d}f}, {c[1]:.{d}f}]"

    lines = ["# Within-proof matched ratio, whole proof vs goal only, every Mathlib proof", "",
             f"Free, no API call. Command: `python -m markov_lean.one_goal_wide_rho --out {out}`. "
             f"Run time {time.time() - t0:.0f} s; {B} paired bootstrap resamples of proofs; cells: all three "
             "similarity measures (as Section 5).", "",
             "| a | b | steps | rho proofs | rho_wp a | rho_wp b | a / b | agreement | prevalence a - b |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['a']} | {r['b']} | {r['steps']:,} | {r['rho_proofs']:,} | {ci(r['rho_a'], r['rho_a_ci'])} "
                     f"| {ci(r['rho_b'], r['rho_b_ci'])} | {ci(r['rho_ratio'], r['rho_ratio_ci'])} "
                     f"| {ci(r['agreement'], r['agreement_ci'])} "
                     f"| {ci(r['prevalence_diff'], r['prevalence_diff_ci'])} |")
    (out / "RHO.md").write_text("\n".join(lines) + "\n")
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="results/rebuild/one_goal_wide")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(Path(a.out), a.boot, a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

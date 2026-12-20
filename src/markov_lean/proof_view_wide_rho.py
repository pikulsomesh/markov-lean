"""Whole proof in view, one step per request, on 2,000 random Mathlib proofs: order against the other readings.

    PYTHONPATH=src python -m markov_lean.proof_view_wide_rho --out results/rebuild/proof_view_wide

Free: no API call, CPU only. Claude Haiku 5.5 labelled 2,000 Mathlib proofs drawn uniformly at random from those
outside the 2,114-proof context sample (``claude_one_goal --design proof_view_wide``, 29,237 requests, $15.10
billed), each request showing the whole proof and asking for one step's area (judge ``#proof_view``). The same
proofs carry Haiku's whole-proof labels (every step in one answer) and its goal-only labels (one goal per request,
theorem name and statement hidden). ``annotation_matrix.pair`` gives the within-proof matched ratio of each pair on
the steps both label, with a paired percentile bootstrap over proofs. The *share of the gap* is how far the
one-step labels sit from the whole-proof labels toward the goal-only labels, on the steps all three label.
Writes ``rho.json`` and ``RHO.md``.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import annotation_matrix as am
from . import one_goal_wide_rho as w

JUDGE = f"{am.HAIKU}#proof_view"
FILE = Path("claude_proof_view_wide") / "labels.parquet"


def proof_view_rows(paths: dict) -> pd.DataFrame | None:
    return am.judge_rows(Path(paths["repro"]) / FILE, JUDGE)


def gap_share(pv: float, whole: float, goal: float) -> float:
    """Where ``pv`` sits between ``whole`` (0) and ``goal`` (1)."""
    return float((pv - whole) / (goal - whole)) if goal != whole else float("nan")


def run(out: Path, B: int = 1000, seed: int = 0) -> list[dict]:
    t0 = time.time()
    paths = am.default_paths()
    pil = "pilot_judge_labels.parquet"
    sets = [am.LabelSet("haiku/A", "Haiku", "A", "pilot", am._pilot_col("haiku"), pil),
            am.LabelSet("haiku/C-all", "Haiku", "C", "pilot", w.goal_only_rows, "goal only"),
            am.LabelSet("haiku/PV-wide", "Haiku", "PV", "pilot", proof_view_rows, str(FILE))]
    data = am.load_data(paths, sets)
    by = {s.key: s for s in data.sets}
    jobs = [("haiku/PV-wide", "haiku/A"), ("haiku/PV-wide", "haiku/C-all"), ("haiku/A", "haiku/C-all")]
    rows = [am.pair(data, by[a], by[b], B, seed) for a, b in jobs]
    share = gap_share(rows[0]["rho_a"], rows[0]["rho_b"], rows[1]["rho_b"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "rho.json").write_text(json.dumps({"pairs": rows, "gap_share": share}, indent=1, default=float))

    def ci(v, c, d=3):
        return f"{v:.{d}f} [{c[0]:.{d}f}, {c[1]:.{d}f}]"

    names = {"haiku/PV-wide": "whole proof, one step per request", "haiku/A": "whole proof, one answer",
             "haiku/C-all": "goal only"}
    lines = ["# Whole proof in view, one step per request, on 2,000 random Mathlib proofs", "",
             f"Free, no API call. Command: `python -m markov_lean.proof_view_wide_rho --out {out}`. Run time "
             f"{time.time() - t0:.0f} s; {B} paired bootstrap resamples of proofs; cells: all three similarity "
             "measures. Labels: data/repro/claude_proof_view_wide (29,237 requests, $15.10).", "",
             "| a | b | steps | proofs | rho_wp a | rho_wp b | a / b |", "|---|---|---|---|---|---|---|"]
    for (a, b), r in zip(jobs, rows):
        lines.append(f"| {names[a]} | {names[b]} | {r['steps']:,} | {r['rho_proofs']:,} "
                     f"| {ci(r['rho_a'], r['rho_a_ci'])} | {ci(r['rho_b'], r['rho_b_ci'])} "
                     f"| {ci(r['rho_ratio'], r['rho_ratio_ci'])} |")
    lines += ["", f"Share of the whole-proof to goal-only gap closed by asking one step per request: {share:.2f}."]
    (out / "RHO.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="results/rebuild/proof_view_wide")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(Path(a.out), a.boot, a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

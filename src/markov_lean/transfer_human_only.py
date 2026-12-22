"""Mathlib's switch matrix against a leave-one-out matrix built from human-written repositories only.

    PYTHONPATH=src python -m markov_lean.transfer_human_only --cases-root <case-labels checkout>/results \\
        --out results/rebuild/transfer_human_only

Free: no API call, CPU only. ``transfer`` scores each research repository's switches with Mathlib's switch matrix
and with a matrix estimated on the other five repositories (leave one project out), whose training set includes the
two AI-written parts. Here the projects are the four human-written repositories alone, so each one's leave-one-out
matrix is estimated on the other three human-written ones. Same models, smoothing (``--alpha``), tasks and joint
bootstrap over proofs as ``transfer.Transfer``. Writes ``differences.csv``, ``prediction.csv`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from . import transfer as tf


def run(mathlib_labels: str, mathlib_steps: str, cases_root: str, nim_root: str, out: str, n_boot: int = 1000,
        seed: int = 0, alpha: float = 1.0) -> dict:
    t0 = time.time()
    outp = Path(out)
    outp.mkdir(parents=True, exist_ok=True)
    corp = tf.corpora(mathlib_labels, mathlib_steps, cases_root, nim_root)
    areas = tf.codes()
    mseqs = corp[("mathlib", "Claude consensus")].seqs
    proj = {}
    for p in tf.HUMAN:
        c = corp.get((p, "Claude consensus"))
        if c is not None:
            proj[p] = c.filter(c.ntac >= 8).seqs
    groups = {"human": list(proj)}
    tr = tf.Transfer(mseqs, proj, groups, areas)
    pred, diff = tr.run(alpha, n_boot, seed)
    seen = {a for s in mseqs for a in s}
    proj_seen = {p: [s for s in ([x for x in q if x in seen] for q in seqs) if len(s) >= 2] for p, seqs in proj.items()}
    _, diff_seen = tf.Transfer(mseqs, proj_seen, groups, areas).run(alpha, n_boot, seed)
    pred.to_csv(outp / "prediction.csv", index=False)
    diff.to_csv(outp / "differences.csv", index=False)
    diff_seen.to_csv(outp / "differences_mathlib_areas.csv", index=False)

    def row(d, u):
        r = d[(d.unit == u) & (d.task == "switch") & (d.baseline == "lopo") & (d.metric == "logloss")].iloc[0]
        return f"{r.est:+.2f} [{r.lo:+.2f}, {r.hi:+.2f}]"

    lines = ["# Mathlib's switch matrix against human-written repositories only", "",
             f"Free, no API call. Command: `python -m markov_lean.transfer_human_only --out {out}`. {n_boot} joint "
             f"bootstrap resamples of proofs; alpha {alpha}. Run time {time.time() - t0:.0f} s.", "",
             "Mathlib log loss minus leave-one-out log loss, bits per switch (below 0: Mathlib predicts better); the "
             "leave-one-out matrix of each repository is estimated on the other human-written repositories only.", "",
             "| unit | all switches | areas Mathlib uses |", "|---|---|---|"]
    for u in list(proj) + ["human"]:
        lines.append(f"| {u} | {row(diff, u)} | {row(diff_seen, u)} |")
    (outp / "REPORT.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return {"diff": diff, "diff_seen": diff_seen}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mathlib-labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--mathlib-steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--cases-root", default="data/repro/case_labels/results")
    ap.add_argument("--nim-root", default="data/repro/case_labels")
    ap.add_argument("--out", default="results/rebuild/transfer_human_only")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--alpha", type=float, default=1.0)
    a = ap.parse_args(argv)
    run(a.mathlib_labels, a.mathlib_steps, a.cases_root, a.nim_root, a.out, a.n_boot, a.seed, a.alpha)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

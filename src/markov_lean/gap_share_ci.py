"""Intervals on the share of the whole-proof to goal-only gap that one step per request closes.

    PYTHONPATH=src python -m markov_lean.gap_share_ci --out results/rebuild/gap_share_ci

Free: no API call, CPU only, from label files already in the repository. On each sample, Haiku's three
labellings (whole proof with every step in one answer, whole proof with one step per request, and goal only) are
restricted to the steps all three label. One percentile bootstrap over proofs (one set of resampled proofs for all
three labellings) gives each labelling's within-proof matched ratio ``rho_wp`` (all three goal-similarity cells) and,
per draw, the share ``(rho_one_step - rho_whole) / (rho_goal - rho_whole)``. Two samples: 2,000 random Mathlib
proofs (``proof_view_wide_rho``) and the 1,826-proof stratified context sample (``haiku_proof_view_compare``).
Writes ``gap_share.json`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from . import annotation_matrix as am


def gap_share_boot(data: am.Data, whole: str, step: str, goal: str, B: int, seed: int) -> dict:
    st = data.st
    by = {s.key: s for s in data.sets}
    common = (st[whole].notna() & st[step].notna() & st[goal].notna()).to_numpy()
    u = by[step].universe
    rows_u = data.universes[u]
    st_u = st.iloc[rows_u].reset_index(drop=True)
    M = am.matrices(data, u, print)
    cu = common[rows_u]
    lab = {k: np.where(cu, st[k].to_numpy(object)[rows_u], None) for k in (whole, step, goal)}
    r0 = am.rho_parts(st_u, lab[whole], M, cells=("all3",), B=B, seed=seed)
    W = r0["W"]
    parts = {whole: r0}
    for k in (step, goal):
        parts[k] = am.rho_parts(st_u, lab[k], M, cells=("all3",), W=W)
        assert np.array_equal(parts[k]["rows"], r0["rows"]), k
    pt = {k: float(p["all3"]["ratio"]) for k, p in parts.items()}
    bs = {k: am._div(W @ p["all3"]["_A"], W @ p["all3"]["_F"]) for k, p in parts.items()}
    share = (pt[step] - pt[whole]) / (pt[goal] - pt[whole])
    share_b = (bs[step] - bs[whole]) / (bs[goal] - bs[whole])
    return {"proofs": int(r0["P"]), "steps": int(common.sum()), "B": B, "seed": seed,
            "rho": {k: {"ratio": pt[k], "ci": am.interval(bs[k])} for k in pt},
            "share": float(share), "share_ci": am.interval(share_b),
            "gap": float(pt[goal] - pt[whole]), "gap_ci": am.interval(bs[goal] - bs[whole])}


def random_sample(B: int, seed: int) -> dict:
    from . import proof_view_wide_rho as pv
    from . import one_goal_wide_rho as w
    sets = [am.LabelSet("haiku/A", "Haiku", "A", "pilot", am._pilot_col("haiku"), "pilot_judge_labels.parquet"),
            am.LabelSet("haiku/C-all", "Haiku", "C", "pilot", w.goal_only_rows, "goal only"),
            am.LabelSet("haiku/PV-wide", "Haiku", "PV", "pilot", pv.proof_view_rows, str(pv.FILE))]
    data = am.load_data(am.default_paths(), sets)
    return gap_share_boot(data, "haiku/A", "haiku/PV-wide", "haiku/C-all", B, seed)


def stratified_sample(B: int, seed: int) -> dict:
    import pandas as pd
    from . import haiku_proof_view_compare as H
    labels_path = Path(H.RUN) / "labels.parquet"
    labels = pd.read_parquet(labels_path)
    labels = labels.assign(proof_id=labels["proof_id"].astype(str))
    keep = H.covered_proofs(labels, H.dropped_proofs(Path(H.RUN)))
    sets = [s for s in H.label_sets(keep, labels_path) if s.key in ("proof_view", "whole", "goal")]
    data = am.load_data(am.default_paths(), sets)
    return gap_share_boot(data, "whole", "proof_view", "goal", B, seed)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/rebuild/gap_share_ci")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    res = {"random_2000": random_sample(a.n_boot, a.seed), "stratified_1826": stratified_sample(a.n_boot, a.seed)}
    (out / "gap_share.json").write_text(json.dumps(res, indent=1, default=float))

    def ci(v, c, d=3):
        return f"{v:.{d}f} [{c[0]:.{d}f}, {c[1]:.{d}f}]"

    lines = ["# Share of the whole-proof to goal-only gap closed by one step per request", "",
             f"Command: `PYTHONPATH=src python -m markov_lean.gap_share_ci --out {out} --n-boot {a.n_boot} "
             f"--seed {a.seed}`. No API call. One percentile bootstrap over proofs for all three labellings; "
             "steps all three label; all three goal-similarity cells.", "",
             "| sample | proofs | steps | whole proof, one answer | one step per request | goal only | gap | share |",
             "|---|---|---|---|---|---|---|---|"]
    for name, r in res.items():
        k = list(r["rho"])
        lines.append(f"| {name} | {r['proofs']:,} | {r['steps']:,} | " + " | ".join(
            ci(r["rho"][x]["ratio"], r["rho"][x]["ci"]) for x in k) +
            f" | {ci(r['gap'], r['gap_ci'])} | {ci(r['share'], r['share_ci'], 2)} |")
    (out / "REPORT.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

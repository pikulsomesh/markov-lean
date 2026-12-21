"""Human agreement on the 200 blinded goals, weighted to the population of adjacent moves.

    PYTHONPATH=src python -m markov_lean.blind_weighted --out results/rebuild/blind_weighted

Free: no API call, from files already in the repository. The blinded design draws 50 adjacent pairs where the
judges' consensus switches area (stratum A1, 9,069 of 83,269 moves) and 50 where it stays (A0, 74,200), so a plain
mean over the 200 goals gives switches about eight times their weight. Here each goal is weighted by its stratum's
share of adjacent moves (A1 0.109, A0 0.891), and a bootstrap that resamples pairs within each stratum gives 95%
percentile intervals. Each human (the first expert, rater R1) is compared with the judges' consensus labels (whole
proof, one answer), with Haiku's goal-only labels (theorem name and statement hidden), and, where the goal lies in a
proof that run covered, with Haiku's one-step-per-request labels (whole proof in view; the 2,000 random proofs and the
1,826 stratified proofs together). Writes ``summary.json`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import annotation_matrix as am
from . import second_raters as SR

DIR = SR.DIR


def item_steps(d: Path = DIR) -> pd.DataFrame:
    units = pd.read_csv(d / "design.csv", dtype=str)
    rows = []
    for u in units.itertuples():
        for s in ("i", "j"):
            rows.append({"unit": u.unit, "stratum": u.stratum, "item": getattr(u, f"item_{s}"),
                         "proof_id": u.proof_id, "step": int(getattr(u, f"step_{s}")),
                         "consensus": SR._code(getattr(u, f"consensus_{s}"))})
    return pd.DataFrame(rows)


def haiku_sources(steps: pd.DataFrame) -> dict[str, pd.Series]:
    from . import haiku_proof_view_compare as H
    from . import one_goal_wide_rho as W
    from . import proof_view_wide_rho as PV
    paths = am.default_paths()
    key = steps.set_index(["proof_id", "step"]).index
    out = {}
    g = W.goal_only_rows(paths)
    out["haiku_goal_only"] = g.set_index(["proof_id", "step"])["area"].reindex(key)
    pv = [PV.proof_view_rows(paths), am.judge_rows(Path(H.RUN) / "labels.parquet", H.JUDGE)]
    pv = pd.concat([p for p in pv if p is not None], ignore_index=True).drop_duplicates(am.KEY)
    out["haiku_one_step"] = pv.set_index(["proof_id", "step"])["area"].reindex(key)
    return {k: pd.Series(v.to_numpy(object), index=steps["item"]) for k, v in out.items()}


def weighted(agree: np.ndarray, valid: np.ndarray, steps: pd.DataFrame, w: dict, B: int, rng) -> dict:
    """Stratum-weighted agreement with a bootstrap over pairs within each stratum."""
    res = {"n": int(valid.sum())}
    per, boots = {}, []
    for h in ("A1", "A0"):
        m = (steps["stratum"] == h).to_numpy() & valid
        per[h] = {"n": int(m.sum()), "p": float(agree[m].mean()) if m.any() else float("nan")}
    res["by_stratum"] = per
    res["weighted"] = float(sum(w[h] * per[h]["p"] for h in w))
    units = {h: steps.loc[steps["stratum"] == h, "unit"].unique() for h in w}
    by_unit = {u: np.flatnonzero((steps["unit"] == u).to_numpy() & valid) for u in steps["unit"].unique()}
    for _ in range(B):
        v = 0.0
        for h in w:
            us = rng.choice(units[h], size=len(units[h]), replace=True)
            idx = np.concatenate([by_unit[u] for u in us])
            v += w[h] * (agree[idx].mean() if len(idx) else np.nan)
        boots.append(v)
    res["weighted_ci"] = am.interval(np.array(boots))
    return res


def run(out: Path, B: int = 5000, seed: int = 0) -> dict:
    steps = item_steps()
    design = json.loads((DIR / "design.json").read_text())
    N = {h: int(design["strata"][h]["N"]) for h in ("A1", "A0")}
    w = {h: N[h] / sum(N.values()) for h in N}
    items = SR.kit_items(DIR / "items.json")
    raters, _ = SR.read_raters(DIR / "second_raters", items)
    humans = {f"rater {r}": SR.label_series(t)["area"].reindex(steps["item"]) for r, t in sorted(raters.items())}
    e = pd.read_csv(DIR / "labels.csv", dtype={"item": str, "msc": str})[["item", "msc", "unsure", "skip"]]
    e["msc"] = e.msc.fillna("")
    humans = {"first expert": SR.label_series(e)["area"].reindex(steps["item"]), **humans}
    others = {"consensus (whole proof, one answer)": pd.Series(steps["consensus"].to_numpy(object), index=steps["item"]),
              **haiku_sources(steps)}
    norm = lambda s: s.map(lambda x: None if x is None or pd.isna(x) else str(x)[:2], na_action=None)
    rng = np.random.default_rng(seed)
    res = {"weights": w, "N": N, "B": B, "seed": seed, "pairs": []}
    srcs = {**humans, **others}
    names = list(humans) + list(others)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if a not in humans and b not in humans:
                continue
            x, y = norm(srcs[a]).to_numpy(object), norm(srcs[b]).to_numpy(object)
            valid = pd.notna(x) & pd.notna(y)
            agree = np.array([p == q for p, q in zip(x, y)], dtype=float)
            r = weighted(agree, valid, steps, w, B, rng)
            r.update({"a": a, "b": b, "unweighted": float(agree[valid].mean())})
            res["pairs"].append(r)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(res, indent=1, default=float))
    L = ["# Human agreement on the blinded goals, weighted to adjacent moves", "",
         f"Command: `PYTHONPATH=src python -m markov_lean.blind_weighted --out {out}`. No API call. Weights: judge "
         f"switches {w['A1']:.3f}, stays {w['A0']:.3f} of {sum(N.values()):,} adjacent moves; 95% percentile "
         f"bootstrap over pairs within each stratum ({B} resamples, seed {seed}). Agreement is on the two-digit area; "
         "it is not accuracy against a true label.", "",
         "| a | b | goals | at judge switches | at judge stays | plain mean | weighted |", "|---|---|---|---|---|---|---|"]
    for r in res["pairs"]:
        s = r["by_stratum"]
        L.append(f"| {r['a']} | {r['b']} | {r['n']} | {s['A1']['p']:.3f} ({s['A1']['n']}) | {s['A0']['p']:.3f} "
                 f"({s['A0']['n']}) | {r['unweighted']:.3f} | {r['weighted']:.3f} [{r['weighted_ci'][0]:.3f}, "
                 f"{r['weighted_ci'][1]:.3f}] |")
    (out / "REPORT.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/rebuild/blind_weighted")
    ap.add_argument("--n-boot", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(Path(a.out), a.n_boot, a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

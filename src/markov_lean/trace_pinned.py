"""The trace's no-order range with the label-error settings pinned by the trace-adjacent pairs that are not tree
edges.  A sensitivity analysis (partial identification), not a test.

    PYTHONPATH=src python -m markov_lean.trace_pinned --out results/reframe/trace_pinned --extra-reps 2000 --jobs 4

No API call; existing labels only.  Run after ``python -m markov_lean.tree_no_order`` (it reads that run's
``reps.csv.gz`` and ``summary.json``).

**Why.**  ``no_order_null`` and ``tree_no_order`` give a no-order range for the trace ratio ``rho_wp`` by stacking
the measured ranges of three label-error quantities: the error share ``eps``, the continuation of error runs
``pi`` and the off-by-one shifts ``early`` and ``late``.  Their strongest setting puts every quantity at the end of
its range at once (0.745).  Those ranges come from separate measurements, so they do not say which combinations the
labels themselves allow.

**Pinning.**  Trace-adjacent pairs that are not edges of the goal tree (relation ``F`` of ``tree_edges``) are read
in the same proofs and cells.  In the simulation, label errors and shifts lower their ratio almost one for one with
the trace ratio (the correlation over the drawn replicates is reported), while the observed ratio on these pairs is
close to 1.  So the observed ``F`` ratio says how much error and shift the labels can carry.  Each ``drawn``
replicate (``eps`` and ``pi`` uniform over their measured ranges, a shift direction with probability 1/2 and its
share uniform up to the open bound) is kept when its simulated ``F`` ratio falls inside the observed ``F`` ratio's
95% interval (``band``), or inside that interval widened by half its width on each side (``wide``); a third reading
weights every drawn replicate by a normal likelihood of the observed ``F`` ratio given the simulated one, with
standard deviation the observed interval's half width over 1.96 (``weighted``).  The trace, tree-edge and sibling
ratios of the kept (or weighted) replicates give the pinned no-order range.

**What this assumes.**  That the trace-adjacent pairs that are not tree edges carry no order of their own beyond
label errors.  If a real order effect lowered their ratio too, the labels carry less error than the pinning allows
and the no-order range would sit closer to 1; only a process that raised that ratio above its no-order value would
make the pinned range too narrow.

Outputs in ``--out``: ``REPORT.md``, ``summary.json`` and, with ``--extra-reps``, ``extra_reps.csv.gz`` (the added
drawn replicates, seed ``--seed``, which must differ from the tree_no_order run's seed). A later run without
``--extra-reps`` reuses that file.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import confound_sim as cs

DEFAULT_TREE = "results/reframe/tree_no_order"
DEFAULT_OUT = "results/reframe/trace_pinned"
STATS = ("trace", "edge", "sib", "trace_nonedge")
STAT_NAME = {"trace": "trace rho_wp (adjacent against 3 to 10 positions apart)",
             "edge": "tree edges (A and B)", "sib": "siblings (C)",
             "trace_nonedge": "trace-adjacent, not a tree edge (F)"}
PARAMS = ("eps", "pi", "early", "late")
RULES = ("band", "wide", "weighted")
Q = (0.025, 0.5, 0.975)


def wquantile(x: np.ndarray, w: np.ndarray, q) -> np.ndarray:
    """Weighted quantiles (inverse of the weighted empirical distribution, midpoint rule)."""
    x, w = np.asarray(x, float), np.asarray(w, float)
    o = np.argsort(x)
    x, w = x[o], w[o]
    c = (np.cumsum(w) - 0.5 * w) / w.sum()
    return np.interp(np.atleast_1d(q), c, x)


def weights(f_sim: np.ndarray, obs: dict, rule: str) -> np.ndarray:
    lo, hi = obs["ci"]
    if rule == "band":
        return ((f_sim >= lo) & (f_sim <= hi)).astype(float)
    if rule == "wide":
        h = (hi - lo) / 2
        return ((f_sim >= lo - h) & (f_sim <= hi + h)).astype(float)
    if rule == "weighted":
        sd = (hi - lo) / 2 / 1.96
        return np.exp(-0.5 * ((f_sim - obs["value"]) / sd) ** 2)
    raise ValueError(rule)


def effective_n(w: np.ndarray) -> float:
    return float(w.sum() ** 2 / (w ** 2).sum()) if w.sum() > 0 else 0.0


def pin(D: pd.DataFrame, obs: dict, rule: str) -> dict:
    """The pinned no-order summaries for one rule over the drawn replicates D (all labellers pooled and each)."""
    out = {}
    for name, g in [("all", D)] + [(c, D[D.content == c]) for c in cs.CONTENTS]:
        if g.empty:
            continue
        w = weights(g.trace_nonedge.to_numpy(), obs["trace_nonedge"], rule)
        r = {"drawn": int(len(g)), "kept": int((w > 0.5).sum()) if rule != "weighted" else None,
             "effective_n": effective_n(w)}
        if w.sum() == 0:
            out[name] = r
            continue
        for s in STATS:
            v = g[s].to_numpy()
            r[s] = {"q": [float(x) for x in wquantile(v, w, Q)], "mean": float(np.average(v, weights=w)),
                    "min": float(v[w > 1e-3].min()) if (w > 1e-3).any() else None,
                    "max": float(v[w > 1e-3].max()) if (w > 1e-3).any() else None,
                    "share_at_or_below_obs": float(np.average(v <= obs[s]["value"], weights=w))}
        for p in PARAMS:
            r[p] = [float(x) for x in wquantile(g[p].to_numpy(), w, Q)]
        r["shift_total_975"] = float(wquantile((g.early + g.late).to_numpy(), w, 0.975)[0])
        out[name] = r
    return out


def gap_share(null_mean: float, obs: float) -> float:
    """Share of the observed gap below 1 that the no-order mean accounts for."""
    return float((1 - null_mean) / (1 - obs)) if obs < 1 else float("nan")


def extra_drawn(reps: int, seed: int, jobs: int, tree_dir: Path, log=print) -> pd.DataFrame:
    """More ``drawn`` replicates with tree_no_order's own simulation (same inputs and calibration)."""
    from . import goal_tree as gt
    from . import no_order_null as nn
    from . import tree_no_order as tno
    st = tno.load(gt.DEFAULT_LABELS, gt.DEFAULT_STEPS)
    T = gt.build_tree(st, log)
    E = cs.prepare(st, seed=0, log=log)            # same content inputs as the tree_no_order run (seed 0)
    setup = tno.Setup(st, T, E, 1, 0, log)
    Sep = json.loads((Path(nn.DEFAULT_OUT) / "summary.json").read_text())
    align = json.loads(Path(nn.DEFAULT_ALIGNMENT).read_text())
    cal = nn.calibration(Sep, align, pd.read_csv(nn.DEFAULT_GOLD))["claude"]
    table = nn.start_table(E.pos)
    tasks = [("drawn", c, r, seed) for c in cs.CONTENTS for r in range(reps)]
    log(f"{len(tasks)} extra drawn replicates (seed {seed})")
    return tno.run_reps(setup, cal, table, tasks, jobs, log)


def _f(x, d=3):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def markdown(S: dict) -> str:
    obs = S["observed"]
    L = ["# Trace no-order range with the error settings pinned by non-tree-edge pairs", "",
         "A sensitivity analysis: the drawn replicates of the calibrated no-order simulation (`tree_no_order`), kept "
         "or weighted by how well their trace-adjacent pairs that are not tree edges (F) match the observed ratio on "
         "those pairs. No API call; existing labels only.", "",
         f"Command: `{S['command']}`", "",
         f"Drawn replicates: {S['n_drawn']} ({S['n_extra']} added here). Correlation of the F ratio with the trace "
         f"ratio over drawn replicates: {_f(S['corr_f_trace'])}; with the tree-edge ratio: {_f(S['corr_f_edge'])}.", "",
         "Observed (consensus labels): " + "; ".join(
             f"{STAT_NAME[s]} {_f(obs[s]['value'])} [{_f(obs[s]['ci'][0])}, {_f(obs[s]['ci'][1])}]" for s in STATS), "",
         "Unpinned (all drawn replicates, three labellers pooled): trace "
         f"{_f(S['unpinned']['trace'][0])} to {_f(S['unpinned']['trace'][2])} (2.5% to 97.5%), median "
         f"{_f(S['unpinned']['trace'][1])}; strongest setting mean {_f(S['strongest_trace'])}.", "",
         "## Pinned ranges (three labellers pooled)", "",
         "| rule | kept / effective n | trace 2.5% to 97.5% (median) | share at or below observed trace | tree edges "
         "2.5% to 97.5% | siblings 2.5% to 97.5% | eps 95% | pi 95% | early + late shift, 97.5% |",
         "|---|---|---|---|---|---|---|---|---|"]
    for rule in RULES:
        a = S["pinned"][rule]["all"]
        if "trace" not in a:
            L.append(f"| {rule} | 0 | none kept | | | | | | |")
            continue
        kept = f"{a['kept']}" if a["kept"] is not None else "weights"
        L.append(f"| {rule} | {kept} / {a['effective_n']:.0f} | {_f(a['trace']['q'][0])} to {_f(a['trace']['q'][2])} "
                 f"({_f(a['trace']['q'][1])}) | {_f(a['trace']['share_at_or_below_obs'])} | "
                 f"{_f(a['edge']['q'][0])} to {_f(a['edge']['q'][2])} | {_f(a['sib']['q'][0])} to "
                 f"{_f(a['sib']['q'][2])} | {_f(a['eps'][0])} to {_f(a['eps'][2])} | {_f(a['pi'][0])} to "
                 f"{_f(a['pi'][2])} | {_f(a['shift_total_975'])} |")
    L += ["", "## By labeller (rule band)", "",
          "| labeller | kept | trace 2.5% to 97.5% (median) | lowest kept trace | tree edges 2.5% to 97.5% |",
          "|---|---|---|---|---|"]
    for c in cs.CONTENTS:
        a = S["pinned"]["band"].get(c, {})
        if "trace" not in a:
            continue
        L.append(f"| {c} | {a['kept']} | {_f(a['trace']['q'][0])} to {_f(a['trace']['q'][2])} "
                 f"({_f(a['trace']['q'][1])}) | {_f(a['trace']['min'])} | {_f(a['edge']['q'][0])} to "
                 f"{_f(a['edge']['q'][2])} |")
    if "gap_share_band" in S:
        L += ["", f"Share of the observed trace gap below 1 that the band-pinned no-order mean accounts for: "
                  f"{_f(S['gap_share_band'], 2)}."]
    L += ["", "## Reading", ""] + [f"- {n}" for n in S["notes"]]
    return "\n".join(L) + "\n"


def run(tree_dir=DEFAULT_TREE, out=DEFAULT_OUT, *, extra_reps: int = 0, seed: int = 1, jobs: int = 1,
        log=print) -> dict:
    t0 = time.time()
    tree_dir, out = Path(tree_dir), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    T = json.loads((tree_dir / "summary.json").read_text())
    if extra_reps and seed == T.get("seed", 0):
        raise SystemExit("--seed must differ from the tree_no_order run's seed")
    obs = T["observed"]
    R = pd.read_csv(tree_dir / "reps.csv.gz")
    D = R[R.setting == "drawn"].copy()
    n_extra = 0
    if extra_reps:
        X = extra_drawn(extra_reps, seed, jobs, tree_dir, log)
        X.to_csv(out / "extra_reps.csv.gz", index=False)
        n_extra = len(X)
        D = pd.concat([D, X[D.columns]], ignore_index=True)
    elif (out / "extra_reps.csv.gz").exists():          # reuse the replicates an earlier run added
        X = pd.read_csv(out / "extra_reps.csv.gz")
        n_extra = len(X)
        D = pd.concat([D, X[D.columns]], ignore_index=True)
    strongest = R[R.setting == "strongest"]
    S = {"command": f"PYTHONPATH=src python -m markov_lean.trace_pinned --tree {tree_dir} --out {out} "
                    f"--extra-reps {extra_reps} --seed {seed} --jobs {jobs}",
         "tree_no_order": str(tree_dir), "seed": seed, "n_drawn": int(len(D)), "n_extra": n_extra,
         "observed": obs,
         "corr_f_trace": float(np.corrcoef(D.trace_nonedge, D.trace)[0, 1]),
         "corr_f_edge": float(np.corrcoef(D.trace_nonedge, D.edge)[0, 1]),
         "unpinned": {s: [float(x) for x in D[s].quantile(Q)] for s in STATS},
         "strongest_trace": float(strongest.trace.mean()) if len(strongest) else None,
         "pinned": {rule: pin(D, obs, rule) for rule in RULES}}
    band = S["pinned"]["band"]["all"]
    if "trace" in band:
        S["gap_share_band"] = gap_share(band["trace"]["mean"], obs["trace"]["value"])
    S["notes"] = [
        "In the simulation the F ratio and the trace ratio move together (correlation above), so the observed F "
        "ratio near 1 limits how much error and shift the labels can carry.",
        "Assumes F pairs carry no order beyond label errors. A real order effect that lowered F would mean less "
        "error and a no-order range closer to 1; only a process that raised F would make this range too narrow.",
        "Errors and shifts are laid along the printed trace, as in no_order_null and tree_no_order. Error runs that "
        "follow the goal tree (carry-forward from a goal to the goals it produces) would lower tree edges and the "
        "trace without lowering F, so this pinning does not cover them; error_persistence measures that kind of "
        "persistence elsewhere (error_persistence), not here.",
        "gap_share_band: share of the observed trace gap below 1 that the band-pinned no-order mean accounts for.",
    ]
    S["seconds"] = time.time() - t0
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    log(f"wrote {out} ({S['seconds']:.0f}s)")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tree", default=DEFAULT_TREE)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--extra-reps", type=int, default=0, help="extra drawn replicates per labeller")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    run(a.tree, a.out, extra_reps=a.extra_reps, seed=a.seed, jobs=a.jobs)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""A no-order range for goal-tree relations: the calibrated label-error simulation of ``no_order_null``, read on
tree edges, siblings and trace neighbours that are not tree edges.  A sensitivity analysis, not a test.

    PYTHONPATH=src python -m markov_lean.tree_no_order --out results/reframe/tree_no_order --reps 300 --jobs 4

No API call; existing labels only.  Inputs: the pilot labels and steps (``data/repro``), the calibration of
``no_order_null`` (``results/error_persistence/summary.json``, ``results/robustness/label_alignment/summary.json``,
``results/gold_by_source/accuracy_by_source.csv``).

**Model** (unchanged from ``no_order_null``): every consensus-labelled step of the real pilot proofs takes the area
that one of ``confound_sim``'s three goal-only labellers gives its goal alone (``sampled``, ``argmax``,
``target``); error runs of share ``eps`` and continuation ``pi`` are laid along the trace (``error_persistence``);
then off-by-one shifts (a label taking the next or previous labelled step's label in the trace, shares ``early``
and ``late``).  The calibration settings are ``no_order_null``'s (``weakest``, ``central``, ``strongest``,
``drawn`` and the central setting split into ``errors_only`` and ``shift_only``), with the Claude consensus's
measured ranges.

**Statistics.**  On each simulated labelling, the matched ratios of ``tree_edges`` on the same goal trees, pairs
and goal-similarity cells: tree edges (``A+B``), siblings (``C``) and trace-adjacent pairs that are not tree edges
(``F``), each against the pairs 3 to 10 tree edges apart in the same proof and cell; and the trace ratio
``rho_wp`` (adjacent against 3 to 10 positions apart) on the same cells, as a check against ``no_order_null``.
The observed values are recomputed from the consensus labels with the same code.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``cells.csv`` (one row per labeller and setting) and
``reps.csv.gz`` (one row per replicate).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import confound as cf
from . import confound_sim as cs
from . import goal_tree as gt
from . import no_order_null as nn
from . import tree_edges as te
from .context_free import interval, proof_bootstrap
from .goal_focus import load

DEFAULT_OUT = "results/reframe/tree_no_order"
STATS = (("edge", "tree edges (A and B)"), ("sib", "siblings (C)"), ("trace_nonedge", "trace-adjacent, not a tree "
         "edge (F)"), ("trace", "trace rho_wp (adjacent against 3 to 10 positions apart)"))
SETTINGS = nn.SETTINGS + nn.DECOMP


class Setup:
    """The real tree pairs and cells, the simulation inputs of ``confound_sim.prepare`` on the same steps, and a
    ``tree_edges.Matched`` per statistic."""

    def __init__(self, st: pd.DataFrame, T: pd.DataFrame, E, n_boot: int, seed: int, log=print):
        LT = gt.LabelledTree(T, st.consensus.to_numpy(object))
        if not np.array_equal(LT.rows, E.pr.rows):
            raise ValueError("the labelled tree and the simulation inputs must cover the same labelled steps")
        depth, _ = te.depth_and_size(LT)
        i, j, d, sib, lag, tr = gt.union_pairs(LT)
        M = cf.build_matrices(st, log)
        content = gt.Content(M).fit(LT.rows[i[tr]], LT.rows[j[tr]])
        cell = content.cells(LT.rows[i], LT.rows[j], own_edges=False)
        proof = LT.pidx[i]
        m = te.pair_types(LT, i, j, d, sib, lag, tr, depth)
        tf = tr & (lag >= gt.FAR_MIN)
        masks = {"edge": (m["edge"], m["far"]), "sib": (m["C"], m["far"]), "trace_nonedge": (m["F"], m["far"]),
                 "trace": (tr & (lag == 1), tf)}
        self.stats = {}
        for k, (a, f) in masks.items():
            ia, jf = np.flatnonzero(a), np.flatnonzero(f)
            self.stats[k] = te.Matched(i[ia], j[ia], i[jf], j[jf], cell[ia], cell[jf], proof[ia], proof[jf], LT.P)
        self.P, self.y, self.E = LT.P, E.yreal, E
        self.W = proof_bootstrap(LT.P, n_boot, seed)
        self.counts = {"labelled_steps": int(len(LT.rows)), "proofs": int(LT.P),
                       **{f"matched_{k}": int(s.n_matched) for k, s in self.stats.items()}}

    def ratios(self, y: np.ndarray) -> dict:
        out = {}
        for k, s in self.stats.items():
            A, F = s.parts(y)
            out[k] = float(A.sum() / F.sum()) if F.sum() > 0 else float("nan")
        return out

    def observed(self) -> dict:
        out = {}
        for k, s in self.stats.items():
            A, F = s.parts(self.y)
            out[k] = {"value": float(A.sum() / F.sum()), "ci": interval(te.boot_ratio(self.W, A, F))}
        return out


_SET, _CAL, _TABLE = None, None, None


def _job(args):
    setting, content, rep, seed = args
    sd = int(np.random.SeedSequence([seed, SETTINGS.index(setting) if setting in SETTINGS else 99,
                                     cs.CONTENTS.index(content), rep]).generate_state(1)[0])
    if setting == "none":
        par = {"eps": 0.0, "pi": 0.0, "early": 0.0, "late": 0.0}
    elif setting == "drawn":
        par = nn.draw_setting(_CAL, np.random.default_rng([sd, 2]))
    else:
        par = nn.fixed_setting(_CAL, setting)
    s = nn.interp_start(_TABLE, par["eps"], par["pi"]) if par["eps"] > 0 else 0.0
    rng = np.random.default_rng([sd, 1])
    X, _ = nn.ep.simulate(_SET.E, content, (0.0,), par["eps"], par["pi"], s, sd)
    y = nn.shift_labels(X[0], _SET.E.pos, par["early"], par["late"], rng)
    return {"setting": setting, "content": content, "rep": rep, **par, "s": s, **_SET.ratios(y)}


def tasks_for(reps: int, seed: int) -> list[tuple]:
    t = [("none", c, r, seed) for c in cs.CONTENTS for r in range(1 if c in cs.DETERMINISTIC else reps)]
    return t + [(s, c, r, seed) for s in SETTINGS for c in cs.CONTENTS for r in range(reps)]


def run_reps(setup: Setup, cal: dict, table: np.ndarray, tasks, jobs: int, log=print) -> pd.DataFrame:
    global _SET, _CAL, _TABLE
    _SET, _CAL, _TABLE = setup, cal, table
    rows, t0 = [], time.time()
    if jobs > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(jobs) as pool:
            it = pool.imap_unordered(_job, tasks, chunksize=8)
            for k, r in enumerate(it, 1):
                rows.append(r)
                if k % 500 == 0 or k == len(tasks):
                    log(f"  {k}/{len(tasks)} replicates ({time.time() - t0:.0f}s)")
    else:
        for k, t in enumerate(tasks, 1):
            rows.append(_job(t))
            if k % 500 == 0 or k == len(tasks):
                log(f"  {k}/{len(tasks)} replicates ({time.time() - t0:.0f}s)")
    return pd.DataFrame(rows).sort_values(["setting", "content", "rep"]).reset_index(drop=True)


def cell_summary(R: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (s, c), d in R.groupby(["setting", "content"], sort=False):
        row = {"setting": s, "content": c, "reps": len(d)}
        for k in ("eps", "pi", "early", "late"):
            row[k] = float(d[k].mean())
        for k, _ in STATS:
            v = d[k].to_numpy(float)
            v = v[np.isfinite(v)]
            row[f"{k}_mean"] = float(v.mean())
            row[f"{k}_q025"], row[f"{k}_q975"] = float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))
        rows.append(row)
    return pd.DataFrame(rows)


def ranges(C: pd.DataFrame, obs: dict, R: pd.DataFrame) -> dict:
    """Per statistic: the central means (over labellers), the drawn setting's 2.5% to 97.5% span and means, the
    full range (lowest 2.5% to highest 97.5% quantile over labellers and the four settings) and the share of drawn
    replicates at or below the observed value."""
    out = {}
    four = C[C.setting.isin(nn.SETTINGS)]
    for k, _ in STATS:
        cen = C[C.setting == "central"]
        dr = C[C.setting == "drawn"]
        st = C[C.setting == "strongest"]
        wk = C[C.setting == "weakest"]
        o = obs[k]["value"]
        pos = [float((R[(R.setting == "drawn") & (R.content == c)][k] <= o).mean()) for c in cs.CONTENTS]
        out[k] = {"observed": o, "observed_ci": obs[k]["ci"],
                  "central_mean": [float(cen[f"{k}_mean"].min()), float(cen[f"{k}_mean"].max())],
                  "drawn_mean": [float(dr[f"{k}_mean"].min()), float(dr[f"{k}_mean"].max())],
                  "drawn_span": [float(dr[f"{k}_q025"].min()), float(dr[f"{k}_q975"].max())],
                  "strongest_mean": [float(st[f"{k}_mean"].min()), float(st[f"{k}_mean"].max())],
                  "weakest_mean": [float(wk[f"{k}_mean"].min()), float(wk[f"{k}_mean"].max())],
                  "range": [float(four[f"{k}_q025"].min()), float(four[f"{k}_q975"].max())],
                  "position_drawn": [min(pos), max(pos)]}
    return out


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def markdown(S: dict) -> str:
    cal = S["calibration"]
    L = ["# No-order range for goal-tree relations", "",
         "The calibrated no-order simulation of `no_order_null` (goal-only content, error runs along the trace, "
         "off-by-one shifts; Claude consensus calibration), read on the goal-tree relations of `tree_edges` with the "
         "same trees, pairs and cells. A sensitivity analysis: it asks how far label errors at measured rates can "
         "move each ratio below 1 with no order effect. No API call; existing labels only.", "",
         f"Command: `{S['command']}`", "",
         f"{S['counts']['labelled_steps']} consensus-labelled steps in {S['counts']['proofs']} proofs. "
         f"{S['reps']} replicates per labeller and setting (one for the deterministic labellers without errors), "
         f"seed {S['seed']}; {S['n_boot']} bootstrap resamples over proofs for the observed intervals; "
         f"{S['seconds']:.0f} s.", "",
         f"Calibration: error share central {_f(cal['eps']['central'], 4)}, range {_f(cal['eps']['lo'])} to "
         f"{_f(cal['eps']['hi'])}; persistence pi central {_f(cal['pi']['central'])}, range 0 to "
         f"{_f(cal['pi']['hi'])}; off-by-one shift central {_f(cal['shift']['early_point'])} early, open up to "
         f"{_f(cal['shift']['early_max'])} early or {_f(cal['shift']['late_max'])} late.", "",
         "## Summary", "",
         "| statistic | observed [95%] | central mean | drawn mean | drawn 2.5% to 97.5% | strongest mean | "
         "full range | drawn reps at or below observed |", "|---|---|---|---|---|---|---|---|"]
    for k, name in STATS:
        r = S["ranges"][k]
        L.append(f"| {name} | {_f(r['observed'])} [{_f(r['observed_ci'][0])}, {_f(r['observed_ci'][1])}] | "
                 f"{_f(r['central_mean'][0])} to {_f(r['central_mean'][1])} | {_f(r['drawn_mean'][0])} to "
                 f"{_f(r['drawn_mean'][1])} | {_f(r['drawn_span'][0])} to {_f(r['drawn_span'][1])} | "
                 f"{_f(r['strongest_mean'][0])} to {_f(r['strongest_mean'][1])} | {_f(r['range'][0])} to "
                 f"{_f(r['range'][1])} | {_f(r['position_drawn'][0])} to {_f(r['position_drawn'][1])} |")
    L += ["", "Central: point estimates; drawn: eps and pi uniform over their ranges, a shift direction w.p. 1/2 and "
          "its share uniform up to the open bound; strongest: highest error share, highest pi, largest open early "
          "shift; full range: lowest 2.5% to highest 97.5% quantile over the three labellers and the four settings "
          "(weakest, central, strongest, drawn).", "",
          "## By labeller and setting", "",
          "| setting | labeller | eps | pi | early / late | " + " | ".join(n for _, n in STATS) + " |",
          "|---|---|---|---|---|" + "---|" * len(STATS)]
    C = pd.DataFrame(S["cells"])
    for s in ("none",) + SETTINGS:
        for c in cs.CONTENTS:
            r = C[(C.setting == s) & (C.content == c)]
            if not len(r):
                continue
            r = r.iloc[0]
            vals = " | ".join(f"{_f(r[k + '_mean'])} [{_f(r[k + '_q025'])}, {_f(r[k + '_q975'])}]" for k, _ in STATS)
            L.append(f"| {nn.SET_NAME[s]} | {c} | {_f(r.eps)} | {_f(r.pi)} | {_f(r.early)} / {_f(r.late)} | {vals} |")
    L += ["", "## Notes", ""] + [f"- {n}" for n in S["notes"]]
    return "\n".join(L) + "\n"


def run(labels=gt.DEFAULT_LABELS, steps=gt.DEFAULT_STEPS, out=DEFAULT_OUT, ep_summary=nn.DEFAULT_OUT,
        alignment=nn.DEFAULT_ALIGNMENT, gold=nn.DEFAULT_GOLD, *, reps: int = 300, jobs: int = 1, n_boot: int = 1000,
        seed: int = 0, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = load(labels, steps)
    log(f"{len(st)} steps, {st.proof_id.nunique()} proofs")
    T = gt.build_tree(st, log)
    log("simulation inputs (confound_sim.prepare)")
    E = cs.prepare(st, seed=seed, log=log)
    setup = Setup(st, T, E, n_boot, seed, log)
    obs = setup.observed()
    log("observed: " + ", ".join(f"{k} {v['value']:.3f}" for k, v in obs.items()))
    Sep = json.loads((Path(ep_summary) / "summary.json").read_text())
    cal = nn.calibration(Sep, json.loads(Path(alignment).read_text()), pd.read_csv(gold))["claude"]
    log("start-probability table")
    table = nn.start_table(E.pos)
    tasks = tasks_for(reps, seed)
    log(f"{len(tasks)} replicates")
    R = run_reps(setup, cal, table, tasks, jobs, log)
    R.to_csv(out / "reps.csv.gz", index=False)
    C = cell_summary(R)
    C.to_csv(out / "cells.csv", index=False)
    S = {"command": f"PYTHONPATH=src python -m markov_lean.tree_no_order --out {out} --reps {reps} --jobs {jobs} "
                    f"--n-boot {n_boot} --seed {seed}",
         "reps": reps, "seed": seed, "n_boot": n_boot, "counts": setup.counts, "calibration": cal,
         "observed": obs, "cells": C.to_dict("records"), "ranges": ranges(C, obs, R)}
    S["notes"] = [
        "Errors and shifts are laid along the printed trace (as in no_order_null), not along the tree: a whole-proof "
        "judge reads the trace, so this is the error process the trace envelope already assumes. Error runs that "
        "follow the tree instead (carry-forward from a goal to the goals it produces) are not modelled.",
        "The trace rho_wp row uses the goal-tree module's cells (quantile edges fixed on the trace pairs) and so "
        "differs slightly from no_order_null's values; it is a check, not a replacement.",
        "The goal-only labellers already give tree edges a ratio below 1 without errors (the no-errors rows): "
        "neighbouring goals in the tree look alike beyond the similarity cells.",
    ]
    S["seconds"] = time.time() - t0
    (out / "summary.json").write_text(json.dumps(te._jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    log(f"wrote {out} ({S['seconds']:.0f}s)")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default=gt.DEFAULT_LABELS)
    ap.add_argument("--steps", default=gt.DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--reps", type=int, default=300)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.out, reps=a.reps, jobs=a.jobs, n_boot=a.n_boot, seed=a.seed)
    return 0


if __name__ == "__main__":
    sys.exit(main())

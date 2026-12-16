"""The share of off-by-one labels: the three estimates side by side, and the no-order range where they jointly hold.

    PYTHONPATH=src python -m markov_lean.shift_joint --out results/reframe/shift_joint

No API call; existing labels and existing simulation replicates only.

**Three estimates, three quantities.**  A label is *shifted* (one step off) when the label meant for step ``i`` is
written at ``i-1`` or ``i+1``.  The paper has three numbers for the share of such labels:

* the switch-timing asymmetry of ``label_alignment`` (consensus labels): 4.6% one step early at its point value,
  with an interval that runs from below 0 to 20%.  It measures the whole shifted share of the consensus labels, under
  the assumption that aligned labels give a symmetric profile;
* two identical Haiku calls (``rerun_blocks``): 7.5% [3.3, 11.7] per call.  It measures only the shifting that
  differs between two calls of one judge, and it counts a step that two calls give to different sides of an area
  boundary as a shift, so it bounds that part from above;
* the label restriction (``trace_pinned``): replicates of the no-order simulation kept when their ratio on
  trace-adjacent pairs that are not goal-tree edges matches the observed one.  The 97.5% quantile of the kept shift
  share is 4.9%.  It assumes those pairs carry no order of their own.

**Part A: what the two calls say about the consensus.**  The consensus label of a step is the area Haiku and Sonnet
both give in one run, so a shift that one judge makes and the other does not turns the step into a disagreement and
drops it.  Only shifts both judges make at the same step reach the consensus.  On the 300 proofs that both judges
labelled twice, for the label pairs Haiku (call 1 against call 2), Sonnet (the same) and consensus (run 1 against
run 2, on the steps with a consensus label in both runs) we report: the disagreement share; its composition by
*displaced boundaries* (a disagreement run of one step whose two labels are the areas of its two neighbours, which
both calls agree on and which differ: the pattern a shift makes), *lone flips* (a run of one step where one call
alone departs from two agreeing neighbours of one area), *other single steps* and *blocks* (runs of two or more);
the per-call shift share of ``rerun_blocks``'s boundary estimator (pooled and line references, both directions,
calibrated by its response to known moved labels, halved); the share of Haiku's disagreement steps, and of its
displaced boundaries, that keep a consensus label in both runs; and the share of labels that two judges shifting
independently within one call would shift at the same step in the same direction, ``s_H s_S / 2``.

**Part B: the no-order range at the jointly supported shift share.**  The drawn replicates of ``tree_no_order``
(and those ``trace_pinned`` added) carry their error share ``eps``, error-run continuation ``pi``, shift shares
``early`` and ``late``, and the simulated trace ratio ``rho_wp`` and the ratio on trace-adjacent pairs that are not
tree edges (``F``).  Each reading weights them: the label restriction (``F`` inside its observed 95% interval, or a
normal likelihood of the observed ``F``), the switch-timing asymmetry (a normal likelihood of the observed asymmetry
given ``slope_early * early + slope_late * late``, standard deviation from its interval), their product (the joint
reading), and for comparison the shift share alone held inside the label restriction's bound or inside the Haiku
two-call interval with the error rates left free.  For each reading: the shift share's 2.5%, 50% and 97.5%
quantiles, the no-order trace ratio's 2.5% to 97.5% range, the share of weight at or below the observed 0.897, and
the gap (no-order minus observed) with a 95% interval from the weighted replicates and a normal draw for the
observed value (standard deviation from its bootstrap interval).  The central error setting of ``paired_stats``'s
grid, interpolated at the ends of the joint shift interval, gives the fixed-rate range.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``readings.csv``, ``rerun_parts.csv``.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_OUT = "results/reframe/shift_joint"
DEFAULT_TREE = "results/reframe/tree_no_order"
DEFAULT_PINNED = "results/reframe/trace_pinned"
DEFAULT_ALIGNMENT = "results/robustness/label_alignment/summary.json"
DEFAULT_GRID = "results/reframe/paired_stats/shift_ranges.csv"
TYPES = ("displaced", "lone_flip", "other_single", "block")
Q = (0.025, 0.5, 0.975)


# =========================================================================== Part A: two calls


def classify(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Per position of one proof: '' where the two label sequences agree, else the kind of disagreement
    (``displaced``, ``lone_flip``, ``other_single`` or ``block``; see the module docstring)."""
    n = len(a)
    out = np.full(n, "", dtype=object)
    d = a != b
    i = 0
    while i < n:
        if not d[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and d[j + 1]:
            j += 1
        if j > i:
            out[i:j + 1] = "block"
        elif 0 < i < n - 1:
            left, right = a[i - 1], a[i + 1]          # both calls agree there (the run has length one)
            if left != right and {a[i], b[i]} == {left, right}:
                out[i] = "displaced"
            elif left == right and (a[i] == left or b[i] == left):
                out[i] = "lone_flip"
            else:
                out[i] = "other_single"
        else:
            out[i] = "other_single"
        i = j + 1
    return out


def composition_counts(A: list[np.ndarray], B: list[np.ndarray]) -> np.ndarray:
    """``(P, 1 + len(TYPES))`` per proof: positions, then the count of each disagreement kind."""
    rows = []
    for a, b in zip(A, B):
        c = classify(a, b)
        rows.append([len(a)] + [int((c == t).sum()) for t in TYPES])
    return np.asarray(rows, float).reshape(-1, 1 + len(TYPES))


def _rows(W: np.ndarray) -> np.ndarray:
    """Point row (all ones) stacked on the bootstrap rows."""
    return np.vstack([np.ones(W.shape[1]), W])


def _pt_iv(x: np.ndarray) -> list:
    from .context_free import interval
    return [float(x[0]), interval(x[1:])]


def composition(C: np.ndarray, W: np.ndarray) -> dict:
    """Disagreement share of positions and the share of disagreement steps of each kind (point, interval)."""
    S = _rows(W) @ C
    dis = S[:, 1:].sum(1)
    out = {"positions": float(S[0, 0]), "disagreements": float(dis[0]),
           "disagreement_share": _pt_iv(dis / S[:, 0])}
    for j, t in enumerate(TYPES):
        out[t] = {"steps": float(S[0, 1 + j]), "share_of_disagreements": _pt_iv(S[:, 1 + j] / dis)}
    return out


def boundary_shift(A, B, W, *, draws: int, seed: int) -> dict:
    """``rerun_blocks``'s boundary estimator: per-call share of labels one step off (pooled and line references,
    both directions, calibrated by the response to known moved labels, halved), bootstrap rows ``W``."""
    from . import rerun_blocks as rb
    rel = {}
    slopes = {}
    for view, (X, Y) in {"call1_vs_call2": (A, B), "call2_vs_call1": (B, A)}.items():
        e = rb.boundary_estimates(rb.per_proof_boundary(X, Y), W)
        inj = rb.boundary_injection(X, Y, draws=draws, seed=seed, n_perm=1)
        slopes[view] = {k: inj["slope"][k] for k in e["relative"]}
        rel[view] = {k: v / inj["slope"][k] for k, v in e["relative"].items()}
    per_call = {k: (rel["call1_vs_call2"][k] + rel["call2_vs_call1"][k]) / 4 for k in rel["call1_vs_call2"]}
    return {"per_call_rows": per_call, "slopes": slopes,
            "per_call": {k: _pt_iv(v) for k, v in per_call.items()}}


def displaced_shift(A, B, C: np.ndarray, W: np.ndarray, *, draws: int, seed: int) -> dict:
    """Per-call shift share read from the displaced boundaries alone: their count over twice the count that one
    unit of shift share in one call adds (moving known shares of call 1's labels, half early and half late, then
    the same for call 2, and averaging).  Every displaced boundary is counted as a shift, and the response to added
    shifts flattens as the share grows (in synthetic proofs with 8% per call the estimate is about 11%), so this is
    an upper bound on call-to-call shifting, as the boundary estimator is."""
    from .no_order_null import shift_labels
    from . import rerun_blocks as rb
    rng = np.random.default_rng(seed)
    j = 1 + TYPES.index("displaced")
    base = float(C[:, j].sum())
    slopes = []
    for X, Y in ((A, B), (B, A)):
        ys = [base]
        for s in rb.INJECT:
            acc = []
            for _ in range(draws):
                X2 = [shift_labels(x, np.arange(len(x)), s / 2, s / 2, rng) for x in X]
                acc.append(float(composition_counts(X2, Y)[:, j].sum()))
            ys.append(float(np.mean(acc)))
        slopes.append(float(np.polyfit(np.r_[0.0, rb.INJECT], ys, 1)[0]))
    k = float(np.mean(slopes)) / float(C[:, 0].sum())           # displaced steps per position per unit share
    S = _rows(W) @ C
    rows = S[:, j] / S[:, 0] / (2 * k)
    return {"slope_per_position": k, "slopes": slopes, "rows": rows, "per_call": _pt_iv(rows)}


def consensus_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Adds ``c1`` and ``c2``: the area Haiku and Sonnet both give in run 1 (production) and run 2 (fresh run)."""
    return df.assign(c1=df["h1"].where(df["h1"] == df["s1"]), c2=df["h2"].where(df["h2"] == df["s2"]))


def survival_counts(df: pd.DataFrame, ids: list[str]) -> np.ndarray:
    """``(P, 4)`` per proof (in ``ids`` order): Haiku disagreement steps, those with a consensus label in both runs,
    Haiku displaced boundaries, those with a consensus label in both runs."""
    from . import rerun_blocks as rb
    out = np.zeros((len(ids), 4))
    pos = {p: k for k, p in enumerate(ids)}
    d = df.dropna(subset=["h1", "h2"]).sort_values(rb.KEY)
    for pid, g in d.groupby("proof_id", sort=True):
        kind = classify(g["h1"].to_numpy(), g["h2"].to_numpy())
        both = (g["c1"].notna() & g["c2"].notna()).to_numpy()
        dis, disp = kind != "", kind == "displaced"
        out[pos[pid]] = [dis.sum(), (dis & both).sum(), disp.sum(), (disp & both).sum()]
    return out


def rerun_parts(df: pd.DataFrame, *, n_boot: int, seed: int, draws: int, log=print) -> dict:
    from . import rerun_blocks as rb
    from .context_free import proof_bootstrap
    df = consensus_columns(df)
    res, rows = {}, {}
    for name, (a, b) in {"haiku": ("h1", "h2"), "sonnet": ("s1", "s2"), "consensus": ("c1", "c2")}.items():
        ids, A, B = rb.proof_arrays(df, a, b)
        W = proof_bootstrap(len(ids), n_boot, seed)
        C = composition_counts(A, B)
        comp = composition(C, W)
        log(f"{name}: {len(ids)} proofs, {int(comp['positions'])} steps; boundary estimator")
        bs = boundary_shift(A, B, W, draws=draws, seed=seed)
        ds = displaced_shift(A, B, C, W, draws=draws, seed=seed)
        res[name] = {"proofs": len(ids), **comp, "per_call_shift": {**bs["per_call"], "displaced": ds["per_call"]},
                     "slopes": {**bs["slopes"], "displaced_per_position": ds["slope_per_position"]}}
        rows[name] = bs["per_call_rows"]["offsets_2_5"]
        if name == "haiku":
            Sv = _rows(W) @ survival_counts(df, ids)
            res[name]["kept_in_both_consensus"] = {
                "disagreements": [float(Sv[0, 1]), float(Sv[0, 0])], "share": _pt_iv(Sv[:, 1] / Sv[:, 0]),
                "displaced": [float(Sv[0, 3]), float(Sv[0, 2])],
                "displaced_share": _pt_iv(Sv[:, 3] / np.where(Sv[:, 2] > 0, Sv[:, 2], np.nan))}
    # independent shifts of the two judges within one call: same step, same direction (bootstrap rows of the two
    # judges are drawn over the same 300 proofs with the same seed, so they pair row by row)
    if len(rows["haiku"]) == len(rows["sonnet"]):
        prod = np.clip(rows["haiku"], 0, None) * np.clip(rows["sonnet"], 0, None) / 2
        res["coincident_shift"] = _pt_iv(prod)
    return res


# =========================================================================== Part B: joint no-order range


def drawn_replicates(tree_dir=DEFAULT_TREE, pinned_dir=DEFAULT_PINNED) -> pd.DataFrame:
    """The ``drawn`` replicates of ``tree_no_order`` and those ``trace_pinned`` added, with ``s = early + late``."""
    R = pd.read_csv(Path(tree_dir) / "reps.csv.gz")
    D = R[R.setting == "drawn"]
    extra = Path(pinned_dir) / "extra_reps.csv.gz"
    if extra.exists():
        D = pd.concat([D, pd.read_csv(extra)[R.columns]], ignore_index=True)
    return D.assign(s=D["early"] + D["late"]).reset_index(drop=True)


def timing_weight(early: np.ndarray, late: np.ndarray, asym: dict, bounds: dict) -> np.ndarray:
    """Normal likelihood of the observed switch-timing asymmetry given the replicate's shift shares (aligned labels
    assumed symmetric, as in ``label_alignment``)."""
    sd = (asym["hi"] - asym["lo"]) / 2 / 1.96
    mu = bounds["slope_early"] * np.asarray(early) + bounds["slope_late"] * np.asarray(late)
    return np.exp(-0.5 * ((mu - asym["est"]) / sd) ** 2)


def summarise(D: pd.DataFrame, w: np.ndarray, obs: dict, rng: np.random.Generator, n_draw: int = 20000) -> dict:
    """Weighted shift quantiles, no-order trace range and the gap (no-order minus observed)."""
    from .trace_pinned import effective_n, wquantile
    w = np.asarray(w, float)
    if w.sum() <= 0:
        return {"effective_n": 0.0}
    tr = D["trace"].to_numpy()
    sd = (obs["ci"][1] - obs["ci"][0]) / 2 / 1.96
    idx = rng.choice(len(D), n_draw, p=w / w.sum())
    gap = tr[idx] - rng.normal(obs["value"], sd, n_draw)
    return {"effective_n": effective_n(w),
            "shift": [float(x) for x in wquantile(D["s"].to_numpy(), w, Q)],
            "eps": [float(x) for x in wquantile(D["eps"].to_numpy(), w, Q)],
            "pi": [float(x) for x in wquantile(D["pi"].to_numpy(), w, Q)],
            "trace": [float(x) for x in wquantile(tr, w, Q)],
            "share_at_or_below_obs": float(np.average(tr <= obs["value"], weights=w)),
            "gap": [float(np.mean(gap)), [float(x) for x in np.quantile(gap, [0.025, 0.975])]]}


def grid_at(grid: pd.DataFrame, setting: str, shift: float) -> tuple[float, float]:
    """Lowest and highest labeller mean of ``paired_stats``'s no-order grid at ``shift``, linear between points."""
    g = grid[grid.setting == setting].sort_values("shift")
    return float(np.interp(shift, g["shift"], g["lo"])), float(np.interp(shift, g["shift"], g["hi"]))


READINGS = {
    "drawn": "all drawn replicates (error rates and shift over their measured ranges)",
    "shift_bound_only": "shift share at most the label restriction's 97.5% quantile, error rates free",
    "rerun_haiku_only": "shift share inside the Haiku two-call interval, error rates free",
    "timing": "weighted by the switch-timing asymmetry",
    "label_band": "label restriction: F ratio inside its observed 95% interval",
    "label_weighted": "label restriction: normal likelihood of the observed F ratio",
    "joint": "label restriction (likelihood) times switch-timing asymmetry",
    "joint_band": "label restriction (interval) times switch-timing asymmetry",
    "label_weighted_rerun_haiku": "label restriction (likelihood), shift share inside the Haiku two-call interval",
}


def joint_part(D: pd.DataFrame, obs: dict, alignment: dict, rerun_iv: list[float], grid: pd.DataFrame | None,
               seed: int) -> dict:
    from . import confound_sim as cs
    from .trace_pinned import weights
    rng = np.random.default_rng(seed)
    f = D["trace_nonedge"].to_numpy()
    asym = next(r for r in alignment["lag"] if r["labels"] == "consensus" and r["scorer"] == "constants")
    asym = asym["asym_p1_minus_m1"]
    b = alignment["bounds"]["consensus"]
    wB, wF = weights(f, obs["trace_nonedge"], "band"), weights(f, obs["trace_nonedge"], "weighted")
    wT = timing_weight(D["early"], D["late"], asym, b)
    from .trace_pinned import wquantile
    s_bound = float(wquantile(D["s"].to_numpy(), wB, 0.975)[0])
    s = D["s"].to_numpy()
    in_rerun = ((s >= rerun_iv[0]) & (s <= rerun_iv[1])).astype(float)
    W = {"drawn": np.ones(len(D)), "shift_bound_only": (s <= s_bound).astype(float), "rerun_haiku_only": in_rerun,
         "timing": wT, "label_band": wB, "label_weighted": wF, "joint": wF * wT, "joint_band": wB * wT,
         "label_weighted_rerun_haiku": wF * in_rerun}
    out = {"label_shift_bound": s_bound, "rerun_haiku_interval": rerun_iv,
           "timing": {"asymmetry": [asym["est"], [asym["lo"], asym["hi"]]], "slope_early": b["slope_early"],
                      "slope_late": b["slope_late"],
                      "early_point": asym["est"] / b["slope_early"],
                      "early_interval": [asym["lo"] / b["slope_early"], asym["hi"] / b["slope_early"]]},
           "readings": {k: summarise(D, w, obs["trace"], rng) for k, w in W.items()},
           "joint_by_labeller": {c: summarise(D, W["joint"] * (D["content"] == c).to_numpy(), obs["trace"], rng)
                                 for c in cs.CONTENTS}}
    if grid is not None:
        j = out["readings"]["joint"]["shift"]
        lo0, hi0 = grid_at(grid, "central", 0.0)
        lo1, hi1 = grid_at(grid, "central", j[2])
        out["central_grid"] = {"shift_interval": [0.0, j[2]], "at_zero": [lo0, hi0], "at_upper": [lo1, hi1],
                               "range": [min(lo0, lo1), max(hi0, hi1)]}
    return out


# =========================================================================== report


def _f(x, d=3):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def _p(x, d=1):
    return _f(100 * x, d)


def _piv(v, d=1):
    return f"{_p(v[0], d)} [{_p(v[1][0], d)}, {_p(v[1][1], d)}]%"


def report(S: dict) -> str:
    A, B, obs = S["rerun"], S["joint"], S["observed"]
    L = ["# Off-by-one labels: three estimates and the no-order range where they jointly hold", "",
         "No API call. Inputs: the two identical whole-proof calls of Haiku and Sonnet on the 300 control proofs "
         "(as in rerun_blocks), the drawn no-order replicates of tree_no_order and trace_pinned, the switch-timing "
         "asymmetry of label_alignment and the shift grid of paired_stats. 95% percentile intervals from "
         f"{S['n_boot']} bootstrap resamples over proofs (seed {S['seed']}).", "",
         f"Command: `{S['command']}`", "",
         "Observed consensus rho_wp " + f"{_f(obs['trace']['value'])} [{_f(obs['trace']['ci'][0])}, "
         f"{_f(obs['trace']['ci'][1])}]; F ratio (trace-adjacent pairs that are not tree edges) "
         f"{_f(obs['trace_nonedge']['value'])} [{_f(obs['trace_nonedge']['ci'][0])}, "
         f"{_f(obs['trace_nonedge']['ci'][1])}].", "",
         "## Part A: two identical calls, by label set", "",
         "| labels | proofs | steps | disagreement | displaced boundary | lone flip | other single step | block (2+) "
         "| shift per call, pooled ref. | shift per call, line ref. | shift per call, displaced boundaries |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name in ("haiku", "sonnet", "consensus"):
        r = A[name]
        L.append(f"| {name} | {r['proofs']} | {int(r['positions']):,} | {_piv(r['disagreement_share'])} | "
                 + " | ".join(f"{int(r[t]['steps'])}: {_piv(r[t]['share_of_disagreements'])}" for t in TYPES)
                 + f" | {_piv(r['per_call_shift']['offsets_2_5'])} | {_piv(r['per_call_shift']['line_2_5'])} | "
                 f"{_piv(r['per_call_shift']['displaced'])} |")
    k = A["haiku"]["kept_in_both_consensus"]
    L += ["", "Shares of disagreements are shares of the disagreement steps of that label set. Consensus: run 1 "
          "against run 2 on the steps with a consensus label in both runs.", "",
          f"Haiku disagreement steps with a consensus label in both runs: {int(k['disagreements'][0])} of "
          f"{int(k['disagreements'][1])}, {_piv(k['share'])}; of Haiku's displaced boundaries "
          f"{int(k['displaced'][0])} of {int(k['displaced'][1])}, {_piv(k['displaced_share'])}.", ""]
    if "coincident_shift" in A:
        L.append("Labels two judges shifting independently within one call would both shift at the same step in "
                 f"the same direction (s_H s_S / 2, pooled reference): {_piv(A['coincident_shift'], 2)}.")
    L += ["", "## Part B: no-order rho_wp by reading", "",
          f"Label restriction's shift bound (97.5% quantile, F inside its interval): {_p(B['label_shift_bound'])}%. "
          f"Switch-timing asymmetry {_f(B['timing']['asymmetry'][0], 4)} [{_f(B['timing']['asymmetry'][1][0], 4)}, "
          f"{_f(B['timing']['asymmetry'][1][1], 4)}], read as {_p(B['timing']['early_point'])}% "
          f"[{_p(B['timing']['early_interval'][0])}, {_p(B['timing']['early_interval'][1])}] one step early. "
          f"Haiku two-call interval used for comparison: {_p(B['rerun_haiku_interval'][0])}% to "
          f"{_p(B['rerun_haiku_interval'][1])}%.", "",
          "| reading | effective n | shift 2.5% / 50% / 97.5% | no-order rho_wp 2.5% to 97.5% (median) | share at or "
          "below observed | gap, no-order minus observed [95%] |", "|---|---|---|---|---|---|"]
    for key, desc in READINGS.items():
        r = B["readings"][key]
        if "trace" not in r:
            L.append(f"| {desc} | 0 | | | | |")
            continue
        L.append(f"| {desc} | {r['effective_n']:.0f} | {' / '.join(_p(x) for x in r['shift'])}% | "
                 f"{_f(r['trace'][0])} to {_f(r['trace'][2])} ({_f(r['trace'][1])}) | "
                 f"{_f(r['share_at_or_below_obs'])} | {_f(r['gap'][0])} [{_f(r['gap'][1][0])}, "
                 f"{_f(r['gap'][1][1])}] |")
    L += ["", "Joint reading by labeller:", "", "| labeller | effective n | shift 97.5% | no-order rho_wp 2.5% to 97.5% "
          "| gap [95%] |", "|---|---|---|---|---|"]
    for c, r in B["joint_by_labeller"].items():
        L.append(f"| {c} | {r['effective_n']:.0f} | {_p(r['shift'][2])}% | {_f(r['trace'][0])} to "
                 f"{_f(r['trace'][2])} | {_f(r['gap'][0])} [{_f(r['gap'][1][0])}, {_f(r['gap'][1][1])}] |")
    if "central_grid" in B:
        g = B["central_grid"]
        L += ["", f"Central error rates (paired_stats grid, labeller means) over shift 0 to "
              f"{_p(g['shift_interval'][1])}%: {_f(g['range'][0])} to {_f(g['range'][1])} "
              f"(at 0: {_f(g['at_zero'][0])} to {_f(g['at_zero'][1])}; at the upper end: {_f(g['at_upper'][0])} to "
              f"{_f(g['at_upper'][1])})."]
    L += ["", "## Reading", ""] + [f"- {n}" for n in S["notes"]]
    return "\n".join(L) + "\n"


def run(out=DEFAULT_OUT, *, n_boot: int = 2000, seed: int = 0, draws: int = 20, log=print) -> dict:
    from . import rerun_blocks as rb
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    T = json.loads((Path(DEFAULT_TREE) / "summary.json").read_text())
    obs = T["observed"]
    alignment = json.loads(Path(DEFAULT_ALIGNMENT).read_text())
    grid = pd.read_csv(DEFAULT_GRID) if Path(DEFAULT_GRID).exists() else None
    A = rerun_parts(rb.load_calls(), n_boot=n_boot, seed=seed, draws=draws, log=log)
    rerun_iv = A["haiku"]["per_call_shift"]["offsets_2_5"][1]
    D = drawn_replicates()
    log(f"{len(D)} drawn replicates")
    B = joint_part(D, obs, alignment, rerun_iv, grid, seed)
    S = {"command": f"PYTHONPATH=src python -m markov_lean.shift_joint --out {out} --n-boot {n_boot} --seed {seed} "
                    f"--draws {draws}",
         "n_boot": n_boot, "seed": seed, "observed": obs, "rerun": A, "joint": B, "n_drawn": int(len(D))}
    S["notes"] = [
        "The timing asymmetry and the label restriction measure the whole shifted share of the consensus labels; "
        "the two calls measure only the part of one judge's shifting that changes between calls, and count a step "
        "the calls give to different sides of a boundary as a shift.",
        "A shift that one judge makes and the other does not removes the step from the consensus, so a judge's "
        "call-to-call shifting reaches the consensus only where both judges shift the same step the same way.",
        "The label restriction assumes that trace-adjacent pairs that are not tree edges carry no order of their "
        "own; error runs that follow the goal tree are not modelled and are not covered by it.",
        "The gap interval combines the weighted no-order replicates with a normal draw for the observed value; "
        "it does not include the uncertainty of the error-rate calibration beyond the drawn ranges.",
    ]
    S["seconds"] = time.time() - t0
    (out / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    (out / "REPORT.md").write_text(report(S))
    pd.DataFrame([{"reading": k, "description": READINGS[k], "effective_n": v.get("effective_n"),
                   "shift_025": v["shift"][0], "shift_50": v["shift"][1], "shift_975": v["shift"][2],
                   "trace_025": v["trace"][0], "trace_50": v["trace"][1], "trace_975": v["trace"][2],
                   "share_at_or_below_obs": v["share_at_or_below_obs"], "gap": v["gap"][0],
                   "gap_lo": v["gap"][1][0], "gap_hi": v["gap"][1][1]}
                  for k, v in B["readings"].items() if "trace" in v]).to_csv(out / "readings.csv", index=False)
    pd.DataFrame([{"labels": n, "proofs": r["proofs"], "steps": r["positions"],
                   "disagreement": r["disagreement_share"][0], "disagreement_lo": r["disagreement_share"][1][0],
                   "disagreement_hi": r["disagreement_share"][1][1],
                   **{f"{t}_share": r[t]["share_of_disagreements"][0] for t in TYPES},
                   **{f"{t}_steps": r[t]["steps"] for t in TYPES},
                   **{f"shift_{k}": v[0] for k, v in r["per_call_shift"].items()},
                   **{f"shift_{k}_lo": v[1][0] for k, v in r["per_call_shift"].items()},
                   **{f"shift_{k}_hi": v[1][1] for k, v in r["per_call_shift"].items()}}
                  for n, r in A.items() if n in ("haiku", "sonnet", "consensus")]).to_csv(
        out / "rerun_parts.csv", index=False)
    log(f"wrote {out} ({S['seconds']:.0f}s)")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--draws", type=int, default=20, help="known-shift draws for the boundary estimator's slope")
    a = ap.parse_args(argv)
    run(a.out, n_boot=a.n_boot, seed=a.seed, draws=a.draws)
    return 0


if __name__ == "__main__":
    sys.exit(main())

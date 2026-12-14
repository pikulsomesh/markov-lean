"""How long do judge errors last along a proof?  Measured from labels already in hand, and the order simulation
rerun at the measured persistence (review round 12: "estimate error persistence from existing data, rerun C.2,
replace 5 to 10%").

    python -m markov_lean.error_persistence --out results/error_persistence --jobs 4

No API call.  Inputs: the pilot labels and steps (``data/repro``), the expert pairs
(``results/calibration/expert/pairs.csv``) and three small label files copied from data branches into
``data/repro/error_persistence`` (see its README).

**Part 1: persistence measured.**  A *departure* at a labelled step is a label ``x`` that differs from a reference
label ``r`` of the same step.  Eight comparisons, each over the steps both label sources cover, in the order of the
proof:

* ``expert``: the consensus against the expert (the truth for this purpose; the expert sees one goal at a time),
  on the 76 adjacent and 74 far pairs of the expert sample, design-weighted;
* ``one_goal``: the Step judge reading whole proofs (batched) against the same judge shown one goal per call, with
  the theorem statement; ``one_goal_bare``: the same with the theorem name and statement hidden (final labels of
  branch ``one-goal-bare-labels`` at ``dd68b38``);
* ``haiku_sonnet``: Haiku against Sonnet on the pilot (the paper's disagreement runs);
* ``retest_haiku``, ``retest_sonnet``: the production run against a fresh in-order run of the same judge on 300
  proofs (test-retest);
* ``order_haiku``, ``order_sonnet``: the production run against the same judge shown the proof's steps
  shuffled.

For a pair of labelled steps ``(i, j)`` of one proof, ``j`` after ``i``, the *carry-over* is
``P(departure at j with x_j = x_i | departure at i)``: the departure goes on with the same wrong area.  At lag 1
(adjacent steps) it mixes errors that last a few steps with errors that hold over the whole proof (a wrong home
area); only the first kind lowers the within-proof matched ratio ``rho_wp``, which compares adjacent with far
pairs of the same proof.  So the persistence that matters is the *adjacent excess*: carry-over at lag 1 minus
carry-over at lags 3 to 10 of the same proof in the same goal-similarity cell (``confound``'s all-three-measures
cells, the same matching as ``rho_wp``), with 95% intervals from 2,000 proof bootstrap resamples.  Also reported:
departure share, lag-1 relative risk of a departure, the carry-over at every lag, unmatched far carry-over, and
the mean length of runs of departures that hold one area.

**Part 2: the order simulation at the measured persistence.**  ``confound_sim``'s model (paper App. C.1:
goal-only content ``c``, an order effect ``gamma`` that copies the previous step's area, true effect ``tau``)
with the independent errors replaced by ``order_sim``'s error runs (App. C.2) of geometric length: a run starts
with probability ``s`` at a step not in a run, continues to the next labelled step with probability ``pi`` and
holds one wrong area; ``s`` gives a share ``eps`` of steps in runs.  ``pi = 0`` is C.1's independent errors;
``pi = 0.6`` has C.2's carry-over for runs of 1 to 4 steps.  The same adjacent excess is measured on the
simulated labels against their content (it is ``pi`` minus the run's carry-over to lags 3 to 10), and the measured
excess is mapped to ``pi`` through it.  For each
goal-only labeller, error share and ``pi``: ``rho_wp`` and ``tau`` over a grid of ``gamma`` (common random
numbers), and the ``tau`` at which ``rho_wp`` equals the judges' 0.897 [0.874, 0.919].  ``eps`` is set per
labeller and ``pi`` so that far pairs switch as often as the judges' far pairs (0.180), as in C.2, with fixed
rates as sensitivities.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``measures.csv`` (one row per comparison),
``lags.csv`` (carry-over by lag), ``sim_grid.csv.gz`` (one row per replicate and gamma), ``sim_cells.csv``,
``inversion.csv``, ``run.log``, ``error_persistence.{pdf,png}`` (and ``--figures/fig_error_persistence.pdf``).

**Part 3** (``markov_lean.no_order_null``, run after this module): the distribution of ``rho_wp`` with no order
effect and label errors at measured rates, added to ``summary.json`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import confound as cf
from . import confound_sim as cs
from . import order_sim as osim
from .context_free import _categorical, interval, proof_bootstrap

DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_EXTRA = "data/repro/error_persistence"
DEFAULT_EXPERT = "results/calibration/expert/pairs.csv"
DEFAULT_OUT = "results/error_persistence"
DEFAULT_FIGURES = "paper/figures"
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
STEP = "nim/stepfun-ai/step-5-preview"

GAMMAS = (0.0, 0.025, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5)
EPS_GRID = (0.0, 0.02, 0.04, 0.08, osim.EPS_GOLD)  # last: the gold error rate
PI_GRID = (0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.45, 0.6)
CONTENTS = cs.CONTENTS
NAME = {"sampled": "soft full-state", "argmax": "full-state", "target": "target only"}

SOURCES = {
    "expert": "consensus vs expert (design-weighted pairs)",
    "one_goal": "Step whole proof vs Step one goal per call",
    "one_goal_bare": "Step whole proof vs Step one goal, names hidden",
    "haiku_sonnet": "Haiku vs Sonnet (pilot)",
    "retest_haiku": "Haiku production vs fresh in-order run",
    "retest_sonnet": "Sonnet production vs fresh in-order run",
    "order_haiku": "Haiku in order vs Haiku with steps shuffled",
    "order_sonnet": "Sonnet in order vs Sonnet with steps shuffled",
}


# --------------------------------------------------------------------------- inputs


def _labels(df: pd.DataFrame, judge: str) -> pd.DataFrame:
    d = df[(df["judge"].astype(str) == judge) & (pd.to_numeric(df["step"]) >= 0)]
    d = d.assign(proof_id=d.proof_id.astype(str), step=pd.to_numeric(d.step).astype("int64"),
                 area=d.msc.astype(str).str.zfill(2))
    return d.drop_duplicates(["proof_id", "step"])[["proof_id", "step", "area"]]


def comparisons(labels: pd.DataFrame, extra: Path) -> dict[str, pd.DataFrame]:
    """``name -> (proof_id, step, x, r)`` for every comparison with label files present."""
    out = {}

    def pair(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
        m = a.merge(b, on=["proof_id", "step"], suffixes=("_x", "_r"))
        return m.rename(columns={"area_x": "x", "area_r": "r"})

    out["haiku_sonnet"] = pair(_labels(labels, HAIKU), _labels(labels, SONNET))
    f = extra / "step_one_goal_labels.parquet"
    if f.exists():
        d = pd.read_parquet(f)
        out["one_goal"] = pair(_labels(d, f"{STEP}#batched"), _labels(d, f"{STEP}#one_goal"))
    f = extra / "step_one_goal_bare_labels.parquet"
    if f.exists():
        d = pd.read_parquet(f)
        out["one_goal_bare"] = pair(_labels(d, f"{STEP}#batched"), _labels(d, f"{STEP}#one_goal_bare"))
    f = extra / "claude_reruns_labels.parquet"
    if f.exists():
        d = pd.read_parquet(f)
        out["retest_haiku"] = pair(_labels(labels, HAIKU), _labels(d, f"{HAIKU}#ordered"))
        out["retest_sonnet"] = pair(_labels(labels, SONNET), _labels(d, f"{SONNET}#ordered"))
        out["order_haiku"] = pair(_labels(labels, HAIKU), _labels(d, f"{HAIKU}#shuffled"))
        out["order_sonnet"] = pair(_labels(labels, SONNET), _labels(d, f"{SONNET}#shuffled"))
    return out


# --------------------------------------------------------------------------- carry-over on pairs


def carry_parts(x: np.ndarray, r: np.ndarray, pr, cell: np.ndarray) -> dict:
    """Per-proof sums for every carry-over statistic of labels ``x`` against reference ``r`` (both over
    ``pr``'s labelled positions, in pair order).  Bootstrap = proof weights times these sums."""
    P = pr.P
    d = x != r
    I, J, lag, proof = pr.I, pr.J, pr.lag, pr.proof
    di = d[I]
    o = (d[J] & (x[J] == x[I])).astype(float)
    dj = d[J].astype(float)
    pid_pos = pr.pidx

    def bc(mask, w=None):
        return np.bincount(proof[mask], weights=None if w is None else w[mask], minlength=P).astype(float)

    parts = {"dev_n": np.bincount(pid_pos, weights=d.astype(float), minlength=P),
             "pos_n": np.bincount(pid_pos, minlength=P).astype(float)}
    for k in range(1, cf.MAX_LAG + 1):
        m = (lag == k) & di
        parts[f"c{k}_num"], parts[f"c{k}_den"] = bc(m, o), bc(m)
    adj, far = lag == 1, lag >= cf.FAR_MIN
    parts["c1_num"], parts["c1_den"] = bc(adj & di, o), bc(adj & di)
    parts["cfar_num"], parts["cfar_den"] = bc(far & di, o), bc(far & di)
    parts["rr_dd"], parts["rr_d"] = bc(adj & di, dj), bc(adj & di)
    parts["rr_ad"], parts["rr_a"] = bc(adj & ~di, dj), bc(adj & ~di)
    mr = cf.matched_ratio(o, lag, cell, proof, P, keep=di)
    A, N, F, _ = mr["_per_proof"]
    parts["m_adj"], parts["m_n"], parts["m_far"] = A, N, F
    # runs of departures that hold one area, in labelled order
    same_p = np.r_[False, pid_pos[1:] == pid_pos[:-1]]
    cont = same_p & d & np.r_[False, d[:-1]] & (x == np.r_[x[:1], x[:-1]])
    starts = d & ~cont
    parts["run_n"] = np.bincount(pid_pos, weights=starts.astype(float), minlength=P)
    return parts


def carry_summary(parts: dict, W: np.ndarray | None) -> dict:
    """Point estimates (and bootstrap intervals when ``W`` is given) from ``carry_parts``."""
    def est(num, den, w=None):
        n, dd = parts[num], parts[den]
        e = float(n.sum() / dd.sum()) if dd.sum() > 0 else float("nan")
        if w is None:
            return e, None
        b = (w @ n) / np.where(w @ dd > 0, w @ dd, np.nan)
        return e, b

    out = {}
    for key, num, den in (("departure_share", "dev_n", "pos_n"), ("carry_lag1", "c1_num", "c1_den"),
                          ("carry_far", "cfar_num", "cfar_den"), ("p_dep_after_dep", "rr_dd", "rr_d"),
                          ("p_dep_after_agree", "rr_ad", "rr_a"), ("carry_lag1_matched", "m_adj", "m_n"),
                          ("carry_far_matched", "m_far", "m_n"), ("mean_run_length", "dev_n", "run_n")):
        e, b = est(num, den, W)
        out[key] = e
        if b is not None:
            out[key + "_ci"] = interval(b)
            out["_b_" + key] = b
    out["relative_risk"] = (out["p_dep_after_dep"] / out["p_dep_after_agree"] if out["p_dep_after_agree"] > 0
                            else float("nan"))
    out["excess_matched"] = out["carry_lag1_matched"] - out["carry_far_matched"]
    out["excess_unmatched"] = out["carry_lag1"] - out["carry_far"]
    if W is not None:
        out["relative_risk_ci"] = interval(out["_b_p_dep_after_dep"] / out["_b_p_dep_after_agree"])
        out["excess_matched_ci"] = interval(out["_b_carry_lag1_matched"] - out["_b_carry_far_matched"])
        out["excess_unmatched_ci"] = interval(out["_b_carry_lag1"] - out["_b_carry_far"])
        out["_b_excess_matched"] = out["_b_carry_lag1_matched"] - out["_b_carry_far_matched"]
    out["coverage_matched"] = float(parts["m_n"].sum() / max(parts["c1_den"].sum(), 1))
    out["lags"] = [float(parts[f"c{k}_num"].sum() / parts[f"c{k}_den"].sum()) if parts[f"c{k}_den"].sum() else
                   float("nan") for k in range(1, cf.MAX_LAG + 1)]
    if W is not None:
        out["lags_ci"] = [interval((W @ parts[f"c{k}_num"]) / np.where(W @ parts[f"c{k}_den"] > 0,
                                                                       W @ parts[f"c{k}_den"], np.nan))
                          for k in range(1, cf.MAX_LAG + 1)]
    return out


def measure(steps: pd.DataFrame, M: dict, comp: pd.DataFrame, n_boot: int, seed: int) -> dict:
    key = pd.MultiIndex.from_frame(steps[["proof_id", "step"]])
    pos = key.get_indexer(pd.MultiIndex.from_frame(comp[["proof_id", "step"]]))
    comp = comp[pos >= 0]
    pos = pos[pos >= 0]
    X = np.full(len(steps), None, dtype=object)
    R = np.full(len(steps), None, dtype=object)
    X[pos], R[pos] = comp.x.to_numpy(object), comp.r.to_numpy(object)
    pr = cf.Pairs(steps, X, M)
    x, r = X[pr.rows].astype(str), R[pr.rows].astype(str)
    parts = carry_parts(x, r, pr, pr.cells("all3"))
    W = proof_bootstrap(pr.P, n_boot, seed)
    S = carry_summary(parts, W)
    S.update({"proofs": int(pr.P), "steps": int(len(pr.rows)), "adjacent_pairs": int((pr.lag == 1).sum())})
    return S


# --------------------------------------------------------------------------- the expert pairs


def expert_measure(path: Path, n_boot: int, seed: int, drop_unsure: bool = False) -> dict:
    """Consensus errors against the expert on the expert's pair sample.  Adjacent strata are uniform draws
    (weight N/n); far strata are PPS draws (Hansen-Hurwitz weight 1/(n p); the matched version weights by
    ``z / p``, the far pairs' share in ``rho_wp``'s denominator)."""
    d = pd.read_csv(path, dtype={"consensus_i": str, "consensus_j": str, "expert_i": str, "expert_j": str})
    d = d[d["usable"].astype(str) == "True"].copy()
    if drop_unsure:
        d = d[(d.unsure_i.astype(int) == 0) & (d.unsure_j.astype(int) == 0)]
    for c in ("consensus_i", "consensus_j", "expert_i", "expert_j"):
        d[c] = d[c].astype(str).str.zfill(2)
    n_h = d.groupby("stratum")["unit"].transform("size").astype(float)
    p = d["p"].astype(float)
    d["w"] = 1.0 / (n_h * p)
    d["wz"] = d["z"].astype(float) / p
    ei = d.consensus_i != d.expert_i
    ej = d.consensus_j != d.expert_j
    d["ei"], d["ej"] = ei.astype(float), ej.astype(float)
    d["o"] = (ei & ej & (d.consensus_i == d.consensus_j)).astype(float)
    d["adj"] = d.kind == "adjacent"
    rng = np.random.default_rng([seed, 5])

    def stats(x: pd.DataFrame) -> dict:
        a, f = x[x.adj], x[~x.adj]
        out = {}
        wa = a.w
        out["error_share"] = float((wa * (a.ei + a.ej)).sum() / (2 * wa.sum()))
        out["carry_lag1"] = float((wa * a.ei * a.o).sum() / (wa * a.ei).sum()) if (wa * a.ei).sum() else np.nan
        out["p_err_after_err"] = float((wa * a.ei * a.ej).sum() / (wa * a.ei).sum()) if (wa * a.ei).sum() else np.nan
        out["p_err_after_ok"] = (float((wa * (1 - a.ei) * a.ej).sum() / (wa * (1 - a.ei)).sum())
                                 if (wa * (1 - a.ei)).sum() else np.nan)
        for nm, ww in (("carry_far", f.w), ("carry_far_matched", f.wz)):
            den = (ww * f.ei).sum()
            out[nm] = float((ww * f.ei * f.o).sum() / den) if den else np.nan
        out["excess_matched"] = out["carry_lag1"] - out["carry_far_matched"]
        out["excess_unmatched"] = out["carry_lag1"] - out["carry_far"]
        out["relative_risk"] = (out["p_err_after_err"] / out["p_err_after_ok"]
                                if out["p_err_after_ok"] else np.nan)
        return out

    S = stats(d)
    boots = []
    groups = [g for _, g in d.groupby("stratum")]
    for _ in range(n_boot):
        bs = pd.concat([g.iloc[rng.integers(0, len(g), len(g))] for g in groups])
        boots.append(stats(bs))
    B = pd.DataFrame(boots)
    for k in list(S):
        S[k + "_ci"] = interval(B[k].to_numpy(float))
    S["_b_excess_matched"] = B["excess_matched"].to_numpy(float)
    S["pairs_adjacent"] = int(d.adj.sum())
    S["pairs_far"] = int((~d.adj).sum())
    S["adjacent_with_error_at_i"] = int(d[d.adj].ei.sum())
    S["far_with_error_at_i"] = int(d[~d.adj].ei.sum())
    S["drop_unsure"] = drop_unsure
    return S


# --------------------------------------------------------------------------- the simulation


def length_pool(pi: float, n: int = 200_000, seed: int = 7, cap: int = 60) -> np.ndarray:
    """Run lengths with ``P(L = l) = (1 - pi) pi^(l - 1)`` (a run continues to the next step w.p. ``pi``)."""
    if pi <= 0:
        return np.ones(n, np.int64)
    rng = np.random.default_rng([seed, int(round(pi * 1e4))])
    return np.minimum(rng.geometric(1 - pi, n), cap).astype(np.int64)


def simulate(E, content: str, gammas, eps: float, pi: float, s: float, seed: int):
    """Labels ``(len(gammas), N)``: goal-only content, the order chain (``confound_sim.simulate``) and error runs
    of geometric length (the same runs and draws for every ``gamma``).  Also returns the content."""
    rng = np.random.default_rng(seed)
    N = len(E.pos)
    if content in cs.DETERMINISTIC:
        c = getattr(E, content).copy()
    else:
        cdf = np.cumsum(E.Q, 1)
        cdf[:, -1] = 1.0
        c = _categorical(cdf, rng)
    u = rng.random(N)
    g = np.asarray(gammas, float)[:, None]
    Z = np.broadcast_to(c, (len(g), N)).copy()
    for t in range(1, int(E.pos.max()) + 1):
        at = np.flatnonzero(E.pos == t)
        Z[:, at] = np.where(u[at] < g, Z[:, at - 1], c[at])
    if eps <= 0:
        return Z, c
    pool = length_pool(pi)
    start = rng.random(N) < s
    L = pool[rng.integers(0, len(pool), N)]
    inrun, origin = osim.run_cover(E.pos, start, L)
    st = np.flatnonzero(inrun & (origin == np.arange(N)))
    v = rng.random(len(st))
    wc = osim.wrong_cdf(E.mix)
    X = Z.copy()
    for k in range(len(g)):
        w = np.full(N, -1, np.int64)
        w[st] = (v[:, None] > wc[Z[k, st]]).sum(1)
        X[k, inrun] = w[origin[inrun]]
    return X, c


_E = None


def _job(args):
    content, eps, pi, rep, s, seed = args
    sd = int(np.random.SeedSequence([seed, CONTENTS.index(content), int(round(eps * 1e4)), int(round(pi * 1e4)),
                                     rep]).generate_state(1)[0])
    X, c = simulate(_E, content, GAMMAS, eps, pi, s, sd)
    m = _E.sets["all3"]
    I, J = _E.pr.I[m], _E.pr.J[m]
    rows = []
    for k, gam in enumerate(GAMMAS):
        r = cs.estimates(_E, X[k], n_perm=0, seed=sd)
        r["adj_switch_matched_n"] = int((X[k][I] != X[k][J]).sum())
        if gam == 0:
            parts = carry_parts(X[k].astype(str), c.astype(str), _E.pr, _E.cells["all3"])
            cs_ = carry_summary(parts, None)
            r["sim_excess_matched"] = cs_["excess_matched"]
            r["sim_carry_lag1"] = cs_["carry_lag1"]
            r["sim_departure_share"] = cs_["departure_share"]
        rows.append({"content": content, "eps": eps, "pi": pi, "rep": rep, "gamma": gam, **r})
    return rows


def run_sim(E, tasks, jobs: int, log=print) -> pd.DataFrame:
    global _E
    _E = E
    rows, t0 = [], time.time()
    if jobs > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(jobs) as pool:
            for k, rr in enumerate(pool.imap_unordered(_job, tasks, chunksize=4), 1):
                rows += rr
                if k % 100 == 0 or k == len(tasks):
                    log(f"  {k}/{len(tasks)} replicates ({time.time() - t0:.0f}s)")
    else:
        for k, t in enumerate(tasks, 1):
            rows += _job(t)
            if k % 100 == 0 or k == len(tasks):
                log(f"  {k}/{len(tasks)} replicates ({time.time() - t0:.0f}s)")
    return pd.DataFrame(rows).sort_values(["content", "eps", "pi", "gamma", "rep"]).reset_index(drop=True)


def sim_cells(G: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (content, eps, pi), d in G.groupby(["content", "eps", "pi"]):
        base = d[d.gamma == 0]
        n0 = base.adj_switch_matched_n.sum()
        for gam, dg in d.groupby("gamma"):
            rows.append({"content": content, "eps": eps, "pi": pi, "gamma": gam, "reps": len(dg),
                         "rho_wp_all3": dg.rho_wp_all3.mean(), "rho_wp_all3_sd": dg.rho_wp_all3.std(ddof=1),
                         "rho_wp_headline": dg.rho_wp_headline.mean(), "far_switch": dg.far_switch.mean(),
                         "adj_switch": dg.adj_switch.mean(),
                         "tau": dg.adj_switch_matched_n.sum() / n0 if n0 else np.nan,
                         "sim_excess_matched": base.sim_excess_matched.mean(),
                         "sim_departure_share": base.sim_departure_share.mean()})
    return pd.DataFrame(rows)


def invert(C: pd.DataFrame, rho: float) -> pd.DataFrame:
    """Per labeller, error share and pi: the gamma and tau at which mean rho_wp (all three) equals ``rho``
    (linear interpolation in gamma; ``tau = 1`` with ``note = 'above'`` when the no-order value already lies
    below ``rho``, NaN with ``note = 'beyond'`` when the grid's largest gamma stays above it)."""
    out = []
    for (content, eps, pi), d in C.groupby(["content", "eps", "pi"]):
        d = d.sort_values("gamma")
        g, rr, t = d.gamma.to_numpy(), d.rho_wp_all3.to_numpy(), d.tau.to_numpy()
        row = {"content": content, "eps": eps, "pi": pi, "rho_no_order": float(rr[0]),
               "far_switch_no_order": float(d.far_switch.iloc[0])}
        if rr[0] <= rho:
            row.update(gamma=0.0, tau=1.0, note="above")
        elif rr[-1] > rho:
            row.update(gamma=np.nan, tau=np.nan, note="beyond")
        else:
            k = int(np.flatnonzero((rr[:-1] - rho) * (rr[1:] - rho) <= 0)[0])
            f = (rr[k] - rho) / (rr[k] - rr[k + 1])
            row.update(gamma=float(g[k] + f * (g[k + 1] - g[k])), tau=float(t[k] + f * (t[k + 1] - t[k])),
                       note="")
        out.append(row)
    return pd.DataFrame(out)


def far_matched_eps(C: pd.DataFrame, target: float) -> dict:
    """Per labeller and pi: the error share at which the no-order far switch rate reaches ``target`` (0 when the
    labeller already switches as often without errors)."""
    out = {}
    for (content, pi), d in C[C.gamma == 0].groupby(["content", "pi"]):
        d = d.sort_values("eps")
        e, f = d.eps.to_numpy(), d.far_switch.to_numpy()
        if f[0] >= target:
            out[(content, pi)] = 0.0
        elif f[-1] < target:
            out[(content, pi)] = float(e[-1])
        else:
            out[(content, pi)] = float(np.interp(target, f, e))
    return out


def tau_at(Iv: pd.DataFrame, content: str, eps: float, pi: float) -> float:
    """``tau`` interpolated in pi (then in eps) from the inversion grid; 1 where the no-order value is below."""
    def at_eps(e):
        d = Iv[(Iv.content == content) & (np.isclose(Iv.eps, e))].sort_values("pi")
        return float(np.interp(pi, d.pi, d.tau.fillna(np.nan)))
    es = np.array(sorted(Iv[Iv.content == content].eps.unique()))
    if eps <= es[0]:
        return at_eps(es[0])
    k = min(int(np.searchsorted(es, eps)), len(es) - 1)
    lo, hi = es[k - 1], es[k]
    a, b = at_eps(lo), at_eps(hi)
    return float(a + (eps - lo) / (hi - lo) * (b - a))


# --------------------------------------------------------------------------- report


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _iv(v, d=3):
    return "" if v is None else f"[{_f(v[0], d)}, {_f(v[1], d)}]"


def markdown(S: dict) -> str:
    L = ["# How long do judge errors last?", "", S["inputs"], "", "## Headline", ""]
    L += [f"- {h}" for h in S["headline"]]
    L += ["", "## Part 1: persistence measured", "",
          "Departure: the label differs from the reference label of the same step. Carry-over: P(departure at j with "
          "the same area as at i | departure at i). Excess: carry-over at lag 1 minus carry-over at lags 3-10 of the "
          "same proof in the same goal-similarity cell (all three measures), the part that lowers rho_wp. 95% "
          "intervals: proof bootstrap (expert: pairs resampled within strata).", "",
          "| comparison | proofs | steps | departure share | carry-over lag 1 | far, same proof and cell | excess "
          "(matched) | far, unmatched | excess (unmatched) | relative risk lag 1 | mean run |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, m in S["measures"].items():
        dep = m.get("departure_share", m.get("error_share"))
        L.append(f"| {SOURCES[k]} | {m.get('proofs', '')} | {m.get('steps', m.get('pairs_adjacent', ''))} | "
                 f"{_f(dep)} {_iv(m.get('departure_share_ci', m.get('error_share_ci')))} | "
                 f"{_f(m['carry_lag1'])} {_iv(m.get('carry_lag1_ci'))} | "
                 f"{_f(m['carry_far_matched'])} {_iv(m.get('carry_far_matched_ci'))} | "
                 f"**{_f(m['excess_matched'])}** {_iv(m.get('excess_matched_ci'))} | "
                 f"{_f(m['carry_far'])} {_iv(m.get('carry_far_ci'))} | "
                 f"{_f(m['excess_unmatched'])} {_iv(m.get('excess_unmatched_ci'))} | "
                 f"{_f(m['relative_risk'], 2)} {_iv(m.get('relative_risk_ci'), 2)} | "
                 f"{_f(m.get('mean_run_length', np.nan), 2)} |")
    L += ["", "For the expert row the steps column holds adjacent pairs, the carry-over at lag 1 is computed on "
          "adjacent pairs with a consensus error at the first step "
          f"({S['measures']['expert']['adjacent_with_error_at_i']} pairs) and the far columns on far pairs "
          f"({S['measures']['expert']['far_with_error_at_i']} with an error at the first step); 'same proof and cell' "
          "there means far pairs weighted by their share in rho_wp's denominator.", "",
          "Carry-over by lag:", "", "| comparison | " + " | ".join(f"lag {k}" for k in range(1, 11)) + " |",
          "|---|" + "---|" * 10]
    for k, m in S["measures"].items():
        if "lags" in m:
            L.append(f"| {SOURCES[k]} | " + " | ".join(_f(v) for v in m["lags"]) + " |")
    L += ["", f"Pooled persistence used for the simulation: {S['pi_hat']['text']} On the run-continuation scale "
          f"(through the simulated excess): pi {_f(S['pi_hat']['pi_pooled'])}, range {_f(S['pi_hat']['pi_lo'])} to "
          f"{_f(S['pi_hat']['pi_hi'])}. Simulated excess by pi: " +
          ", ".join(f"{k}: {_f(v)}" for k, v in S['pi_hat']['sim_excess_by_pi'].items()) + ".", "",
          "## Part 2: the order simulation at the measured persistence", "",
          "rho_wp (all three) with no order effect and the tau at which the simulated rho_wp equals the judges' "
          f"{_f(S['real_rho'])} [{_f(S['real_rho_ci'][0])}, {_f(S['real_rho_ci'][1])}]; error share matched to the judges' "
          f"far switch rate {_f(S['real_far'])}. tau = 1 means the no-order labels already reach the judges' value.", "",
          "| labeller | pi | error share (far matched) | simulated excess | rho_wp, no order | tau at judges' "
          "0.897 | tau at 0.874 | tau at 0.919 |", "|---|---|---|---|---|---|---|---|"]
    for r in S["at_far_matched"]:
        L.append(f"| {NAME[r['content']]} | {r['pi']:.2f} | {_f(r['eps'])} | {_f(r['sim_excess'])} | "
                 f"{_f(r['rho_no_order'])} | {_f(r['tau'])} | {_f(r['tau_lo_rho'])} | {_f(r['tau_hi_rho'])} |")
    L += ["", "Fixed error shares (tau at the judges' 0.897; 'above' = tau 1):", "",
          "| labeller | error share | " + " | ".join(f"pi {p:.2f}" for p in PI_GRID) + " |",
          "|---|---|" + "---|" * len(PI_GRID)]
    Iv = pd.DataFrame(S["inversion"])
    for (c, e), d in Iv.groupby(["content", "eps"]):
        d = d.set_index("pi").reindex(PI_GRID)
        L.append(f"| {NAME[c]} | {e:.3f} | " + " | ".join(
            ("1 (above)" if n == "above" else "beyond grid" if n == "beyond" else _f(t))
            for t, n in zip(d.tau, d.note)) + " |")
    L += ["", "## Notes", ""] + [f"- {n}" for n in S["notes"]]
    if S.get("no_order_null"):
        from .no_order_null import markdown_part3
        L += markdown_part3(S["no_order_null"])
    return "\n".join(L) + "\n"


def draw(S: dict, out: Path, figures) -> None:
    import matplotlib.pyplot as plt

    from . import style

    M = S["measures"]
    order = [k for k in ("expert", "one_goal", "one_goal_bare", "haiku_sonnet", "retest_haiku", "retest_sonnet",
                         "order_haiku", "order_sonnet") if k in M]
    short = {"expert": "consensus vs expert", "one_goal": "Step: whole vs one goal",
             "one_goal_bare": "Step: whole vs one goal, bare", "haiku_sonnet": "Haiku vs Sonnet",
             "retest_haiku": "Haiku: rerun", "retest_sonnet": "Sonnet: rerun", "order_haiku": "Haiku: shuffled",
             "order_sonnet": "Sonnet: shuffled"}
    cols = {"expert": style.COLORS["red"], "one_goal": style.COLORS["blue"], "one_goal_bare": style.COLORS["blue_light"],
            "haiku_sonnet": style.COLORS["gray_dark"], "retest_haiku": style.COLORS["red_light"],
            "retest_sonnet": style.COLORS["red_dark"], "order_haiku": style.COLORS["gray"],
            "order_sonnet": style.COLORS["gray_light"]}
    mk = {"expert": "o", "one_goal": "s", "one_goal_bare": "s", "haiku_sonnet": "D", "retest_haiku": "^",
          "retest_sonnet": "v", "order_haiku": "P", "order_sonnet": "X"}
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.35), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.0, 1.15, 1.0]})
        ax = axes[0]
        for k in order:
            if "lags" not in M[k]:
                continue
            ax.plot(np.arange(1, 11), M[k]["lags"], color=cols[k], marker=mk[k], ms=3, lw=1.1, label=short[k])
        ax.set_xlabel("lag (labelled steps)")
        ax.set_ylabel("carry-over")
        ax.set_ylim(0, 0.65)
        ax.set_xticks([1, 3, 5, 7, 9])
        ax = axes[1]
        for y, k in enumerate(order[::-1]):
            m = M[k]
            ci = m.get("excess_matched_ci")
            if ci:
                ax.plot(ci, [y, y], color=cols[k], lw=1.2)
            ax.plot(m["excess_matched"], y, marker=mk[k], color=cols[k], ms=4.5, ls="")
        ax.axvline(0, **style.REFERENCE_LINE)
        ph = S["pi_hat"]
        ax.axvspan(ph["lo"], ph["hi"], color=style.COLORS["gray_bg"], zorder=0)
        c2 = ph["sim_excess_by_pi"]["0.60"]
        ax.axvline(c2, color=style.COLORS["gray"], lw=0.8, ls=":")
        ax.text(c2, len(order) - 0.45, "runs of 1-4", fontsize=7, ha="center", va="bottom",
                color=style.COLORS["gray_dark"])
        ax.set_yticks(range(len(order)), [short[k] for k in order[::-1]], fontsize=7.5)
        ax.set_xlabel("adjacent excess carry-over")
        ax.set_ylim(-0.6, len(order) - 0.1)
        ax = axes[2]
        sty = {"sampled": (style.COLORS["red"], "o", "-"), "argmax": (style.COLORS["blue"], "s", "--"),
               "target": (style.COLORS["gray_dark"], "^", ":")}
        F = pd.DataFrame(S["far_matched_curve"])
        for c in CONTENTS:
            d = F[F.content == c].sort_values("pi")
            col, m_, ls = sty[c]
            ax.plot(d.pi, d.tau, color=col, marker=m_, ls=ls, ms=3.5, label=NAME[c])
        ax.axvspan(ph["pi_lo"], ph["pi_hi"], color=style.COLORS["gray_bg"], zorder=0)
        ax.axhline(1, **style.REFERENCE_LINE)
        ax.set_xlabel(r"error continuation $\pi$")
        ax.set_ylabel(r"true effect $\tau$ at 0.897")
        ax.set_ylim(0.78, 1.02)
        ax.legend(frameon=False, fontsize=7.5, loc="lower right", handlelength=1.6, borderaxespad=0.1,
                  labelspacing=0.25)
        style.panel_labels(axes, xs=[-0.3, -0.62, -0.3])
    style.save(fig, out / "error_persistence")
    style.check(fig, out / "error_persistence")
    if figures:
        style.save(fig, Path(figures) / "fig_error_persistence", png=False)
    plt.close(fig)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items() if not str(k).startswith("_b_")}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


# --------------------------------------------------------------------------- run


def pooled_pi(M: dict, keys) -> dict:
    """Inverse-variance pooled adjacent excess over ``keys`` with a 95% interval, plus the range of the
    per-comparison point estimates and intervals (the simulation uses the range)."""
    est = np.array([M[k]["excess_matched"] for k in keys])
    se = np.array([(M[k]["excess_matched_ci"][1] - M[k]["excess_matched_ci"][0]) / 3.92 for k in keys])
    w = 1 / se ** 2
    p = float((w * est).sum() / w.sum())
    s = float(np.sqrt(1 / w.sum()))
    lo = float(min(M[k]["excess_matched_ci"][0] for k in keys))
    hi = float(max(M[k]["excess_matched_ci"][1] for k in keys))
    return {"pooled": p, "pooled_ci": [p - 1.96 * s, p + 1.96 * s], "lo": max(lo, 0.0), "hi": hi,
            "point_min": float(est.min()), "point_max": float(est.max()), "keys": list(keys)}


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, extra=DEFAULT_EXTRA, expert=DEFAULT_EXPERT, out=DEFAULT_OUT,
        figures=DEFAULT_FIGURES, *, reps: int = 40, jobs: int = 1, seed: int = 0, n_boot: int = 2000,
        cache: str | None = None, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    D = cf.load_pilot(labels, steps)
    st = D["steps"]
    raw = pd.read_parquet(labels)
    # ---------------- Part 1
    log("Part 1: matrices for the pilot steps")
    M = cf.build_matrices(st, log)
    comps = comparisons(raw, Path(extra))
    measures = {"expert": expert_measure(Path(expert), n_boot, seed)}
    measures_sure = expert_measure(Path(expert), n_boot, seed, drop_unsure=True)
    for k, comp in comps.items():
        log(f"  {k}: {len(comp)} steps in both")
        measures[k] = measure(st, M, comp, n_boot, seed)
        m = measures[k]
        log(f"    departure {m['departure_share']:.3f}, carry lag 1 {m['carry_lag1']:.3f}, far matched "
            f"{m['carry_far_matched']:.3f}, excess {m['excess_matched']:.3f} {_iv(m['excess_matched_ci'])}")
    lags = pd.DataFrame([{"comparison": k, "lag": i + 1, "carry": v, "lo": m["lags_ci"][i][0],
                          "hi": m["lags_ci"][i][1]} for k, m in measures.items() if "lags" in m
                         for i, v in enumerate(m["lags"])])
    lags.to_csv(out / "lags.csv", index=False)
    flat = []
    for k, m in measures.items():
        row = {"comparison": k}
        for a, b in _jsonable(m).items():
            if isinstance(b, list) and len(b) == 2 and not isinstance(b[0], list) and a.endswith("_ci"):
                row[a[:-3] + "_lo"], row[a[:-3] + "_hi"] = b
            elif not isinstance(b, list):
                row[a] = b
        flat.append(row)
    pd.DataFrame(flat).to_csv(out / "measures.csv", index=False)
    model_keys = [k for k in ("one_goal", "one_goal_bare", "haiku_sonnet", "retest_haiku", "retest_sonnet",
                              "order_haiku", "order_sonnet", "expert") if k in measures]
    ph = pooled_pi(measures, model_keys)
    ph["text"] = (f"precision-weighted average excess {ph['pooled']:.3f} [{ph['pooled_ci'][0]:.3f}, "
                  f"{ph['pooled_ci'][1]:.3f}] over {len(model_keys)} comparisons; the simulation reads tau over "
                  f"excess from {ph['lo']:.3f} to {ph['hi']:.3f} (lowest lower and highest upper 95% bound).")
    log("  " + ph["text"])
    # ---------------- Part 2
    if cache and Path(cache).exists():
        E = pickle.loads(Path(cache).read_bytes())
        log(f"Part 2: simulation inputs from {cache}")
    else:
        log("Part 2: the real pairs, cells and goal-only classifiers")
        E = cs.prepare(st, seed=seed, log=log)
        if cache:
            Path(cache).write_bytes(pickle.dumps(E))
    real_rho, real_far = E.real["rho_wp_all3"], E.real["far_switch"]
    Wr = proof_bootstrap(E.pr.P, n_boot, seed)
    sw = (E.yreal[E.pr.I] != E.yreal[E.pr.J]).astype(np.int8)
    rr = cf.matched_ratio(sw, E.pr.lag, E.cells["all3"], E.pr.proof, E.pr.P, W=Wr)
    real_ci = rr["ratio_wp_ci"]
    log(f"  judges' rho_wp {real_rho:.3f} {_iv(real_ci)}, far switch {real_far:.3f}")
    svals = {(e, p): osim.start_prob(E.pos, e, length_pool(p, 20_000)) for e in EPS_GRID for p in PI_GRID if e > 0}
    tasks = [(c, e, p, r, svals.get((e, p), 0.0), seed) for c in CONTENTS for e in EPS_GRID for p in PI_GRID
             for r in range(reps)
             if not (e == 0 and (p > 0 or (c in cs.DETERMINISTIC and r > 0)))]
    log(f"  {len(tasks)} replicates x {len(GAMMAS)} gammas")
    G = run_sim(E, tasks, jobs, log)
    # eps = 0 has no errors, so every pi shares it
    z = G[G.eps == 0]
    G = pd.concat([G[G.eps > 0]] + [z.assign(pi=p) for p in PI_GRID], ignore_index=True)
    G.to_csv(out / "sim_grid.csv.gz", index=False)
    C = sim_cells(G)
    C.to_csv(out / "sim_cells.csv", index=False)
    Iv = invert(C, real_rho)
    Iv_lo, Iv_hi = invert(C, real_ci[0]), invert(C, real_ci[1])
    Iv.to_csv(out / "inversion.csv", index=False)
    fm = far_matched_eps(C, real_far)
    curve = []
    for (c, p), e in fm.items():
        ex = C[(C.content == c) & (C.pi == p) & (C.gamma == 0) & (C.eps > 0)].sort_values("eps")
        curve.append({"content": c, "pi": p, "eps": e, "tau": tau_at(Iv, c, e, p),
                      "tau_lo_rho": tau_at(Iv_lo, c, e, p), "tau_hi_rho": tau_at(Iv_hi, c, e, p),
                      "rho_no_order": float(np.interp(e, C[(C.content == c) & (C.pi == p) & (C.gamma == 0)].sort_values("eps").eps,
                                                      C[(C.content == c) & (C.pi == p) & (C.gamma == 0)].sort_values("eps").rho_wp_all3)),
                      "sim_excess": float(ex.sim_excess_matched.mean()) if len(ex) else float("nan")})
    curve = sorted(curve, key=lambda r: (CONTENTS.index(r["content"]), r["pi"]))
    # the measured excess on the pi scale, through the simulated excess (no order, errors only)
    xs = C[(C.gamma == 0) & (C.eps > 0)].groupby("pi").sim_excess_matched.mean().reindex(PI_GRID)
    xs.loc[0.0] = 0.0
    ex_grid = np.maximum.accumulate(xs.to_numpy(float))
    for nm, v in (("pooled", ph["pooled"]), ("lo", ph["lo"]), ("hi", ph["hi"])):
        ph[f"pi_{nm}"] = float(np.interp(max(v, 0.0), ex_grid, PI_GRID))
    ph["sim_excess_by_pi"] = {f"{p:.2f}": float(e) for p, e in zip(PI_GRID, ex_grid)}
    log(f"  on the pi scale: pooled {ph['pi_pooled']:.3f}, range {ph['pi_lo']:.3f} to {ph['pi_hi']:.3f}")
    # tau at the measured persistence (pi range), far-matched error share, judges' interval
    at_measured = []
    for c in CONTENTS:
        F = pd.DataFrame([r for r in curve if r["content"] == c]).sort_values("pi")
        vals = {}
        for nm, p in (("pooled", ph["pi_pooled"]), ("lo", ph["pi_lo"]), ("hi", ph["pi_hi"])):
            vals[nm] = {k: float(np.interp(p, F.pi, F[k])) for k in ("tau", "tau_lo_rho", "tau_hi_rho", "eps")}
        allv = np.array([v[k] for v in vals.values() for k in ("tau", "tau_lo_rho", "tau_hi_rho")])
        span = [float(np.nanmin(allv)), float(np.nanmax(allv)), int(np.isnan(allv).sum())]
        at_measured.append({"content": c, **{f"{nm}_{k}": v[k] for nm, v in vals.items() for k in v},
                            "tau_span": span})
    # independent errors (C.1) at the same far-matched share, for the comparison
    S = {"seed": seed, "reps": reps, "n_boot": n_boot, "gammas": GAMMAS, "eps_grid": EPS_GRID, "pi_grid": PI_GRID,
         "real_rho": real_rho, "real_rho_ci": real_ci, "real_far": real_far,
         "measures": measures, "expert_sure_only": measures_sure, "pi_hat": ph,
         "inversion": Iv.to_dict("records"), "inversion_lo_rho": Iv_lo.to_dict("records"),
         "inversion_hi_rho": Iv_hi.to_dict("records"), "far_matched_curve": curve, "at_measured": at_measured,
         "at_far_matched": [r for r in curve if r["pi"] in (0.0, 0.1, 0.2, 0.3, 0.6)],
         "start_prob": {f"{k[0]}|{k[1]}": v for k, v in svals.items()}}
    S["inputs"] = (f"Inputs: `{labels}`, `{steps}`, `{extra}`, `{expert}`. Part 1: {n_boot} proof bootstrap "
                   f"resamples. Part 2: {len(E.pos)} consensus-labelled steps of {E.pr.P} pilot proofs; {reps} "
                   f"replicates per cell (one for the deterministic labellers without errors), gammas {list(GAMMAS)}, "
                   f"error shares {list(EPS_GRID)}, pi {list(PI_GRID)}. Seed {seed}.")
    S["headline"] = headline(S)
    S["notes"] = [
        "A departure is measured against another labeller, not the truth, except in the expert row; it holds "
        "errors of either labeller. The one-goal and expert references see one goal at a time, so departures from "
        "them are what reading the whole proof changes.",
        "The excess subtracts carry-over at lags 3-10 of the same proof and similarity cell, as rho_wp does; errors "
        "that hold across a whole proof (a wrong home area) carry over at every lag and leave rho_wp unchanged.",
        "The one-goal names-hidden labels are the final labels of that run, which is complete: 15,967 one-goal "
        "requests answered and 2 ended at the token limit (see the README of data/repro/error_persistence).",
        "In the simulation the error runs are laid over the order chain, and tau is the ratio of matched adjacent "
        "switches with and without the order effect under the same errors (common random numbers), so it measures "
        "the order effect alone.",
        "Error shares above the far-matched one make far pairs switch more than the judges' do; they are "
        "sensitivities, not fits. 'beyond grid': the largest gamma simulated (0.5) still leaves rho_wp above the "
        "target.",
        "The precision-weighted average of the excess treats the comparisons as independent; they share labels "
        "(Haiku's production run is in four of them), so its interval is too narrow, and the simulation reads tau "
        "over the range of the comparisons' own 95% bounds instead.",
    ]
    S["seconds"] = time.time() - t0
    S = _jsonable(S)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    try:
        draw(S, out, figures)
    except Exception as e:  # pragma: no cover
        log(f"figure failed: {e!r}")
    for h in S["headline"]:
        log(h)
    return S


def headline(S: dict) -> list[str]:
    M, ph = S["measures"], S["pi_hat"]
    h = []
    for k, m in M.items():
        h.append(f"{SOURCES[k]}: carry-over at lag 1 {_f(m['carry_lag1'])}, at lags 3-10 of the same proof and cell "
                 f"{_f(m['carry_far_matched'])}, adjacent excess {_f(m['excess_matched'])} "
                 f"{_iv(m.get('excess_matched_ci'))}.")
    h.append(f"Precision-weighted average excess {_f(ph['pooled'])} {_iv(ph['pooled_ci'])}; range of 95% bounds "
             f"{_f(ph['lo'])} to {_f(ph['hi'])}. On the run-continuation scale: pi {_f(ph['pi_pooled'])}, range "
             f"{_f(ph['pi_lo'])} to {_f(ph['pi_hi'])} (C.2's runs of 1 to 4 steps carry over like pi = 0.6, "
             f"excess {_f(ph['sim_excess_by_pi']['0.60'])}).")
    for r in S["at_measured"]:
        h.append(f"{NAME[r['content']]}: far-matched error share {_f(r['pooled_eps'])}; tau at the judges' 0.897 is "
                 f"{_f(r['pooled_tau'])} at the pooled excess, {_f(r['lo_tau'])} to {_f(r['hi_tau'])} over its range; "
                 f"with the judges' interval, {_f(r['tau_span'][0])} to {_f(r['tau_span'][1])}.")
    return h


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--extra", default=DEFAULT_EXTRA)
    ap.add_argument("--expert", default=DEFAULT_EXPERT)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES)
    ap.add_argument("--reps", type=int, default=40)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--cache", default=None, help="pickle of the simulation inputs (saves the classifier fit)")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    logf = open(out / "run.log", "w")

    def log(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    run(a.labels, a.steps, a.extra, a.expert, a.out, a.figures, reps=a.reps, jobs=a.jobs, seed=a.seed,
        n_boot=a.n_boot, cache=a.cache, log=log)
    return 0


if __name__ == "__main__":
    sys.exit(main())

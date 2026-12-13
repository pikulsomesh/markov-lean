"""Where the order effect lives, and how much judge error would explain it.

    python -m markov_lean.order_trims --labels data/repro/pilot_judge_labels.parquet \\
        --steps data/repro/pilot_steps.parquet --out results/robustness/order_trims

The headline is the within-proof matched ratio ``rho_wp`` (``confound.matched_ratio``, all-three-measures cells,
adjacent pairs against far pairs 3 to 10 labelled steps apart in the same proof and cell): 0.897 [0.874, 0.919].
``headline_checks`` (section 3) drops the proofs that pull the ratio most: without the 5% most coherent proofs it is
1.096, without the 5% least coherent 0.756.  Those trims select proofs on the outcome, so they move the ratio even
when the labels carry no order at all.  This module asks four questions, from the saved labels and with no API call.

1. **Trims under no order.**  The same six trims (1% and 5%; most coherent, least coherent, both) on synthetic labels
   with no order effect.  The proofs, positions, pairs and cells are the real ones; only the labels are synthetic, as
   in ``order_sim``.  Each step takes the area a goal-only labeller gives its goal alone (``confound_sim``'s three:
   ``sampled``, ``argmax``, ``target``), and judge errors are laid over it at the judges' *per-area* error rates:
   one minus the recall of the area, from (i) the gold problems (Haiku and Sonnet averaged, ``results/robustness/
   judge/gold_per_class.csv``) or (ii) the expert's step labels (``results/calibration/expert/items.csv``), each
   shrunk toward its pooled rate with a prior worth 10 items (empirical Bayes); areas without data take the pooled
   rate.  Errors come independently or in runs of 1 to 4 labelled steps (``order_sim``'s run model, with the run's
   start probability proportional to the area's error rate), and in one null the expert profile is scaled so that far
   pairs switch as often as the judges' far pairs do.  The judges' trims are set against each null's trims: the
   judges' trimmed ratio over the null's mean, with an interval from the judges' proof bootstrap and the null's spread.
2. **Per-proof contributions.**  ``1 - rho_wp = sum_p (F_p - A_p) / sum_p F_p`` with ``A_p`` the proof's adjacent
   switches and ``F_p`` the switches its matched far pairs predict, so each proof adds ``(F_p - A_p) / sum F`` to the
   gap.  Proofs sorted by that contribution: how much of the gap the top and bottom 1, 5 and 10% carry, against the
   no-order nulls and against labels with a known order effect spread evenly over all proofs (``confound_sim``'s
   copy model, ``gamma`` set so that the true effect ``tau`` is 0.90, independent errors 0.02).
3. **Interval coverage.**  In those replicates with a known ``tau = 0.90``: how often the 95% percentile proof
   bootstrap interval (2,000 draws), the bias-corrected and accelerated (BCa) interval and a Wald interval on the log
   ratio cover ``tau`` (Clopper-Pearson intervals on the rates).
4. **Breakdown point.**  The smallest share of the 91,050 consensus-labelled steps that, relabelled in the worst
   place, turns the judges' labels into labels whose ``rho_wp`` is 1 (or the goal-only classifier's 0.957, a
   calibrated ratio of 1).  Equivalently: if the true labels had no order effect, how few judge errors, placed
   adversarially, could produce 0.897.  ``A - t F`` is linear in the pair switch indicators (strata depend on the
   cells, not the labels), so a greedy relabelling (each step at most once, to a fresh area or to a partner's area,
   whichever gains most) gives an upper bound and the sum of each step's largest possible gain a lower bound.
   Also with errors allowed only at steps either judge labelled with confidence below 0.7, and only at steps next to
   a step the judges disagree on.  Then the structured counterpart: the share of steps in error runs of 1 to 4, shaped
   like the per-area profiles, at which a no-order labeller reaches 0.897.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``null_grid.csv`` (one row per replicate), ``rates.csv``
(per-area error rates), ``breakdown_path.csv``, ``coverage.csv``, ``order_trims.{pdf,png}`` (and with ``--figures``
``fig_order_trims.pdf``).
"""
from __future__ import annotations

import argparse
import heapq
import json
import math
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from . import confound as cf
from . import confound_sim as cs
from . import order_sim as osim
from .bridges import read_table
from .context_free import _categorical, interval, proof_bootstrap

DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_OUT = "results/robustness/order_trims"
GOLD_CLASS = "results/robustness/judge/gold_per_class.csv"
EXPERT_ITEMS = "results/calibration/expert/items.csv"
CONTENTS = ("sampled", "argmax", "target")
NAME = {"sampled": "soft full-state", "argmax": "full-state", "target": "target only"}
TRIMS = (("1% most coherent", 0.01, "most"), ("1% least coherent", 0.01, "least"),
         ("1% both ends", 0.01, "both"), ("5% most coherent", 0.05, "most"),
         ("5% least coherent", 0.05, "least"), ("5% both ends", 0.05, "both"))
SLICES = (("top 1%", 0.0, 0.01), ("top 5%", 0.0, 0.05), ("top 10%", 0.0, 0.10), ("middle 80%", 0.10, 0.90),
          ("bottom 10%", 0.90, 1.0), ("bottom 5%", 0.95, 1.0), ("bottom 1%", 0.99, 1.0))
PRIOR_ITEMS = 10.0
LOW_CONF = 0.7
TAU = 0.90


# --------------------------------------------------------------------------- fast rho_wp on fixed strata


class Strata:
    """The headline's strata (proof x all-three cell), fixed by positions and goals, not by labels."""

    def __init__(self, pr, cell: np.ndarray):
        adj, far = pr.lag == 1, pr.lag >= cf.FAR_MIN
        use = np.flatnonzero(adj | far)
        s = cf._strata(pr.proof[use], cell[use])
        S = int(s.max()) + 1
        na = np.bincount(s, weights=adj[use].astype(float), minlength=S)
        nf = np.bincount(s, weights=far[use].astype(float), minlength=S)
        sp = np.zeros(S, np.int64)
        sp[s] = pr.proof[use]
        ok = (na > 0) & (nf > 0)
        self.pr, self.P = pr, pr.P
        self.use, self.s, self.adj = use, s, adj[use]
        self.na, self.nf, self.sp, self.ok = na, nf, sp, ok
        self.N = np.bincount(sp[ok], weights=na[ok], minlength=pr.P)
        # each pair's coefficient in A - F: +1 for a matched adjacent pair, -na/nf for a far pair of an ok stratum
        coef = np.zeros(len(pr.lag))
        okp = ok[s]
        coef[use[self.adj & okp]] = 1.0
        fw = np.divide(na, nf, out=np.zeros(S), where=nf > 0)
        coef[use[~self.adj & okp]] = -fw[s[~self.adj & okp]]
        self.coef = coef                                  # A - F = sum_p coef_p * switch_p (adjacent +, far -)

    def parts(self, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Per-proof ``A`` (matched adjacent switches) and ``F`` (switches the matched far pairs predict)."""
        pr = self.pr
        sw = (y[pr.I[self.use]] != y[pr.J[self.use]]).astype(float)
        S = len(self.na)
        sa = np.bincount(self.s, weights=sw * self.adj, minlength=S)
        sf = np.bincount(self.s, weights=sw * ~self.adj, minlength=S)
        ok = self.ok
        A = np.bincount(self.sp[ok], weights=sa[ok], minlength=self.P)
        F = np.bincount(self.sp[ok], weights=(self.na * sf / np.where(self.nf > 0, self.nf, 1))[ok],
                        minlength=self.P)
        return A, F


def trim_masks(A: np.ndarray, F: np.ndarray, N: np.ndarray) -> dict[str, np.ndarray]:
    """``headline_checks``' outcome-selected trims: proofs ranked by ``A - rho F`` (most coherent first)."""
    has = N > 0
    ratio = A.sum() / F.sum()
    io = np.argsort(A - ratio * F, kind="stable")
    out = {"none": np.ones(len(A), bool)}
    for name, frac, side in TRIMS:
        k = int(np.ceil(frac * has.sum()))
        idx = {"most": io[:k], "least": io[::-1][:k], "both": np.r_[io[:k], io[::-1][:k]]}[side]
        keep = np.ones(len(A), bool)
        keep[idx] = False
        out[name] = keep
    return out


def trims(A, F, N, W=None) -> dict:
    out = {}
    for name, keep in trim_masks(A, F, N).items():
        r = {"ratio": float(A[keep].sum() / F[keep].sum())}
        if W is not None:
            b = (W @ (A * keep)) / (W @ (F * keep))
            r["boot"] = b
            r["lo"], r["hi"] = interval(b)
        out[name] = r
    return out


def contributions(A, F, N) -> dict:
    """Share of ``1 - rho_wp`` carried by slices of proofs sorted by their contribution ``(F_p - A_p) / sum F``."""
    has = N > 0
    d = np.sort((F - A)[has])[::-1] / F.sum()
    n = len(d)
    out = {"gap": float(d.sum())}
    for name, lo, hi in SLICES:
        out[name] = float(d[int(np.floor(lo * n)):int(np.floor(hi * n))].sum())
    cum = np.r_[0, np.cumsum(d)]
    grid = np.linspace(0, 1, 101)
    out["curve"] = np.interp(grid * n, np.arange(n + 1), cum)
    return out


# --------------------------------------------------------------------------- per-area error rates


def eb_rates(n: pd.Series, err: pd.Series, pooled: float, prior: float = PRIOR_ITEMS) -> pd.Series:
    return (err + prior * pooled) / (n + prior)


def gold_rates(path=GOLD_CLASS) -> tuple[pd.DataFrame, float]:
    g = pd.read_csv(path, dtype={"msc": str})
    g = g[(g.scope == "all labelled") & g.judge.isin(["Claude Haiku 5.5", "Claude Sonnet 5.5"])]
    g["err"] = g.n * (1 - g.recall)
    a = g.groupby("msc").agg(n=("n", "mean"), err=("err", "mean"))
    pooled = osim.EPS_GOLD
    a["rate"] = eb_rates(a.n, a.err, pooled)
    a["raw"] = a.err / a.n
    return a.reset_index().rename(columns={"msc": "area"}), pooled


def expert_rates(path=EXPERT_ITEMS) -> tuple[pd.DataFrame, float]:
    e = pd.read_csv(path, dtype={"expert": str, "consensus": str})
    e = e[e.expert.notna() & e.consensus.notna() & (e.expert.str.len() > 0)]
    e["err"] = (e.expert != e.consensus).astype(float)
    pooled = float(e.err.mean())
    a = e.groupby("expert").agg(n=("err", "size"), err=("err", "sum"))
    a["rate"] = eb_rates(a.n, a.err, pooled)
    a["raw"] = a.err / a.n
    return a.reset_index().rename(columns={"expert": "area"}), pooled


def rate_vector(names: np.ndarray, table: pd.DataFrame, pooled: float) -> np.ndarray:
    m = dict(zip(table.area.astype(str), table.rate))
    return np.array([m.get(str(a), pooled) for a in names], float)


# --------------------------------------------------------------------------- no-order labellers with per-area errors


def content_draw(E, content: str, rng) -> np.ndarray:
    if content in cs.DETERMINISTIC:
        return getattr(E, content).copy()
    cdf = np.cumsum(E.Q, 1)
    cdf[:, -1] = 1.0
    return _categorical(cdf, rng)


def lay_errors(E, c: np.ndarray, rate: np.ndarray, lengths, scale: float, rng) -> np.ndarray:
    """Errors over content ``c``: a run starts at step ``t`` (not already in one) with probability
    ``min(1, scale * rate[c_t])``, lasts ``L`` labelled steps, and gives its steps one wrong area drawn from the
    judges' mix without ``c`` at the run's start.  ``lengths == (1,)`` and ``scale == 1``: independent errors at the
    per-area rates."""
    if scale <= 0:
        return c
    p = np.minimum(1.0, scale * rate[c])
    u = rng.random(len(c))
    L = rng.choice(np.asarray(lengths), len(c))
    if tuple(lengths) == (1,):
        inrun, origin = u < p, np.arange(len(c))
    else:
        inrun, origin = osim.run_cover(E.pos, u < p, L)
    starts = np.flatnonzero(inrun & (origin == np.arange(len(c))))
    w = np.full(len(c), -1, np.int64)
    w[starts] = _categorical(osim.wrong_cdf(E.mix)[c[starts]], rng)
    x = c.copy()
    x[inrun] = w[origin[inrun]]
    return x


def far_switch(E, y) -> float:
    far = E.pr.lag >= cf.FAR_MIN
    return float((y[E.pr.I[far]] != y[E.pr.J[far]]).mean())


def calibrate_scale(E, content, rate, lengths, *, target_share=None, target_far=None, seed=7, reps=3) -> float:
    """``scale`` at which the realised error share (or the far switch rate) hits its target (bisection on fixed
    draws)."""
    def stat(scale):
        v = []
        for r in range(reps if content == "sampled" or target_far is not None else 1):
            rng = np.random.default_rng([seed, r])
            c = content_draw(E, content, rng)
            x = lay_errors(E, c, rate, lengths, scale, rng)
            v.append(far_switch(E, x) if target_far is not None else float((x != c).mean()))
        return float(np.mean(v))
    target = target_far if target_far is not None else target_share
    if stat(0.0) >= target:
        return 0.0
    lo, hi = 0.0, 1.0
    while stat(hi) < target and hi < 64:
        lo, hi = hi, hi * 2
    for _ in range(18):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if stat(mid) < target else (lo, mid)
    return (lo + hi) / 2


# --------------------------------------------------------------------------- intervals


def bca(theta: float, boot: np.ndarray, jack: np.ndarray, level: float = 0.95) -> list[float]:
    b = boot[np.isfinite(boot)]
    z0 = stats.norm.ppf(np.clip((b < theta).mean() + 0.5 * (b == theta).mean(), 1e-6, 1 - 1e-6))
    jm = jack.mean()
    num, den = ((jm - jack) ** 3).sum(), 6 * (((jm - jack) ** 2).sum() ** 1.5)
    a = num / den if den > 0 else 0.0
    out = []
    for q in ((1 - level) / 2, (1 + level) / 2):
        z = stats.norm.ppf(q)
        out.append(float(np.quantile(b, stats.norm.cdf(z0 + (z0 + z) / (1 - a * (z0 + z))))))
    return out


def log_wald(A, F, level: float = 0.95) -> list[float]:
    keep = (A > 0) | (F > 0)
    A, F = A[keep], F[keep]
    P = len(A)
    r = A.sum() / F.sum()
    z = A / A.sum() - F / F.sum()
    se = math.sqrt(P / (P - 1) * (z ** 2).sum())
    q = stats.norm.ppf((1 + level) / 2)
    return [float(r * math.exp(-q * se)), float(r * math.exp(q * se))]


def jackknife(A, F) -> np.ndarray:
    keep = (A > 0) | (F > 0)
    A, F = A[keep], F[keep]
    return (A.sum() - A) / (F.sum() - F)


def cp(k: int, n: int) -> list[float]:
    lo = 0.0 if k == 0 else float(stats.beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(stats.beta.ppf(0.975, k + 1, n - k))
    return [lo, hi]


# --------------------------------------------------------------------------- breakdown point


class Breakdown:
    """Relabel the fewest steps so that ``sum_p c_p switch_p >= 0`` with ``c = coef`` for adjacent pairs and
    ``t * coef`` for far pairs (``A - t F >= 0``).  Each step changes at most once, to a fresh area (every pair it
    is in becomes a switch) or to the area of one of its partners."""

    def __init__(self, I, J, coef_adj, coef_far, y, n_steps):
        self.I, self.J = I, J
        self.ca, self.cf = coef_adj, coef_far           # per pair: adjacent part (>= 0), far part (<= 0)
        self.y0 = y.copy()
        self.n = n_steps
        inc_s = np.r_[I, J]
        inc_p = np.r_[np.arange(len(I)), np.arange(len(I))]
        o = np.argsort(inc_s, kind="stable")
        self.inc_p = inc_p[o]
        self.ptr = np.r_[0, np.cumsum(np.bincount(inc_s, minlength=n_steps))]

    def coef(self, t: float) -> np.ndarray:
        return self.ca + t * self.cf

    def gain_of(self, i, y, c):
        ps = self.inc_p[self.ptr[i]:self.ptr[i + 1]]
        if len(ps) == 0:
            return 0.0, -1
        other = np.where(self.I[ps] == i, self.J[ps], self.I[ps])
        yo, cc = y[other], c[ps]
        sw = (yo != y[i])
        fresh = float((cc * (~sw)).sum())
        best, lab = fresh, -1
        for b in np.unique(yo):
            if b == y[i]:
                continue
            g = fresh - float(cc[yo == b].sum())
            if g > best:
                best, lab = g, int(b)
        return best, lab

    def upper_bound(self, t: float, allowed: np.ndarray | None = None, extra: float = 0.0, log=print) -> dict:
        """Greedy relabelling until ``A - t F >= 0``; ``extra`` keeps going until the gain also covers ``extra`` times
        the need (for the bootstrap)."""
        y = self.y0.copy().astype(np.int64)
        c = self.coef(t)
        sw = (y[self.I] != y[self.J])
        G0 = float((c * sw).sum())
        need = -G0
        fresh_id = int(y.max()) + 1
        allowed = np.ones(self.n, bool) if allowed is None else allowed
        done = np.zeros(self.n, bool)
        ver = np.zeros(self.n, np.int64)
        heap = []
        for i in np.flatnonzero(allowed):
            g, _ = self.gain_of(i, y, c)
            if g > 0:
                heap.append((-g, int(i), 0))
        heapq.heapify(heap)
        path, total = [], 0.0
        A_adj = float((self.ca * sw).sum())
        F_far = float((-self.cf * sw).sum())
        while heap and total < need * (1 + extra):
            ng, i, v = heapq.heappop(heap)
            if done[i] or v != ver[i]:
                continue
            g, lab = self.gain_of(i, y, c)
            if g <= 1e-12:
                continue
            if g < -ng - 1e-12:                       # stale: push back with its true gain
                ver[i] += 1
                heapq.heappush(heap, (-g, i, int(ver[i])))
                continue
            ps = self.inc_p[self.ptr[i]:self.ptr[i + 1]]
            before = (y[self.I[ps]] != y[self.J[ps]])
            if lab < 0:
                lab, fresh_id = fresh_id, fresh_id + 1
            y[i] = lab
            after = (y[self.I[ps]] != y[self.J[ps]])
            dsw = after.astype(float) - before
            A_adj += float((self.ca[ps] * dsw).sum())
            F_far += float((-self.cf[ps] * dsw).sum())
            total += g
            done[i] = True
            path.append({"step": i, "gain": g, "A": A_adj, "F": F_far})
            other = np.where(self.I[ps] == i, self.J[ps], self.I[ps])
            for j in np.unique(other):
                if done[j] or not allowed[j]:
                    continue
                gj, _ = self.gain_of(j, y, c)
                ver[j] += 1
                if gj > 0:
                    heapq.heappush(heap, (-gj, int(j), int(ver[j])))
        path = pd.DataFrame(path)
        k = int(np.searchsorted(np.cumsum(path.gain.to_numpy()), need - 1e-9) + 1) if len(path) else 0
        reached = bool(len(path) and path.gain.sum() >= need - 1e-9)
        return {"need": need, "steps": k if reached else None, "reached": reached, "path": path, "y": y}

    def lower_bound(self, t: float, allowed: np.ndarray | None = None) -> dict:
        """No set of ``k`` steps can gain more than the sum of their ``k`` largest per-step bounds, the sum over the
        step's pairs of each pair's largest possible gain."""
        c = self.coef(t)
        sw = (self.y0[self.I] != self.y0[self.J])
        G0 = float((c * sw).sum())
        m = np.where(c > 0, c * ~sw, -c * sw)
        u = np.bincount(self.I, weights=m, minlength=self.n) + np.bincount(self.J, weights=m, minlength=self.n)
        if allowed is not None:
            u = u * allowed
        top = np.cumsum(np.sort(u)[::-1])
        need = -G0
        k = int(np.searchsorted(top, need - 1e-9) + 1)
        return {"need": need, "steps": k if top[-1] >= need - 1e-9 else None, "u": u}


def bootstrap_breakdown(path: pd.DataFrame, pidx_step: np.ndarray, G0_p: np.ndarray, n_p: np.ndarray,
                        W: np.ndarray) -> np.ndarray:
    """Share of steps in the greedy order (reweighted by each proof's bootstrap count) at which the reweighted gain
    first covers the reweighted need.  NaN where the recorded path is too short."""
    pp = pidx_step[path.step.to_numpy()]
    g = path.gain.to_numpy()
    out = np.full(len(W), np.nan)
    for b, w in enumerate(W):
        need = -(w * G0_p).sum()
        wg = w[pp] * g
        cum = np.cumsum(wg)
        if len(cum) == 0 or cum[-1] < need:
            continue
        k = int(np.searchsorted(cum, need - 1e-9))
        out[b] = w[pp[:k + 1]].sum() / (w * n_p).sum()
    return out


# --------------------------------------------------------------------------- the run


def null_specs(E, gold, expert, log=print) -> list[dict]:
    specs = []
    for c in CONTENTS:
        specs.append({"content": c, "null": "no errors", "rate": np.zeros(E.K), "lengths": (1,), "scale": 0.0})
        for prof, (rate, _) in (("gold", gold), ("expert", expert)):
            specs.append({"content": c, "null": f"independent, {prof} per-area", "rate": rate, "lengths": (1,),
                          "scale": 1.0})
            target = float(rate[content_draw(E, c, np.random.default_rng(0))].mean())
            sc = calibrate_scale(E, c, rate, (1, 2, 3, 4), target_share=target)
            specs.append({"content": c, "null": f"runs 1-4, {prof} per-area", "rate": rate,
                          "lengths": (1, 2, 3, 4), "scale": sc})
        rate = expert[0]
        sc = calibrate_scale(E, c, rate, (1, 2, 3, 4), target_far=E.real_far_switch)
        specs.append({"content": c, "null": "runs 1-4, expert profile, far matched", "rate": rate,
                      "lengths": (1, 2, 3, 4), "scale": sc})
        log(f"  {c}: run scales gold {specs[-5]['scale']:.3f}, expert {specs[-2]['scale']:.3f}, far matched {sc:.3f}")
    return specs


def replicate(E, ST, spec, rep, seed) -> tuple[dict, dict]:
    sd = np.random.SeedSequence([seed, CONTENTS.index(spec["content"]), zlib.crc32(spec["null"].encode()), rep])
    rng = np.random.default_rng(sd)
    c = content_draw(E, spec["content"], rng)
    x = lay_errors(E, c, spec["rate"], spec["lengths"], spec["scale"], rng)
    A, F = ST.parts(x)
    tr = trims(A, F, ST.N)
    co = contributions(A, F, ST.N)
    row = {"content": spec["content"], "null": spec["null"], "rep": rep, "error_share": float((x != c).mean()),
           "far_switch": far_switch(E, x), "rho_wp": tr["none"]["ratio"],
           **{f"trim:{k}": v["ratio"] for k, v in tr.items() if k != "none"},
           **{f"slice:{k}": co[k] for k, *_ in SLICES}}
    return row, {"curve": co["curve"]}


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, out=DEFAULT_OUT, figures=None, *, reps: int = 100,
        cov_reps: int = 200, n_boot: int = 2000, seed: int = 0, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    D = cf.load_pilot(labels, steps)
    log("building the real pairs, cells and the goal-only classifiers")
    E = cs.prepare(D["steps"], seed=seed, log=log)
    pr = E.pr
    ST = Strata(pr, E.cells["all3"])
    W = proof_bootstrap(pr.P, n_boot, seed)
    S: dict = {"inputs": {"labels": str(labels), "steps": str(steps), "steps_labelled": int(len(E.pos)),
                          "proofs": int(pr.P), "pairs": int(len(pr.lag)), "reps": reps, "coverage_reps": cov_reps,
                          "n_boot": n_boot, "seed": seed}}

    # ---- the judges
    A, F = ST.parts(E.yreal)
    jt = trims(A, F, ST.N, W)
    S["judges"] = {"rho_wp": jt["none"]["ratio"], "ci": [jt["none"]["lo"], jt["none"]["hi"]],
                   "trims": {k: {"ratio": v["ratio"], "ci": [v["lo"], v["hi"]]} for k, v in jt.items() if k != "none"},
                   "far_switch": E.real_far_switch, "classifier_rho_wp": E.classifier["rho_wp_all3"]}
    jc = contributions(A, F, ST.N)
    S["judges"]["slices"] = {k: jc[k] for k, *_ in SLICES}
    S["judges"]["gap"] = jc["gap"]
    # bootstrap of the slices (proofs resampled, then re-sorted)
    jb = []
    rng = np.random.default_rng(seed + 3)
    for _ in range(200):
        idx = rng.integers(0, pr.P, pr.P)
        cb = contributions(A[idx], F[idx], ST.N[idx])
        jb.append({k: cb[k] for k, *_ in SLICES})
    jb = pd.DataFrame(jb)
    S["judges"]["slices_ci"] = {k: interval(jb[k].to_numpy()) for k, *_ in SLICES}
    log(f"judges: rho_wp {S['judges']['rho_wp']:.3f}; trims " +
        ", ".join(f"{k} {v['ratio']:.3f}" for k, v in S["judges"]["trims"].items()))

    # ---- per-area rates
    gt, gp = gold_rates()
    et, ep = expert_rates()
    gold = (rate_vector(E.names, gt, gp), gp)
    expert = (rate_vector(E.names, et, ep), ep)
    mix = pd.Series(E.mix, index=E.names)
    rates = pd.DataFrame({"area": E.names, "share_of_steps": E.mix, "gold_rate": gold[0], "expert_rate": expert[0]})
    rates = rates.merge(gt[["area", "n", "raw"]].rename(columns={"n": "gold_items", "raw": "gold_raw"}), "left", "area")
    rates = rates.merge(et[["area", "n", "raw"]].rename(columns={"n": "expert_items", "raw": "expert_raw"}), "left",
                        "area")
    rates.sort_values("share_of_steps", ascending=False).to_csv(out / "rates.csv", index=False)
    S["rates"] = {"gold_pooled": gp, "expert_pooled": ep,
                  "gold_weighted": float((mix * gold[0]).sum()), "expert_weighted": float((mix * expert[0]).sum()),
                  "gold_areas_with_data": int(gt.area.isin(E.names).sum()),
                  "expert_areas_with_data": int(et.area.isin(E.names).sum()), "prior_items": PRIOR_ITEMS}

    # ---- no-order nulls
    specs = null_specs(E, gold, expert, log)
    rows, curves = [], {}
    for sp in specs:
        cc = []
        for r in range(reps):
            row, extra = replicate(E, ST, sp, r, seed)
            row["scale"] = sp["scale"]
            rows.append(row)
            cc.append(extra["curve"])
        curves[(sp["content"], sp["null"])] = np.array(cc)
        d = pd.DataFrame(rows[-reps:])
        log(f"  {sp['content']:8s} {sp['null']:40s} rho_wp {d.rho_wp.mean():.3f} (sd {d.rho_wp.std():.3f}); "
            f"5% most {d['trim:5% most coherent'].mean():.3f}, 5% least {d['trim:5% least coherent'].mean():.3f}; "
            f"errors {d.error_share.mean():.3f}, far {d.far_switch.mean():.3f}")
    G = pd.DataFrame(rows)
    G.to_csv(out / "null_grid.csv", index=False)

    # judges against each null, trim by trim
    cmp = []
    rngc = np.random.default_rng(seed + 11)
    for (content, null), d in G.groupby(["content", "null"], sort=False):
        for name in ["none", *[t[0] for t in TRIMS]]:
            col = "rho_wp" if name == "none" else f"trim:{name}"
            nv = d[col].to_numpy(float)
            obs = jt[name]["ratio"]
            eff = jt[name]["boot"] / rngc.choice(nv, len(jt[name]["boot"]))
            cmp.append({"content": content, "null": null, "trim": name, "judges": obs, "null_mean": float(nv.mean()),
                        "null_sd": float(nv.std(ddof=1)), "null_lo": float(np.quantile(nv, 0.025)),
                        "null_hi": float(np.quantile(nv, 0.975)), "effect": float(obs / nv.mean()),
                        "effect_lo": interval(eff)[0], "effect_hi": interval(eff)[1],
                        "p_low": float((1 + (nv <= obs).sum()) / (len(nv) + 1)),
                        "p_high": float((1 + (nv >= obs).sum()) / (len(nv) + 1))})
    C = pd.DataFrame(cmp)
    C.to_csv(out / "trims_vs_null.csv", index=False)
    S["trims_vs_null"] = cmp
    sl = []
    for (content, null), d in G.groupby(["content", "null"], sort=False):
        for name, *_ in SLICES:
            nv = d[f"slice:{name}"].to_numpy(float)
            sl.append({"content": content, "null": null, "slice": name, "judges": S["judges"]["slices"][name],
                       "null_mean": float(nv.mean()), "null_lo": float(np.quantile(nv, 0.025)),
                       "null_hi": float(np.quantile(nv, 0.975)),
                       "excess": float(S["judges"]["slices"][name] - nv.mean())})
    S["slices_vs_null"] = sl

    # ---- a known order effect spread evenly: trims, slices, coverage
    cov, orows, ocurves = [], [], {}
    S["order_effect"] = {}
    for content in CONTENTS:
        def tau_of(g):
            return cs.true_ratios(E, content, 0.02, g)["tau_all3"]
        lo, hi = 0.0, 0.6
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if tau_of(mid) > TAU else (lo, mid)
        gamma = (lo + hi) / 2
        tau = tau_of(gamma)
        r0 = []
        for r in range(50):
            sd = int(np.random.SeedSequence([seed, 98, CONTENTS.index(content), r]).generate_state(1)[0])
            A0, F0 = ST.parts(cs.simulate(E, content, 0.02, (0.0,), sd)[0])
            r0.append(A0.sum() / F0.sum())
        rho0 = float(np.mean(r0))
        S["order_effect"][content] = {"gamma": gamma, "tau": tau, "rho_wp_no_order": rho0}
        log(f"  order effect {content}: gamma {gamma:.4f}, tau {tau:.4f}, rho_wp with no order {rho0:.4f}")
        cc = []
        for r in range(cov_reps):
            sd = int(np.random.SeedSequence([seed, 99, CONTENTS.index(content), r]).generate_state(1)[0])
            y = cs.simulate(E, content, 0.02, (gamma,), sd)[0]
            A1, F1 = ST.parts(y)
            rho = A1.sum() / F1.sum()
            b = (W @ A1) / (W @ F1)
            pct = interval(b)
            bc = bca(rho, b, jackknife(A1, F1))
            lw = log_wald(A1, F1)
            tr = trims(A1, F1, ST.N)
            co = contributions(A1, F1, ST.N)
            cc.append(co["curve"])
            orows.append({"content": content, "rep": r, "rho_wp": rho, "tau": tau,
                          "pct_lo": pct[0], "pct_hi": pct[1], "bca_lo": bc[0], "bca_hi": bc[1],
                          "wald_lo": lw[0], "wald_hi": lw[1],
                          **{f"trim:{k}": v["ratio"] for k, v in tr.items() if k != "none"},
                          **{f"slice:{k}": co[k] for k, *_ in SLICES}})
        ocurves[content] = np.array(cc)
        d = pd.DataFrame(orows[-cov_reps:])
        R = len(d)
        mu = float(d.rho_wp.mean())
        crow = {"content": content, "gamma": gamma, "tau": tau, "rho_wp_no_order": rho0, "reps": R,
                "rho_wp_mean": mu, "rho_wp_sd": float(d.rho_wp.std(ddof=1)), "bias": float(mu - tau)}
        for m in ("pct", "bca", "wald"):
            k = int(((d[f"{m}_lo"] <= mu) & (d[f"{m}_hi"] >= mu)).sum())
            crow[f"{m}_coverage_mean"] = k / R
            crow[f"{m}_coverage_mean_ci"] = cp(k, R)
            k = int(((d[f"{m}_lo"] / rho0 <= tau) & (d[f"{m}_hi"] / rho0 >= tau)).sum())
            crow[f"{m}_coverage_calibrated"] = k / R
            crow[f"{m}_coverage_calibrated_ci"] = cp(k, R)
            k = int(((d[f"{m}_lo"] <= tau) & (d[f"{m}_hi"] >= tau)).sum())
            crow[f"{m}_coverage"] = k / R
            crow[f"{m}_coverage_ci"] = cp(k, R)
            crow[f"{m}_width"] = float((d[f"{m}_hi"] - d[f"{m}_lo"]).mean())
            crow[f"{m}_miss_low"] = float((d[f"{m}_hi"] < tau).mean())
            crow[f"{m}_miss_high"] = float((d[f"{m}_lo"] > tau).mean())
        cov.append(crow)
        log(f"  coverage {content}: rho_wp {crow['rho_wp_mean']:.3f} vs tau {tau:.3f}; percentile "
            f"{crow['pct_coverage']:.2f}, BCa {crow['bca_coverage']:.2f}, log Wald {crow['wald_coverage']:.2f}; "
            f"of the mean {crow['pct_coverage_mean']:.2f}/{crow['bca_coverage_mean']:.2f}/{crow['wald_coverage_mean']:.2f}; "
            f"calibrated {crow['pct_coverage_calibrated']:.2f}/{crow['bca_coverage_calibrated']:.2f}/"
            f"{crow['wald_coverage_calibrated']:.2f}")
    O = pd.DataFrame(orows)
    O.to_csv(out / "order_effect_grid.csv", index=False)
    pd.DataFrame(cov).to_csv(out / "coverage.csv", index=False)
    S["coverage"] = cov
    oe = []
    for content, d in O.groupby("content", sort=False):
        for name in ["none", *[t[0] for t in TRIMS]]:
            col = "rho_wp" if name == "none" else f"trim:{name}"
            oe.append({"content": content, "trim": name, "mean": float(d[col].mean()),
                       "lo": float(d[col].quantile(0.025)), "hi": float(d[col].quantile(0.975))})
        for name, *_ in SLICES:
            oe.append({"content": content, "slice": name, "mean": float(d[f"slice:{name}"].mean()),
                       "lo": float(d[f"slice:{name}"].quantile(0.025)),
                       "hi": float(d[f"slice:{name}"].quantile(0.975))})
    S["order_effect_trims"] = oe

    # ---- breakdown point
    log("breakdown point")
    BD = Breakdown(pr.I, pr.J, np.where(ST.coef > 0, ST.coef, 0.0), np.where(ST.coef < 0, ST.coef, 0.0),
                   E.yreal, len(E.pos))
    allst = D["steps"]
    raw = read_table(labels)
    raw = raw.assign(proof_id=raw.proof_id.astype(str), step=pd.to_numeric(raw.step).astype("int64"))
    raw = raw[(raw.step >= 0) & raw.judge.astype(str).isin([cf.HAIKU, cf.SONNET])]
    if "confidence" in raw.columns:
        conf = raw.groupby(["proof_id", "step"]).confidence.min().rename("cmin").reset_index()
        cmin = allst[["proof_id", "step"]].merge(conf, how="left", on=["proof_id", "step"]).cmin.to_numpy(float)
    else:
        cmin = np.full(len(allst), np.nan)
    cmin = cmin[pr.rows]
    dis = (allst.haiku.notna() & allst.sonnet.notna() & (allst.haiku != allst.sonnet)).to_numpy()
    pid = allst.proof_id.to_numpy()
    same_prev = np.r_[False, pid[1:] == pid[:-1]]
    same_next = np.r_[pid[:-1] == pid[1:], False]
    near = dis | (np.r_[False, dis[:-1]] & same_prev) | (np.r_[dis[1:], False] & same_next)
    near = near[pr.rows]
    restrictions = {"any step": None, f"steps with a judge confidence below {LOW_CONF}": cmin < LOW_CONF,
                    "steps the judges disagree on, or next to one": near}
    S["restriction_sizes"] = {k: (int(len(E.pos)) if v is None else int(v.sum())) for k, v in restrictions.items()}
    targets = {"rho_wp = 1": 1.0, f"rho_wp = {E.classifier['rho_wp_all3']:.3f} (calibrated 1)":
               float(E.classifier["rho_wp_all3"])}
    bd = []
    n_p = np.bincount(pr.pidx, minlength=pr.P).astype(float)
    pidx_step = pr.pidx
    paths = {}
    for tname, t in targets.items():
        c = BD.coef(t)
        sw = (E.yreal[pr.I] != E.yreal[pr.J])
        G0_p = np.bincount(pr.proof, weights=c * sw, minlength=pr.P)
        for rname, allowed in restrictions.items():
            lb = BD.lower_bound(t, allowed)
            ub = BD.upper_bound(t, allowed, extra=0.5 if allowed is None else 0.0, log=log)
            row = {"target": tname, "t": t, "errors_at": rname, "need": ub["need"],
                   "lower_steps": lb["steps"], "upper_steps": ub["steps"], "reached": ub["reached"],
                   "lower_share": lb["steps"] / len(E.pos) if lb["steps"] else None,
                   "upper_share": ub["steps"] / len(E.pos) if ub["steps"] else None}
            if ub["reached"]:
                k = ub["steps"]
                p = ub["path"].iloc[:k]
                row["proofs_touched"] = int(len(np.unique(pidx_step[p.step.to_numpy()])))
                row["proofs_touched_share"] = row["proofs_touched"] / pr.P
                # check: the first k relabels alone reach the target
                y2 = E.yreal.copy().astype(np.int64)
                y2[p.step.to_numpy()] = ub["y"][p.step.to_numpy()]
                A2, F2 = ST.parts(y2)
                row["check_rho_wp"] = float(A2.sum() / F2.sum())
                if allowed is None:
                    bb = bootstrap_breakdown(ub["path"], pidx_step, G0_p, n_p, W[:500])
                    row["upper_share_ci"] = interval(bb)
                    row["boot_missing"] = int(np.isnan(bb).sum())
                    paths[tname] = ub["path"]
            bd.append(row)
            log(f"  {tname}, {rname}: lower {row['lower_share']}, upper {row['upper_share']} "
                f"(check {row.get('check_rho_wp')})")
    S["breakdown"] = bd
    pth = []
    for tname, p in paths.items():
        q = p.copy()
        q["target"] = tname
        q["steps_changed"] = np.arange(1, len(q) + 1)
        q["share"] = q.steps_changed / len(E.pos)
        q["rho_wp"] = q.A / q.F
        pth.append(q)
    pd.concat(pth).to_csv(out / "breakdown_path.csv", index=False)

    # ---- structured counterpart: per-area runs, scaled
    log("structured inversion")
    inv, inv_rows = [], []
    shares = (0.0025, 0.005, 0.01, 0.02, 0.04, 0.08)
    for prof, (rate, _) in (("gold", gold), ("expert", expert)):
        for content in CONTENTS:
            pts = []
            for sh in shares:
                sc = calibrate_scale(E, content, rate, (1, 2, 3, 4), target_share=sh)
                vals, errs = [], []
                for r in range(30):
                    rng = np.random.default_rng([seed, 5, CONTENTS.index(content), int(sh * 1e4), r])
                    c = content_draw(E, content, rng)
                    x = lay_errors(E, c, rate, (1, 2, 3, 4), sc, rng)
                    A3, F3 = ST.parts(x)
                    vals.append(A3.sum() / F3.sum())
                    errs.append(float((x != c).mean()))
                pts.append((float(np.mean(errs)), float(np.mean(vals)), float(np.std(vals, ddof=1))))
                inv_rows.append({"profile": prof, "content": content, "target_share": sh, "error_share": pts[-1][0],
                                 "rho_wp": pts[-1][1], "sd": pts[-1][2]})
            base = cs.estimates(E, content_draw(E, content, np.random.default_rng(1)), n_perm=0, seed=0)["rho_wp_all3"]
            xs = np.r_[0.0, [p[0] for p in pts]]
            ys = np.r_[base, [p[1] for p in pts]]
            obs = S["judges"]["rho_wp"]
            cross = None
            for k in range(1, len(xs)):
                if ys[k - 1] >= obs >= ys[k]:
                    cross = float(np.interp(obs, [ys[k], ys[k - 1]], [xs[k], xs[k - 1]]))
                    break
            if ys[0] <= obs:
                cross = 0.0
            inv.append({"profile": prof, "content": content, "rho_wp_no_errors": float(base),
                        "share_reaching_judges": cross})
            log(f"  {prof} {content}: reaches {obs:.3f} at error share {cross}")
    pd.DataFrame(inv_rows).to_csv(out / "inversion.csv", index=False)
    S["inversion"] = inv
    S["seconds"] = time.time() - t0

    (out / "summary.json").write_text(json.dumps(osim._jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    try:
        draw(S, G, curves, ocurves, jc, pd.concat(pth), pd.DataFrame(inv_rows), out, figures)
    except ImportError as e:                                     # matplotlib missing
        log(f"no figure: {e}")
    log(f"done in {S['seconds']:.0f}s")
    return S


# --------------------------------------------------------------------------- report


def _f(x, d=3):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"


def _ci(v, d=3):
    return f"[{_f(v[0], d)}, {_f(v[1], d)}]"


def _pct(x, d=2):
    return "n/a" if x is None else f"{100 * x:.{d}f}%"


def markdown(S: dict) -> str:
    J = S["judges"]
    i = S["inputs"]
    L = ["# Where the order effect lives, and how much judge error would explain it", "",
         f"Inputs: `{i['labels']}`, `{i['steps']}`. {i['steps_labelled']} consensus-labelled steps of {i['proofs']} "
         f"proofs, {i['pairs']} pairs. Nulls: {i['reps']} replicates each; known order effect: {i['coverage_reps']} "
         f"replicates per labeller; {i['n_boot']} proof bootstrap draws; seed {i['seed']}. No API call.", "",
         "rho_wp: within-proof matched ratio (adjacent switch rate over the far switch rate at matched goal "
         "similarity, all-three-measures cells). Trims drop the proofs with the most negative (most coherent) or most "
         "positive (least coherent) A_p - rho F_p, as in `headline_checks` section 3.", "",
         "## Judges", "",
         f"rho_wp {_f(J['rho_wp'])} {_ci(J['ci'])}; goal-only classifier on the same pairs {_f(J['classifier_rho_wp'])}.", "",
         "| trim | judges [95% CI] |", "|---|---|"]
    for k, v in J["trims"].items():
        L.append(f"| {k} | {_f(v['ratio'])} {_ci(v['ci'])} |")
    r = S["rates"]
    L += ["", "## Per-area error rates", "",
          f"Gold problems (pooled {_f(r['gold_pooled'])}, {r['gold_areas_with_data']} areas with gold items) and expert "
          f"step labels (pooled {_f(r['expert_pooled'])}, {r['expert_areas_with_data']} areas), shrunk toward the pooled "
          f"rate with a prior worth {r['prior_items']:.0f} items. Weighted by the areas' shares of labelled steps: "
          f"gold {_f(r['gold_weighted'])}, expert {_f(r['expert_weighted'])}. Table: `rates.csv`.", "",
          "## 1. Trims under no-order labellers", "",
          "Judges' trimmed ratio, the null's mean [2.5%, 97.5% of replicates], and the calibrated value (judges over "
          "null mean, interval from the judges' proof bootstrap and the null's spread).", "",
          "| labeller | null | trim | judges | null mean [range] | calibrated [95% CI] |", "|---|---|---|---|---|---|"]
    for c in S["trims_vs_null"]:
        L.append(f"| {NAME[c['content']]} | {c['null']} | {c['trim']} | {_f(c['judges'])} | {_f(c['null_mean'])} "
                 f"[{_f(c['null_lo'])}, {_f(c['null_hi'])}] | {_f(c['effect'])} [{_f(c['effect_lo'])}, "
                 f"{_f(c['effect_hi'])}] |")
    L += ["", "Known order effect spread over all proofs (tau 0.90, independent errors 0.02):", "",
          "| labeller | trim | mean [2.5%, 97.5%] |", "|---|---|---|"]
    for o in S["order_effect_trims"]:
        if "trim" in o:
            L.append(f"| {NAME[o['content']]} | {o['trim']} | {_f(o['mean'])} [{_f(o['lo'])}, {_f(o['hi'])}] |")
    L += ["", "## 2. Where the gap 1 - rho_wp sits", "",
          f"Judges' gap {_f(J['gap'])}. Proofs sorted by contribution (F_p - A_p) / sum F; each slice's sum. 95% CI "
          "for the judges from 200 proof bootstrap draws.", "",
          "| slice | judges [95% CI] |", "|---|---|"]
    for k, *_ in SLICES:
        L.append(f"| {k} | {_f(J['slices'][k])} {_ci(J['slices_ci'][k])} |")
    L += ["", "| labeller | null | slice | judges | null mean [range] | judges minus null |", "|---|---|---|---|---|---|"]
    for s in S["slices_vs_null"]:
        L.append(f"| {NAME[s['content']]} | {s['null']} | {s['slice']} | {_f(s['judges'])} | {_f(s['null_mean'])} "
                 f"[{_f(s['null_lo'])}, {_f(s['null_hi'])}] | {_f(s['excess'])} |")
    L += ["", "| labeller (known order effect) | slice | mean [2.5%, 97.5%] |", "|---|---|---|"]
    for o in S["order_effect_trims"]:
        if "slice" in o:
            L.append(f"| {NAME[o['content']]} | {o['slice']} | {_f(o['mean'])} [{_f(o['lo'])}, {_f(o['hi'])}] |")
    L += ["", "## 3. Interval coverage at a known tau", "",
          "Order effect by copying (gamma) set so that the true effect tau is 0.90, independent errors 0.02. Coverage "
          "of tau itself; of the estimator's own mean over replicates (how well the interval measures its estimand); "
          "and of tau after dividing the interval by the labeller's rho_wp with no order (50 replicates). "
          "Clopper-Pearson intervals.", "",
          "| labeller | gamma | rho_wp with no order | rho_wp mean (sd) | interval | covers tau | covers the mean | "
          "covers tau, calibrated | mean width |", "|---|---|---|---|---|---|---|---|---|"]
    for c in S["coverage"]:
        for m, mn in (("pct", "percentile"), ("bca", "BCa"), ("wald", "log Wald")):
            L.append(f"| {NAME[c['content']]} | {_f(c['gamma'], 4)} | {_f(c['rho_wp_no_order'])} | "
                     f"{_f(c['rho_wp_mean'])} ({_f(c['rho_wp_sd'])}) | {mn} | {_f(c[m + '_coverage'], 2)} "
                     f"{_ci(c[m + '_coverage_ci'], 2)} | {_f(c[m + '_coverage_mean'], 2)} "
                     f"{_ci(c[m + '_coverage_mean_ci'], 2)} | {_f(c[m + '_coverage_calibrated'], 2)} "
                     f"{_ci(c[m + '_coverage_calibrated_ci'], 2)} | {_f(c[m + '_width'])} |")
    L += ["", "## 4. Breakdown point", "",
          "Smallest share of consensus-labelled steps whose relabelling brings rho_wp to the target. Lower: sum of "
          "per-step bounds; upper: greedy relabelling (checked by recomputing rho_wp). Upper interval: 500 proof "
          "bootstrap draws along the same greedy order.", "",
          "| target | errors allowed at | steps there | need (A - tF) | lower | upper [95% CI] | proofs touched | check rho_wp |",
          "|---|---|---|---|---|---|---|---|"]
    for b in S["breakdown"]:
        up = _pct(b["upper_share"]) + (f" [{_pct(b['upper_share_ci'][0])}, {_pct(b['upper_share_ci'][1])}]"
                                       if b.get("upper_share_ci") else "")
        L.append(f"| {b['target']} | {b['errors_at']} | {S['restriction_sizes'][b['errors_at']]} | {_f(b['need'], 1)} | "
                 f"{_pct(b['lower_share'])} ({b['lower_steps']}) | {up} ({b['upper_steps']}) | "
                 f"{b.get('proofs_touched', 'n/a')} | {_f(b.get('check_rho_wp'))} |")
    L += ["", "Structured counterpart: share of steps in error runs of 1 to 4, shaped like the per-area profile, at "
          "which a no-order labeller's mean rho_wp (30 replicates per point, linear interpolation) reaches the judges' "
          f"{_f(J['rho_wp'])}.", "",
          "| profile | labeller | rho_wp without errors | error share reaching the judges |", "|---|---|---|---|"]
    for v in S["inversion"]:
        L.append(f"| {v['profile']} | {NAME[v['content']]} | {_f(v['rho_wp_no_errors'])} | "
                 f"{_pct(v['share_reaching_judges'])} |")
    L += ["", f"Total time {S['seconds']:.0f} s.", ""]
    return "\n".join(L)


# --------------------------------------------------------------------------- figure


def draw(S, G, curves, ocurves, jc, paths, inv, out: Path, figures=None):
    """A: the trims (judges, a no-order labeller with independent per-area errors, an even order effect).
    B: running sum of proof contributions to 1 - rho_wp.  C: rho_wp against the share of steps changed."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    from . import style
    content, null = "sampled", "independent, gold per-area"
    gray, blue = style.COLORS["gray_dark"], style.COLORS["blue"]
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.55), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.25, 1, 1]})
        # A: trims
        ax = axes[0]
        names = ["none", *[t[0] for t in TRIMS]]
        short = ["none", "1% most", "1% least", "1% both", "5% most", "5% least", "5% both"]
        x = np.arange(len(names))
        d = G[(G.content == content) & (G.null == null)]
        cols = ["rho_wp" if n == "none" else f"trim:{n}" for n in names]
        for k, c in enumerate(cols):
            ax.add_patch(plt.Rectangle((k - 0.32, d[c].quantile(0.025)), 0.64,
                                       d[c].quantile(0.975) - d[c].quantile(0.025),
                                       color=style.COLORS["gray_light"], lw=0, zorder=1))
        ax.plot(x, [d[c].mean() for c in cols], color=gray, marker="D", ms=3.2, ls="", zorder=2)
        oe = {o["trim"]: o for o in S["order_effect_trims"] if o.get("content") == content and "trim" in o}
        ax.plot(x + 0.22, [oe[n]["mean"] for n in names], color=blue, marker="s", ms=3.2, ls="", zorder=2)
        J = S["judges"]
        jv = [J["rho_wp"], *[J["trims"][n]["ratio"] for n in names[1:]]]
        jl = [J["ci"][0], *[J["trims"][n]["ci"][0] for n in names[1:]]]
        jh = [J["ci"][1], *[J["trims"][n]["ci"][1] for n in names[1:]]]
        ax.errorbar(x - 0.22, jv, yerr=[np.subtract(jv, jl), np.subtract(jh, jv)], color=style.HERO, marker="o",
                    ms=3.2, ls="", lw=1, zorder=3)
        ax.axhline(1, **style.REFERENCE_LINE)
        ax.set_xticks(x, short, rotation=60, ha="right", rotation_mode="anchor", fontsize=7.5)
        ax.set_xlabel("proofs dropped (most or least coherent)", fontsize=8)
        ax.set_ylabel(r"$\rho_{\mathrm{wp}}$ after dropping")
        # B: running sum of contributions
        ax = axes[1]
        grid = np.linspace(0, 100, 101)
        cn = curves[(content, null)]
        ax.fill_between(grid, np.quantile(cn, 0.025, 0), np.quantile(cn, 0.975, 0),
                        color=style.COLORS["gray_light"], lw=0)
        ax.plot(grid, cn.mean(0), color=gray, ls="--", lw=1.1)
        ax.plot(grid, ocurves[content].mean(0), color=blue, ls=":", lw=1.4)
        ax.plot(grid, jc["curve"], color=style.HERO, lw=1.5)
        ax.axhline(0, **style.REFERENCE_LINE)
        ax.annotate(rf"total {jc['gap']:.3f}", (100, jc["curve"][-1]), (55, 0.04), fontsize=7, color=style.HERO,
                    arrowprops={"arrowstyle": "-", "color": style.HERO, "lw": 0.6})
        ax.set_xlabel("proofs, largest first (%)", fontsize=8)
        ax.set_ylabel(r"running sum toward $1-\rho_{\mathrm{wp}}$", fontsize=8)
        # C: breakdown
        ax = axes[2]
        p = paths[paths.target == "rho_wp = 1"]
        ax.plot(np.r_[1e-5, p.share], np.r_[J["rho_wp"], p.rho_wp], color=style.HERO, lw=1.5,
                label="judges, worst place")
        sty = {"sampled": ":", "argmax": "--", "target": "-."}
        for c in CONTENTS:
            q = inv[(inv.profile == "expert") & (inv.content == c)].sort_values("error_share")
            ax.plot(q.error_share, q.rho_wp, color=blue, ls=sty[c], lw=1.1, label=f"runs, {NAME[c]}")
        ax.axhline(1, **style.REFERENCE_LINE)
        ax.axhline(J["rho_wp"], color=style.HERO, lw=0.7, ls=(0, (1, 2)))
        ax.set_xscale("log")
        ax.set_xlim(5e-4, 0.1)
        ax.set_xticks([1e-3, 1e-2, 1e-1], ["0.1%", "1%", "10%"])
        ax.set_xlabel("steps relabelled or in error", fontsize=8)
        ax.set_ylabel(r"$\rho_{\mathrm{wp}}$")
        ax.legend(frameon=False, fontsize=6.5, loc="lower left", handlelength=1.8, borderaxespad=0.1,
                  labelspacing=0.15)
        handles = [Line2D([], [], color=style.HERO, marker="o", ms=3.2, lw=1.5, label="judges"),
                   Line2D([], [], color=gray, marker="D", ms=3.2, ls="--", lw=1.1, label="no order"),
                   Patch(color=style.COLORS["gray_light"], label="no order, 95% of replicates"),
                   Line2D([], [], color=blue, marker="s", ms=3.2, ls=":", lw=1.4,
                          label=r"even order effect ($\tau$ = 0.90)")]
        fig.legend(handles=handles, loc="outside upper center", ncol=4, frameon=False, fontsize=7.5,
                   handlelength=2.0, columnspacing=1.2)
        style.panel_labels(axes, xs=[-0.3, -0.3, -0.3])
    style.save(fig, out / "order_trims")
    style.check(fig, out / "order_trims")
    if figures:
        style.save(fig, Path(figures) / "fig_order_trims", png=False)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.order_trims", description=__doc__.split("\n\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=None)
    ap.add_argument("--reps", type=int, default=100)
    ap.add_argument("--coverage-reps", type=int, default=200)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    logf = open(out / "run.log", "w")

    def log(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    run(a.labels, a.steps, a.out, a.figures, reps=a.reps, cov_reps=a.coverage_reps, n_boot=a.n_boot, seed=a.seed,
        log=log)
    return 0


if __name__ == "__main__":
    sys.exit(main())

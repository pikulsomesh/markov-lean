"""Expert-corrected adjacent switch rate with exact per-stratum intervals.

    python -m markov_lean.ppi_exact --design data/expert --labels results/calibration/expert/labels.csv \\
        --out results/robustness/ppi_exact

The expert labelled both steps of pairs drawn from two strata of adjacent moves (``expert_labels.py``):
``A1``, moves where the judges' consensus switches area (N1 = 9,069 of the 83,269 moves), and ``A0``, moves where
it stays (N0 = 74,200).  Draws are uniform with replacement within a stratum, so the number of sampled moves the
expert calls a switch is exactly binomial, ``X_h ~ Bin(n_h, p_h)``, where ``p_h`` is the expert's switch share in
stratum ``h``.  The difference (prediction-powered) estimator of ``calibration.py`` then reduces to a stratified
mean,

    rate = (N1 * X1 / n1 + N0 * X0 / n0) / (N1 + N0) = w1 * phat1 + w0 * phat0,

with known weights ``w_h = N_h / N`` (the judges' labels of every move are fixed, so ``N_h`` are counts, not
estimates).  ``calibration.py`` gives a percentile bootstrap that resamples the drawn pairs and the population's
proofs; with one expert switch among 52 judge stays that bootstrap puts about a third of its mass on a stay
stratum with no switch at all and is likely too narrow.  This module gives intervals that do not lean on large
samples:

1. **Exact (test inversion)**: the set of rates ``theta`` not rejected by an exact two-sided test at 5%, where the
   test statistic is the estimate itself and the p-value is maximised over every ``(p1, p0)`` on the line
   ``w1 p1 + w0 p0 = theta`` (the nuisance split).  Coverage is at least 95% for every ``(p1, p0)``.
2. **Clopper-Pearson, Bonferroni**: an exact 97.5% interval per stratum, combined as ``sum_h w_h [L_h, U_h]``.
   Coverage at least 95%; conservative.
3. **Wilson, Bonferroni**: as 2 with Wilson score intervals per stratum (not guaranteed, usually close).
4. **Jeffreys**: equal-tailed 95% interval of ``w1 p1 + w0 p0`` under independent Beta(x + 1/2, n - x + 1/2)
   posteriors (a Bayesian interval with good frequentist coverage for binomials).
5. **Stratified bootstrap**: percentile interval from resampling the drawn pairs within each stratum (the
   population held fixed).

Each interval's coverage is checked by simulation at the observed shares and at two other ``(p1, p0)``
points, including one with the judges' rate 0.109.  The same is repeated without the steps the expert marked
unsure.

Outputs in ``--out``: ``summary.json``, ``REPORT.md``, ``intervals.csv``, ``coverage.csv``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

DEFAULT_DESIGN = "data/expert"
DEFAULT_LABELS = "results/calibration/expert/labels.csv"
DEFAULT_OUT = "results/robustness/ppi_exact"
ALPHA = 0.05
METHODS = ("exact", "clopper_pearson_bonferroni", "wilson_bonferroni", "jeffreys", "stratified_bootstrap")
METHOD_NAME = {"exact": "exact test inversion (nuisance maximised)",
               "clopper_pearson_bonferroni": "Clopper-Pearson per stratum, Bonferroni-combined",
               "wilson_bonferroni": "Wilson per stratum, Bonferroni-combined",
               "jeffreys": "Jeffreys posterior per stratum (Bayesian)",
               "stratified_bootstrap": "stratified bootstrap of the drawn pairs (percentile)"}


# --------------------------------------------------------------------------- per-stratum intervals


def clopper_pearson(x: int, n: int, level: float) -> tuple[float, float]:
    a = 1 - level
    lo = 0.0 if x == 0 else float(stats.beta.ppf(a / 2, x, n - x + 1))
    hi = 1.0 if x == n else float(stats.beta.ppf(1 - a / 2, x + 1, n - x))
    return lo, hi


def wilson(x: int, n: int, level: float) -> tuple[float, float]:
    z = stats.norm.ppf(1 - (1 - level) / 2)
    p = x / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return float(max(0.0, c - h)), float(min(1.0, c + h))


def combined(w: np.ndarray, x: np.ndarray, n: np.ndarray, fn, alpha: float = ALPHA) -> list[float]:
    """Bonferroni: each of the k strata at level 1 - alpha / k, bounds summed with weights (monotone)."""
    k = len(w)
    b = np.array([fn(int(xi), int(ni), 1 - alpha / k) for xi, ni in zip(x, n)])
    return [float(w @ b[:, 0]), float(w @ b[:, 1])]


def jeffreys(w, x, n, alpha: float = ALPHA, draws: int = 400_000, seed: int = 0) -> list[float]:
    rng = np.random.default_rng(seed)
    s = sum(wi * rng.beta(xi + 0.5, ni - xi + 0.5, draws) for wi, xi, ni in zip(w, x, n))
    return [float(np.quantile(s, alpha / 2)), float(np.quantile(s, 1 - alpha / 2))]


def stratified_bootstrap(w, x, n, alpha: float = ALPHA, B: int = 20_000, seed: int = 0) -> tuple[list[float], dict]:
    """Resampling n_h draws with replacement from a stratum's 0/1 outcomes is Bin(n_h, x_h / n_h)."""
    rng = np.random.default_rng(seed)
    s = sum(wi * rng.binomial(ni, xi / ni, B) / ni for wi, xi, ni in zip(w, x, n))
    zero = {f"share_of_resamples_with_no_switch_in_stratum_{k}": float((1 - xi / ni) ** ni)
            for k, (xi, ni) in enumerate(zip(x, n))}
    return [float(np.quantile(s, alpha / 2)), float(np.quantile(s, 1 - alpha / 2))], zero


# --------------------------------------------------------------------------- exact test inversion


def _pmfs(n: np.ndarray, p: np.ndarray) -> list[np.ndarray]:
    return [stats.binom.pmf(np.arange(ni + 1), ni, pi) for ni, pi in zip(n, p)]


class Exact:
    """Exact p-values for ``theta = w1 p1 + w0 p0`` (two strata), statistic ``T = sum_h w_h X_h / n_h``."""

    def __init__(self, w, x, n, grid: int = 801):
        self.w, self.x, self.n = np.asarray(w, float), np.asarray(x, int), np.asarray(n, int)
        assert len(self.w) == 2, "two strata"
        self.grid = grid
        T = self.w[0] * np.arange(self.n[0] + 1)[:, None] / self.n[0] + \
            self.w[1] * np.arange(self.n[1] + 1)[None, :] / self.n[1]
        t = float(self.w @ (self.x / self.n))
        eps = 1e-12
        self.le = T <= t + eps            # outcomes at least as small as observed (ties count: conservative)
        self.ge = T >= t - eps
        self.t = t

    def _line(self, theta: float) -> np.ndarray:
        """Grid of (p1, p0) with w1 p1 + w0 p0 = theta, 0 <= p <= 1."""
        w1, w0 = self.w
        lo = max(0.0, (theta - w0) / w1)
        hi = min(1.0, theta / w1)
        p1 = np.linspace(lo, hi, self.grid)
        p0 = np.clip((theta - w1 * p1) / w0, 0.0, 1.0)
        return np.stack([p1, p0], 1)

    def pvalues(self, theta: float) -> tuple[float, float]:
        """(max P(T <= t_obs), max P(T >= t_obs)) over the nuisance line."""
        P = self._line(theta)
        a = stats.binom.pmf(np.arange(self.n[0] + 1)[None, :], self.n[0], P[:, :1])
        b = stats.binom.pmf(np.arange(self.n[1] + 1)[None, :], self.n[1], P[:, 1:])
        le = ((a @ self.le) * b).sum(1)
        ge = ((a @ self.ge) * b).sum(1)
        return float(le.max()), float(ge.max())

    def interval(self, alpha: float = ALPHA, tol: float = 1e-6, scan: int = 400) -> list[float]:
        """All theta with both one-sided maxima >= alpha/2: a scan over theta, then bisection at each end of
        the accepted set (the accepted set is an interval around the estimate in every case we have seen)."""
        th = np.linspace(1e-9, 1 - 1e-9, scan)
        ok = np.array([min(self.pvalues(t)) >= alpha / 2 for t in th])
        if not ok.any():
            return [self.t, self.t]
        k0, k1 = int(np.flatnonzero(ok)[0]), int(np.flatnonzero(ok)[-1])

        def edge(out, inn):           # out rejected, inn accepted
            while abs(inn - out) > tol:
                mid = (out + inn) / 2
                out, inn = (out, mid) if min(self.pvalues(mid)) >= alpha / 2 else (mid, inn)
            return inn
        lower = th[0] if k0 == 0 else edge(th[k0 - 1], th[k0])
        upper = th[-1] if k1 == len(th) - 1 else edge(th[k1 + 1], th[k1])
        return [float(lower), float(upper)]

    def pvalue_two_sided(self, theta: float) -> float:
        le, ge = self.pvalues(theta)
        return float(min(1.0, 2 * min(le, ge)))


# --------------------------------------------------------------------------- everything for one (x, n)


def intervals(w, x, n, *, alpha: float = ALPHA, seed: int = 0, grid: int = 801) -> dict:
    w, x, n = np.asarray(w, float), np.asarray(x, int), np.asarray(n, int)
    out = {"estimate": float(w @ (x / n))}
    ex = Exact(w, x, n, grid=grid)
    out["exact"] = ex.interval(alpha)
    out["clopper_pearson_bonferroni"] = combined(w, x, n, clopper_pearson, alpha)
    out["wilson_bonferroni"] = combined(w, x, n, wilson, alpha)
    out["jeffreys"] = jeffreys(w, x, n, alpha, seed=seed)
    out["stratified_bootstrap"], out["bootstrap_degeneracy"] = stratified_bootstrap(w, x, n, alpha, seed=seed)
    out["_exact"] = ex
    return out


def coverage(w, n, p, *, reps: int = 2000, seed: int = 0, alpha: float = ALPHA, grid: int = 201) -> dict:
    """Share of simulated samples (X_h ~ Bin(n_h, p_h)) whose interval contains the true rate, per method.
    Intervals depend only on (X1, X0), so each distinct outcome is computed once."""
    w, n, p = np.asarray(w, float), np.asarray(n, int), np.asarray(p, float)
    theta = float(w @ p)
    rng = np.random.default_rng(seed)
    X = np.stack([rng.binomial(ni, pi, reps) for ni, pi in zip(n, p)], 1)
    keys, inv = np.unique(X, axis=0, return_inverse=True)
    hit = {m: np.zeros(len(keys), bool) for m in METHODS}
    width = {m: np.zeros(len(keys)) for m in METHODS}
    for k, xx in enumerate(keys):
        r = intervals(w, xx, n, alpha=alpha, seed=seed + k, grid=grid)
        for m in METHODS:
            lo, hi = r[m]
            hit[m][k] = lo - 1e-9 <= theta <= hi + 1e-9
            width[m][k] = hi - lo
    inv = inv.ravel()
    return {"p": p.tolist(), "theta": theta, "reps": reps,
            **{m: {"coverage": float(hit[m][inv].mean()), "mean_width": float(width[m][inv].mean())} for m in METHODS}}


# --------------------------------------------------------------------------- data


def load(design: str | Path = DEFAULT_DESIGN, labels: str | Path = DEFAULT_LABELS, drop_unsure: bool = False) -> dict:
    from . import calibration as K

    D = K.load_design(design)
    u = K.attach(D["units"], K.read_expert(labels), drop_unsure=drop_unsure)
    st = D["design"]["strata"]
    N = np.array([st["A1"]["N"], st["A0"]["N"]], float)
    a = u[(u["kind"] == "adjacent") & u["usable"]]
    x = np.array([int(a.loc[a.stratum == h, "g"].sum()) for h in ("A1", "A0")])
    n = np.array([int((a.stratum == h).sum()) for h in ("A1", "A0")])
    drawn = np.array([int(((u["stratum"] == h)).sum()) for h in ("A1", "A0")])
    tot = D["pop"]["totals"]
    assert abs(N.sum() - float(tot["n_moves"])) < 1e-6 and abs(N[0] - float(tot["sw"])) < 1e-6
    return {"N": N, "w": N / N.sum(), "x": x, "n": n, "drawn": drawn,
            "judge_rate": float(tot["sw"] / tot["n_moves"]), "n_moves": int(N.sum())}


# --------------------------------------------------------------------------- report


def _f(v, d=3):
    return "n/a" if v is None or not np.isfinite(v) else f"{v:.{d}f}"


def _iv(v, d=3):
    return f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"


def markdown(S: dict) -> str:
    m = S["main"]
    L = ["# Expert-corrected adjacent switch rate with exact per-stratum intervals", "", S["inputs"], "",
         "## Headline", ""] + [f"- {h}" for h in S["headline"]] + [""]
    L += ["## Strata", "", "| stratum | moves in population (N) | weight N/total | pairs drawn | usable | expert switch "
          "(x) | share x/n |", "|---|---|---|---|---|---|---|"]
    for k, h in enumerate(("A1 (judges switch)", "A0 (judges stay)")):
        L.append(f"| {h} | {int(m['N'][k])} | {m['w'][k]:.4f} | {m['drawn'][k]} | {m['n'][k]} | {m['x'][k]} | "
                 f"{m['x'][k] / m['n'][k]:.3f} |")
    L += ["", "## Intervals (95%)", "",
          "| sample | estimate | " + " | ".join(METHOD_NAME[k] for k in METHODS) + " | contains 0.109 (exact) |",
          "|---|---|" + "---|" * len(METHODS) + "---|"]
    for name in ("main", "without_unsure"):
        r = S[name]
        L.append(f"| {r['label']} | {_f(r['estimate'])} | " + " | ".join(_iv(r[k]) for k in METHODS) +
                 f" | {'yes' if r['exact'][0] <= S['judge_rate'] <= r['exact'][1] else 'no'} |")
    L += ["", f"Exact two-sided p-value of the hypothesis that the expert's rate equals the judges' "
              f"{S['judge_rate']:.3f}: {_f(m['p_judge_rate'], 4)} (all usable pairs), "
              f"{_f(S['without_unsure']['p_judge_rate'], 4)} (without unsure steps).", "",
          f"Stratified bootstrap degeneracy (all pairs): {', '.join(f'{k} {v:.2f}' for k, v in m['bootstrap_degeneracy'].items())} "
          "(stratum 0 = A1, 1 = A0).", "",
          "## Coverage check (simulation)", "",
          "Share of simulated samples whose 95% interval contains the true rate, and mean width. Same strata sizes and "
          "weights as the real sample.", "",
          "| true (p_A1, p_A0) | true rate | reps | " + " | ".join(f"{k}: coverage (width)" for k in METHODS) + " |",
          "|---|---|---|" + "---|" * len(METHODS)]
    for c in S["coverage"]:
        L.append(f"| ({c['p'][0]:.3f}, {c['p'][1]:.4f}) | {c['theta']:.3f} | {c['reps']} | " +
                 " | ".join(f"{c[k]['coverage']:.3f} ({c[k]['mean_width']:.3f})" for k in METHODS) + " |")
    L += ["", "## Notes", ""] + [f"- {x}" for x in S["notes"]] + [""]
    return "\n".join(L)


def _jsonable(o):
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    return o


def run(design=DEFAULT_DESIGN, labels=DEFAULT_LABELS, out=DEFAULT_OUT, *, reps: int = 2000, seed: int = 0,
        log=print) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    S: dict = {"seed": seed, "alpha": ALPHA}
    rows = []
    for name, drop, label in (("main", False, "all usable pairs"), ("without_unsure", True, "without unsure steps")):
        d = load(design, labels, drop_unsure=drop)
        r = intervals(d["w"], d["x"], d["n"], seed=seed)
        r.update({k: d[k] for k in ("N", "w", "x", "n", "drawn")}, label=label)
        r["p_judge_rate"] = r["_exact"].pvalue_two_sided(d["judge_rate"])
        S[name] = r
        S["judge_rate"] = d["judge_rate"]
        S["n_moves"] = d["n_moves"]
        for k in METHODS:
            rows.append({"sample": label, "method": k, "estimate": r["estimate"], "lo": r[k][0], "hi": r[k][1],
                         "contains_judge_rate": bool(r[k][0] <= d["judge_rate"] <= r[k][1])})
        log(f"{label}: {r['estimate']:.4f} exact {r['exact']} CP {r['clopper_pearson_bonferroni']} "
            f"Jeffreys {r['jeffreys']} boot {r['stratified_bootstrap']}; p(0.109) {r['p_judge_rate']:.4f}")
    m = S["main"]
    w, n = np.asarray(m["w"]), np.asarray(m["n"])
    p_obs = np.asarray(m["x"]) / n
    # the judges' rate reached by raising the stay stratum's share, A1 at its observed share
    p0_at_judge = (S["judge_rate"] - w[0] * p_obs[0]) / w[1]
    points = [p_obs, np.array([p_obs[0], p0_at_judge]), np.array([0.5, 0.005])]
    S["coverage"] = []
    for k, p in enumerate(points):
        c = coverage(w, n, p, reps=reps, seed=seed + 100 + k)
        S["coverage"].append(c)
        log(f"coverage at {p}: " + ", ".join(f"{mm} {c[mm]['coverage']:.3f}" for mm in METHODS))
    pd.DataFrame(rows).to_csv(out / "intervals.csv", index=False)
    pd.DataFrame([{"p_A1": c["p"][0], "p_A0": c["p"][1], "theta": c["theta"], "reps": c["reps"], "method": mm,
                   "coverage": c[mm]["coverage"], "mean_width": c[mm]["mean_width"]}
                  for c in S["coverage"] for mm in METHODS]).to_csv(out / "coverage.csv", index=False)
    ex = m["exact"]
    inside = ex[0] <= S["judge_rate"] <= ex[1]
    S["headline"] = [
        f"Expert-corrected adjacent switch rate {m['estimate']:.3f} (x = {m['x'][0]} of {m['n'][0]} judge switches and "
        f"{m['x'][1]} of {m['n'][1]} judge stays are expert switches), against the judges' {S['judge_rate']:.3f}.",
        f"Exact 95% interval [{ex[0]:.3f}, {ex[1]:.3f}]; Clopper-Pearson with Bonferroni "
        f"{_iv(m['clopper_pearson_bonferroni'])}; Jeffreys {_iv(m['jeffreys'])}; stratified bootstrap "
        f"{_iv(m['stratified_bootstrap'])} (the earlier bootstrap, which also resampled proofs, gave [0.014, 0.089]); "
        f"the Jeffreys upper end is {m['jeffreys'][1]:.4f} against the judges' {S['judge_rate']:.4f}.",
        ("The exact interval contains the judges' 0.109: this expert sample cannot rule out that the expert's switch "
         "rate equals the judges'." if inside else
         "The exact interval excludes the judges' 0.109."),
        f"Exact two-sided p-value for a rate of {S['judge_rate']:.3f}: {m['p_judge_rate']:.3f}.",
        f"Ratio of the expert-corrected to the judges' rate: {m['estimate'] / S['judge_rate']:.2f} "
        f"(exact interval {ex[0] / S['judge_rate']:.2f} to {ex[1] / S['judge_rate']:.2f}).",
        f"Without the steps the expert marked unsure: {S['without_unsure']['estimate']:.3f}, exact "
        f"{_iv(S['without_unsure']['exact'])}."]
    S["notes"] = [
        "The population counts N_h are fixed: they are the judges' labels of all 83,269 adjacent moves of the 7,781 "
        "pilot proofs, so the only randomness is in which pairs the expert labelled. The inference is about this "
        "finite set of moves; the earlier interval also resampled proofs, which adds almost nothing here.",
        "Draws are with replacement within a stratum (all draws were distinct), so X_h is exactly binomial.",
        "One A1 pair is not usable (the expert skipped one of its steps); it is dropped within its stratum, which "
        "assumes it is missing at random there.",
        "The stay stratum dominates the uncertainty: it carries weight 0.891, and its expert switch share rests on "
        "one event in 52 pairs.",
        "Ties in the exact test count toward the tail (conservative). The nuisance split is maximised on a grid of "
        "801 points along the line of fixed rate.",
    ]
    S["inputs"] = (f"Inputs: `{design}` (design, population totals), `{labels}` (expert labels). Adjacent strata only: "
                   f"the switch rate over all {S['n_moves']} adjacent moves. Seed {seed}; {reps} simulated samples per "
                   "coverage point.")
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(_jsonable(S) | {}))
    for h in S["headline"]:
        log(h)
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--design", default=DEFAULT_DESIGN)
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--reps", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.design, a.labels, a.out, reps=a.reps, seed=a.seed)
    return 0


if __name__ == "__main__":
    sys.exit(main())

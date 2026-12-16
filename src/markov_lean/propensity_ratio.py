"""Whole-proof against one-goal labels with propensity weights in place of exact similarity cells.

    PYTHONPATH=src python -m markov_lean.propensity_ratio --out results/robustness/propensity_ratio

The contrasts of the Claude one-goal run (``annotation_matrix.pair``; Table ``tab:claude-one-goal``) compare the
within-proof matched ratio ``rho_wp`` of Claude Haiku 5.5's whole-proof labels (context A) with its labels made
one goal at a time with the statement shown (B) or with name and statement hidden (C), on the steps both
labellings share (2,114 proofs).  ``rho_wp`` matches each adjacent pair (consecutive labelled steps) to the far
pairs (3 to 10 labelled steps apart) of the same proof in the same ``all3`` similarity cell (10 bins of the
TF-IDF cosine distance of the full goal state x 5 bins of the target's x 5 target-token Jaccard bins, the last
one "identical target"); adjacent pairs whose cell holds no far pair of their proof are dropped.

This module recomputes the same ratios with a continuous alternative.  A logistic regression of "adjacent"
(against "far") on the same three similarity variables (cubic splines of the two cosine distances, the Jaccard
bin as dummies, and the bin's interactions with both distances), fitted on the analysed pairs of each contrast,
gives each pair a propensity ``e`` of being adjacent.  Each far pair gets the odds weight ``e / (1 - e)``,
normalised within its proof so that the weighted far pairs of a proof count as many as its adjacent pairs:

    F_p = n_adj(p) * sum_far(w * switch) / sum_far(w),    A_p = adjacent switches of p,    rho = sum A_p / sum F_p.

The weighted far pairs then have the adjacent pairs' similarity distribution, within proof up to the model; a
proof-level constant in the odds cancels in the normalisation, so the pooled model acts as a model with proof
effects.  Every adjacent pair of a proof with at least one far pair is kept.  The labels of the two contexts
sit on the same steps, so their pairs, similarity values and weights are identical; only the switch indicators
differ.  A third estimator normalises the same weights within proof x coarse cell (target Jaccard bin x
quintile of the full-state cosine distance, 25 cells), exact on the coarse cell and weighted inside it.
Intervals: 95% percentile bootstrap over proofs (``--n-boot`` draws, the same draws for A and for the
other context, so the ratio of ratios is paired); the propensity model is fitted once and not refitted within
the bootstrap.  Balance: standardised mean differences between adjacent and far pairs before and after
weighting (the exact matching's own weights included).  Existing labels only, no API call.  Outputs in
``--out``: ``summary.json`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from . import annotation_matrix as am
from . import confound as cf

DEFAULT_OUT = "results/robustness/propensity_ratio"
FAR_MIN, MAX_LAG = 3, 10
CONTRASTS = (("haiku/A", "haiku/B"), ("haiku/A", "haiku/C"))
METHODS = ("matched", "weighted", "weighted_coarse")
METHOD_NAMES = {"matched": "exact all3 cells (paper)", "weighted": "propensity weights within proof",
                "weighted_coarse": "propensity weights within proof x coarse cell"}
NAMES = {"haiku/A": "A, whole proof", "haiku/B": "B, one goal, statement shown",
         "haiku/C": "C, one goal, name and statement hidden"}


# --------------------------------------------------------------------------- the estimators


def design(dfull: np.ndarray, dtarg: np.ndarray, jbin: np.ndarray, n_knots: int = 6) -> np.ndarray:
    """Propensity features: cubic splines of both cosine distances, Jaccard-bin dummies, bin x distance terms."""
    from sklearn.preprocessing import SplineTransformer

    x = np.c_[dfull, dtarg]
    S = SplineTransformer(n_knots=n_knots, degree=3, knots="quantile", include_bias=False).fit_transform(x)
    J = (jbin[:, None] == np.arange(1, 5)[None, :]).astype(float)          # bin 0 is the reference level
    return np.c_[S, J, J * dfull[:, None], J * dtarg[:, None]]


def propensity(X: np.ndarray, adj: np.ndarray) -> tuple[np.ndarray, dict]:
    """Fitted probability of being adjacent for every analysed pair (standardised features, weak L2 penalty)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    Xs = StandardScaler().fit_transform(X)
    m = LogisticRegression(C=100.0, max_iter=2000).fit(Xs, adj.astype(int))
    e = m.predict_proba(Xs)[:, 1]
    ll = float(np.mean(adj * np.log(e) + (1 - adj) * np.log1p(-e)))
    p0 = adj.mean()
    ll0 = float(p0 * np.log(p0) + (1 - p0) * np.log1p(-p0))
    return e, {"features": int(X.shape[1]), "mean_log_lik": ll, "mcfadden_r2": 1 - ll / ll0}


def weighted_parts(sw, adj, far, w, proof, P: int, stratum: np.ndarray | None = None) -> dict:
    """Per-proof parts of the weighted within-proof ratio: odds weights normalised within ``stratum`` (default:
    the proof; any finer stratum must lie inside one proof)."""
    sw = sw.astype(float)
    s = proof if stratum is None else np.unique(stratum, return_inverse=True)[1]
    S = int(s.max()) + 1 if len(s) else 0
    sp = np.zeros(S, np.int64)
    sp[s] = proof
    na = np.bincount(s[adj], minlength=S).astype(float)
    sa = np.bincount(s[adj], weights=sw[adj], minlength=S)
    wf = np.bincount(s[far], weights=w[far], minlength=S)
    swf = np.bincount(s[far], weights=w[far] * sw[far], minlength=S)
    ok = (na > 0) & (wf > 0)
    fs = np.divide(swf, wf, out=np.zeros(S), where=wf > 0)
    A = np.bincount(sp[ok], weights=sa[ok], minlength=P)
    F = np.bincount(sp[ok], weights=(na * fs)[ok], minlength=P)
    N = np.bincount(sp[ok], weights=na[ok], minlength=P)
    return {"A": A, "F": F, "N": N, "n_adjacent": int(adj.sum()), "n_adjacent_kept": int(N.sum()),
            "n_proofs_kept": int((N > 0).sum())}


def matched_parts(sw, lag, cell, proof, P: int) -> dict:
    """The exact cell matching of ``rho_wp`` (``confound.matched_ratio``)."""
    r = cf.matched_ratio(sw, lag, cell, proof, P)
    A, N, F, _ = r["_per_proof"]
    return {"A": A, "F": F, "N": N, "n_adjacent": r["n_adjacent"], "n_adjacent_kept": r["n_adjacent_matched"],
            "n_proofs_kept": r["n_proofs_matched"]}


def ratio_ci(parts: dict, W: np.ndarray) -> dict:
    A, F = parts["A"], parts["F"]
    b = am._div(W @ A, W @ F)
    return {"ratio": float(A.sum() / F.sum()) if F.sum() > 0 else np.nan, "ci": am.interval(b), "_b": b}


def smd(x: np.ndarray, adj: np.ndarray, far: np.ndarray, w: np.ndarray) -> float:
    """Standardised mean difference of ``x``, weighted adjacent minus weighted far pairs, over the pooled
    unweighted standard deviation of all adjacent and far pairs."""
    sd = np.sqrt((x[adj].var() + x[far].var()) / 2)
    if sd == 0 or w[adj].sum() == 0 or w[far].sum() == 0:
        return 0.0
    return float((np.average(x[adj], weights=w[adj]) - np.average(x[far], weights=w[far])) / sd)


def normalised_weights(w: np.ndarray, stratum: np.ndarray, *, adj: np.ndarray, far: np.ndarray) -> np.ndarray:
    """Far weights rescaled so each stratum's far pairs sum to its adjacent count (adjacent pairs keep weight 1,
    adjacent pairs of a stratum without far pairs weight 0)."""
    s = np.unique(stratum, return_inverse=True)[1]
    S = int(s.max()) + 1 if len(s) else 0
    na = np.bincount(s[adj], minlength=S).astype(float)
    wf = np.bincount(s[far], weights=w[far], minlength=S)
    scale = np.divide(na, wf, out=np.zeros(S), where=wf > 0)
    out = np.where(adj & (wf[s] > 0), 1.0, 0.0)
    out[far] = w[far] * scale[s[far]]
    return out


# --------------------------------------------------------------------------- one contrast


def contrast(data: am.Data, a: am.LabelSet, b: am.LabelSet, *, n_boot: int, seed: int, log=print) -> dict:
    st = data.st
    common = (st[a.key].notna() & st[b.key].notna()).to_numpy()
    u = b.universe
    rows_u = data.universes[u]
    st_u = st.iloc[rows_u].reset_index(drop=True)
    M = am.matrices(data, u, log)
    cu = common[rows_u]
    la = np.where(cu, st[a.key].to_numpy(object)[rows_u], None)
    lb = np.where(cu, st[b.key].to_numpy(object)[rows_u], None)
    pa, pb = cf.Pairs(st_u, la, M), cf.Pairs(st_u, lb, M)
    assert np.array_equal(pa.rows, pb.rows) and np.array_equal(pa.I, pb.I) and np.array_equal(pa.J, pb.J)
    P = pa.P
    lag = pa.lag
    adj, far = lag == 1, (lag >= FAR_MIN) & (lag <= MAX_LAG)
    use = adj | far
    W = am.boot(P, n_boot, seed)
    # exact cells, each labelling's own (identical here: same pairs)
    cells = {k: p.cells("all3") for k, p in ((a.key, pa), (b.key, pb))}
    # propensity on the analysed pairs
    t0 = time.time()
    X = design(pa.dfull[use], pa.dtarg[use], pa.jbin[use])
    e_use, fit = propensity(X, adj[use])
    e = np.zeros(len(lag))
    e[use] = np.clip(e_use, 1e-6, 1 - 1e-6)
    w = e / (1 - e)
    log(f"  {a.key} vs {b.key}: propensity fitted on {int(use.sum())} pairs ({time.time() - t0:.0f}s), "
        f"McFadden R2 {fit['mcfadden_r2']:.3f}")
    res = {"a": a.key, "b": b.key, "proofs": int(P), "steps": int(len(pa.rows)), "pairs_analysed": int(use.sum()),
           "adjacent_pairs": int(adj.sum()), "far_pairs": int(far.sum()), "propensity_model": fit}
    C = int(cells[a.key].max()) + 1
    coarse = pa.jbin * 5 + cf.qbin(pa.dfull, 5)
    strata = {"matched": (np.ones(len(lag)), pa.proof.astype(np.int64) * C + cells[a.key]),
              "weighted": (w, pa.proof),
              "weighted_coarse": (w, pa.proof.astype(np.int64) * 25 + coarse)}
    est = {}
    for method in METHODS:
        out = {}
        for key, pr in ((a.key, pa), (b.key, pb)):
            if method == "matched":
                parts = matched_parts(pr.switch, np.where(use, lag, 0), cells[key], pr.proof, P)
            else:
                ww, ss = strata[method]
                parts = weighted_parts(pr.switch, adj, far, ww, pr.proof, P, ss)
            r = ratio_ci(parts, W)
            out[key] = {"rho": r["ratio"], "ci": r["ci"], "n_adjacent": parts["n_adjacent"],
                        "n_adjacent_kept": parts["n_adjacent_kept"],
                        "coverage": parts["n_adjacent_kept"] / max(parts["n_adjacent"], 1),
                        "n_proofs_kept": parts["n_proofs_kept"], "_b": r["_b"]}
        ba, bb = out[a.key].pop("_b"), out[b.key].pop("_b")
        out["ratio_of_ratios"] = {"value": out[a.key]["rho"] / out[b.key]["rho"], "ci": am.interval(ba / bb)}
        est[method] = out
        log(f"    {method}: {a.key} {out[a.key]['rho']:.3f} {b.key} {out[b.key]['rho']:.3f} "
            f"ratio {out['ratio_of_ratios']['value']:.3f} {out['ratio_of_ratios']['ci']}")
    res["estimates"] = est
    # balance (adjacent pairs that enter against far pairs as weighted) and weight diagnostics
    ident = (pa.jbin == 4).astype(float)
    wts = {m: normalised_weights(*strata[m], adj=adj, far=far) for m in METHODS}
    bal = {}
    for nm, x in (("full-state cosine distance", pa.dfull), ("target cosine distance", pa.dtarg),
                  ("Jaccard bin", pa.jbin.astype(float)), ("identical target", ident)):
        bal[nm] = {"unweighted": smd(x, adj, far, np.ones(len(lag))),
                   **{m: smd(x, adj, far, wts[m]) for m in METHODS}}
    res["balance_smd"] = bal
    wf = wts["weighted"][far]
    res["far_weights"] = {"effective_far_pairs": float(wf.sum() ** 2 / (wf ** 2).sum()),
                          "propensity_quantiles": dict(zip(("p01", "p50", "p99"),
                                                           (float(v) for v in np.quantile(e[use], [.01, .5, .99]))))}
    return res


# --------------------------------------------------------------------------- report


def _ci(v, d=3):
    return f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"


def markdown(S: dict) -> str:
    L = ["# Whole-proof against one-goal labels: exact cell matching against propensity weights", "", S["inputs"], "",
         "Command:", "", "```", S["command"], "```", "",
         "Exact: the paper's `rho_wp` (adjacent pairs matched to far pairs 3-10 labelled steps apart in the same "
         "proof and `all3` similarity cell). Propensity weights within proof: every far pair of the proof weighted "
         "by the odds of a logistic propensity of being adjacent given the same similarity variables, normalised "
         "within the proof. Within proof x coarse cell: the same weights normalised within the proof, the target "
         "Jaccard bin and the quintile of the full-state cosine distance (25 coarse cells instead of the 250 `all3` "
         "cells). All rows use the same pairs and the same bootstrap draws; the last ratio divides the whole-proof "
         "ratio by the one-goal ratio (below 1: fewer switches in whole-proof labels).", ""]
    for c in S["contrasts"]:
        a, b = c["a"], c["b"]
        L += [f"## {NAMES[a]} against {NAMES[b]}", "",
              f"{c['steps']} steps labelled in both, {c['proofs']} proofs with 2+ such steps; "
              f"{c['adjacent_pairs']} adjacent and {c['far_pairs']} far pairs.", "",
              f"| method | rho_wp A [95% CI] | rho_wp {b.split('/')[1]} [95% CI] | A over {b.split('/')[1]} [95% CI] "
              "| adjacent pairs used | proofs used |", "|---|---|---|---|---|---|"]
        for m in METHODS:
            e = c["estimates"][m]
            ea, eb, rr = e[a], e[b], e["ratio_of_ratios"]
            L.append(f"| {METHOD_NAMES[m]} | {ea['rho']:.3f} {_ci(ea['ci'])} | {eb['rho']:.3f} {_ci(eb['ci'])} | "
                     f"{rr['value']:.3f} {_ci(rr['ci'])} | {ea['n_adjacent_kept']} of {ea['n_adjacent']} "
                     f"({100 * ea['coverage']:.1f}%) | {ea['n_proofs_kept']} |")
        f = c["propensity_model"]
        fw = c["far_weights"]
        q = fw["propensity_quantiles"]
        L += ["", f"Propensity model: {f['features']} features, McFadden R2 {f['mcfadden_r2']:.3f}; fitted "
                  f"propensities 1st / 50th / 99th percentile {q['p01']:.3f} / {q['p50']:.3f} / {q['p99']:.3f}; "
                  f"effective number of weighted far pairs (within proof) {fw['effective_far_pairs']:.0f} of "
                  f"{c['far_pairs']}.", "",
              "Balance: standardised mean difference, adjacent pairs that enter minus far pairs as weighted "
              "(0 = balanced).", "",
              "| similarity variable | unweighted | " + " | ".join(METHOD_NAMES[m] for m in METHODS) + " |",
              "|---|---|" + "---|" * len(METHODS)]
        for nm, v in c["balance_smd"].items():
            L.append(f"| {nm} | {v['unweighted']:+.3f} | " + " | ".join(f"{v[m]:+.3f}" for m in METHODS) + " |")
        L.append("")
    L += ["## Reading", "", S["reading"], ""]
    return "\n".join(L)


def reading(S: dict) -> str:
    parts = []
    for c in S["contrasts"]:
        b = c["b"].split("/")[1]
        parts.append(f"A/{b}: " + ", ".join(
            f"{METHOD_NAMES[m].split(' (')[0]} {c['estimates'][m]['ratio_of_ratios']['value']:.3f} "
            f"{_ci(c['estimates'][m]['ratio_of_ratios']['ci'])}" for m in METHODS))
    c0 = S["contrasts"][0]
    a = c0["a"]
    e = {m: c0["estimates"][m][a] for m in METHODS}
    bal = c0["balance_smd"]
    worst = {m: max(abs(v[m]) for v in bal.values()) for m in METHODS}
    rr = {c["b"].split("/")[1]: [c["estimates"][m]["ratio_of_ratios"] for m in METHODS] for c in S["contrasts"]}
    rng = " and ".join(f"from {min(x['value'] for x in v):.3f} to {max(x['value'] for x in v):.3f} (A/{k})"
                       for k, v in rr.items())
    all_below = all(x["ci"][1] < 1 for v in rr.values() for x in v)
    return (f"{'; '.join(parts)}. Exact matching uses {e['matched']['n_adjacent_kept']} of "
            f"{e['matched']['n_adjacent']} adjacent pairs ({100 * e['matched']['coverage']:.1f}%); weighting within "
            f"proof keeps {e['weighted']['n_adjacent_kept']} ({100 * e['weighted']['coverage']:.1f}%) and within "
            f"proof x coarse cell {e['weighted_coarse']['n_adjacent_kept']} "
            f"({100 * e['weighted_coarse']['coverage']:.1f}%). The largest absolute standardised difference left "
            f"is {worst['matched']:.3f} (exact), {worst['weighted']:.3f} (within proof) and "
            f"{worst['weighted_coarse']:.3f} (within proof x coarse cell): within a proof the far pairs often do not "
            f"cover the adjacent pairs' similarity, so the weights alone cannot balance it, and the more of the "
            f"adjacent pairs' extra similarity is left, the lower each context's ratio (A: "
            f"{e['weighted']['rho']:.3f}, {e['weighted_coarse']['rho']:.3f}, {e['matched']['rho']:.3f}). On "
            f"identical pairs and weights the whole-proof over one-goal ratio ranges {rng} across the three "
            f"estimators, and every interval {'lies below 1' if all_below else 'does not lie below 1'}.")


def run(out=DEFAULT_OUT, *, n_boot: int = 2000, seed: int = 0, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    am.default_registry()
    sets = [am.REGISTRY[k] for k in dict.fromkeys(k for c in CONTRASTS for k in c)]
    data = am.load_data(am.default_paths(), sets, log)
    rows = [contrast(data, am.REGISTRY[a], am.REGISTRY[b], n_boot=n_boot, seed=seed, log=log) for a, b in CONTRASTS]
    S = {"seed": seed, "n_boot": n_boot, "far_min": FAR_MIN, "max_lag": MAX_LAG, "contrasts": rows,
         "inputs": (f"Inputs: `data/repro/pilot_judge_labels.parquet` (Claude Haiku 5.5, context A), "
                    f"`data/repro/claude_one_goal/labels.parquet` (contexts B and C), `data/repro/pilot_steps.parquet`."
                    f" Goal-text matrices on the steps of the one-goal run's proofs, as in `annotation_matrix`. "
                    f"{n_boot} proof-bootstrap draws, seed {seed}. No API call."),
         "command": (f"PYTHONPATH=src python -m markov_lean.propensity_ratio --out {out} --n-boot {n_boot} "
                     f"--seed {seed}")}
    S["reading"] = reading(S)
    S["seconds"] = time.time() - t0
    (out / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    (out / "REPORT.md").write_text(markdown(S))
    log(f"done in {S['seconds']:.0f}s")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.propensity_ratio", description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.out, n_boot=a.n_boot, seed=a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

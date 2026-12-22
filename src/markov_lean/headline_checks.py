"""Robustness of the paper's headline: the within-proof matched ratio (0.90 [0.87, 0.92]).

    python -m markov_lean.headline_checks --labels data/pilot3/judge_labels.parquet \\
        --steps data/pilot3/sample_steps.parquet --out results/headline_checks

``confound`` defines the statistic: pairs of labelled steps of one proof, adjacent (lag 1) against far
(lag 3-10) pairs of the same proof in the same goal-similarity cell, ``rho_wp = sum A / sum F`` with ``A``
the adjacent switches and ``F`` the adjacent pairs times the far switch share of their stratum.  The
headline uses the judges' consensus and the ``all3`` cells (10 x 5 TF-IDF cosine cells x 5 goal-target
Jaccard bins).  This module asks how much that number depends on the choices behind it, and what it is
made of.  It uses the existing two-judge labels only: no API call, nothing refit.

1. **Specification curve.**  Every combination of label source (consensus, Haiku, Sonnet, confidence
   tie-break, consensus with both confidences >= 0.7), MSC granularity applied before the consensus
   (two-digit codes, the ten most-confused pairs merged, six coarse groups), similarity cells (8 schemes,
   including all3 x relative position in the proof and all3 x head tactic of the first step), the far
   window's start (2-5) and end (6-20), and step filtering (none, nested-block parents dropped, steps
   whose goal state repeats the previous one dropped as well).  Each spec gets its ratio, a proof
   bootstrap interval and the exact stratified (Mantel-Haenszel) z.
2. **Inference unit.**  The headline interval when whole Mathlib files, theorem namespaces or top-level
   folders are resampled instead of proofs, and the Mantel-Haenszel common odds ratio of a switch
   (adjacent vs far, within strata) as a second effect size.
3. **Heterogeneity and influence.**  Proofs weighted equally, the most influential proofs dropped,
   per-proof direction, labelled-length bands, Mathlib folders (Holm) and leave one folder out, all in
   the headline's all3 cells.
4. **Lag profile at matched content.**  Lag-k pairs against lag 8-10 pairs in the same stratum, k = 1..7.
5. **Granularity by random merging.**  Consensus codes merged into k random groups (same steps), 50
   partitions per k: an artefact of fine code boundaries would push the ratio to 1 as k falls.
6. **Per area.**  The matched ratio of moves that start in each area (far pairs from the same area).
7. **Which areas meet.**  Directed adjacent switches a -> b against their within-proof shuffle
   expectation (lift), direction asymmetry, per-area stay lift: the edge weights for the area-network
   figures, with intervals.
8. **Runs.**  Run lengths, the switching hazard by time already spent in an area, returns to the area just
   left (A -> B -> A) and first-vs-last area, each against 200 within-proof shuffles.  These are
   descriptive and not matched for goal content; section 1 carries the content-matched claim.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``specs.csv`` and one CSV per section, and figures
``headline_checks.{pdf,png}`` and ``area_pairs.{pdf,png}`` in the paper style (``style``).
"""
from __future__ import annotations

import argparse
import itertools
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.stats import norm

from .bridges import read_table
from .case_study import nested_parents
from .coherence_checks import COARSE6, HAIKU, SONNET, merge_map
from .confound import Pairs, build_matrices, qbin
from .significance import holm

KEY = ["proof_id", "step"]
DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_OUT = "results/headline_checks"
HEADLINE = {"label": "consensus", "granularity": "msc2", "cells": "all3", "far_min": 3, "max_lag": 10,
            "filter": "none"}
LABELS = ("consensus", "haiku", "sonnet", "tiebreak", "consensus_conf0.7")
GRANULARITY = ("msc2", "merge10", "coarse6")
CELLS = ("headline", "coarse", "jaccard", "all3", "all3_fine", "all3_coarse", "all3_pos", "all3_tactic")
FAR_MIN = (2, 3, 4, 5)
MAX_LAG = (6, 10, 15, 20)
FILTERS = ("none", "denest", "denest_repeat")


# --------------------------------------------------------------------------- labels


def paired_labels(labels_path) -> pd.DataFrame:
    """One row per judged step: both judges' two-digit codes and confidences."""
    raw = read_table(labels_path)
    raw = raw.assign(proof_id=raw.proof_id.astype(str), step=pd.to_numeric(raw.step).astype("int64"))
    raw = raw[raw.step >= 0]
    raw = raw.assign(msc=raw.msc.astype(str).str.zfill(2), confidence=raw.confidence.astype(float))
    out = None
    for j, s in ((HAIKU, "h"), (SONNET, "s")):
        d = raw[raw.judge.astype(str) == j].drop_duplicates(KEY)[KEY + ["msc", "confidence"]]
        d = d.rename(columns={"msc": f"msc_{s}", "confidence": f"conf_{s}"})
        out = d if out is None else out.merge(d, on=KEY, how="outer")
    return out


def top_confusions(p: pd.DataFrame, n: int = 10) -> list[tuple]:
    d = p.dropna(subset=["msc_h", "msc_s"])
    d = d[d.msc_h != d.msc_s]
    pairs = pd.Series([tuple(sorted(t)) for t in zip(d.msc_h, d.msc_s)]).value_counts()
    return [(a, b, int(c)) for (a, b), c in pairs.head(n).items()]


def label_column(p: pd.DataFrame, kind: str, mapping: dict | None) -> pd.Series:
    h, s = p.msc_h, p.msc_s
    if mapping:
        h, s = h.map(lambda c: mapping.get(c, c) if isinstance(c, str) else c), \
            s.map(lambda c: mapping.get(c, c) if isinstance(c, str) else c)
    both = h.notna() & s.notna()
    if kind == "consensus":
        return h.where(both & (h == s))
    if kind == "consensus_conf0.7":
        return h.where(both & (h == s) & (p.conf_h >= 0.7) & (p.conf_s >= 0.7))
    if kind == "haiku":
        return h
    if kind == "sonnet":
        return s
    if kind == "tiebreak":
        return h.where(both & (p.conf_h > p.conf_s), s).where(both)
    raise ValueError(kind)


def granularity_map(name: str, confusions: list[tuple]) -> dict | None:
    if name == "msc2":
        return None
    if name == "merge10":
        return merge_map(confusions)
    if name == "coarse6":
        return dict(COARSE6)
    raise ValueError(name)


# --------------------------------------------------------------------------- the statistic


def cells_for(kind: str, dfull, dtarg, jbin, relpos=None, tactic=None) -> np.ndarray:
    if kind == "headline":
        return qbin(dfull, 20) * 11 + qbin(dtarg, 10)
    if kind == "coarse":
        return qbin(dfull, 10) * 6 + qbin(dtarg, 5)
    if kind == "jaccard":
        return jbin * 36 + qbin(dfull, 5) * 6 + qbin(dtarg, 5)
    all3 = (qbin(dfull, 10) * 6 + qbin(dtarg, 5)) * 5 + jbin
    if kind == "all3":
        return all3
    if kind == "all3_fine":
        return (qbin(dfull, 20) * 11 + qbin(dtarg, 10)) * 5 + jbin
    if kind == "all3_coarse":
        return (qbin(dfull, 5) * 4 + qbin(dtarg, 3)) * 5 + jbin
    if kind == "all3_pos":
        return all3 * 3 + np.minimum((relpos * 3).astype(np.int64), 2)
    if kind == "all3_tactic":
        codes = pd.factorize(tactic)[0].astype(np.int64)
        return all3 * (codes.max() + 1) + codes
    raise ValueError(kind)


def strata_counts(sw, adj, far, cell, proof):
    use = adj | far
    sw, cell, proof, adj = sw[use].astype(float), cell[use].astype(np.int64), proof[use], adj[use]
    C = int(cell.max()) + 1 if len(cell) else 1
    s = np.unique(proof.astype(np.int64) * C + cell, return_inverse=True)[1]
    S = int(s.max()) + 1 if len(s) else 0
    na = np.bincount(s, weights=adj.astype(float), minlength=S)
    sa = np.bincount(s, weights=sw * adj, minlength=S)
    nf = np.bincount(s, weights=(~adj).astype(float), minlength=S)
    sf = np.bincount(s, weights=sw * (~adj), minlength=S)
    sp = np.zeros(S, np.int64)
    sp[s] = proof
    return na, sa, nf, sf, sp


def wp(sw, adj, far, cell, proof, P, W=None, *, mh_or: bool = False) -> dict:
    """Within-proof matched ratio (``confound.matched_ratio``'s ``ratio_wp`` and MH z), lean and fast."""
    na, sa, nf, sf, sp = strata_counts(sw, adj, far, cell, proof)
    ok = (na > 0) & (nf > 0)
    fshare = np.divide(sf, nf, out=np.zeros(len(nf)), where=nf > 0)
    A = np.bincount(sp[ok], weights=sa[ok], minlength=P)
    N = np.bincount(sp[ok], weights=na[ok], minlength=P)
    F = np.bincount(sp[ok], weights=(na * fshare)[ok], minlength=P)
    out = {"ratio": float(A.sum() / F.sum()) if F.sum() > 0 else np.nan, "n_adjacent": int(adj.sum()),
           "n_adjacent_matched": int(N.sum()), "coverage": float(N.sum() / max(adj.sum(), 1)),
           "n_proofs": int((N > 0).sum()), "adjacent_rate": float(A.sum() / max(N.sum(), 1)),
           "far_rate": float(F.sum() / max(N.sum(), 1))}
    Nn, K = na + nf, sa + sf
    v = ok & (Nn > 1)
    E = (na * K / np.maximum(Nn, 1))[v].sum()
    V = (na * K * (Nn - K) * (Nn - na) / np.maximum(Nn ** 2 * (Nn - 1), 1))[v].sum()
    out["mh_z"] = float((sa[v].sum() - E) / np.sqrt(V)) if V > 0 else np.nan
    if mh_or:   # Mantel-Haenszel common odds ratio, adjacent vs far, strata = proof x cell
        n = np.maximum(Nn, 1)
        num = np.bincount(sp[v], weights=(sa * (nf - sf) / n)[v], minlength=P)
        den = np.bincount(sp[v], weights=((na - sa) * sf / n)[v], minlength=P)
        out["mh_or"] = float(num.sum() / den.sum())
        out["_or_parts"] = (num, den)
    if W is not None:
        b = (W @ A) / np.where(W @ F > 0, W @ F, np.nan)
        out["lo"], out["hi"] = (float(x) for x in np.nanquantile(b, [0.025, 0.975]))
        if mh_or:
            bo = (W @ num) / (W @ den)
            out["mh_or_lo"], out["mh_or_hi"] = (float(x) for x in np.nanquantile(bo, [0.025, 0.975]))
    out["_parts"] = (A, N, F)
    return out


def boot_weights(P: int, n: int, seed: int, cluster: np.ndarray | None = None) -> np.ndarray:
    """``(n, P)`` bootstrap weights: proofs, or whole clusters of proofs (``cluster`` = cluster code per proof)."""
    rng = np.random.default_rng(seed)
    if cluster is None:
        return rng.multinomial(P, np.full(P, 1.0 / P), size=n).astype(float)
    K = int(cluster.max()) + 1
    return rng.multinomial(K, np.full(K, 1.0 / K), size=n).astype(float)[:, cluster]


def clean(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith("_")}


# --------------------------------------------------------------------------- pairs per label set


class PairSet:
    """``confound.Pairs`` for one label column, with the extra per-pair fields the checks need."""

    def __init__(self, st: pd.DataFrame, label: pd.Series, M: dict, max_lag: int):
        pr = Pairs(st, label.to_numpy(object), M, max_lag=max_lag)
        self.pr, self.P = pr, pr.P
        pos = pd.Series(pr.pidx).groupby(pr.pidx).cumcount().to_numpy()
        rel = pos / np.maximum(pr.length[pr.pidx] - 1, 1)
        self.relpos = rel[pr.I]
        self.codes = pd.Series(label.to_numpy(object)[pr.rows]).astype(str).to_numpy()

    def subset(self, max_lag: int) -> np.ndarray:
        return self.pr.lag <= max_lag

    def cells(self, kind: str, m: np.ndarray) -> np.ndarray:
        pr = self.pr
        return cells_for(kind, pr.dfull[m], pr.dtarg[m], pr.jbin[m], self.relpos[m], pr.tactic_class[m])


# --------------------------------------------------------------------------- 1. specification curve


def specification_curve(st, p, M, confusions, filters, *, n_boot, seed, log) -> pd.DataFrame:
    rows = []
    for lab, gran, filt in itertools.product(LABELS, GRANULARITY, FILTERS):
        t0 = time.time()
        col = label_column(p, lab, granularity_map(gran, confusions))
        col = col.where(~filters[filt])
        ps = PairSet(st, col, M, max(MAX_LAG))
        W = boot_weights(ps.P, n_boot, seed)
        pr = ps.pr
        for ml in MAX_LAG:
            m = ps.subset(ml)
            sw, lag, proof = pr.switch[m], pr.lag[m], pr.proof[m]
            for ck in CELLS:
                cell = ps.cells(ck, m)
                for fm in FAR_MIN:
                    if fm > ml:
                        continue
                    r = wp(sw, lag == 1, lag >= fm, cell, proof, ps.P, W)
                    rows.append({"label": lab, "granularity": gran, "filter": filt, "cells": ck, "far_min": fm,
                                 "max_lag": ml, **clean(r)})
        log(f"  specs {lab}/{gran}/{filt}: {len(rows)} so far ({time.time() - t0:.0f}s)")
    df = pd.DataFrame(rows)
    hl = np.ones(len(df), bool)
    for k, v in HEADLINE.items():
        hl &= (df[k] == v).to_numpy()
    df["is_headline"] = hl
    return df


def spec_summary(df: pd.DataFrame) -> dict:
    r = df.ratio.to_numpy()
    out = {"n_specs": int(len(df)), "median": float(np.median(r)), "q025": float(np.quantile(r, 0.025)),
           "q975": float(np.quantile(r, 0.975)), "min": float(r.min()), "max": float(r.max()),
           "share_below_1": float((r < 1).mean()), "share_ci_below_1": float((df.hi < 1).mean()),
           "share_ci_above_1": float((df.lo > 1).mean()),
           "headline": clean(df[df.is_headline].iloc[0].to_dict()) if df.is_headline.any() else None}
    marg = []
    for f in ("label", "granularity", "filter", "cells", "far_min", "max_lag"):
        for lvl, g in df.groupby(f, sort=False):
            marg.append({"factor": f, "level": str(lvl), "n": int(len(g)), "median": float(g.ratio.median()),
                         "q025": float(g.ratio.quantile(0.025)), "q975": float(g.ratio.quantile(0.975)),
                         "share_ci_below_1": float((g.hi < 1).mean()),
                         "median_coverage": float(g.coverage.median())})
    out["by_factor"] = marg
    return out


# --------------------------------------------------------------------------- 2-6. headline set


def headline_checks(st, ps: PairSet, *, n_boot, seed, log) -> dict:
    pr, P = ps.pr, ps.P
    m = ps.subset(10)
    sw, lag, proof = pr.switch[m], pr.lag[m], pr.proof[m]
    cell = ps.cells("all3", m)
    adj, far = lag == 1, lag >= 3
    W = boot_weights(P, n_boot, seed)
    S: dict = {}

    # 2. inference unit
    base = wp(sw, adj, far, cell, proof, P, W, mh_or=True)
    S["headline"] = clean(base)
    pid = pr.proof_ids
    meta = st.drop_duplicates("proof_id").set_index("proof_id").loc[pid]
    theorem = pd.Series(pid).str.replace(r"^leandojo:", "", regex=True)
    clusters = {"proof": None,
                "file": pd.factorize(meta.file_path.fillna("?").to_numpy())[0],
                "namespace": pd.factorize(theorem.str.rsplit(".", n=1).str[0].to_numpy())[0],
                "folder": pd.factorize(pd.Series(pr.folder).groupby(pr.proof).first().reindex(range(P)).fillna("other").to_numpy())[0]}
    unit = []
    for name, cl in clusters.items():
        Wc = boot_weights(P, n_boot, seed + 1, cl)
        r = wp(sw, adj, far, cell, proof, P, Wc, mh_or=True)
        unit.append({"resample": name, "clusters": int(P if cl is None else cl.max() + 1), **clean(r)})
        log(f"  unit {name}: {r['ratio']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}] OR {r['mh_or']:.3f}")
    S["inference_unit"] = unit

    # 3. heterogeneity and influence
    A, N, F = base["_parts"]
    has = N > 0
    eq_num, eq_den = np.where(has, A / np.maximum(N, 1), 0), np.where(has, F / np.maximum(N, 1), 0)
    beq = (W @ eq_num) / (W @ eq_den)
    het = [{"variant": "proofs weighted equally", "ratio": float(eq_num.sum() / eq_den.sum()),
            "lo": float(np.quantile(beq, 0.025)), "hi": float(np.quantile(beq, 0.975)), "n_proofs": int(has.sum())}]
    order = np.argsort(-N)
    for frac in (0.01, 0.05, 0.10, 0.25):
        drop = np.zeros(P, bool)
        drop[order[: int(np.ceil(frac * has.sum()))]] = True
        keep = ~drop[proof]
        r = wp(sw, adj & keep, far & keep, cell, proof, P, W)
        het.append({"variant": f"drop the {frac:.0%} of proofs with most matched adjacent pairs", **clean(r)})
    # most influential by jackknife-style contribution (A - ratio * F)
    infl = A - base["ratio"] * F
    io = np.argsort(infl)
    for frac in (0.01, 0.05):
        k = int(np.ceil(frac * has.sum()))
        for side, idx in (("most coherent", io[:k]), ("least coherent", io[::-1][:k]),
                          ("most and least coherent (symmetric trim)", np.r_[io[:k], io[::-1][:k]])):
            drop = np.zeros(P, bool)
            drop[idx] = True
            keep = ~drop[proof]
            r = wp(sw, adj & keep, far & keep, cell, proof, P, W)
            het.append({"variant": f"drop the {frac:.0%} {side} proofs", **clean(r)})
    S["influence"] = het
    S["per_proof_direction"] = {"proofs_matched": int(has.sum()),
                                "fewer_switches_than_expected": int((A[has] < F[has] - 1e-9).sum()),
                                "equal": int((np.abs(A[has] - F[has]) <= 1e-9).sum()),
                                "more_switches_than_expected": int((A[has] > F[has] + 1e-9).sum()),
                                "expected_zero_and_observed_zero": int(((F[has] <= 1e-9) & (A[has] == 0)).sum())}
    # length, folder, leave one folder out
    lens = pr.length[proof]
    bands = []
    for lo, hi in ((2, 7), (8, 15), (16, 31), (32, 10 ** 6)):
        keep = (lens >= lo) & (lens <= hi)
        r = wp(sw, adj & keep, far & keep, cell, proof, P, W)
        bands.append({"labelled_length": f"{lo}-{hi}" if hi < 10 ** 6 else f"{lo}+", **clean(r)})
    S["length"] = bands
    fold = pr.folder[m]
    big = pd.Series(fold[adj]).value_counts()
    big = [f for f in big.index if (pd.Series(proof[fold == f]).nunique() >= 100)]
    ft = []
    for f in big:
        keep = fold == f
        r = wp(sw, adj & keep, far & keep, cell, proof, P, W)
        r2 = wp(sw, adj & ~keep, far & ~keep, cell, proof, P, W)
        ft.append({"folder": f, **clean(r), "p_one_sided": float(norm.cdf(r["mh_z"])),
                   "ratio_without": r2["ratio"], "lo_without": r2["lo"], "hi_without": r2["hi"]})
    hp = holm([x["p_one_sided"] for x in ft])
    for x, h in zip(ft, hp):
        x["holm_p"] = h
    S["folders"] = ft

    # 4. lag profile (lag k against lag 8-10, same stratum)
    prof = []
    for k in range(1, 8):
        r = wp(sw, lag == k, lag >= 8, cell, proof, P, W)
        prof.append({"lag": k, "reference": "8-10", **clean(r)})
    S["lag_profile"] = prof
    log("  lag profile " + " ".join(f"{x['ratio']:.3f}" for x in prof))

    # 5. random merges of the consensus codes (same steps)
    codes = ps.codes
    uniq, y = np.unique(codes, return_inverse=True)
    I, J = pr.I[m], pr.J[m]
    rng = np.random.default_rng(seed + 5)
    W5 = W[: min(len(W), 500)]
    gm = []
    for k in (2, 3, 4, 6, 8, 12, 16, 24, 32):
        for rep in range(50):
            g = rng.integers(0, k, len(uniq))
            s2 = (g[y[I]] != g[y[J]]).astype(np.int8)
            r = wp(s2, adj, far, cell, proof, P, W5 if rep < 5 else None)
            gm.append({"groups": k, "rep": rep, **clean(r)})
    gm.append({"groups": len(uniq), "rep": 0, **clean(base)})
    S["random_merge"] = gm

    # 6. per area (moves that start in area a; far pairs from a too)
    ya = codes[I]
    areas = []
    for a, n in pd.Series(ya[adj]).value_counts().items():
        if n < 400:
            break
        keep = ya == a
        r = wp(sw, adj & keep, far & keep, cell, proof, P, W)
        areas.append({"area": a, **clean(r), "p_one_sided": float(norm.cdf(r["mh_z"]))})
    for x, h in zip(areas, holm([x["p_one_sided"] for x in areas])):
        x["holm_p"] = h
    S["per_area"] = areas
    return S


# --------------------------------------------------------------------------- 7. which areas meet


def sequences(ps: PairSet):
    """Labelled area sequences: codes, proof index, in (proof, step) order."""
    return ps.codes, ps.pr.pidx, ps.pr.length


def area_pairs(ps: PairSet, *, n_boot, seed, min_switches: int = 25) -> tuple[pd.DataFrame, pd.DataFrame]:
    codes, pidx, L = sequences(ps)
    uniq, y = np.unique(codes, return_inverse=True)
    K, P = len(uniq), ps.P
    nxt = np.r_[pidx[1:] == pidx[:-1], False]
    i = np.flatnonzero(nxt)
    a, b = y[i], y[i + 1]
    obs = sparse.csr_matrix((np.ones(len(i)), (pidx[i], a * K + b)), shape=(P, K * K))
    cnt = sparse.csr_matrix((np.ones(len(y)), (pidx, y)), shape=(P, K)).tocsr()
    # expected ordered adjacent (a, b) under a within-proof shuffle: n_a n_b / L (a != b), n_a (n_a - 1) / L (a = b)
    rows, cols, vals = [], [], []
    for p in range(P):
        s, e = cnt.indptr[p], cnt.indptr[p + 1]
        ks, ns = cnt.indices[s:e], cnt.data[s:e]
        if L[p] < 2:
            continue
        nn = np.outer(ns, ns) - np.diag(ns)
        rows.append(np.full(nn.size, p))
        cols.append((ks[:, None] * K + ks[None, :]).ravel())
        vals.append((nn / L[p]).ravel())
    exp = sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(P, K * K))
    W = boot_weights(P, n_boot, seed)
    O, E = np.asarray(obs.sum(0)).ravel(), np.asarray(exp.sum(0)).ravel()
    BO, BE = (obs.T @ W.T).T, (exp.T @ W.T).T
    recs = []
    for c in np.flatnonzero(O + E > 0):
        ai, bi = divmod(c, K)
        if ai == bi or O[c] < min_switches:
            continue
        bl = BO[:, c] / np.where(BE[:, c] > 0, BE[:, c], np.nan)
        rev = bi * K + ai
        ratio_dir = BO[:, c] / np.where(BO[:, c] + BO[:, rev] > 0, BO[:, c] + BO[:, rev], np.nan)
        recs.append({"from": uniq[ai], "to": uniq[bi], "switches": int(O[c]), "expected_shuffle": float(E[c]),
                     "lift": float(O[c] / E[c]), "lift_lo": float(np.nanquantile(bl, 0.025)),
                     "lift_hi": float(np.nanquantile(bl, 0.975)),
                     # normal approximation on the bootstrap scale (a percentile p floors at 1/n_boot)
                     "p_lift": float(2 * norm.sf(abs(np.log(O[c] / E[c])) / np.nanstd(np.log(bl)))),
                     "reverse_switches": int(O[rev]), "share_this_direction": float(O[c] / (O[c] + O[rev])),
                     "dir_lo": float(np.nanquantile(ratio_dir, 0.025)), "dir_hi": float(np.nanquantile(ratio_dir, 0.975)),
                     "p_direction": float(2 * norm.sf(abs(O[c] / (O[c] + O[rev]) - 0.5) / np.nanstd(ratio_dir)))})
    pairs = pd.DataFrame(recs)
    if len(pairs):
        pairs["holm_lift"] = holm(pairs.p_lift.tolist())
        pairs["holm_direction"] = holm(pairs.p_direction.tolist())
        pairs = pairs.sort_values("switches", ascending=False).reset_index(drop=True)
    stay = []
    tot = np.asarray(cnt.sum(0)).ravel()
    for k in np.argsort(-tot):
        c = k * K + k
        if tot[k] < 200:
            continue
        bl = BO[:, c] / np.where(BE[:, c] > 0, BE[:, c], np.nan)
        out_moves = O[k * K:(k + 1) * K].sum()
        stay.append({"area": uniq[k], "labelled_steps": int(tot[k]), "moves_from": int(out_moves),
                     "stays": int(O[c]), "stay_prob": float(O[c] / max(out_moves, 1)),
                     "expected_stays_shuffle": float(E[c]), "stay_lift": float(O[c] / E[c]) if E[c] > 0 else np.nan,
                     "lo": float(np.nanquantile(bl, 0.025)), "hi": float(np.nanquantile(bl, 0.975))})
    return pairs, pd.DataFrame(stay)


# --------------------------------------------------------------------------- 8. runs


def run_stats(y: np.ndarray, pidx: np.ndarray, P: int, max_age: int = 8, ret_window: int = 5) -> dict:
    """Per-proof run statistics of one labelled sequence set (arrays in proof order)."""
    same_proof = np.r_[False, pidx[1:] == pidx[:-1]]
    new_run = ~same_proof | (np.r_[True, y[1:] != y[:-1]])
    run_id = np.cumsum(new_run) - 1
    run_len = np.bincount(run_id)
    run_proof = pidx[new_run]
    end_of_proof = np.r_[pidx[1:] != pidx[:-1], True][np.r_[new_run[1:], True]]   # run ends at proof end
    n_runs = np.bincount(run_proof, minlength=P)
    mean_run = np.bincount(run_proof, weights=run_len, minlength=P) / np.maximum(n_runs, 1)
    # hazard: P(run ends after exactly d steps | reached d), runs ending at the proof's end are censored there
    haz = []
    for d in range(1, max_age + 1):
        at_risk = run_len >= d
        ended = (run_len == d) & ~end_of_proof
        cens = (run_len == d) & end_of_proof
        denom = (at_risk & ~cens).sum()
        haz.append(ended.sum() / denom if denom else np.nan)
    # returns: after a switch a -> b at position t, does a come back within ret_window labelled steps?
    sw = np.flatnonzero(same_proof[1:] & (y[1:] != y[:-1]))      # switch between t and t+1
    back = np.zeros(len(sw), bool)
    for w in range(2, ret_window + 1):
        j = sw + w
        okj = j < len(y)
        jj = np.minimum(j, len(y) - 1)
        back |= okj & (pidx[jj] == pidx[sw]) & (y[jj] == y[sw])
    first = np.r_[True, pidx[1:] != pidx[:-1]]
    last = np.r_[pidx[1:] != pidx[:-1], True]
    fl_same = (y[first] == y[last]).mean()
    return {"mean_run_length": float(np.nanmean(mean_run[n_runs > 0])),
            "share_single_run": float((n_runs[n_runs > 0] == 1).mean()),
            "hazard": haz, "return_share": float(back.mean()) if len(sw) else np.nan,
            "n_switches": int(len(sw)), "first_equals_last": float(fl_same)}


def runs_vs_shuffle(ps: PairSet, *, n_shuffle: int, seed: int) -> dict:
    codes, pidx, _ = sequences(ps)
    y = np.unique(codes, return_inverse=True)[1]
    P = ps.P
    obs = run_stats(y, pidx, P)
    rng = np.random.default_rng(seed)
    sims = []
    for _ in range(n_shuffle):
        order = np.lexsort((rng.random(len(y)), pidx))
        sims.append(run_stats(y[order], pidx, P))
    out = {"observed": obs, "n_shuffle": n_shuffle}
    for k in ("mean_run_length", "share_single_run", "return_share", "first_equals_last"):
        v = np.array([s[k] for s in sims])
        out[k] = {"observed": obs[k], "shuffle_mean": float(v.mean()),
                  "shuffle_q": [float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))],
                  "ratio": float(obs[k] / v.mean())}
    H = np.array([s["hazard"] for s in sims])
    out["hazard"] = [{"run_age": d + 1, "observed": obs["hazard"][d], "shuffle_mean": float(np.nanmean(H[:, d])),
                      "shuffle_lo": float(np.nanquantile(H[:, d], 0.025)),
                      "shuffle_hi": float(np.nanquantile(H[:, d], 0.975))} for d in range(H.shape[1])]
    return out


# --------------------------------------------------------------------------- report and figures


def f3(x):
    return "nan" if x is None or not np.isfinite(x) else f"{x:.3f}"


def ci(r, lo="lo", hi="hi"):
    return f"{f3(r[lo])} [{f3(r[lo])}, {f3(r[hi])}]" if False else f"[{f3(r[lo])}, {f3(r[hi])}]"


def markdown(S: dict) -> str:
    L = ["# Robustness of the within-proof matched ratio", "", S["inputs"], ""]
    h = S["checks"]["headline"]
    sc = S["spec_summary"]
    L += ["## Summary", "",
          f"Headline (consensus, all3 cells, far lags 3-10): **{f3(h['ratio'])}** {ci(h)}; Mantel-Haenszel "
          f"common odds ratio of a switch, adjacent vs far within proof x cell strata, {f3(h['mh_or'])} "
          f"[{f3(h['mh_or_lo'])}, {f3(h['mh_or_hi'])}].",
          f"Across {sc['n_specs']} specifications the ratio has median {f3(sc['median'])} (2.5-97.5% of specs "
          f"{f3(sc['q025'])}-{f3(sc['q975'])}, range {f3(sc['min'])}-{f3(sc['max'])}); {sc['share_below_1']:.1%} "
          f"of specs are below 1, {sc['share_ci_below_1']:.1%} have a 95% interval entirely below 1 and "
          f"{sc['share_ci_above_1']:.1%} entirely above 1.", ""]
    L += ["## 1. Specification curve: by factor (all other choices varied)", "",
          "| factor | level | specs | median ratio | 2.5-97.5% of specs | share with CI < 1 | median coverage |",
          "|---|---|---|---|---|---|---|"]
    for r in sc["by_factor"]:
        L.append(f"| {r['factor']} | {r['level']} | {r['n']} | {f3(r['median'])} | {f3(r['q025'])}-{f3(r['q975'])} "
                 f"| {r['share_ci_below_1']:.0%} | {r['median_coverage']:.0%} |")
    L += ["", "Every spec is in `specs.csv` (ratio, 95% proof-bootstrap interval, MH z, coverage).", ""]
    L += ["## 2. Inference unit (headline spec)", "",
          "| resampled unit | clusters | ratio [95% CI] | MH odds ratio [95% CI] |", "|---|---|---|---|"]
    for r in S["checks"]["inference_unit"]:
        L.append(f"| {r['resample']} | {r['clusters']} | {f3(r['ratio'])} {ci(r)} | {f3(r['mh_or'])} "
                 f"[{f3(r['mh_or_lo'])}, {f3(r['mh_or_hi'])}] |")
    L += ["", "## 3. Heterogeneity and influence", "", "| variant | ratio [95% CI] | proofs |", "|---|---|---|"]
    for r in S["checks"]["influence"]:
        L.append(f"| {r['variant']} | {f3(r['ratio'])} {ci(r)} | {r.get('n_proofs', '')} |")
    d = S["checks"]["per_proof_direction"]
    L += ["", f"Per proof (matched proofs {d['proofs_matched']}): fewer adjacent switches than matched far pairs "
              f"predict in {d['fewer_switches_than_expected']}, more in {d['more_switches_than_expected']}, equal "
              f"in {d['equal']} (of which {d['expected_zero_and_observed_zero']} have no switch either way).", "",
          "| labelled length | proofs | ratio [95% CI] | MH z |", "|---|---|---|---|"]
    for r in S["checks"]["length"]:
        L.append(f"| {r['labelled_length']} | {r['n_proofs']} | {f3(r['ratio'])} {ci(r)} | {r['mh_z']:.1f} |")
    L += ["", "| folder | proofs | ratio [95% CI] | Holm p | ratio without it [95% CI] |", "|---|---|---|---|---|"]
    for r in S["checks"]["folders"]:
        L.append(f"| {r['folder']} | {r['n_proofs']} | {f3(r['ratio'])} {ci(r)} | {r['holm_p']:.4f} | "
                 f"{f3(r['ratio_without'])} [{f3(r['lo_without'])}, {f3(r['hi_without'])}] |")
    L += ["", "## 4. Lag profile at matched content (lag k vs lag 8-10, same proof and cell)", "",
          "| lag | adjacent pairs matched | ratio [95% CI] |", "|---|---|---|"]
    for r in S["checks"]["lag_profile"]:
        L.append(f"| {r['lag']} | {r['n_adjacent_matched']} | {f3(r['ratio'])} {ci(r)} |")
    gm = pd.DataFrame(S["checks"]["random_merge"])
    L += ["", "## 5. Codes merged into k random groups (same steps, 50 partitions per k)", "",
          "| groups | median ratio | 2.5-97.5% over partitions | median 95% CI of one partition |", "|---|---|---|---|"]
    for k, g in gm.groupby("groups"):
        wid = g.dropna(subset=["lo"]) if "lo" in g else g.iloc[:0]
        cis = f"[{f3(wid.lo.median())}, {f3(wid.hi.median())}]" if len(wid) else ""
        L.append(f"| {k} | {f3(g.ratio.median())} | {f3(g.ratio.quantile(0.025))}-{f3(g.ratio.quantile(0.975))} | {cis} |")
    L += ["", "## 6. Per area (moves starting in the area; far pairs from the same area)", "",
          "| MSC | adjacent pairs matched | ratio [95% CI] | Holm p |", "|---|---|---|---|"]
    for r in S["checks"]["per_area"]:
        L.append(f"| {r['area']} | {r['n_adjacent_matched']} | {f3(r['ratio'])} {ci(r)} | {r['holm_p']:.4f} |")
    L += ["", "## 7. Which areas meet (adjacent switches against the within-proof shuffle; not content-matched)", "",
          "Top 25 directed pairs by count; all in `area_pairs.csv`. Lift < 1: the pair is adjacent less often than "
          "a shuffle of the same proof predicts.", "",
          "| from | to | switches | lift [95% CI] | Holm p | share in this direction [95% CI] | Holm p |",
          "|---|---|---|---|---|---|---|"]
    for r in S["area_pairs_top"]:
        L.append(f"| {r['from']} | {r['to']} | {r['switches']} | {f3(r['lift'])} [{f3(r['lift_lo'])}, "
                 f"{f3(r['lift_hi'])}] | {r['holm_lift']:.3f} | {f3(r['share_this_direction'])} "
                 f"[{f3(r['dir_lo'])}, {f3(r['dir_hi'])}] | {r['holm_direction']:.3f} |")
    L += ["", "| area | labelled steps | stay probability | stay lift over shuffle [95% CI] |", "|---|---|---|---|"]
    for r in S["area_stay"]:
        L.append(f"| {r['area']} | {r['labelled_steps']} | {f3(r['stay_prob'])} | {f3(r['stay_lift'])} {ci(r)} |")
    R = S["runs"]
    L += ["", f"## 8. Runs against {R['n_shuffle']} within-proof shuffles (not content-matched)", "",
          "| statistic | observed | shuffle mean [2.5, 97.5%] | observed / shuffle |", "|---|---|---|---|"]
    for k in ("mean_run_length", "share_single_run", "return_share", "first_equals_last"):
        r = R[k]
        L.append(f"| {k.replace('_', ' ')} | {f3(r['observed'])} | {f3(r['shuffle_mean'])} [{f3(r['shuffle_q'][0])}, "
                 f"{f3(r['shuffle_q'][1])}] | {f3(r['ratio'])} |")
    L += ["", "Return share: after a switch a -> b, the share where a comes back within 5 labelled steps.", "",
          "| run age (labelled steps in the area) | P(switch next) observed | shuffle [2.5, 97.5%] |", "|---|---|---|"]
    for r in R["hazard"]:
        L.append(f"| {r['run_age']} | {f3(r['observed'])} | {f3(r['shuffle_mean'])} [{f3(r['shuffle_lo'])}, "
                 f"{f3(r['shuffle_hi'])}] |")
    L += ["", f"Total time {S['seconds']:.0f} s."]
    return "\n".join(L) + "\n"


def draw(S: dict, specs: pd.DataFrame, out: Path, figures: Path | None):
    import matplotlib.pyplot as plt
    from . import style
    C = style.COLORS
    paths = []
    with style.context():
        fig = plt.figure(figsize=(style.TEXT_WIDTH, 4.8), layout="constrained")
        gs = fig.add_gridspec(2, 3, width_ratios=[1.0, 1.0, 1.05])
        axA = fig.add_subplot(gs[0, :2])
        d = specs.sort_values("ratio").reset_index(drop=True)
        x = np.arange(len(d))
        lo_y, hi_y = 0.5, 1.3
        axA.fill_between(x, d.lo.clip(lo_y, hi_y), d.hi.clip(lo_y, hi_y), color=C["gray_light"], lw=0,
                         label="95% CI (proof bootstrap)")
        axA.plot(x, d.ratio, color=C["red"], lw=1.2, label="matched ratio")
        hx = np.flatnonzero(d.is_headline)
        if len(hx):
            axA.plot(hx, d.ratio[hx], "o", color=C["red_dark"], ms=5, mec="white", mew=0.6, label="headline spec")
        axA.axhline(1, **style.REFERENCE_LINE)
        axA.set(xlabel=f"specification, sorted (n = {len(d):,})", ylabel=r"$\rho_{\mathrm{wp}}$",
                xlim=(0, len(d) - 1), ylim=(lo_y, hi_y))
        axA.legend(loc="upper left", frameon=False, fontsize=7)
        axB = fig.add_subplot(gs[:, 2])
        sc = pd.DataFrame(S["spec_summary"]["by_factor"])
        names = {"label": "labels", "granularity": "codes", "filter": "steps", "cells": "cells",
                 "far_min": "far from lag", "max_lag": "far to lag"}
        short = {"consensus_conf0.7": "consensus, conf. 0.7", "denest_repeat": "denest + repeats",
                 "all3_fine": "all3 fine", "all3_coarse": "all3 coarse", "all3_pos": "all3 + position",
                 "all3_tactic": "all3 + tactic"}
        ylab, yy = [], []
        y0 = 0
        for f in names:
            g = sc[sc.factor == f]
            for _, r in g.iterrows():
                axB.plot([r.q025, r.q975], [y0, y0], color=C["gray"], lw=1)
                axB.plot(r["median"], y0, "o", color=C["red"] if str(r.level) == str(HEADLINE[f]) else C["blue"],
                         ms=3.5)
                ylab.append(f"{names[f]}: {short.get(str(r.level), r.level)}")
                yy.append(y0)
                y0 += 1
            y0 += 0.8
        axB.set_yticks(yy, ylab, fontsize=6.5)
        axB.set_ylim(y0 - 0.4, -0.8)
        axB.axvline(1, **style.REFERENCE_LINE)
        axB.set_xlabel(r"$\rho_{\mathrm{wp}}$ over specs (median, 95%)")
        axC = fig.add_subplot(gs[1, 0])
        lp = pd.DataFrame(S["checks"]["lag_profile"])
        axC.errorbar(lp.lag, lp.ratio, yerr=[lp.ratio - lp.lo, lp.hi - lp.ratio], color=C["red"], marker="o",
                     ms=4, capsize=2, lw=1.2)
        axC.axhline(1, **style.REFERENCE_LINE)
        axC.set_xticks(lp.lag.astype(int).tolist())
        axC.set(xlabel="lag k (labelled steps)", ylabel="switch rate, lag k / lags 8-10")
        axD = fig.add_subplot(gs[1, 1])
        gm = pd.DataFrame(S["checks"]["random_merge"])
        q = gm.groupby("groups").ratio.agg(["median", lambda v: v.quantile(0.025), lambda v: v.quantile(0.975)])
        q.columns = ["m", "lo", "hi"]
        axD.fill_between(q.index, q.lo, q.hi, color=C["blue_light"], lw=0, alpha=0.6, label="95% of partitions")
        axD.plot(q.index, q.m, "s-", color=C["blue"], ms=3.5, lw=1.2, label="random merges, median")
        hl = S["checks"]["headline"]
        axD.errorbar([q.index.max()], [hl["ratio"]], yerr=[[hl["ratio"] - hl["lo"]], [hl["hi"] - hl["ratio"]]],
                     fmt="o", color=C["red"], ms=4, capsize=2, label="two-digit MSC")
        axD.set_xscale("log", base=2)
        axD.axhline(1, **style.REFERENCE_LINE)
        axD.set(xlabel="number of area groups", ylabel=r"$\rho_{\mathrm{wp}}$", ylim=(0.84, 1.08))
        axD.legend(loc="upper left", frameon=False, fontsize=6.5)
        style.panel_labels([axA, axB, axC, axD])
        paths += style.save(fig, out / "headline_checks")
        style.check(fig, out / "headline_checks")
        if figures:
            paths += style.save(fig, figures / "headline_checks", png=False)
        plt.close(fig)
    return paths


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, out=DEFAULT_OUT, figures=None, *, n_boot: int = 2000,
        n_boot_specs: int = 1000, n_shuffle: int = 200, seed: int = 0, skip_specs: bool = False, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = read_table(steps)[["proof_id", "step", "file_path", "tactic", "state_before"]].copy()
    st["proof_id"] = st.proof_id.astype(str)
    st["step"] = pd.to_numeric(st.step).astype("int64")
    st = st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    p = st[KEY].merge(paired_labels(labels), on=KEY, how="left")
    confusions = top_confusions(p, 10)
    nested = nested_parents(st)
    sb = st.state_before.fillna("").astype(str).to_numpy()
    repeat = np.r_[False, (st.proof_id.to_numpy()[1:] == st.proof_id.to_numpy()[:-1]) & (sb[1:] == sb[:-1])]
    filters = {"none": pd.Series(False, index=st.index), "denest": pd.Series(nested, index=st.index),
               "denest_repeat": pd.Series(nested | repeat, index=st.index)}
    S = {"seed": seed, "n_boot": n_boot, "n_boot_specs": n_boot_specs, "headline_spec": HEADLINE,
         "top_confusions": confusions, "nested_parent_share": float(nested.mean()),
         "repeated_state_share": float(repeat.mean()),
         "inputs": (f"Inputs: `{labels}`, `{steps}`: {len(st)} steps of {st.proof_id.nunique()} pilot proofs, labels of "
                    f"{HAIKU} and {SONNET}. Nested-block parents are {nested.mean():.1%} of steps, steps repeating the "
                    f"previous goal state {repeat.mean():.1%}. {n_boot} bootstrap resamples ({n_boot_specs} per spec), "
                    f"seed {seed}. No API call.")}
    log("building matrices")
    M = build_matrices(st, log)
    cons = label_column(p, "consensus", None)
    ps = PairSet(st, cons, M, 10)
    log("headline checks")
    S["checks"] = headline_checks(st, ps, n_boot=n_boot, seed=seed, log=log)
    log(f"  headline {S['checks']['headline']['ratio']:.4f}")
    pairs, stay = area_pairs(ps, n_boot=n_boot, seed=seed)
    pairs.to_csv(out / "area_pairs.csv", index=False)
    stay.to_csv(out / "area_stay.csv", index=False)
    S["area_pairs_top"] = pairs.head(25).to_dict("records")
    S["area_stay"] = stay.to_dict("records")
    log("runs")
    S["runs"] = runs_vs_shuffle(ps, n_shuffle=n_shuffle, seed=seed)
    for name in ("inference_unit", "influence", "length", "folders", "lag_profile", "random_merge", "per_area"):
        pd.DataFrame(S["checks"][name]).to_csv(out / f"{name}.csv", index=False)
    pd.DataFrame(S["runs"]["hazard"]).to_csv(out / "hazard.csv", index=False)
    if not skip_specs:
        log("specification curve")
        specs = specification_curve(st, p, M, confusions, filters, n_boot=n_boot_specs, seed=seed, log=log)
        specs.to_csv(out / "specs.csv", index=False)
    else:
        specs = pd.read_csv(out / "specs.csv")
    S["spec_summary"] = spec_summary(specs)
    pd.DataFrame(S["spec_summary"]["by_factor"]).to_csv(out / "spec_by_factor.csv", index=False)
    S["seconds"] = time.time() - t0
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    try:
        draw(S, specs, out, Path(figures) if figures else None)
    except Exception as e:  # figures never block the numbers
        log(f"figure failed: {e!r}")
    log(f"done in {S['seconds']:.0f}s")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=None)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--n-boot-specs", type=int, default=1000)
    ap.add_argument("--n-shuffle", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skip-specs", action="store_true")
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.out, a.figures, n_boot=a.n_boot, n_boot_specs=a.n_boot_specs, n_shuffle=a.n_shuffle,
        seed=a.seed, skip_specs=a.skip_specs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

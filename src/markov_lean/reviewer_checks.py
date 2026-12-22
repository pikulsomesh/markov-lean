"""Answers to the reviewer-bank questions that need only the existing labels (cloud, no API call).

    python -m markov_lean.reviewer_checks --labels data/repro/pilot_judge_labels.parquet \\
        --steps data/repro/pilot_steps.parquet --leandojo data/leandojo --out results/reviewer_checks

Each section names the question it answers (the reviewer bank's ids).

1. **Prevalence** (A1, A2, B1, D9): the share of proofs with two or more agreed steps that change area at
   least once (the paper's 35.9%), with intervals that resample proofs and whole Mathlib files; when the
   new area must last two or more labelled steps; when switches between the ten most-confused code pairs
   (or within the six coarse groups) do not count; reweighted to the tactic-length mix of every 8+ step
   proof, and extrapolated to every multi-step LeanDojo training proof (a logistic fit in log length;
   an extrapolation, so the lower bound that counts every unlabelled short proof as switch-free is given
   too).
2. **Clustered intervals** (C7 of the twelve, D9): the within-proof matched ratio and the calibrated
   ratio (judges over a cross-fitted goal-only classifier on the same pairs) when proofs, Mathlib files,
   theorem namespaces or top-level folders are resampled.
3. **A judge-free goal label** (5 of the twelve): each goal's area from where its constants are declared.
   Every dotted or capitalised identifier in the goal target is placed in a Mathlib file by the
   ``premise_areas`` resolver (theorem index of all LeanDojo splits, namespace majority, suffix) and the
   step takes the majority MSC code.  It reads one goal at a time, so it is a deterministic content-only
   labeller: its raw ratio shows how much coherence goal content alone makes, and its matched ratio how
   well the matching removes it.  Reported beside the judges on the same steps and pairs.
4. **Disagreement steps and switches** (C7): whether the steps the consensus drops sit inside the gaps
   where the consensus switches, and how often a single judge switches at those steps.
5. **Matched against dropped adjacent pairs** (D5): the 45% of adjacent pairs the all3 matching keeps
   against the 55% it drops, feature by feature, with standardised differences and each group's raw ratio.
6. **Cut and sampled steps** (B2, B4): shares of goal states longer than the judge's 1,500-character cut
   and of proofs shown as an even sample of 48 steps, and the matched ratio without them and with
   "adjacent" restricted to consecutive tactics.

Outputs: ``REPORT.md``, ``summary.json`` and one CSV per table in ``--out``.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from .bridges import read_table
from .coherence_checks import COARSE6, goal_targets
from .confound import build_matrices
from .context_free import count_matrix, crossfit, file_folds, full_tokens
from .headline_checks import (KEY, PairSet, _jsonable, boot_weights, clean, label_column, paired_labels,
                              top_confusions, wp)
from .premise_areas import AreaMap, Resolver, build_index

DEFAULT_OUT = "results/reviewer_checks"
MAX_STATE_CHARS, MAX_STEPS = 1500, 48
_NAME = re.compile(r"(?<![\w.'!?])[^\W\d][\w'!?]*(?:\.[^\W\d][\w'!?]*)*", re.UNICODE)


def q(b):
    b = np.asarray(b, float)
    b = b[np.isfinite(b)]
    return [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))] if len(b) else [np.nan, np.nan]


# --------------------------------------------------------------------------- shared setup


PREMISE_LABELS = "data/repro/premise_labels.parquet"


def setup(labels, steps, leandojo, log):
    st = read_table(steps)[["proof_id", "step", "file_path", "tactic", "state_before", "theorem"]].copy()
    st["proof_id"] = st.proof_id.astype(str)
    st["step"] = pd.to_numeric(st.step).astype("int64")
    st = st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    p = st[KEY].merge(paired_labels(labels), on=KEY, how="left")
    log("building matrices")
    M = build_matrices(st, log)
    ld = None
    if leandojo and Path(leandojo).exists():
        ld = pd.concat([pd.read_parquet(f, columns=["proof_id", "step", "theorem", "file_path"])
                        for f in sorted(Path(leandojo).glob("leandojo_*.parquet"))], ignore_index=True)
    elif Path(PREMISE_LABELS).exists():
        # without the LeanDojo tables: the committed premise table carries theorem and file_path for every
        # LeanDojo step (train, val, test), which is all the theorem index and the proof counts read
        log(f"no LeanDojo tables at {leandojo}; theorem index from {PREMISE_LABELS}")
        ld = pd.read_parquet(PREMISE_LABELS, columns=["proof_id", "step", "theorem", "file_path"])
    return st, p, M, ld


def proof_clusters(st: pd.DataFrame, proof_ids: np.ndarray) -> dict:
    meta = st.drop_duplicates("proof_id").set_index("proof_id").loc[proof_ids]
    from .evaluate import folder_label
    th = pd.Series(proof_ids).str.replace(r"^leandojo:", "", regex=True)
    return {"proof": None, "file": pd.factorize(meta.file_path.fillna("?").to_numpy())[0],
            "namespace": pd.factorize(th.str.rsplit(".", n=1).str[0].to_numpy())[0],
            "folder": pd.factorize(meta.file_path.map(folder_label).fillna("other").to_numpy())[0]}


# --------------------------------------------------------------------------- 1. prevalence


def switch_flags(y: np.ndarray, pidx: np.ndarray, P: int, *, min_new_run: int = 1, merge: dict | None = None,
                 codes: np.ndarray | None = None) -> np.ndarray:
    """Per proof: does the labelled sequence change area at least once (new run at least ``min_new_run``)."""
    if merge is not None:
        y = np.unique(np.array([merge.get(c, c) for c in codes], dtype=object).astype(str), return_inverse=True)[1]
    same = np.r_[False, pidx[1:] == pidx[:-1]]
    new_run = ~same | np.r_[True, y[1:] != y[:-1]]
    rid = np.cumsum(new_run) - 1
    rlen = np.bincount(rid)
    starts = np.flatnonzero(new_run)
    entered = same[starts]                         # a run that starts by a switch (not at the proof's start)
    ok = entered & (rlen >= min_new_run)
    return np.bincount(pidx[starts[ok]], minlength=P) > 0


def prevalence(st, ps: PairSet, confusions, ld, *, n_boot, seed, log) -> dict:
    codes, pidx, P = ps.codes, ps.pr.pidx, ps.P
    y = np.unique(codes, return_inverse=True)[1]
    tac_len = st.groupby("proof_id").size()
    L = tac_len.loc[ps.pr.proof_ids].to_numpy()
    cl = proof_clusters(st, ps.pr.proof_ids)
    Wp = boot_weights(P, n_boot, seed)
    Wf = boot_weights(P, n_boot, seed + 1, cl["file"])
    from .coherence_checks import merge_map
    m10 = merge_map(confusions)
    variants = {"agreed steps (paper)": switch_flags(y, pidx, P),
                "new area lasts 2+ labelled steps": switch_flags(y, pidx, P, min_new_run=2),
                "new area lasts 3+ labelled steps": switch_flags(y, pidx, P, min_new_run=3),
                "ten most-confused pairs do not count": switch_flags(y, pidx, P, merge=m10, codes=codes),
                "six coarse groups": switch_flags(y, pidx, P, merge=dict(COARSE6), codes=codes),
                "confused pairs excluded and new area 2+": switch_flags(y, pidx, P, min_new_run=2, merge=m10,
                                                                         codes=codes),
                "coarse groups and new area 2+": switch_flags(y, pidx, P, min_new_run=2, merge=dict(COARSE6),
                                                              codes=codes)}
    rows = []
    for name, h in variants.items():
        h = h.astype(float)
        rows.append({"variant": name, "proofs": P, "prevalence": float(h.mean()),
                     "ci_proofs": q((Wp @ h) / Wp.sum(1)), "ci_files": q((Wf @ h) / Wf.sum(1))})
        log(f"  prevalence {name}: {h.mean():.3f}")
    out = {"variants": rows}
    # by tactic length, and reweighted to every 8+ proof's length mix
    bins = [8, 12, 16, 24, 32, 49, 10 ** 6]
    names = ["8-11", "12-15", "16-23", "24-31", "32-48", "49+"]
    h = variants["agreed steps (paper)"].astype(float)
    b = np.digitize(L, bins[1:-1])
    all8 = np.digitize(tac_len.to_numpy(), bins[1:-1])
    w_all8 = np.bincount(all8, minlength=len(names)) / len(all8)
    by = []
    for k, n in enumerate(names):
        m = b == k
        by.append({"tactic_length": n, "proofs": int(m.sum()), "prevalence": float(h[m].mean()) if m.any() else np.nan,
                   "share_of_labelled_proofs": float(m.mean()), "share_of_all_8plus_proofs": float(w_all8[k])})
    out["by_length"] = by
    def reweight(W):
        num = np.stack([(W[:, b == k] @ h[b == k]) / np.maximum(W[:, b == k].sum(1), 1e-9) for k in range(len(names))], 1)
        return num @ w_all8
    out["reweighted_8plus"] = {"prevalence": float(sum(r["prevalence"] * r["share_of_all_8plus_proofs"] for r in by)),
                               "ci_proofs": q(reweight(Wp)), "ci_files": q(reweight(Wf))}
    # all multi-step training proofs: lower bound and log-length logistic extrapolation
    if ld is not None:
        tr = ld[ld.proof_id.astype(str).str.startswith("leandojo:")]
        lens = tr.groupby("proof_id").size()
        lens = lens[lens >= 2]
        n_short = int((lens < 8).sum())
        n_all = int(len(lens))
        from sklearn.linear_model import LogisticRegression
        X = np.log(L)[:, None]
        fit = LogisticRegression(C=1e6).fit(X, h)
        short = np.log(lens[lens < 8].to_numpy())[:, None]
        est = (h.sum() / P * (n_all - n_short) + fit.predict_proba(short)[:, 1].sum()) / n_all
        rng = np.random.default_rng(seed + 7)
        bs = []
        for _ in range(200):
            i = rng.integers(0, P, P)
            if h[i].min() == h[i].max():
                continue
            f = LogisticRegression(C=1e6).fit(X[i], h[i])
            bs.append((h[i].mean() * (n_all - n_short) + f.predict_proba(short)[:, 1].sum()) / n_all)
        short_pred = fit.predict_proba(np.log(np.arange(2, 8))[:, None])[:, 1]
        out["all_training_proofs"] = {
            "multi_step_proofs": n_all, "proofs_2_to_7_steps": n_short,
            "lower_bound_short_never_switch": float(h.mean() * (n_all - n_short) / n_all),
            "extrapolated": float(est), "extrapolated_ci_proofs": q(bs),
            "predicted_by_length_2_to_7": [float(x) for x in short_pred],
            "logit_slope_per_log_length": float(fit.coef_[0, 0])}
    return out


# --------------------------------------------------------------------------- 2. clustered intervals, calibration


def classifier_labels(st, p, seed, log) -> pd.Series:
    cons = label_column(p, "consensus", None)
    log("cross-fitting the goal-only classifier")
    X = count_matrix(st.state_before.fillna("").astype(str).tolist(), full_tokens)
    codes, names = pd.factorize(cons.fillna("").astype(str))
    y = np.where(cons.notna().to_numpy(), codes, -1)
    fold = file_folds(st.file_path.fillna("").astype(str).to_numpy(), 5, seed)
    rows = np.flatnonzero(y >= 0)
    pred = crossfit(X[rows], y[rows], fold[rows], seed=seed)
    lab = pd.Series([None] * len(st), dtype=object)
    lab.iloc[rows] = np.asarray(names, dtype=object)[pred]
    log(f"  classifier accuracy {(pred == y[rows]).mean():.3f}")
    return lab


def clustered(st, ps: PairSet, ps_c: PairSet, *, n_boot, seed) -> list[dict]:
    pr, pc = ps.pr, ps_c.pr
    assert pr.P == pc.P and len(pr.lag) == len(pc.lag)
    m = pr.lag <= 10
    cell = ps.cells("all3", m)
    rows = []
    for name, cl in proof_clusters(st, pr.proof_ids).items():
        W = boot_weights(pr.P, n_boot, seed + 3, cl)
        rj = wp(pr.switch[m], pr.lag[m] == 1, pr.lag[m] >= 3, cell, pr.proof[m], pr.P, W)
        rc = wp(pc.switch[m], pc.lag[m] == 1, pc.lag[m] >= 3, cell, pc.proof[m], pc.P, W)
        A1, _, F1 = rj["_parts"]
        A2, _, F2 = rc["_parts"]
        b = ((W @ A1) / (W @ F1)) / ((W @ A2) / (W @ F2))
        rows.append({"resample": name, "clusters": int(pr.P if cl is None else cl.max() + 1),
                     "judges": rj["ratio"], "judges_ci": [rj["lo"], rj["hi"]],
                     "classifier": rc["ratio"], "classifier_ci": [rc["lo"], rc["hi"]],
                     "calibrated": float(rj["ratio"] / rc["ratio"]), "calibrated_ci": q(b),
                     "calibrated_share_ge_1": float((b >= 1).mean())})
    return rows


# --------------------------------------------------------------------------- 3. constant-provenance labels


_HYP = re.compile(r"^([^\s:][^:]*?) : ", re.M)


def place(res: Resolver, name: str, thm: str) -> tuple[str | None, str | None]:
    """MSC area of the Mathlib file a goal constant is declared in (or, for a type or definition, where the
    theorems of its namespace live): theorem index first (opened namespaces, exact), then the namespace
    named by the constant itself under the theorem's opened namespaces (majority of its theorems' files),
    then the resolver's own namespace-majority and suffix tiers."""
    f, tier = res.resolve(name, thm)
    if f is not None:
        return res.amap.area(f, False, "msc"), tier
    ns = thm.split(".")[:-1]
    for k in range(len(ns), -1, -1):
        key = ".".join(ns[:k] + [name])
        fs = res.prefix_files.get(key)
        if fs and len(fs) >= 3:
            a = res._common_area(fs, False, "msc", res.majority)
            if a is not None:
                return a, "own_namespace"
            break
    return res.areas(name, thm)[(False, "msc")]


def constant_labels(st, ld, log, *, scope: str = "target") -> tuple[pd.Series, dict]:
    """One MSC code per step: the most common area among the goal's constants (ties: first seen).
    ``scope`` "target" reads the turnstile lines only, "state" every hypothesis type too; names bound in
    the goal's context (hypothesis and variable names) are never constants."""
    index = build_index([ld[["theorem", "file_path"]]])
    res = Resolver(index, AreaMap.load())
    lab, tiers, n_names, n_res = [], Counter(), 0, 0
    cache: dict = {}
    for state, thm in zip(st.state_before.fillna("").astype(str), st.theorem.fillna("").astype(str)):
        bound = {n for m in _HYP.findall(state) for n in m.split()}
        text = goal_targets(state) if scope == "target" else "\n".join(
            ln.split(" : ", 1)[1] if " : " in ln and not ln.startswith("⊢") else ln for ln in state.split("\n"))
        areas = []
        for nm in dict.fromkeys(_NAME.findall(text)):
            if nm in bound or len(nm) < 2 or nm in ("fun", "Type", "Sort", "Prop", "match", "with", "if", "then",
                                                    "else", "let", "have", "show", "from", "by", "case"):
                continue
            n_names += 1
            ns = ".".join(thm.split(".")[:-1])
            key = (nm, ns)
            if key not in cache:
                cache[key] = place(res, nm, thm)
            a, t = cache[key]
            if a is not None:
                areas.append(a)
                tiers[t] += 1
                n_res += 1
        if areas:
            c = Counter(areas)
            top = max(c.values())
            lab.append(next(a for a in areas if c[a] == top))
        else:
            lab.append(None)
    s = pd.Series(lab, dtype=object)
    info = {"scope": scope, "index_names": len(index), "names_seen": n_names, "names_resolved": n_res,
            "tiers": dict(tiers), "steps_labelled": float(s.notna().mean())}
    log(f"  constant labels ({scope}) on {s.notna().mean():.1%} of steps; tiers {dict(tiers)}")
    return s, info


def raw_ratio(codes, pidx, P, W):
    y = np.unique(codes, return_inverse=True)[1]
    K = y.max() + 1
    C = np.bincount(pidx * K + y, minlength=P * K).reshape(P, K).astype(float)
    Lp = C.sum(1)
    e = 1 - (C * (C - 1)).sum(1) / np.maximum(Lp * (Lp - 1), 1)
    same = pidx[1:] == pidx[:-1]
    s = np.bincount(pidx[1:][same], weights=(y[1:] != y[:-1])[same].astype(float), minlength=P)
    r = s / np.maximum(Lp - 1, 1)
    out = {"ratio": float(r.mean() / e.mean())}
    out["ci"] = q((W @ r) / (W @ e))
    return out


def judge_free(st, p, M, ld, *, n_boot, seed, log, scope="state") -> dict:
    const, info = constant_labels(st, ld, log, scope=scope)
    cons = label_column(p, "consensus", None)
    both = cons.notna() & const.notna()
    out = {"coverage": info, "steps_both": int(both.sum())}
    ok = both.to_numpy()
    out["agreement_with_consensus"] = float((cons[ok] == const[ok]).mean())
    from sklearn.metrics import cohen_kappa_score
    out["kappa_with_consensus"] = float(cohen_kappa_score(cons[ok].astype(str), const[ok].astype(str)))
    for name, h in (("haiku", p.msc_h), ("sonnet", p.msc_s)):
        k = (h.notna() & const.notna()).to_numpy()
        out[f"agreement_with_{name}"] = float((h[k] == const[k]).mean())
    # same steps for both labellers: those labelled by both
    pj = PairSet(st, cons.where(both), M, 10)
    pk = PairSet(st, const.where(both), M, 10)
    assert pj.P == pk.P and len(pj.pr.lag) == len(pk.pr.lag)
    W = boot_weights(pj.P, n_boot, seed)
    m = pj.pr.lag <= 10
    cell = pj.cells("all3", m)
    rows = {}
    for name, ps in (("judges (consensus)", pj), ("constant provenance", pk)):
        pr = ps.pr
        r = wp(pr.switch[m], pr.lag[m] == 1, pr.lag[m] >= 3, cell, pr.proof[m], pr.P, W)
        rows[name] = {"matched": clean(r), "raw": raw_ratio(ps.codes, pr.pidx, pr.P, W), "_r": r}
    A1, _, F1 = rows["judges (consensus)"]["_r"]["_parts"]
    A2, _, F2 = rows["constant provenance"]["_r"]["_parts"]
    b = ((W @ A1) / (W @ F1)) / ((W @ A2) / (W @ F2))
    out["calibrated_judges_over_constant"] = {"ratio": float((A1.sum() / F1.sum()) / (A2.sum() / F2.sum())),
                                              "ci": q(b), "share_ge_1": float((b >= 1).mean())}
    # the constant label alone on every step it covers
    pa = PairSet(st, const, M, 10)
    Wa = boot_weights(pa.P, n_boot, seed)
    ma = pa.pr.lag <= 10
    ra = wp(pa.pr.switch[ma], pa.pr.lag[ma] == 1, pa.pr.lag[ma] >= 3, pa.cells("all3", ma), pa.pr.proof[ma], pa.P, Wa)
    out["constant_all_steps"] = {"proofs": pa.P, "matched": clean(ra), "raw": raw_ratio(pa.codes, pa.pr.pidx, pa.P, Wa)}
    out["same_steps"] = {k: {kk: vv for kk, vv in v.items() if kk != "_r"} for k, v in rows.items()}
    return out


# --------------------------------------------------------------------------- 4. disagreement steps


def disagreement(st, p, M, *, n_boot, seed) -> dict:
    both = p.msc_h.notna() & p.msc_s.notna()
    agree = both & (p.msc_h == p.msc_s)
    dis = (both & ~agree).to_numpy()
    cons = label_column(p, "consensus", None)
    pid = st.proof_id.to_numpy()
    # consensus gaps: consecutive agreed steps (in step order); does the gap hold a disagreement step?
    idx = np.flatnonzero(agree.to_numpy())
    c = np.cumsum(dis)
    nxt = idx[1:]
    cur = idx[:-1]
    same = pid[cur] == pid[nxt]
    cur, nxt = cur[same], nxt[same]
    gap_dis = (c[nxt - 1] - c[cur]) > 0
    sw = (cons.to_numpy()[cur] != cons.to_numpy()[nxt])
    proofs, pidx = np.unique(pid[cur], return_inverse=True)
    P = len(proofs)
    W = boot_weights(P, n_boot, seed)
    def share(mask):
        n = np.bincount(pidx[mask], minlength=P).astype(float)
        k = np.bincount(pidx[mask], weights=gap_dis[mask].astype(float), minlength=P)
        return float(k.sum() / n.sum()), q((W @ k) / (W @ n))
    s1, c1 = share(sw)
    s0, c0 = share(~sw)
    out = {"disagreement_step_share": float(dis[both.to_numpy()].mean()),
           "gaps_with_disagreement_given_switch": s1, "ci_switch": c1,
           "gaps_with_disagreement_given_stay": s0, "ci_stay": c0}
    # each judge alone: switch rate of its own consecutive pairs touching a disagreement step vs not
    for name, col in (("haiku", p.msc_h), ("sonnet", p.msc_s)):
        lab = col.to_numpy(object)
        okj = col.notna().to_numpy()
        ii = np.flatnonzero(okj)
        a, b2 = ii[:-1], ii[1:]
        sm = pid[a] == pid[b2]
        a, b2 = a[sm], b2[sm]
        touch = dis[a] | dis[b2]
        swj = lab[a] != lab[b2]
        out[f"{name}_switch_rate_touching_disagreement"] = float(swj[touch].mean())
        out[f"{name}_switch_rate_agreed_pairs"] = float(swj[~touch].mean())
        out[f"{name}_share_pairs_touching_disagreement"] = float(touch.mean())
        out[f"{name}_share_of_switches_touching_disagreement"] = float(touch[swj].mean())
        # decomposition of the judge's matched ratio: pairs among agreed steps vs pairs touching a disagreement
        ps = PairSet(st, col, M, 10)
        pr = ps.pr
        m = pr.lag <= 10
        cell = ps.cells("all3", m)
        rows = pr.rows
        t = dis[rows[pr.I[m]]] | dis[rows[pr.J[m]]]
        Wj = boot_weights(pr.P, n_boot, seed)
        for tag, keep in (("all pairs", np.ones(len(t), bool)), ("both steps agreed", ~t), ("touching a disagreement", t)):
            r = wp(pr.switch[m], (pr.lag[m] == 1) & keep, (pr.lag[m] >= 3) & keep, cell, pr.proof[m], pr.P, Wj)
            out[f"{name}_rho_wp_{tag.replace(' ', '_')}"] = clean(r)
    return out


# --------------------------------------------------------------------------- 5. matched vs dropped pairs


def matched_vs_dropped(st, ps: PairSet, M) -> pd.DataFrame:
    pr = ps.pr
    m = pr.lag <= 10
    cell = ps.cells("all3", m)
    sw, lag, proof = pr.switch[m], pr.lag[m], pr.proof[m]
    C = int(cell.max()) + 1
    s = np.unique(proof.astype(np.int64) * C + cell, return_inverse=True)[1]
    has_far = np.bincount(s, weights=(lag >= 3).astype(float)) > 0
    adj = lag == 1
    kept = has_far[s] & adj
    drop = (~has_far[s]) & adj
    I = pr.I[m]
    rows = pr.rows
    Lp = pr.length[proof]
    tn = M["tactic"][rows[I]]
    feats = {"switch (raw)": sw.astype(float), "labelled length": Lp.astype(float),
             "log labelled length": np.log(Lp), "relative position": ps.relpos[m],
             "goal-target Jaccard": pr.jac[m], "identical target": pr.identical[m].astype(float),
             "full-state cosine distance": pr.dfull[m], "target cosine distance": pr.dtarg[m],
             "structural tactic between": pr.structural[m].astype(float),
             "goal count changes": pr.goals_change[m].astype(float),
             "state over 1,500 chars": (st.state_before.fillna("").str.len().to_numpy()[rows[I]] > MAX_STATE_CHARS).astype(float)}
    for t in pd.Series(tn[adj]).value_counts().index[:8]:
        feats[f"tactic {t}"] = (tn == t).astype(float)
    codes = ps.codes[I]
    for a in pd.Series(codes[adj]).value_counts().index[:6]:
        feats[f"area {a}"] = (codes == a).astype(float)
    fold = pr.folder[m]
    for f in pd.Series(fold[adj]).value_counts().index[:5]:
        feats[f"folder {f}"] = (fold == f).astype(float)
    out = []
    for k, v in feats.items():
        a, b = v[kept], v[drop]
        sd = np.sqrt((a.var() + b.var()) / 2)
        out.append({"feature": k, "matched": float(a.mean()), "dropped": float(b.mean()),
                    "standardised_difference": float((a.mean() - b.mean()) / sd) if sd > 0 else 0.0})
    df = pd.DataFrame(out)
    # raw coherence in each group: switch share over the proof's shuffle expectation
    y = np.unique(ps.codes, return_inverse=True)[1]
    K = y.max() + 1
    Cn = np.bincount(pr.pidx * K + y, minlength=pr.P * K).reshape(pr.P, K).astype(float)
    Lq = Cn.sum(1)
    e = 1 - (Cn * (Cn - 1)).sum(1) / np.maximum(Lq * (Lq - 1), 1)
    extra = pd.DataFrame([{"feature": "raw ratio (switch share / shuffle expectation)",
                           "matched": float(sw[kept].sum() / e[proof[kept]].sum()),
                           "dropped": float(sw[drop].sum() / e[proof[drop]].sum()), "standardised_difference": np.nan},
                          {"feature": "pairs", "matched": int(kept.sum()), "dropped": int(drop.sum()),
                           "standardised_difference": np.nan}])
    return pd.concat([extra, df], ignore_index=True)


# --------------------------------------------------------------------------- 6. cut and sampled steps


def cut_and_sampled(st, p, M, *, n_boot, seed) -> dict:
    cons = label_column(p, "consensus", None)
    long_state = (st.state_before.fillna("").str.len() > MAX_STATE_CHARS).to_numpy()
    n_tac = st.groupby("proof_id").step.transform("size").to_numpy()
    sampled = n_tac > MAX_STEPS
    lab = cons.notna().to_numpy()
    out = {"share_steps_over_1500_chars": float(long_state.mean()),
           "share_labelled_steps_over_1500_chars": float(long_state[lab].mean()),
           "share_proofs_sampled": float(st.groupby("proof_id").size().gt(MAX_STEPS).mean()),
           "share_labelled_steps_in_sampled_proofs": float(sampled[lab].mean())}
    rows = []
    step = st.step.to_numpy()
    for name, drop, consecutive in (("all (headline)", np.zeros(len(st), bool), False),
                                    ("without states over 1,500 chars", long_state, False),
                                    ("without sampled (49+ step) proofs", sampled, False),
                                    ("adjacent = consecutive tactics", np.zeros(len(st), bool), True),
                                    ("all three", long_state | sampled, True)):
        ps = PairSet(st, cons.where(~pd.Series(drop)), M, 10)
        pr = ps.pr
        m = pr.lag <= 10
        cell = ps.cells("all3", m)
        adj = pr.lag[m] == 1
        if consecutive:
            adj = adj & ((step[pr.rows[pr.J[m]]] - step[pr.rows[pr.I[m]]]) == 1)
        W = boot_weights(pr.P, n_boot, seed)
        r = wp(pr.switch[m], adj, pr.lag[m] >= 3, cell, pr.proof[m], pr.P, W)
        rows.append({"variant": name, **clean(r)})
    out["ratios"] = rows
    return out


# --------------------------------------------------------------------------- report


def f3(x):
    return "nan" if x is None or not np.isfinite(x) else f"{x:.3f}"


def iv(c):
    return f"[{f3(c[0])}, {f3(c[1])}]"


def markdown(S: dict) -> str:
    L = ["# Reviewer-bank checks on the existing labels", "", S["inputs"], ""]
    P = S["prevalence"]
    L += ["## 1. Prevalence: share of proofs that change area at least once (A1, A2, B1, D9)", "",
          "| variant | proofs | prevalence | 95% CI, proofs resampled | 95% CI, files resampled |", "|---|---|---|---|---|"]
    for r in P["variants"]:
        L.append(f"| {r['variant']} | {r['proofs']} | {f3(r['prevalence'])} | {iv(r['ci_proofs'])} | {iv(r['ci_files'])} |")
    rw = P["reweighted_8plus"]
    L += ["", f"Reweighted to the tactic-length mix of all 8,423 proofs with 8+ tactics: {f3(rw['prevalence'])} "
              f"{iv(rw['ci_proofs'])} (files resampled {iv(rw['ci_files'])}).", "",
          "| tactic length | proofs | prevalence | share of labelled proofs | share of all 8+ proofs |", "|---|---|---|---|---|"]
    for r in P["by_length"]:
        L.append(f"| {r['tactic_length']} | {r['proofs']} | {f3(r['prevalence'])} | {r['share_of_labelled_proofs']:.1%} "
                 f"| {r['share_of_all_8plus_proofs']:.1%} |")
    if "all_training_proofs" in P:
        a = P["all_training_proofs"]
        L += ["", f"All {a['multi_step_proofs']:,} multi-step LeanDojo training proofs ({a['proofs_2_to_7_steps']:,} of "
                  f"them have 2-7 tactics and no labels): lower bound {f3(a['lower_bound_short_never_switch'])} "
                  f"(short proofs counted as never switching); logistic extrapolation in log length "
                  f"{f3(a['extrapolated'])} {iv(a['extrapolated_ci_proofs'])}. The fit predicts "
                  + ", ".join(f"{x:.2f}" for x in a["predicted_by_length_2_to_7"])
                  + " for 2-7 tactics. This is an extrapolation below the labelled range."]
    L += ["", "## 2. Clustered intervals (D9): headline matched ratio and the calibrated ratio", "",
          "| resampled unit | clusters | judges rho_wp [95% CI] | classifier rho_wp [95% CI] | calibrated [95% CI] | share of resamples >= 1 |",
          "|---|---|---|---|---|---|"]
    for r in S["clustered"]:
        L.append(f"| {r['resample']} | {r['clusters']} | {f3(r['judges'])} {iv(r['judges_ci'])} | {f3(r['classifier'])} "
                 f"{iv(r['classifier_ci'])} | {f3(r['calibrated'])} {iv(r['calibrated_ci'])} | {r['calibrated_share_ge_1']:.4f} |")
    L += ["", "## 3. Judge-free goal label from where the goal's constants are declared (twelve-question #5)", "",
          "Each identifier in the goal (scope `state`: every hypothesis type and the target; scope `target`: the "
          "turnstile lines only), other than names bound in the goal's context, is placed in a Mathlib file through the "
          "LeanDojo theorem index (opened namespaces, exact name, the namespace the constant names, namespace majority, "
          "unique suffix), and the step takes the most common MSC code. A deterministic, content-only labeller."]
    for sc, J in S["judge_free"].items():
        cv = J["coverage"]
        L += ["", f"**Scope `{sc}`.** Labels {cv['steps_labelled']:.1%} of steps ({cv['names_resolved']:,} of "
                  f"{cv['names_seen']:,} identifiers placed). On the {J['steps_both']:,} steps both label, agreement with "
                  f"the consensus {J['agreement_with_consensus']:.1%} (kappa {J['kappa_with_consensus']:.2f}); Haiku "
                  f"{J['agreement_with_haiku']:.1%}, Sonnet {J['agreement_with_sonnet']:.1%}.", "",
              "| labeller (same steps) | raw ratio [95% CI] | matched rho_wp [95% CI] | coverage of adjacent pairs |",
              "|---|---|---|---|"]
        for k, v in J["same_steps"].items():
            L.append(f"| {k} | {f3(v['raw']['ratio'])} {iv(v['raw']['ci'])} | {f3(v['matched']['ratio'])} "
                     f"[{f3(v['matched']['lo'])}, {f3(v['matched']['hi'])}] | {v['matched']['coverage']:.0%} |")
        ca = J["constant_all_steps"]
        c = J["calibrated_judges_over_constant"]
        L += ["", f"Judges over constant provenance on the same pairs: **{f3(c['ratio'])}** {iv(c['ci'])} (share of "
                  f"resamples >= 1: {c['share_ge_1']:.4f}). Constant provenance alone on all {ca['proofs']:,} proofs it "
                  f"covers: raw {f3(ca['raw']['ratio'])} {iv(ca['raw']['ci'])}, matched {f3(ca['matched']['ratio'])} "
                  f"[{f3(ca['matched']['lo'])}, {f3(ca['matched']['hi'])}]."]
    D = S["disagreement"]
    L += ["", "## 4. Do dropped disagreement steps sit at switches? (C7)", "",
          f"{D['disagreement_step_share']:.1%} of doubly-labelled steps are disagreements. A gap between consecutive agreed "
          f"steps holds a disagreement step in {D['gaps_with_disagreement_given_switch']:.1%} {iv(D['ci_switch'])} of "
          f"consensus switches and {D['gaps_with_disagreement_given_stay']:.1%} {iv(D['ci_stay'])} of stays.", "",
          "| judge | pairs touching a disagreement step | their switch rate | switch rate of agreed pairs | share of the judge's switches touching one |",
          "|---|---|---|---|---|"]
    for j in ("haiku", "sonnet"):
        L.append(f"| {j} | {D[f'{j}_share_pairs_touching_disagreement']:.1%} | {f3(D[f'{j}_switch_rate_touching_disagreement'])} "
                 f"| {f3(D[f'{j}_switch_rate_agreed_pairs'])} | {D[f'{j}_share_of_switches_touching_disagreement']:.1%} |")
    L += ["", "| judge | pairs used | rho_wp [95% CI] | coverage |", "|---|---|---|---|"]
    for j in ("haiku", "sonnet"):
        for tag in ("all pairs", "both steps agreed", "touching a disagreement"):
            r = D[f"{j}_rho_wp_{tag.replace(' ', '_')}"]
            L.append(f"| {j} | {tag} | {f3(r['ratio'])} [{f3(r['lo'])}, {f3(r['hi'])}] | {r['coverage']:.0%} |")
    L += ["", "## 5. Adjacent pairs the all3 matching keeps against those it drops (D5)", "",
          "| feature | matched | dropped | standardised difference |", "|---|---|---|---|"]
    for r in S["matched_vs_dropped"]:
        sd = r["standardised_difference"]
        L.append(f"| {r['feature']} | {r['matched']:.3f} | {r['dropped']:.3f} | {'' if sd is None or not np.isfinite(sd) else f'{sd:+.2f}'} |"
                 if r["feature"] != "pairs" else f"| pairs | {int(r['matched']):,} | {int(r['dropped']):,} | |")
    C = S["cut_sampled"]
    L += ["", "## 6. Cut and sampled steps (B2, B4)", "",
          f"Goal states over 1,500 characters (cut in the middle for the judges): {C['share_steps_over_1500_chars']:.1%} of "
          f"steps, {C['share_labelled_steps_over_1500_chars']:.1%} of agreed steps. Proofs shown as an even sample of 48: "
          f"{C['share_proofs_sampled']:.1%} of proofs, holding {C['share_labelled_steps_in_sampled_proofs']:.1%} of agreed steps.", "",
          "| variant | proofs | adjacent pairs matched | rho_wp [95% CI] |", "|---|---|---|---|"]
    for r in C["ratios"]:
        L.append(f"| {r['variant']} | {r['n_proofs']} | {r['n_adjacent_matched']} | {f3(r['ratio'])} [{f3(r['lo'])}, {f3(r['hi'])}] |")
    L += ["", "## Elsewhere", ""] + [f"- {x}" for x in S["missing"]] + ["", f"Total time {S['seconds']:.0f} s."]
    return "\n".join(L) + "\n"


MISSING = [
    "The shuffled-order control (D3) and every judge on the gold set (C3-C5) need the Mac's `results/context_control/` "
    "and `results/gold/`: see `markov_lean.judge_checks` (`results/judge_checks/`). The RH analysed-vs-missing "
    "comparison (F7) and the AI vs human leave-one-project-out need the case labels: see `markov_lean.case_checks` "
    "(`results/case_checks/`).",
]


def run(labels, steps, leandojo, out, *, n_boot=2000, seed=0, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st, p, M, ld = setup(labels, steps, leandojo, log)
    S = {"seed": seed, "n_boot": n_boot, "missing": MISSING,
         "inputs": f"Inputs: `{labels}`, `{steps}`, `{leandojo}`. {len(st)} steps of {st.proof_id.nunique()} pilot proofs. "
                   f"{n_boot} bootstrap resamples, seed {seed}. Matched ratios use the headline spec (consensus, all3 "
                   f"cells, adjacent = lag 1, far = lags 3-10). No API call."}
    def save():
        S["seconds"] = time.time() - t0
        (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    cons = label_column(p, "consensus", None)
    ps = PairSet(st, cons, M, 10)
    confusions = top_confusions(p, 10)
    log("prevalence")
    S["prevalence"] = prevalence(st, ps, confusions, ld, n_boot=n_boot, seed=seed, log=log)
    pd.DataFrame(S["prevalence"]["variants"]).to_csv(out / "prevalence.csv", index=False)
    pd.DataFrame(S["prevalence"]["by_length"]).to_csv(out / "prevalence_by_length.csv", index=False)
    save()
    log("cut and sampled")
    S["cut_sampled"] = cut_and_sampled(st, p, M, n_boot=n_boot, seed=seed)
    pd.DataFrame(S["cut_sampled"]["ratios"]).to_csv(out / "cut_sampled.csv", index=False)
    log("matched vs dropped")
    mv = matched_vs_dropped(st, ps, M)
    mv.to_csv(out / "matched_vs_dropped.csv", index=False)
    S["matched_vs_dropped"] = mv.to_dict("records")
    log("disagreement")
    S["disagreement"] = disagreement(st, p, M, n_boot=n_boot, seed=seed)
    save()
    log("clustered calibration")
    ps_c = PairSet(st, classifier_labels(st, p, seed, log), M, 10)
    S["clustered"] = clustered(st, ps, ps_c, n_boot=n_boot, seed=seed)
    pd.DataFrame(S["clustered"]).to_csv(out / "clustered.csv", index=False)
    save()
    log("judge-free constant labels")
    S["judge_free"] = {sc: judge_free(st, p, M, ld, n_boot=n_boot, seed=seed, log=log, scope=sc)
                       for sc in ("state", "target")}
    save()
    (out / "REPORT.md").write_text(markdown(S))
    log(f"done in {S['seconds']:.0f}s")
    return S


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--leandojo", default="data/leandojo")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.leandojo, a.out, n_boot=a.n_boot, seed=a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

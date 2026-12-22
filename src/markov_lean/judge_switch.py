"""Could area switches be judge confusion? Confusion structure, cross-family replication and hard areas.

    python -m markov_lean.judge_switch --labels data/pilot3/judge_labels.parquet \\
        --third results/pilot3/judge/nim --gold data/gold/msc_gold.csv --gold-labels results/gold \\
        --out results/robustness/judge_switch

No API call; under two minutes. A step's consensus area is kept where Claude Haiku 5.5 and Claude Sonnet 5.5
give the same two-digit code of the Mathematics Subject Classification (MSC 2020). A *move* joins two
consecutive consensus steps of a proof; it is a *switch* when their areas differ, a *detour* when the proof
comes back to the source area later, and a *lasting move* when it never does (as in ``area_dynamics``).
A skeptical reader asks whether switches between neighbouring codes, such as real functions (26) and measure
and integration (28), are only two codes the judges cannot tell apart. Five analyses:

1. **Confusion structure.** The Haiku-by-Sonnet table of steps where they disagree, and the gold-set
   confusion table of every judge (problem statements of known area). The *confusability* of an area pair
   {A, B} is the number of steps one judge labels A and the other B (either way round), divided by the
   number of steps that either judge labels A or B: 0 means the judges never mix the two codes, 1 means
   they never agree on either.
2. **Switch pairs against confusable pairs.** For each pair of common areas, consensus switches (both
   directions), detours and lasting moves; Spearman correlation of the switch rate (switches over consensus
   steps in A or B) with confusability, and the share of switches and of lasting moves on the ten most
   confusable pairs, against the share expected if switch endpoints were drawn independently from the areas'
   frequencies.
3. **Cross-family replication.** Three judges from other model families (Nemotron 3.5 Super, Step 5
   preview, GLM 5.3 Flash) labelled the steps of 96 to 128 of the same proofs. At each consensus move both
   of whose steps a third judge labelled: does it also switch, and does it give both areas? A third-judge
   switch at a Claude stay is its false-switch rate. Under the assumption that a switch the Claude judges
   invented never gets both of its areas from an unrelated judge, the full-replication rate at switches
   divided by the rate at which the third judge keeps both areas of a stay is a lower bound on the share of
   switches that are not Claude confusion.
4. **Where disagreement sits.** In each proof's sequence of steps both Claude judges labelled, the
   disagreement rate k = 1..5 labelled steps before a move's source step and after its destination step,
   and inside the gap between them, for stays, switches, detours and lasting moves; and the judges'
   confidence at the two ends of switches and stays.
5. **Hard areas.** Per area, the specific agreement of the two judges (2 n_AA / (n_A by Haiku + n_A by
   Sonnet)), their mean confidence on steps they label A, and how often A is a switch destination per
   consensus step in A; Spearman correlation across areas.

All intervals are 95% percentile bootstraps over proofs (1000 resamples) unless marked Wilson.
Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``pairs.csv``, ``disagreement_matrix.csv``,
``gold_confusions.csv``, ``third_judge.csv``, ``positions.csv``, ``areas.csv``, and optionally a figure.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd

KEY = ["proof_id", "step"]
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
THIRD_NAMES = {"nemotron": "Nemotron 3.5 Super", "step-5": "Step 5 (preview)", "glm": "GLM 5.3 Flash",
               "minimax": "MiniMax M3.1 Flash", "mistral": "Mistral Large 4"}
KINDS = ("stay", "switch", "detour", "lasting", "immediate_return")


def _short(judge: str) -> str:
    j = judge.lower()
    if "haiku" in j:
        return "Claude Haiku 5.5"
    if "sonnet" in j:
        return "Claude Sonnet 5.5"
    for k, v in THIRD_NAMES.items():
        if k in j:
            return v
    return judge


def _code(x) -> str | None:
    from .msc import normalize

    return normalize(x)


def _title(a: str) -> str:
    from .msc import short_title

    return short_title(a)


# ----------------------------------------------------------------------------- data

def wide_labels(labels: pd.DataFrame, judge_a: str = HAIKU, judge_b: str = SONNET) -> pd.DataFrame:
    """One row per step both judges labelled (step >= 0): h, s (codes), ch, cs (confidence), pos (rank in proof)."""
    lab = labels[labels["step"] >= 0].copy()
    lab["msc"] = lab["msc"].astype(str).str.zfill(2)
    if "confidence" not in lab:
        lab["confidence"] = np.nan
    a = lab[lab["judge"] == judge_a].drop_duplicates(KEY)[KEY + ["msc", "confidence"]]
    b = lab[lab["judge"] == judge_b].drop_duplicates(KEY)[KEY + ["msc", "confidence"]]
    w = a.merge(b, on=KEY, suffixes=("_a", "_b"))
    w = w.rename(columns={"msc_a": "h", "msc_b": "s", "confidence_a": "ch", "confidence_b": "cs"})
    w = w.sort_values(KEY).reset_index(drop=True)
    w["pos"] = w.groupby("proof_id").cumcount()
    w["agree"] = w["h"] == w["s"]
    return w


def moves(w: pd.DataFrame) -> pd.DataFrame:
    """Consecutive consensus steps of each proof: a, b, kind, pos_i, pos_j, step_i, step_j, gap (positions between)."""
    rows = []
    c = w[w["agree"]]
    for pid, g in c.groupby("proof_id", sort=True):
        ar, pos, st = g["h"].tolist(), g["pos"].tolist(), g["step"].tolist()
        for i in range(len(ar) - 1):
            a, b = ar[i], ar[i + 1]
            if a == b:
                kind, imm = "stay", False
            else:
                rest = ar[i + 1:]
                kind = "detour" if a in rest else "lasting"
                imm = len(rest) > 1 and rest[1] == a
            rows.append((pid, a, b, kind, imm, pos[i], pos[i + 1], st[i], st[i + 1]))
    m = pd.DataFrame(rows, columns=["proof_id", "a", "b", "kind", "immediate_return", "pos_i", "pos_j",
                                    "step_i", "step_j"])
    m["switch"] = m["kind"] != "stay"
    m["gap"] = m["pos_j"] - m["pos_i"] - 1
    return m


def _pair(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a < b else (b, a)


# ----------------------------------------------------------------------------- bootstrap helpers

class Boot:
    """Resample proofs: per-proof count vectors summed under bootstrap weights."""

    def __init__(self, proofs: Sequence[str], n_boot: int = 1000, seed: int = 0):
        self.proofs = list(proofs)
        self.ix = {p: i for i, p in enumerate(self.proofs)}
        n = len(self.proofs)
        rng = np.random.default_rng(seed)
        self.W = np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(n_boot)]).astype(np.float32)

    def totals(self, per_proof: np.ndarray) -> np.ndarray:
        """per_proof: n_proofs x F -> n_boot x F."""
        out = np.empty((self.W.shape[0], per_proof.shape[1]), dtype=np.float64)
        for s in range(0, per_proof.shape[1], 512):
            out[:, s:s + 512] = self.W @ per_proof[:, s:s + 512].astype(np.float32)
        return out

    def vec(self, df: pd.DataFrame, mask=None, weight=None) -> np.ndarray:
        """Per-proof count (or sum of ``weight``) of rows of df (with proof_id) under ``mask``: n_proofs x 1."""
        d = df if mask is None else df[mask]
        v = np.zeros(len(self.proofs))
        idx = d["proof_id"].map(self.ix).to_numpy(dtype=np.int64)
        if len(idx) == 0:
            return v
        np.add.at(v, idx, 1.0 if weight is None else np.asarray(weight if mask is None else weight[mask], float))
        return v

    def ratio(self, num: np.ndarray, den: np.ndarray) -> list[float]:
        t = self.totals(np.column_stack([num, den]))
        r = t[:, 0] / np.maximum(t[:, 1], 1e-12)
        return [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))]


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [float("nan"), float("nan")]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [float(c - h), float(c + h)]


def _spearman(x: np.ndarray, y: np.ndarray) -> float:
    from scipy.stats import spearmanr

    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3 or np.ptp(x[ok]) == 0 or np.ptp(y[ok]) == 0:
        return float("nan")
    return float(spearmanr(x[ok], y[ok]).statistic)


# ----------------------------------------------------------------------------- 1. confusion

def disagreement_matrix(w: pd.DataFrame) -> pd.DataFrame:
    d = w[~w["agree"]].groupby(["h", "s"]).size().rename("steps").reset_index()
    return d.sort_values("steps", ascending=False).reset_index(drop=True)


def gold_confusions(gold: pd.DataFrame, gold_labels: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per judge on strict gold problems: accuracy (Wilson) and the off-diagonal cells (gold, predicted, count)."""
    from . import judge_accuracy as JA

    g = gold[gold["status"] == "strict"].copy()
    g["msc"] = g["msc"].map(_code)
    pl = JA.problem_labels(JA.clean_labels(gold_labels))
    acc, cells = [], []
    for judge, p in pl.groupby("judge"):
        m = g.merge(p, left_on="id", right_on="proof_id")
        if m.empty:
            continue
        right = (m["msc"] == m["pred"]).to_numpy()
        acc.append(dict(judge=_short(judge), problems=len(m), accuracy=float(right.mean()),
                        ci=wilson(int(right.sum()), len(m))))
        bad = m[~right]
        for (y, p_), n in bad.groupby(["msc", "pred"], dropna=False).size().items():
            cells.append(dict(judge=_short(judge), gold=y, predicted=p_ if isinstance(p_, str) else "invalid",
                              problems=int(n), gold_class_size=int((m["msc"] == y).sum())))
    return pd.DataFrame(acc), pd.DataFrame(cells)


# ----------------------------------------------------------------------------- 2. pairs

def pair_table(w: pd.DataFrame, mv: pd.DataFrame, areas: Sequence[str]) -> pd.DataFrame:
    """Unordered pairs among ``areas``: disagreements, union of steps, consensus switches by kind, rates."""
    aset = set(areas)
    dis = w[~w["agree"] & w["h"].isin(aset) & w["s"].isin(aset)]
    dc = dis.apply(lambda r: _pair(r["h"], r["s"]), axis=1).value_counts() if len(dis) else pd.Series(dtype=int)
    anyA = {a: int(((w["h"] == a) | (w["s"] == a)).sum()) for a in areas}
    cons = w[w["agree"]]["h"].value_counts()
    sw = mv[mv["switch"] & mv["a"].isin(aset) & mv["b"].isin(aset)].copy()
    sw["pair"] = [_pair(a, b) for a, b in zip(sw["a"], sw["b"])]
    g = sw.groupby("pair")
    rows = []
    for i, a in enumerate(areas):
        for b in areas[i + 1:]:
            p = (a, b)
            d = int(dc.get(p, 0))
            union = anyA[a] + anyA[b] - d
            s = g.get_group(p) if p in g.groups else sw.iloc[:0]
            rows.append(dict(a=a, b=b, disagreements=d, union_steps=union,
                             confusability=d / union if union else np.nan,
                             consensus_steps=int(cons.get(a, 0) + cons.get(b, 0)),
                             switches=len(s), detours=int((s["kind"] == "detour").sum()),
                             lasting=int((s["kind"] == "lasting").sum()),
                             immediate_returns=int(s["immediate_return"].sum())))
    t = pd.DataFrame(rows)
    t["switch_rate"] = t["switches"] / t["consensus_steps"].clip(lower=1)
    t["detour_share"] = t["detours"] / t["switches"].where(t["switches"] > 0)
    t["pair_name"] = [f"{_title(a)} / {_title(b)}" for a, b in zip(t["a"], t["b"])]
    return t.sort_values("confusability", ascending=False).reset_index(drop=True)


def independence_share(w: pd.DataFrame, pairs: Sequence[tuple[str, str]]) -> float:
    """Share of switches expected on ``pairs`` if switch endpoints were independent draws from consensus area
    frequencies (conditioned on the two areas differing)."""
    f = w[w["agree"]]["h"].value_counts(normalize=True)
    off = 1 - float((f ** 2).sum())
    return float(sum(2 * f.get(a, 0) * f.get(b, 0) for a, b in pairs) / off)


def pair_analysis(w: pd.DataFrame, mv: pd.DataFrame, boot: Boot, min_steps: int = 300, top: int = 10,
                  min_disagreements: int = 20) -> tuple[dict, pd.DataFrame]:
    cons = w[w["agree"]]["h"].value_counts()
    areas = sorted(cons[cons >= min_steps].index)
    t = pair_table(w, mv, areas)
    sup = t[t["disagreements"] >= min_disagreements]
    top_pairs = [(a, b) for a, b in sup.head(top)[["a", "b"]].itertuples(index=False)]
    t["top_confusable"] = [(a, b) in set(top_pairs) for a, b in zip(t["a"], t["b"])]

    # bootstrap: per-proof feature matrices for every pair
    pidx = {(a, b): k for k, (a, b) in enumerate(zip(t["a"], t["b"]))}
    P, n = len(pidx), len(boot.proofs)
    aix = {a: k for k, a in enumerate(areas)}
    D = np.zeros((n, P), np.float32)
    S = np.zeros((n, P), np.float32)
    L = np.zeros((n, P), np.float32)
    anyA = np.zeros((n, len(areas)), np.float32)
    consA = np.zeros((n, len(areas)), np.float32)
    aset = set(areas)
    wi = w["proof_id"].map(boot.ix).to_numpy()
    for k, (h, s, ag) in enumerate(zip(w["h"], w["s"], w["agree"])):
        r = wi[k]
        if h in aset:
            anyA[r, aix[h]] += 1
        if s in aset and s != h:
            anyA[r, aix[s]] += 1
        if ag and h in aset:
            consA[r, aix[h]] += 1
        if not ag and h in aset and s in aset:
            D[r, pidx[_pair(h, s)]] += 1
    mi = mv["proof_id"].map(boot.ix).to_numpy()
    for k, (a, b, kind) in enumerate(zip(mv["a"], mv["b"], mv["kind"])):
        if kind == "stay" or a not in aset or b not in aset:
            continue
        S[mi[k], pidx[_pair(a, b)]] += 1
        if kind == "lasting":
            L[mi[k], pidx[_pair(a, b)]] += 1
    tD, tS, tL = boot.totals(D), boot.totals(S), boot.totals(L)
    tAny, tCons = boot.totals(anyA), boot.totals(consA)
    ia = np.array([aix[a] for a in t["a"]])
    ib = np.array([aix[b] for b in t["b"]])
    top_mask = t["top_confusable"].to_numpy()
    sup_mask = (t["disagreements"] >= min_disagreements).to_numpy()
    rho_all, rho_sup, rho_cnt, sh_sw, sh_l, sh_d = [], [], [], [], [], []
    for r in range(tD.shape[0]):
        union = tAny[r, ia] + tAny[r, ib] - tD[r]
        conf = tD[r] / np.maximum(union, 1)
        rate = tS[r] / np.maximum(tCons[r, ia] + tCons[r, ib], 1)
        rho_all.append(_spearman(conf, rate))
        rho_sup.append(_spearman(conf[sup_mask], rate[sup_mask]))
        rho_cnt.append(_spearman(tD[r], tS[r]))
        sh_sw.append(tS[r, top_mask].sum() / max(tS[r].sum(), 1))
        sh_l.append(tL[r, top_mask].sum() / max(tL[r].sum(), 1))
        dd = tS[r] - tL[r]
        sh_d.append(dd[top_mask].sum() / max(dd.sum(), 1))

    def ci(x):
        x = np.asarray(x, float)
        x = x[np.isfinite(x)]
        if not len(x):
            return [float("nan"), float("nan")]
        return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]

    # mixture bound: if confusion-made switches spread over pairs like disagreements do, and real switches are
    # at least as concentrated on the top-k pairs as independent draws, the confusion share is at most
    # (switch share - independent share) / (disagreement share - independent share).
    f = cons[areas] / cons[areas].sum()
    off = 1 - float((f ** 2).sum())
    order = sup.index.to_numpy()
    mixture = []
    for kk in (5, 10, 20):
        km = np.zeros(len(t), bool)
        km[order[:kk]] = True
        e = float(sum(2 * f[a] * f[b] for a, b in zip(t.loc[km, "a"], t.loc[km, "b"])) / off)
        vals = {"switch": [], "lasting": [], "detour": []}
        for r in range(tD.shape[0]):
            dsh = tD[r, km].sum() / max(tD[r].sum(), 1)
            for nm, arr in (("switch", tS[r]), ("lasting", tL[r]), ("detour", tS[r] - tL[r])):
                vals[nm].append((arr[km].sum() / max(arr.sum(), 1) - e) / max(dsh - e, 1e-9))
        dsh0 = t.loc[km, "disagreements"].sum() / max(t["disagreements"].sum(), 1)
        row = {"k": kk, "expected_independent": e, "disagreement_share": float(dsh0)}
        for nm, col in (("switch", "switches"), ("lasting", "lasting"), ("detour", "detours")):
            sh = t.loc[km, col].sum() / max(t[col].sum(), 1)
            row[f"{nm}_share"] = float(sh)
            row[f"{nm}_confusion_bound"] = float((sh - e) / (dsh0 - e)) if dsh0 != e else float("nan")
            row[f"{nm}_confusion_bound_ci"] = ci(vals[nm])
        mixture.append(row)

    sw_all = int(t["switches"].sum())
    lt_all = int(t["lasting"].sum())
    dt_all = int(t["detours"].sum())
    top_t = t[top_mask]
    expected = independence_share(w, top_pairs)
    # within the common areas, the frequency baseline over the switches among them
    f = cons[areas] / cons[areas].sum()
    off = 1 - float((f ** 2).sum())
    expected_common = float(sum(2 * f[a] * f[b] for a, b in top_pairs) / off)
    # second baseline: the switch rate of those pairs if they switched at the median rate of the common pairs
    out = {
        "areas": areas, "pairs": int(P), "pairs_with_min_disagreements": int(sup_mask.sum()),
        "min_consensus_steps": min_steps, "min_disagreements_for_top": min_disagreements,
        "switches_among_common_areas": sw_all, "switches_total": int(mv["switch"].sum()),
        "spearman_confusability_vs_switch_rate": _spearman(t["confusability"].to_numpy(), t["switch_rate"].to_numpy()),
        "spearman_ci": ci(rho_all),
        "spearman_supported_pairs": _spearman(t.loc[sup_mask, "confusability"].to_numpy(),
                                              t.loc[sup_mask, "switch_rate"].to_numpy()),
        "spearman_supported_ci": ci(rho_sup),
        "spearman_counts": _spearman(t["disagreements"].to_numpy(), t["switches"].to_numpy()),
        "spearman_counts_ci": ci(rho_cnt),
        "top_pairs": [f"{a}/{b}" for a, b in top_pairs],
        "top_share_switches": float(top_t["switches"].sum() / max(sw_all, 1)), "top_share_switches_ci": ci(sh_sw),
        "top_share_lasting": float(top_t["lasting"].sum() / max(lt_all, 1)), "top_share_lasting_ci": ci(sh_l),
        "top_share_detours": float(top_t["detours"].sum() / max(dt_all, 1)), "top_share_detours_ci": ci(sh_d),
        "top_share_disagreements": float(top_t["disagreements"].sum() / max(t["disagreements"].sum(), 1)),
        "top_share_expected_independent_all_areas": expected,
        "top_share_expected_independent_common_areas": expected_common,
        "top_detour_share": float(top_t["detours"].sum() / max(top_t["switches"].sum(), 1)),
        "rest_detour_share": float(t.loc[~top_mask, "detours"].sum() / max(t.loc[~top_mask, "switches"].sum(), 1)),
        "mixture": mixture,
    }
    return out, t


# ----------------------------------------------------------------------------- 3. third judges

def _own_switch_rate(df: pd.DataFrame, col: str) -> tuple[int, int]:
    """Switches and moves along consecutive rows of each proof (df sorted by proof and step)."""
    sw = n = 0
    for _, g in df.groupby("proof_id", sort=False):
        v = g[col].to_numpy()
        sw += int((v[1:] != v[:-1]).sum())
        n += len(v) - 1
    return sw, n


def third_judge(w: pd.DataFrame, mv: pd.DataFrame, third: pd.DataFrame, pairs: pd.DataFrame | None = None,
                n_boot: int = 1000, seed: int = 0, window: int = 2) -> tuple[pd.DataFrame, dict]:
    """Per third judge (and pooled over judges): at Claude consensus moves whose two steps it labelled, the share
    where it switches, where it gives both Claude areas, and per-step agreement at each end; plus the judges' own
    switch propensity, a within-family reference, a timing-tolerant replication, breakdowns by Claude confidence
    and by confusability, and proof-level agreement."""
    th = third[third["step"] >= 0].copy()
    th["msc"] = th["msc"].map(_code)
    conf = w.set_index(KEY)[["ch", "cs"]].mean(axis=1)
    cons = w[w["agree"]]
    detail: dict = {"propensity": [], "within_family": [], "proof_level": []}
    pooled = []
    for judge, g in th.groupby("judge"):
        name = _short(judge)
        lab = g.drop_duplicates(KEY).set_index(KEY)["msc"]
        # own switch propensity on the steps it shares with both Claude judges
        m3 = g.drop_duplicates(KEY).merge(w, on=KEY).sort_values(KEY)
        row = {"judge": name, "steps": int(len(m3)), "proofs": int(m3["proof_id"].nunique())}
        for col, nm in (("msc", "third"), ("h", "haiku"), ("s", "sonnet")):
            k, n = _own_switch_rate(m3, col)
            row[f"{nm}_switch_rate"] = k / max(n, 1)
        detail["propensity"].append(row)
        # within-family reference on raw consecutive steps: at Haiku's switches, Sonnet vs third judge
        hs, hst = [], []
        for _, q in m3.groupby("proof_id", sort=False):
            h, s, t = q["h"].to_numpy(), q["s"].to_numpy(), q["msc"].to_numpy()
            for i in range(len(h) - 1):
                (hs if h[i] != h[i + 1] else hst).append((s[i] == h[i] and s[i + 1] == h[i + 1],
                                                          t[i] == h[i] and t[i + 1] == h[i + 1]))
        hs = np.array(hs, dtype=bool).reshape(-1, 2)
        hst = np.array(hst, dtype=bool).reshape(-1, 2)
        detail["within_family"].append({"judge": name, "haiku_switches": int(len(hs)), "haiku_stays": int(len(hst)),
                                        "sonnet_both_at_stays": float(hst[:, 0].mean()) if len(hst) else np.nan,
                                        "third_both_at_stays": float(hst[:, 1].mean()) if len(hst) else np.nan,
                                        "sonnet_gives_both": float(hs[:, 0].mean()) if len(hs) else np.nan,
                                        "sonnet_ci": wilson(int(hs[:, 0].sum()), len(hs)),
                                        "third_gives_both": float(hs[:, 1].mean()) if len(hs) else np.nan,
                                        "third_ci": wilson(int(hs[:, 1].sum()), len(hs))})
        # consensus moves both of whose steps the judge labelled, with a timing-tolerant check
        cc = cons[cons["proof_id"].isin(set(g["proof_id"]))]
        win = {}
        prow = []
        for pid, q in cc.groupby("proof_id", sort=False):
            st, ar = q["step"].to_numpy(), q["h"].to_numpy()
            tl = np.array([lab.get((pid, s)) for s in st], dtype=object)
            for i in range(len(st) - 1):
                left = set(tl[max(0, i - window):i + 1]) - {None}
                right = set(tl[i + 1:i + 2 + window]) - {None}
                win[(pid, st[i])] = (ar[i] in left) and (ar[i + 1] in right)
            ok = np.array([x is not None for x in tl])
            if ok.sum() >= 2:
                ta, ca = tl[ok], ar[ok]
                prow.append((len(set(ca)) > 1, len(set(ta)) > 1, ca[0] != ca[-1], ta[0] != ta[-1]))
        p = np.array(prow, dtype=bool).reshape(-1, 4)
        if len(p):
            cs_, ts_ = p[:, 0], p[:, 1]
            detail["proof_level"].append({
                "judge": name, "proofs": int(len(p)), "claude_switching": float(cs_.mean()),
                "third_switching": float(ts_.mean()), "agree": float((cs_ == ts_).mean()),
                "third_given_claude": float(ts_[cs_].mean()) if cs_.any() else np.nan,
                "third_given_claude_ci": wilson(int(ts_[cs_].sum()), int(cs_.sum())),
                "claude_given_third": float(cs_[ts_].mean()) if ts_.any() else np.nan,
                "claude_given_third_ci": wilson(int(cs_[ts_].sum()), int(ts_.sum())),
                "claude_given_third_n": int(ts_.sum()), "claude_switching_n": int(cs_.sum())})
        m = mv[mv["proof_id"].isin(set(g["proof_id"]))].copy()
        m["t_i"] = [lab.get((p_, s)) for p_, s in zip(m["proof_id"], m["step_i"])]
        m["t_j"] = [lab.get((p_, s)) for p_, s in zip(m["proof_id"], m["step_j"])]
        m = m[m["t_i"].notna() & m["t_j"].notna()].copy()
        m["t_window"] = [win.get((p_, s), False) for p_, s in zip(m["proof_id"], m["step_i"])]
        m["judge"] = name
        pooled.append(m)
    allm = pd.concat(pooled, ignore_index=True) if pooled else pd.DataFrame()
    if allm.empty:
        return pd.DataFrame(), {}
    allm["t_switch"] = allm["t_i"] != allm["t_j"]
    allm["t_both"] = (allm["t_i"] == allm["a"]) & (allm["t_j"] == allm["b"])
    allm["t_src"] = allm["t_i"] == allm["a"]
    allm["t_dst"] = allm["t_j"] == allm["b"]
    ci_ = conf.reindex(pd.MultiIndex.from_arrays([allm["proof_id"], allm["step_i"]])).to_numpy()
    cj_ = conf.reindex(pd.MultiIndex.from_arrays([allm["proof_id"], allm["step_j"]])).to_numpy()
    allm["conf_min"] = np.minimum(ci_, cj_)
    if pairs is not None and len(pairs):
        cmap = {(a, b): c for a, b, c in zip(pairs["a"], pairs["b"], pairs["confusability"])}
        tmap = {(a, b) for a, b, t in zip(pairs["a"], pairs["b"], pairs["top_confusable"]) if t}
        pp = [_pair(a, b) for a, b in zip(allm["a"], allm["b"])]
        allm["confusability"] = [cmap.get(x, np.nan) for x in pp]
        allm["top_confusable"] = [x in tmap for x in pp]
    boot = Boot(sorted(allm["proof_id"].unique()), n_boot, seed)
    sw_mask = allm["switch"]
    cats = [("stay", allm["kind"] == "stay"), ("switch", sw_mask),
            ("lasting move", allm["kind"] == "lasting"), ("detour", allm["kind"] == "detour"),
            ("detour, immediate return", allm["immediate_return"]),
            ("detour, later return", (allm["kind"] == "detour") & ~allm["immediate_return"])]
    bins = [("confidence < 0.6", allm["conf_min"] < 0.6), ("confidence 0.6 to 0.7", allm["conf_min"].between(0.6, 0.7, "left")),
            ("confidence >= 0.7", allm["conf_min"] >= 0.7)]
    extra = [(f"switch, {b}", sw_mask & m_) for b, m_ in bins] + [(f"stay, {b}", (allm["kind"] == "stay") & m_) for b, m_ in bins]
    if "top_confusable" in allm:
        med = float(allm.loc[sw_mask, "confusability"].median())
        detail["confusability_median_at_switches"] = med
        extra += [("switch, 10 most confusable pairs", sw_mask & allm["top_confusable"]),
                  ("switch, other pairs", sw_mask & ~allm["top_confusable"]),
                  ("switch, confusability above median", sw_mask & (allm["confusability"] >= med)),
                  ("switch, confusability below median", sw_mask & (allm["confusability"] < med))]
    rows = []
    judges = ["all third judges"] + list(dict.fromkeys(allm["judge"]))
    for jname in judges:
        sub = allm if jname == "all third judges" else allm[allm["judge"] == jname]
        for cname, cm in cats + (extra if jname == "all third judges" else []):
            s = sub[cm.loc[sub.index]]
            if s.empty:
                continue
            row = dict(judge=jname, kind=cname, moves=len(s), proofs=s["proof_id"].nunique())
            for col in ("t_switch", "t_both", "t_window", "t_src", "t_dst"):
                row[col] = float(s[col].mean())
                if jname == "all third judges":
                    row[col + "_ci"] = boot.ratio(boot.vec(s, None, s[col].astype(float)), boot.vec(s))
                else:
                    row[col + "_ci"] = wilson(int(s[col].sum()), len(s))
            rows.append(row)
    tab = pd.DataFrame(rows)

    def bound(num_mask, col="t_both"):
        a, b = allm[num_mask], allm[allm["kind"] == "stay"]
        t = boot.totals(np.column_stack([boot.vec(a, None, a[col].astype(float)), boot.vec(a),
                                         boot.vec(b, None, b[col].astype(float)), boot.vec(b)]))
        r = (t[:, 0] / np.maximum(t[:, 1], 1)) / np.maximum(t[:, 2] / np.maximum(t[:, 3], 1), 1e-9)
        return {"point": float(a[col].mean() / b[col].mean()),
                "ci": [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))], "n": int(len(a))}

    # lower bound on the share of switches not specific to Claude: replication at switches over that at stays
    detail["replication_bound"] = bound(sw_mask)
    detail["replication_bound_window"] = bound(sw_mask, "t_window")
    detail["replication_bound_lasting_move"] = bound(allm["kind"] == "lasting")
    detail["replication_bound_detour"] = bound(allm["kind"] == "detour")
    detail["replication_bound_confident"] = bound(sw_mask & (allm["conf_min"] >= 0.7))
    la, de = allm[allm["kind"] == "lasting"], allm[allm["kind"] == "detour"]
    t = boot.totals(np.column_stack([boot.vec(la, None, la["t_both"].astype(float)), boot.vec(la),
                                     boot.vec(de, None, de["t_both"].astype(float)), boot.vec(de)]))
    dd = t[:, 0] / np.maximum(t[:, 1], 1) - t[:, 2] / np.maximum(t[:, 3], 1)
    detail["lasting_minus_detour_both"] = {"point": float(la["t_both"].mean() - de["t_both"].mean()),
                                           "ci": [float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))]}
    detail["moves"] = int(len(allm))
    detail["proofs"] = int(allm["proof_id"].nunique())
    detail["switches"] = int(sw_mask.sum())
    tsw = allm[allm["t_switch"]]
    detail["third_switches_on_consensus_moves"] = int(len(tsw))
    detail["share_of_third_switches_claude_also_switches"] = float(tsw["switch"].mean()) if len(tsw) else float("nan")
    detail["share_of_third_switches_claude_also_switches_ci"] = boot.ratio(
        boot.vec(tsw, None, tsw["switch"].astype(float)), boot.vec(tsw))
    detail["claude_switch_rate_on_these_moves"] = float(sw_mask.mean())
    sw = allm[sw_mask].copy()
    sw["pair"] = [f"{_pair(a, b)[0]}/{_pair(a, b)[1]}" for a, b in zip(sw["a"], sw["b"])]
    pr = sw.groupby("pair").agg(switches=("t_both", "size"), proofs=("proof_id", "nunique"), replicated=("t_both", "mean"),
                                third_switches=("t_switch", "mean")).sort_values("switches", ascending=False)
    detail["pairs"] = pr.head(12).reset_index().to_dict(orient="records")
    return tab, detail


# ----------------------------------------------------------------------------- 4. positions

def positions(w: pd.DataFrame, mv: pd.DataFrame, boot: Boot, K: int = 5) -> tuple[pd.DataFrame, dict]:
    """Disagreement rate at labelled positions around each move, by kind of move."""
    dis = {pid: g["agree"].to_numpy() for pid, g in w.groupby("proof_id", sort=False)}
    kinds = {"stay": mv["kind"] == "stay", "switch": mv["switch"], "detour": mv["kind"] == "detour",
             "lasting move": mv["kind"] == "lasting", "detour, immediate return": mv["immediate_return"]}
    offsets = [f"before {k}" for k in range(K, 0, -1)] + ["gap"] + [f"after {k}" for k in range(1, K + 1)]
    num = {(kn, o): np.zeros(len(boot.proofs)) for kn in kinds for o in offsets}
    den = {(kn, o): np.zeros(len(boot.proofs)) for kn in kinds for o in offsets}
    gap_num = {kn: np.zeros(len(boot.proofs)) for kn in kinds}
    gap_den = {kn: np.zeros(len(boot.proofs)) for kn in kinds}
    kmask = {kn: m.to_numpy() for kn, m in kinds.items()}
    for r, (pid, pi, pj) in enumerate(zip(mv["proof_id"], mv["pos_i"], mv["pos_j"])):
        ag = dis[pid]
        n = len(ag)
        p = boot.ix[pid]
        ks = [kn for kn in kinds if kmask[kn][r]]
        vals = {}
        for k in range(1, K + 1):
            if pi - k >= 0:
                vals[f"before {k}"] = (0.0 if ag[pi - k] else 1.0)
            if pj + k < n:
                vals[f"after {k}"] = (0.0 if ag[pj + k] else 1.0)
        g = pj - pi - 1
        for kn in ks:
            for o, v in vals.items():
                num[(kn, o)][p] += v
                den[(kn, o)][p] += 1
            if g > 0:
                num[(kn, "gap")][p] += 1  # gap positions are all disagreements by construction
                den[(kn, "gap")][p] += 1
            gap_num[kn][p] += g > 0
            gap_den[kn][p] += 1
    rows = []
    for kn in kinds:
        for o in offsets:
            if o == "gap":
                continue
            d = den[(kn, o)]
            if d.sum() == 0:
                continue
            rows.append(dict(kind=kn, offset=o, positions=int(d.sum()), disagreement=float(num[(kn, o)].sum() / d.sum()),
                             ci=boot.ratio(num[(kn, o)], d)))
    tab = pd.DataFrame(rows)
    gaps = {kn: {"share_with_disagreement_gap": float(gap_num[kn].sum() / gap_den[kn].sum()),
                 "ci": boot.ratio(gap_num[kn], gap_den[kn]), "moves": int(gap_den[kn].sum())} for kn in kinds}
    # mean disagreement over the 3 positions on each side, paired difference lasting - detour
    near = {}
    for kn in kinds:
        n_, d_ = np.zeros(len(boot.proofs)), np.zeros(len(boot.proofs))
        for o in [f"before {k}" for k in (1, 2, 3)] + [f"after {k}" for k in (1, 2, 3)]:
            n_ += num[(kn, o)]
            d_ += den[(kn, o)]
        near[kn] = (n_, d_)
    out = {"gap": gaps, "near3": {}}
    T = boot.totals(np.column_stack([v for kn in kinds for v in near[kn]]))
    for i, kn in enumerate(kinds):
        r = T[:, 2 * i] / np.maximum(T[:, 2 * i + 1], 1)
        out["near3"][kn] = {"disagreement": float(near[kn][0].sum() / near[kn][1].sum()),
                            "ci": [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))]}
    names = list(kinds)
    il, idt, ist = names.index("lasting move"), names.index("detour"), names.index("stay")
    diff = T[:, 2 * il] / np.maximum(T[:, 2 * il + 1], 1) - T[:, 2 * idt] / np.maximum(T[:, 2 * idt + 1], 1)
    out["near3_lasting_minus_detour"] = {"point": out["near3"]["lasting move"]["disagreement"] - out["near3"]["detour"]["disagreement"],
                                         "ci": [float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))]}
    gl = np.column_stack([gap_num["lasting move"], gap_den["lasting move"], gap_num["detour"], gap_den["detour"]])
    G = boot.totals(gl)
    gd = G[:, 0] / np.maximum(G[:, 1], 1) - G[:, 2] / np.maximum(G[:, 3], 1)
    out["gap_lasting_minus_detour"] = {"point": gaps["lasting move"]["share_with_disagreement_gap"] - gaps["detour"]["share_with_disagreement_gap"],
                                       "ci": [float(np.percentile(gd, 2.5)), float(np.percentile(gd, 97.5))]}
    del ist
    st_ = tab[tab["kind"] == "stay"].set_index("offset")["disagreement"]
    sw_ = tab[tab["kind"] == "switch"].set_index("offset")["disagreement"]
    out["excess"] = [float(v) for v in (sw_ - st_).dropna()]
    return tab, out


def endpoint_confidence(w: pd.DataFrame, mv: pd.DataFrame, boot: Boot) -> dict:
    """Mean of the two judges' confidence at the source and destination steps of switches and stays, with an
    area-matched difference (switch minus stay within the same destination area, weighted by switches)."""
    conf = w.set_index(KEY)[["ch", "cs"]].mean(axis=1)
    m = mv.copy()
    m["c_i"] = conf.reindex(pd.MultiIndex.from_arrays([m["proof_id"], m["step_i"]])).to_numpy()
    m["c_j"] = conf.reindex(pd.MultiIndex.from_arrays([m["proof_id"], m["step_j"]])).to_numpy()
    out = {}
    for kn, mask in (("stay", m["kind"] == "stay"), ("switch", m["switch"]), ("lasting move", m["kind"] == "lasting"),
                     ("detour", m["kind"] == "detour")):
        s = m[mask]
        out[kn] = {"source": float(s["c_i"].mean()), "destination": float(s["c_j"].mean()),
                   "destination_ci": boot.ratio(boot.vec(s, None, s["c_j"].to_numpy()), boot.vec(s)), "moves": len(s)}
    # area-matched: stays in area B vs switches into B
    st = m[m["kind"] == "stay"].groupby("b")["c_j"].mean()
    sw = m[m["switch"]]
    adj = sw["c_j"] - sw["b"].map(st)
    out["destination_switch_minus_stay_same_area"] = {
        "point": float(adj.mean()),
        "ci": boot.ratio(boot.vec(sw, adj.notna().to_numpy(), adj.fillna(0).to_numpy()),
                         boot.vec(sw, adj.notna().to_numpy()))}
    return out


# ----------------------------------------------------------------------------- 5. areas

def area_table(w: pd.DataFrame, mv: pd.DataFrame, boot: Boot, min_steps: int = 200) -> tuple[pd.DataFrame, dict]:
    cons = w[w["agree"]]["h"].value_counts()
    areas = sorted(cons[cons >= min_steps].index)
    rows = []
    for a in areas:
        nh, ns = int((w["h"] == a).sum()), int((w["s"] == a).sum())
        both = int(((w["h"] == a) & (w["s"] == a)).sum())
        sw_in = mv[mv["switch"] & (mv["b"] == a)]
        out_of = mv[mv["a"] == a]
        top_other = w[(w["h"] == a) ^ (w["s"] == a)]
        other = np.where(top_other["h"] == a, top_other["s"], top_other["h"])
        oc = pd.Series(other).value_counts()
        rows.append(dict(area=a, name=_title(a), consensus_steps=int(cons[a]), haiku_steps=nh, sonnet_steps=ns,
                         specific_agreement=2 * both / (nh + ns),
                         haiku_confidence=float(w.loc[w["h"] == a, "ch"].mean()),
                         sonnet_confidence=float(w.loc[w["s"] == a, "cs"].mean()),
                         consensus_confidence=float(w.loc[w["agree"] & (w["h"] == a), ["ch", "cs"]].mean(axis=1).mean()),
                         switches_in=len(sw_in), lasting_in=int((sw_in["kind"] == "lasting").sum()),
                         destination_rate=len(sw_in) / cons[a],
                         leave_rate=float(out_of["switch"].mean()) if len(out_of) else np.nan,
                         most_confused_with=_title(oc.index[0]) if len(oc) else "",
                         most_confused_share=float(oc.iloc[0] / oc.sum()) if len(oc) else np.nan))
    t = pd.DataFrame(rows).sort_values("specific_agreement").reset_index(drop=True)
    # bootstrap Spearman of specific agreement vs destination rate (and leave rate) across areas
    aix = {a: i for i, a in enumerate(areas)}
    k = len(areas)
    M = np.zeros((len(boot.proofs), 5 * k), np.float32)
    wi = w["proof_id"].map(boot.ix).to_numpy()
    for r, (h, s) in enumerate(zip(w["h"], w["s"])):
        p = wi[r]
        if h in aix:
            M[p, aix[h]] += 1
        if s in aix:
            M[p, k + aix[s]] += 1
        if h == s and h in aix:
            M[p, 2 * k + aix[h]] += 1
    mi = mv["proof_id"].map(boot.ix).to_numpy()
    for r, (a, b, sw) in enumerate(zip(mv["a"], mv["b"], mv["switch"])):
        if sw and b in aix:
            M[mi[r], 3 * k + aix[b]] += 1
        if a in aix:
            M[mi[r], 4 * k + aix[a]] += sw
    T = boot.totals(M)
    rd, rl = [], []
    for r in range(T.shape[0]):
        h, s, both, si, lo = (T[r, i * k:(i + 1) * k] for i in range(5))
        agree = 2 * both / np.maximum(h + s, 1)
        rd.append(_spearman(agree, si / np.maximum(both, 1)))
        rl.append(_spearman(agree, lo / np.maximum(both, 1)))
    out = {"areas": k, "min_consensus_steps": min_steps,
           "spearman_agreement_vs_destination_rate": _spearman(t["specific_agreement"].to_numpy(), t["destination_rate"].to_numpy()),
           "spearman_agreement_vs_destination_rate_ci": [float(np.nanpercentile(rd, 2.5)), float(np.nanpercentile(rd, 97.5))],
           "spearman_agreement_vs_leave_rate": _spearman(t["specific_agreement"].to_numpy(), t["leave_rate"].to_numpy()),
           "spearman_agreement_vs_leave_rate_ci": [float(np.nanpercentile(rl, 2.5)), float(np.nanpercentile(rl, 97.5))],
           "spearman_confidence_vs_destination_rate": _spearman(t["consensus_confidence"].to_numpy(), t["destination_rate"].to_numpy())}
    return t, out


# ----------------------------------------------------------------------------- report

def _pct(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f}%"


def _ci(c: Sequence[float], pct: bool = True, d: int = 1) -> str:
    if c is None or any(not np.isfinite(v) for v in c):
        return ""
    return f"[{100 * c[0]:.{d}f}, {100 * c[1]:.{d}f}]" if pct else f"[{c[0]:.3f}, {c[1]:.3f}]"


def _row(third: pd.DataFrame, kind: str, judge: str = "all third judges"):
    r = third[(third["judge"] == judge) & (third["kind"] == kind)]
    if r.empty:
        nan = float("nan")
        return pd.Series({"moves": 0, "proofs": 0, **{c: nan for c in ("t_switch", "t_both", "t_window", "t_src", "t_dst")},
                          **{c + "_ci": [nan, nan] for c in ("t_switch", "t_both", "t_window", "t_src", "t_dst")}})
    return r.iloc[0]


def render(S: dict, pairs: pd.DataFrame, dmat: pd.DataFrame, gacc: pd.DataFrame, gcells: pd.DataFrame,
           third: pd.DataFrame, pos: pd.DataFrame, areas: pd.DataFrame) -> str:
    P, T, Q, C, A = S["pairs"], S.get("third", {}), S["positions"], S["confidence"], S["areas"]
    d = S["data"]
    mix = {r["k"]: r for r in P["mixture"]}
    L = ["# Could area switches be judge confusion?", "",
         f"Data: the Mathlib sample, {d['steps']:,} steps that both Claude judges labelled in {d['proofs']:,} proofs, "
         f"{d['disagreement_share']:.1%} of them disagreements; {d['moves']:,} moves between consecutive consensus steps, "
         f"{d['switches']:,} of them switches ({d['lasting']:,} lasting moves, {d['detours']:,} detours). Third judges and "
         "gold-set labels from the `mac-results` branch. No API call. Intervals are 95% percentile bootstraps over proofs "
         "(1000 resamples) unless marked Wilson (a score interval for a proportion, used for single-judge rows).", "",
         "Terms. A *consensus* step is one where Claude Haiku 5.5 and Claude Sonnet 5.5 give the same two-digit code "
         "of the Mathematics Subject Classification (MSC 2020). A *move* joins two consecutive consensus steps of a "
         "proof; a *switch* is a move whose two areas differ, a *stay* one whose areas are equal. A *detour* is a "
         "switch after which the proof comes back to the area it left; a *lasting move* is a switch after which it "
         "never does. The *confusability* of an area pair {A, B} is the number of steps one judge labels A and the "
         "other B, divided by the number of steps either judge labels A or B. A *third judge* is a model from another "
         "family (Nemotron 3.5 Super, Step 5 preview, GLM 5.3 Flash) that labelled the same steps of a subsample of "
         "proofs; it *replicates* a switch when it gives both Claude areas at the two steps.", ""]

    L += ["## Bottom line", ""]
    if T:
        rb, sw, st = T["replication_bound"], _row(third, "switch"), _row(third, "stay")
        lo_sw, hi_sw = _row(third, "switch, confidence < 0.6"), _row(third, "switch, confidence 0.6 to 0.7")
        lo_st, hi_st = _row(third, "stay, confidence < 0.6"), _row(third, "stay, confidence 0.6 to 0.7")
        prop = {r["judge"]: r for r in T["propensity"]}
        wf = T["within_family"]
        pl = T["proof_level"]
        ratios = {j: _row(third, "switch", j)["t_both"] / _row(third, "stay", j)["t_both"]
                  for j in third["judge"].unique() if j != "all third judges"}
        L += [f"1. **Bound from a third model family.** On {T['proofs']} proofs labelled by other families, a third "
              f"judge replicates {_pct(sw['t_both'])} {_ci(sw['t_both_ci'])} of {int(sw['moves'])} judge-switch pairs "
              f"(in {int(sw['proofs'])} proofs) and keeps both areas of {_pct(st['t_both'])} {_ci(st['t_both_ci'])} of stays. "
              f"Their ratio, {_pct(rb['point'], 0)} {_ci(rb['ci'], d=0)}, is a lower bound on the share of switches that "
              f"are not specific to the Claude judges, if a Claude-made switch is never replicated by an unrelated judge. "
              f"So **at most about {_pct(1 - rb['point'], 0)} (upper end {_pct(1 - rb['ci'][0], 0)}) of individual "
              f"step-level switches could be Claude confusion.** The ratio is similar at matched Claude confidence "
              f"({_pct(lo_sw['t_both'], 0)} vs {_pct(lo_st['t_both'], 0)} below 0.6; {_pct(hi_sw['t_both'], 0)} vs "
              f"{_pct(hi_st['t_both'], 0)} at 0.6 to 0.7), so it is not only that switches sit on hard steps.",
              f"2. **But any second judge reproduces step-level switches this poorly, Claude included.** Inside the "
              f"Claude family, Sonnet gives both of Haiku's areas at {_pct(min(r['sonnet_gives_both'] for r in wf), 0)} to "
              f"{_pct(max(r['sonnet_gives_both'] for r in wf), 0)} of Haiku's own switches against "
              f"{_pct(min(r['sonnet_both_at_stays'] for r in wf), 0)} to {_pct(max(r['sonnet_both_at_stays'] for r in wf), 0)} "
              f"of Haiku's stays, a ratio of {min(r['sonnet_gives_both'] / r['sonnet_both_at_stays'] for r in wf):.2f} to "
              f"{max(r['sonnet_gives_both'] / r['sonnet_both_at_stays'] for r in wf):.2f}, about the cross-family ratio of "
              f"consensus switches. Third judges reproduce Haiku's own (single-judge) switches at a ratio of "
              f"{min(r['third_gives_both'] / r['third_both_at_stays'] for r in wf):.2f} to "
              f"{max(r['third_gives_both'] / r['third_both_at_stays'] for r in wf):.2f}; requiring both Claude judges to "
              f"agree lifts it to {rb['point']:.2f}. The ratio does not follow how sticky a third judge is: they change "
              f"code between consecutive steps {_pct(min(r['third_switch_rate'] for r in prop.values()))} to "
              f"{_pct(max(r['third_switch_rate'] for r in prop.values()))} of the time (Claude judges "
              f"{_pct(min(min(r['haiku_switch_rate'], r['sonnet_switch_rate']) for r in prop.values()))} to "
              f"{_pct(max(max(r['haiku_switch_rate'], r['sonnet_switch_rate']) for r in prop.values()))}), yet their ratios "
              f"are all between {min(ratios.values()):.2f} and {max(ratios.values()):.2f}. So the missing three quarters is "
              f"not a private Claude confusion; it is that the exact step and the exact pair of codes at a field "
              f"boundary are not well defined for any judge.",
              f"3. **What does replicate.** When a third judge switches on a consensus move, Claude switches there too in "
              f"{_pct(T['share_of_third_switches_claude_also_switches'])} {_ci(T['share_of_third_switches_claude_also_switches_ci'])} "
              f"of cases, against a base rate of {_pct(T['claude_switch_rate_on_these_moves'])}. At the proof level, when a "
              f"third judge sees a proof change area, the Claude consensus agrees in "
              + ", ".join(f"{_pct(r['claude_given_third'], 0)} {_ci(r['claude_given_third_ci'], d=0)} ({r['judge']}, "
                          f"{r['claude_given_third_n']} proofs)" for r in pl)
              + " (Wilson). Lasting moves replicate better than detours: "
              f"{_pct(_row(third, 'lasting move')['t_both'])} against {_pct(_row(third, 'detour')['t_both'])}, difference "
              f"{100 * T['lasting_minus_detour_both']['point']:+.1f} points {_ci(T['lasting_minus_detour_both']['ci'])}; the "
              f"least reproducible kind is the destination of a one-step excursion A, B, A "
              f"({_pct(_row(third, 'detour, immediate return')['t_dst'], 0)} agreement on B).",
              ]
    t10, t5 = mix[10], mix[5]
    L += [f"4. **Confusability does not mark the unreliable switches.** Switches are concentrated on confusable pairs "
          f"({_pct(P['top_share_switches'])} {_ci(P['top_share_switches_ci'])} of switches on the ten most confusable "
          f"pairs of common areas, against {_pct(P['top_share_expected_independent_common_areas'])} under independent "
          f"draws; Spearman of switch rate with confusability {P['spearman_supported_pairs']:.2f} "
          f"{_ci(P['spearman_supported_ci'], False)} over the {P['pairs_with_min_disagreements']} pairs with 20+ "
          f"disagreements), but this is also what real moves between neighbouring fields would give. Two facts argue "
          f"against confusion as the cause. The most confused pairs barely switch: the five most confusable pairs hold "
          f"{_pct(t5['disagreement_share'])} of disagreements but {_pct(t5['switch_share'])} of switches, near the "
          f"independent {_pct(t5['expected_independent'])}, because a one-sided code preference (Haiku saying logic where "
          f"Sonnet says computer science) drops steps from the consensus rather than creating switches. And a third "
          + (f"judge replicates switches on the ten most confusable pairs as often as on other pairs "
             f"({_pct(_row(third, 'switch, 10 most confusable pairs')['t_both'])} of "
             f"{int(_row(third, 'switch, 10 most confusable pairs')['moves'])} vs "
             f"{_pct(_row(third, 'switch, other pairs')['t_both'])} of {int(_row(third, 'switch, other pairs')['moves'])}; "
             f"split at the median confusability, {_pct(_row(third, 'switch, confusability above median')['t_both'])} "
             f"against {_pct(_row(third, 'switch, confusability below median')['t_both'])}, intervals overlapping; few proofs)."
             if T else "judge was not available."),
          f"5. **Switches sit in ambiguous stretches, not next to one confused step.** "
          f"{_pct(Q['gap']['switch']['share_with_disagreement_gap'])} {_ci(Q['gap']['switch']['ci'])} of switches have a "
          f"dropped disagreement step inside them against {_pct(Q['gap']['stay']['share_with_disagreement_gap'])} "
          f"{_ci(Q['gap']['stay']['ci'])} of stays (the paper's 34.3% and 8.7%), and the excess disagreement around "
          f"switches over stays, {100 * min(Q['excess']):.0f} to {100 * max(Q['excess']):.0f} points, is the same five "
          f"labelled steps away as one step away. Lasting moves do not have cleaner "
          f"surroundings than detours: {100 * Q['near3_lasting_minus_detour']['point']:+.1f} points "
          f"{_ci(Q['near3_lasting_minus_detour']['ci'])} more disagreement within three steps.", ""]
    L += ["**What this means for a mathematician.** A switch has two parts: that the proof moves from one field to "
          "another, and the exact tactic step and pair of codes at which it does. The first part is fairly robust: when "
          "a judge from another model family sees a proof change field, the Claude judges see it too in most proofs, "
          "and its switches fall on Claude switches five times more often than chance (the reverse, a third judge "
          "seeing a proof switch that Claude sees, holds in under half the proofs, partly because the other judges "
          "change codes far less often). The second part is not: about "
          "three quarters of individual step-level switches are not reproduced by a second judge, and this is as true "
          "of Sonnet checking Haiku as of an unrelated model. The noise is not concentrated on the code pairs the judges "
          "confuse most; it sits on steps whose goal belongs to two fields at once (the judges' own confidence is lower "
          "there). For the paper this argues for leading with proof-level statements (a proof leaves its starting "
          "area; lasting moves; how far it goes) and presenting step-level counts and pair tables as what the judges "
          "see, with this replication rate beside them. Whether the unreproduced switches are judge error or goals no "
          "single code fits cannot be told from judges alone; an expert relabel of switch steps would (speculative).", ""]

    # 1
    L += ["## 1. Confusion structure", "",
          "Haiku by Sonnet on the steps where they disagree (the 15 largest cells; the first column is Haiku's code):", "",
          "| Haiku | Sonnet | steps | share of all disagreements |", "|---|---|---|---|"]
    tot = dmat["steps"].sum()
    for r in dmat.head(15).itertuples(index=False):
        L.append(f"| {_title(r.h)} | {_title(r.s)} | {r.steps:,} | {_pct(r.steps / tot)} |")
    L += ["", f"The 15 cells hold {_pct(dmat.head(15)['steps'].sum() / tot)} of {tot:,} disagreements. Haiku uses 03 "
          f"(mathematical logic) as a fallback: 03 is on the Haiku side of {S['confusion']['logic_on_haiku_side_of_top15']} "
          f"of the 15 cells and on the Sonnet side of {S['confusion']['logic_on_sonnet_side_of_top15']}. Of the "
          f"{S['confusion']['asymmetric_tested']} area pairs with 100+ disagreements, {S['confusion']['asymmetric_cells']} lean significantly one way (binomial test, "
          "Benjamini-Hochberg q < 0.05), meaning one judge systematically prefers one code. Such one-sided preferences "
          "remove steps from the consensus but cannot create a consensus switch, which needs both judges to change code "
          "together.", "",
          "Most confusable pairs of common areas (each area 300+ consensus steps, pair 20+ disagreements):", "",
          "| pair | confusability | disagreements | consensus switches | lasting | detours | detour share |",
          "|---|---|---|---|---|---|---|"]
    sup = pairs[pairs["disagreements"] >= P["min_disagreements_for_top"]]
    for r in sup.head(15).itertuples(index=False):
        ds = "" if not np.isfinite(r.detour_share) else _pct(r.detour_share)
        L.append(f"| {r.pair_name} | {r.confusability:.3f} | {r.disagreements:,} | {r.switches:,} | {r.lasting} | {r.detours} | {ds} |")
    L += ["", "Gold set (problem statements of known area, strict labels only, one label per problem). Accuracy with "
          "Wilson intervals:", "", "| judge | problems | accuracy [95% CI] |", "|---|---|---|"]
    for r in gacc.sort_values("accuracy", ascending=False).itertuples(index=False):
        L.append(f"| {r.judge} | {r.problems} | {_pct(r.accuracy)} {_ci(r.ci)} |")
    if not gcells.empty:
        top = (gcells.groupby(["gold", "predicted"])["problems"].sum().sort_values(ascending=False).head(10))
        L += ["", "Most frequent gold-set errors, summed over the seven judges:", "",
              "| gold | predicted | errors over all judges |", "|---|---|---|"]
        for (g, p), n in top.items():
            L.append(f"| {_title(g)} | {_title(p) if p != 'invalid' else 'invalid code'} | {n} |")
        L += ["", "The gold set holds competition and textbook problems (number theory, algebra, combinatorics, real "
              "functions, topology), with no measure theory (28), functional analysis (46) or probability (60). It shows "
              "the elementary codes every judge mixes (linear algebra with fields and polynomials, group theory with "
              "number theory, sequences with topology, complex with real functions) but cannot test the analysis pairs "
              "where most Mathlib switches sit; those rest on sections 2 and 3. Per-judge cells are in `gold_confusions.csv`."]
    L.append("")

    # 2
    L += ["## 2. Switch pairs against confusable pairs", "",
          f"{len(P['areas'])} common areas (300+ consensus steps), {P['pairs']} pairs, "
          f"{P['switches_among_common_areas']:,} of the {P['switches_total']:,} consensus switches.", "",
          "| quantity | value [95% CI] |", "|---|---|",
          f"| Spearman, switch rate vs confusability, {P['pairs_with_min_disagreements']} pairs with 20+ disagreements | {P['spearman_supported_pairs']:.2f} {_ci(P['spearman_supported_ci'], False)} |",
          f"| Spearman, same, all {P['pairs']} pairs (many tied at zero) | {P['spearman_confusability_vs_switch_rate']:.2f} {_ci(P['spearman_ci'], False)} |",
          f"| Spearman, raw switch count vs raw disagreement count | {P['spearman_counts']:.2f} {_ci(P['spearman_counts_ci'], False)} |",
          f"| share of switches on the 10 most confusable pairs | {_pct(P['top_share_switches'])} {_ci(P['top_share_switches_ci'])} |",
          f"| share of lasting moves on them | {_pct(P['top_share_lasting'])} {_ci(P['top_share_lasting_ci'])} |",
          f"| share of detours on them | {_pct(P['top_share_detours'])} {_ci(P['top_share_detours_ci'])} |",
          f"| share of disagreements on them | {_pct(P['top_share_disagreements'])} |",
          f"| share expected if switch endpoints were independent draws by area frequency | {_pct(P['top_share_expected_independent_common_areas'])} |",
          f"| detour share of switches on them / on the other pairs | {_pct(P['top_detour_share'])} / {_pct(P['rest_detour_share'])} |",
          "", f"The ten pairs: {', '.join(_title(p.split('/')[0]) + ' / ' + _title(p.split('/')[1]) for p in P['top_pairs'])}.", "",
          "A mixture bound, and why it fails. If confusion-made switches spread over pairs like disagreements do, and real "
          "switches were at least as concentrated on the top pairs as independent draws, the confusion share of switches "
          "would be at most (switch share - independent share) / (disagreement share - independent share). The bound "
          "depends on how many pairs one takes:", "",
          "| top-k confusable pairs | disagreement share | switch share | independent share | bound, switches [95% CI] | lasting | detours |",
          "|---|---|---|---|---|---|---|"]
    for k in (5, 10, 20):
        r = mix[k]
        L.append(f"| {k} | {_pct(r['disagreement_share'])} | {_pct(r['switch_share'])} | {_pct(r['expected_independent'])} | "
                 f"{_pct(r['switch_confusion_bound'], 0)} {_ci(r['switch_confusion_bound_ci'], d=0)} | "
                 f"{_pct(r['lasting_confusion_bound'], 0)} | {_pct(r['detour_confusion_bound'], 0)} |")
    L += ["", "The swing from about 1% (top 5) to about 65% (top 20) shows that its premise is false: the most confused "
          "pairs (linear algebra / associative rings, logic / computer science, logic / combinatorics) are not where "
          "switches are. Disagreement between two judges measures one-sided code preference, not the joint flips that "
          "a spurious consensus switch needs. The bound is reported for completeness and not used.", ""]

    # 3
    if T:
        L += ["## 3. Cross-family check", "",
              f"Third judges labelled the steps of {T['proofs']} of the same proofs ({T['moves']:,} judge-move pairs, "
              f"{T['switches']} at Claude switches). Columns: 'switches', the third judge's two labels differ; 'both areas', "
              "it gives exactly the Claude source and destination; 'within 2 steps', it gives the source area at one of "
              "the move's source step or the two consensus steps before it, and the destination area at the destination "
              "step or one of the two after (a timing-tolerant replication); 'source' and 'destination', per-step "
              "agreement. Pooled rows resample proofs; per-judge rows use Wilson intervals, which ignore the clustering "
              "of switches in proofs and are too narrow.", "",
              "| judge | Claude move | n | third judge switches | both areas | within 2 steps | source | destination |",
              "|---|---|---|---|---|---|---|---|"]
        for r in third.itertuples(index=False):
            flag = " (small)" if r.moves < 30 else ""
            L.append(f"| {r.judge} | {r.kind} | {r.moves}{flag} | {_pct(r.t_switch)} {_ci(r.t_switch_ci)} | "
                     f"{_pct(r.t_both)} {_ci(r.t_both_ci)} | {_pct(r.t_window)} | {_pct(r.t_src)} | {_pct(r.t_dst)} |")
        L += ["", "Confidence is the smaller of the two steps' mean Claude confidence. 'Confusable' uses the pair "
              "confusability of section 2.", "",
              "Replication relative to stays (a lower bound on the share not specific to Claude):", "",
              "| switches | n | ratio [95% CI] |", "|---|---|---|"]
        for key, nm in (("replication_bound", "all"), ("replication_bound_window", "all, within 2 steps"),
                        ("replication_bound_lasting_move", "lasting moves"), ("replication_bound_detour", "detours"),
                        ("replication_bound_confident", "both steps confidence 0.7+")):
            b = T[key]
            flag = " (small)" if b["n"] < 30 else ""
            L.append(f"| {nm} | {b['n']}{flag} | {_pct(b['point'], 0)} {_ci(b['ci'], d=0)} |")
        L += ["", "The bound assumes an invented switch never gets both areas from the third judge. If the third judge "
              "shares the difficulty (the goal mixes two fields for any reader), the ratio is the share of switches "
              "not specific to Claude, not of switches that are unambiguous.", "",
              "Switch propensity on the same steps (share of consecutive labelled steps whose code changes):", "",
              "| third judge | proofs | steps | third judge | Haiku | Sonnet | replication ratio (switches / stays) |",
              "|---|---|---|---|---|---|---|"]
        for r in T["propensity"]:
            rr = _row(third, "switch", r["judge"])["t_both"] / _row(third, "stay", r["judge"])["t_both"]
            L.append(f"| {r['judge']} | {r['proofs']} | {r['steps']:,} | {_pct(r['third_switch_rate'])} | "
                     f"{_pct(r['haiku_switch_rate'])} | {_pct(r['sonnet_switch_rate'])} | {rr:.2f} |")
        L += ["", "Within-family reference: at Haiku's own switches (raw consecutive steps), the share where Sonnet, or "
              "the third judge, gives both of Haiku's areas (Wilson):", "",
              "| proofs of | Haiku switches | Sonnet gives both | at Haiku stays | ratio | third judge gives both | at Haiku stays | ratio |",
              "|---|---|---|---|---|---|---|---|"]
        for r in T["within_family"]:
            L.append(f"| {r['judge']} | {r['haiku_switches']} | {_pct(r['sonnet_gives_both'])} {_ci(r['sonnet_ci'])} | "
                     f"{_pct(r['sonnet_both_at_stays'])} | {r['sonnet_gives_both'] / r['sonnet_both_at_stays']:.2f} | "
                     f"{_pct(r['third_gives_both'])} {_ci(r['third_ci'])} | {_pct(r['third_both_at_stays'])} | "
                     f"{r['third_gives_both'] / r['third_both_at_stays']:.2f} |")
        L += ["", "Proof level, on consensus steps the third judge also labelled ('switching' = 2+ areas; Wilson):", "",
              "| third judge | proofs | Claude switching | third switching | same verdict | third switches, given Claude does | Claude switches, given third does |",
              "|---|---|---|---|---|---|---|"]
        for r in T["proof_level"]:
            L.append(f"| {r['judge']} | {r['proofs']} | {_pct(r['claude_switching'])} | {_pct(r['third_switching'])} | "
                     f"{_pct(r['agree'])} | {_pct(r['third_given_claude'])} {_ci(r['third_given_claude_ci'])} | "
                     f"{_pct(r['claude_given_third'])} {_ci(r['claude_given_third_ci'])} (n={r['claude_given_third_n']}) |")
        L += ["", f"Of the {T['third_switches_on_consensus_moves']} third-judge switches on consensus moves, "
              f"{_pct(T['share_of_third_switches_claude_also_switches'])} {_ci(T['share_of_third_switches_claude_also_switches_ci'])} "
              f"are Claude switches too (base rate {_pct(T['claude_switch_rate_on_these_moves'])}).", "",
              "Most frequent Claude switch pairs in this sample (judge-switch pairs; few proofs each, so read as anecdote):", "",
              "| pair | n | proofs | both areas | third judge switches |", "|---|---|---|---|---|"]
        for r in T["pairs"]:
            a, b = r["pair"].split("/")
            L.append(f"| {_title(a)} / {_title(b)} | {r['switches']} | {r['proofs']} | {_pct(r['replicated'])} | {_pct(r['third_switches'])} |")
        L.append("")

    # 4
    L += ["## 4. Where disagreement sits", "",
          "A move's gap is the run of labelled steps between its two consensus steps; every step in it is a "
          "disagreement. 'Near' is the disagreement rate over the three labelled steps before the source step and the "
          "three after the destination step.", "",
          "| move | moves | gap holds a disagreement [95% CI] | disagreement near the move [95% CI] |",
          "|---|---|---|---|"]
    for kn, g in Q["gap"].items():
        L.append(f"| {kn} | {g['moves']:,} | {_pct(g['share_with_disagreement_gap'])} {_ci(g['ci'])} | "
                 f"{_pct(Q['near3'][kn]['disagreement'])} {_ci(Q['near3'][kn]['ci'])} |")
    L += ["", f"Lasting moves minus detours: gap {100 * Q['gap_lasting_minus_detour']['point']:+.1f} points "
          f"{_ci(Q['gap_lasting_minus_detour']['ci'])}, near {100 * Q['near3_lasting_minus_detour']['point']:+.1f} "
          f"points {_ci(Q['near3_lasting_minus_detour']['ci'])}.", "",
          "Disagreement rate by labelled position (before k: the k-th labelled step before the source step; after k: "
          "after the destination step):", "",
          "| move | " + " | ".join(pos["offset"].unique()) + " |", "|---|" + "---|" * pos["offset"].nunique()]
    for kn, g in pos.groupby("kind", sort=False):
        L.append(f"| {kn} | " + " | ".join(_pct(v) for v in g["disagreement"]) + " |")
    L += ["", "Every profile dips next to the move because the anchors are agreed steps and neighbouring steps resemble "
          "each other. Against that, switches carry a near-constant excess over stays at every distance: they "
          "happen inside stretches of the proof that the judges find ambiguous, not beside a single confused step. "
          "Lasting moves are followed by the most disagreement (rising to the fifth step after), consistent with the "
          "proof working on goals that are less typical of any one field after it leaves for good (speculative).", "",
          "Mean judge confidence (average of the two judges, 0 to 1) at the two ends of a move:", "",
          "| move | n | source | destination [95% CI] |", "|---|---|---|---|"]
    for kn in ("stay", "switch", "lasting move", "detour"):
        c = C[kn]
        L.append(f"| {kn} | {c['moves']:,} | {c['source']:.3f} | {c['destination']:.3f} {_ci(c['destination_ci'], False)} |")
    dm = C["destination_switch_minus_stay_same_area"]
    L += ["", f"Within the same destination area, confidence at a switch's destination minus that at a stay's: "
          f"{dm['point']:+.3f} {_ci(dm['ci'], False)}. The judges know these steps are harder.", ""]

    # 5
    L += ["## 5. Hard areas", "",
          "Areas with 200+ consensus steps, hardest first. Specific agreement is 2 x (steps both label A) / (steps "
          "Haiku labels A + steps Sonnet labels A): 1 means the judges never split on A. Destination rate is consensus "
          "switches into A per consensus step in A; leave rate is the share of moves from A that switch.", "",
          "| area | consensus steps | specific agreement | confidence (Haiku / Sonnet) | most confused with (share of its disagreements) | destination rate | leave rate |",
          "|---|---|---|---|---|---|---|"]
    for r in areas.itertuples(index=False):
        L.append(f"| {r.name} | {r.consensus_steps:,} | {r.specific_agreement:.2f} | {r.haiku_confidence:.2f} / "
                 f"{r.sonnet_confidence:.2f} | {r.most_confused_with} ({_pct(r.most_confused_share, 0)}) | "
                 f"{_pct(r.destination_rate)} | {_pct(r.leave_rate)} |")
    L += ["", f"Across {A['areas']} areas, Spearman of specific agreement with destination rate "
          f"{A['spearman_agreement_vs_destination_rate']:.2f} {_ci(A['spearman_agreement_vs_destination_rate_ci'], False)}, "
          f"with leave rate {A['spearman_agreement_vs_leave_rate']:.2f} {_ci(A['spearman_agreement_vs_leave_rate_ci'], False)}; "
          f"consensus confidence with destination rate {A['spearman_confidence_vs_destination_rate']:.2f}. The harder an "
          "area is to label, the more often proofs switch into and out of it. The hardest areas are of two kinds: "
          "fallback codes (03 logic, 16 associative rings) that one judge uses for generic goals and that are switch "
          "destinations at or below the typical rate, and small analysis areas that border a large one (33 special functions, 40 sequences "
          "and series, 52 convex geometry, 46 functional analysis, all most confused with 26 real functions or 30 "
          "complex functions) that are frequent destinations. The second kind is where switch counts are least "
          "trustworthy. The easiest are 18 category theory, 17 nonassociative rings and 28 measure and integration, the "
          "first two also the least likely to be left.", ""]
    L += ["## Command", "", "The third-judge and gold-set labels live on the `archive/mac-results` tag; copy them into the working "
          "tree (not committed) first, for example "
          "`git show archive/mac-results:results/pilot3/judge/nim/<judge>/labels.parquet > results/pilot3/judge/nim/<judge>/labels.parquet` "
          "for each of the three judges, and the same for `results/gold/api/labels.parquet` and the five "
          "`results/gold/nim/<provider>/<model>/labels.parquet` files (Mistral Large 4 from `mistralai/mistral-large-4-1t-a52b`). Then:",
          "", "```", S["command"], "```", "", f"Total time {S['seconds']:.0f} s."]
    return "\n".join(L) + "\n"


def asymmetric_cells(dmat: pd.DataFrame, min_n: int = 100) -> tuple[int, int]:
    from scipy.stats import binomtest

    from .area_dynamics import _bh

    d = {(r.h, r.s): r.steps for r in dmat.itertuples(index=False)}
    ps = []
    seen = set()
    for (h, s), n in d.items():
        p = _pair(h, s)
        if p in seen:
            continue
        seen.add(p)
        a, b = d.get(p, 0), d.get((p[1], p[0]), 0)
        if a + b >= min_n:
            ps.append(binomtest(int(a), int(a + b), 0.5).pvalue)
    return (int((_bh(np.array(ps)) < 0.05).sum()) if ps else 0), len(ps)


# ----------------------------------------------------------------------------- figure

def figure(pairs: pd.DataFrame, third: pd.DataFrame, pos: pd.DataFrame, out: Path) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from . import style

    with style.context():
        fig, ax = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.4), layout="constrained")
        p = pairs[pairs["switches"] + pairs["disagreements"] > 0]
        ax[0].scatter(p["confusability"], p["switch_rate"], s=8, color=style.CONTEXT, marker="o", lw=0)
        tp = p[p["top_confusable"]]
        ax[0].scatter(tp["confusability"], tp["switch_rate"], s=14, color=style.HERO, marker="o", lw=0,
                      label="10 most\nconfusable")
        ax[0].set_xscale("symlog", linthresh=1e-3)
        ax[0].set_yscale("symlog", linthresh=1e-3)
        ax[0].set_xlabel("confusability")
        ax[0].set_ylabel("switch rate")
        ax[0].legend(frameon=False, loc="lower right", bbox_to_anchor=(1.0, 0.12), fontsize=7, handletextpad=0.2)
        if not third.empty:
            t = third[third["judge"] == "all third judges"].set_index("kind")
            ks = [k for k in ("stay", "lasting move", "detour, later return", "detour, immediate return") if k in t.index]
            y = np.arange(len(ks))
            v = t.loc[ks, "t_both"].to_numpy()
            ci = np.array([t.loc[k, "t_both_ci"] for k in ks])
            ax[1].barh(y, v, color=[style.CONTEXT] + [style.HERO] * (len(ks) - 1))
            ax[1].errorbar(v, y, xerr=[v - ci[:, 0], ci[:, 1] - v], fmt="none", color="black", lw=0.8)
            ax[1].set_yticks(y, [k.replace("detour, ", "detour,\n") for k in ks])
            ax[1].set_xlabel("third judge gives both areas")
            ax[1].set_xlim(0, 1)
        for kn, (c, m) in (("stay", style.ROLE["control"]), ("lasting move", style.ROLE["result"]),
                           ("detour", style.ROLE["baseline"])):
            g = pos[pos["kind"] == kn]
            x = [-int(o.split()[1]) if o.startswith("before") else int(o.split()[1]) for o in g["offset"]]
            ax[2].plot(x, g["disagreement"], marker=m, color=c, ms=3, label=kn)
        ax[2].axvline(0, **style.REFERENCE_LINE)
        ax[2].set_xlabel("labelled steps from the move")
        ax[2].set_ylabel("disagreement rate")
        ax[2].legend(frameon=False, loc="center", bbox_to_anchor=(0.56, 0.33), ncol=3, fontsize=6.5,
                     handlelength=1.2, columnspacing=0.6, handletextpad=0.3)
        style.panel_labels(ax)
        base = out / "judge_switch"
        style.save(fig, str(base))
        plt.close(fig)
    return [base.with_suffix(".pdf"), base.with_suffix(".png")]


# ----------------------------------------------------------------------------- run

def _find(paths: Sequence[str], name: str = "labels.parquet") -> list[Path]:
    out = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            out += sorted(x for x in p.rglob(name) if "bench" not in x.parts)
            out += sorted(x for x in p.rglob("*.parquet") if x.name != name and "bench" not in x.parts
                          and x.parent == p)
        elif p.exists():
            out.append(p)
    return out


def run(labels: pd.DataFrame, third: pd.DataFrame | None = None, gold: pd.DataFrame | None = None,
        gold_labels: pd.DataFrame | None = None, n_boot: int = 1000, seed: int = 0,
        min_pair_steps: int = 300, min_area_steps: int = 200) -> dict:
    w = wide_labels(labels)
    mv = moves(w)
    boot = Boot(sorted(w["proof_id"].unique()), n_boot, seed)
    S: dict = {"data": {"proofs": int(w["proof_id"].nunique()), "steps": int(len(w)),
                        "disagreement_share": float(1 - w["agree"].mean()), "moves": int(len(mv)),
                        "switches": int(mv["switch"].sum()), "lasting": int((mv["kind"] == "lasting").sum()),
                        "detours": int((mv["kind"] == "detour").sum()),
                        "immediate_returns": int(mv["immediate_return"].sum())}}
    dmat = disagreement_matrix(w)
    sig, tested = asymmetric_cells(dmat)
    top15 = dmat.head(15)
    S["confusion"] = {"asymmetric_cells": sig, "asymmetric_tested": tested,
                      "logic_on_haiku_side_of_top15": int((top15["h"] == "03").sum()),
                      "logic_on_sonnet_side_of_top15": int((top15["s"] == "03").sum())}
    S["pairs"], pairs = pair_analysis(w, mv, boot, min_steps=min_pair_steps)
    tab = pd.DataFrame()
    if third is not None and len(third):
        tab, S["third"] = third_judge(w, mv, third, pairs, n_boot, seed)
    pos, S["positions"] = positions(w, mv, boot)
    S["confidence"] = endpoint_confidence(w, mv, boot)
    areas, S["areas"] = area_table(w, mv, boot, min_steps=min_area_steps)
    gacc, gcells = pd.DataFrame(columns=["judge", "problems", "accuracy", "ci"]), pd.DataFrame()
    if gold is not None and gold_labels is not None and len(gold_labels):
        gacc, gcells = gold_confusions(gold, gold_labels)
        S["gold"] = gacc.to_dict(orient="records")
    return dict(summary=S, pairs=pairs, dmat=dmat, gacc=gacc, gcells=gcells, third=tab, pos=pos, areas=areas)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    return o


def write(res: dict, out: Path, figures: bool = True) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    S = res["summary"]
    files = [out / "REPORT.md", out / "summary.json"]
    (out / "REPORT.md").write_text(render(S, res["pairs"], res["dmat"], res["gacc"], res["gcells"], res["third"],
                                          res["pos"], res["areas"]))
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    res["pairs"].drop(columns=["pair_name"]).to_csv(out / "pairs.csv", index=False, float_format="%.5g")
    res["dmat"].to_csv(out / "disagreement_matrix.csv", index=False)
    if not res["gcells"].empty:
        res["gcells"].to_csv(out / "gold_confusions.csv", index=False)
    if not res["third"].empty:
        res["third"].to_csv(out / "third_judge.csv", index=False, float_format="%.5g")
    res["pos"].to_csv(out / "positions.csv", index=False, float_format="%.5g")
    res["areas"].to_csv(out / "areas.csv", index=False, float_format="%.5g")
    files += [out / f for f in ("pairs.csv", "disagreement_matrix.csv", "positions.csv", "areas.csv")]
    if figures:
        try:
            files += figure(res["pairs"], res["third"], res["pos"], out)
        except ImportError as e:  # seaborn missing
            print(f"figure skipped: {e}")
    return files


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--third", nargs="*", default=["data/repro/pilot_judge_nim"],
                    help="third-judge label files or folders (labels.parquet); none with an empty --third")
    ap.add_argument("--gold", default="data/gold/msc_gold.csv")
    ap.add_argument("--gold-labels", nargs="*", default=["data/repro/gold"], help="gold-set label files or folders")
    ap.add_argument("--out", default="results/robustness/judge_switch")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-figure", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.time()
    labels = pd.read_parquet(a.labels)
    third = pd.concat([pd.read_parquet(p) for p in _find(a.third)], ignore_index=True) if _find(a.third) else None
    gl = [pd.read_parquet(p) for p in _find(a.gold_labels)]
    gold_labels = pd.concat([g[["proof_id", "step", "judge", "msc"]] for g in gl], ignore_index=True) if gl else None
    gold = pd.read_csv(a.gold, dtype=str, keep_default_na=False) if Path(a.gold).exists() else None
    res = run(labels, third, gold, gold_labels, a.n_boot, a.seed)
    res["summary"]["inputs"] = {"labels": a.labels, "third": a.third, "gold": a.gold, "gold_labels": a.gold_labels}
    res["summary"]["command"] = "python -m markov_lean.judge_switch " + " ".join(argv or __import__("sys").argv[1:])
    res["summary"]["seconds"] = time.time() - t0
    for f in write(res, Path(a.out), figures=not a.no_figure):
        print(f)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

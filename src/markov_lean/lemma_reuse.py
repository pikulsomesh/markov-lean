"""Lemma reuse and Mathlib's history: are cross-area lemmas reused more, and did proofs move more as Mathlib grew?

    python -m markov_lean.lemma_reuse --premise data/repro/premise_labels.parquet \\
        --labels data/repro/pilot_judge_labels.parquet --steps data/repro/pilot_steps.parquet \\
        --mathlib data/repro/mathlib_files.csv.gz --out results/robustness/lemma_reuse \\
        --figures-dir paper/figures

No API call and no download (the Mathlib metadata is the saved table of :mod:`markov_lean.mathlib_meta`); a few
minutes on a 4-vCPU cloud machine, most of it the goal-similarity matrices of the matched ratio.

**Terms.**  A *lemma* here is any Mathlib theorem LeanDojo Benchmark 4 traced with a tactic proof (61,540 names;
term-mode proofs are not traced, so a lemma proved in term mode is never in this universe).  A *citation* is a
lemma name written in a tactic's text and placed exactly (tier ``exact`` or ``namespace_open`` of
:class:`markov_lean.premise_areas.Resolver`); a citation of a theorem inside its own proof is dropped.
A lemma's *reuse* is the number of other traced proofs that cite it.  This undercounts Mathlib's real use (lemmas
used silently by ``simp`` or by term-mode proofs are not seen), so reuse is a lower bound read the same way for
every lemma.  A step's *area* is the two Claude judges' consensus MSC 2020 top-level code; a *switch* is a change
of area between consecutive labelled steps of one proof; a *lasting move* and a *detour* are as in
:mod:`markov_lean.lemma_kinds` (a detour returns to the area it left later in the proof).  *Plumbing* is the
broad definition of :func:`markov_lean.lemma_kinds.citation_plumbing` (casts, scalar actions, algebra maps, basic
identities, logic, glue folders).

**Analyses** (95% percentile intervals; bootstraps resample whole files for lemma-level comparisons and whole
proofs for step-level ones):

1. ``reuse``: does a lemma whose own proof switches area get reused more than one whose proof stays in one area?
   Two exposures: the judges' labels (the pilot's 7,926 consensus-labelled proofs) and, judge-free, the areas of
   the lemmas each step cites (every traced proof with two or more premise-labelled steps).  The effect is a rate
   ratio of mean reuse, raw and *within file*: strata are file x proof-length bin, the comparison is standardised
   to the crossing lemmas (sum over strata of n_cross times the single-area mean), so file, folder, file age and
   import depth are held fixed by construction.  Also the share of lemmas cited at least once (a risk
   difference) and reuse from other files only.
2. ``cited_at_switches``: among the pilot's labelled moves, the share of citations made at a switch, by how much
   the cited lemma is reused across the corpus, plumbing and other lemmas apart; and the ratio of the geometric
   mean reuse of lemmas cited at switches to that at stays.
3. ``bridges``: non-plumbing lemmas cited from proofs in many areas (the area of the citing proof's file), the
   lemmas cited at the pilot's switches among them, and the area-to-area citation flow (the share of each area's
   lemma citations that come from proofs filed in another area).
4. ``history``: the within-proof matched ratio of :mod:`markov_lean.confound` (the paper's headline: all three
   similarity measures, ``all3`` cells), the adjacent
   switch rate and the detour share of switches, by when the proof's file was first written (copyright year),
   by its depth in Mathlib's import graph and by how many files depend on it; the top-minus-bottom group
   difference with a proof bootstrap.  The judge-free premise switch rate of every traced proof by the same
   groups, standardised to one proof-length mix.

Outputs in ``--out``: ``summary.json``, ``REPORT.md``, ``lemmas.csv.gz`` (one row per lemma), ``bridges.csv``,
``area_flow.csv``, ``history.csv``; figures ``lemma_reuse.{pdf,png}`` and ``library_history.{pdf,png}`` in
``--figures-dir`` with grayscale and deuteranopia previews in ``--out``.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .bridges import judge_areas
from .context_free import interval, proof_bootstrap
from .lemma_kinds import move_kinds, plumbing_category
from .premise_areas import AreaMap, Resolver, build_index

KEY = ["proof_id", "step"]
STRICT = ("exact", "namespace_open")
PILOT_LEN_BINS = (1, 9, 13, 21, 10 ** 6)            # labelled steps: 1-8, 9-12, 13-20, 21+
PREMISE_LEN_BINS = (2, 4, 8, 16, 10 ** 6)           # premise-labelled steps: 2-3, 4-7, 8-15, 16+
REUSE_BINS = (0, 1, 2, 5, 20, 100, 10 ** 9)         # other citing proofs: 0, 1, 2-4, 5-19, 20-99, 100+
REUSE_NAMES = ("0", "1", "2-4", "5-19", "20-99", "100+")
YEAR_BINS = (0, 2019, 2021, 2023, 10 ** 4)          # copyright year: <=2018, 2019-20, 2021-22, 2023-24
YEAR_NAMES = ("2018 or earlier", "2019-2020", "2021-2022", "2023-2024")

DEFAULT_PREMISE = "data/repro/premise_labels.parquet"
DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_MATHLIB = "data/repro/mathlib_files.csv.gz"
DEFAULT_OUT = "results/robustness/lemma_reuse"
DEFAULT_FIGURES = "paper/figures"


# ----------------------------------------------------------------------------- citations


def resolve_citations(prem: pd.DataFrame, amap: AreaMap | None = None) -> tuple[pd.DataFrame, dict]:
    """One row per exactly placed citation: citing proof, step, file; cited lemma (full name) and its file.

    The full name is the indexed name the resolver matched (own namespaces first, then the name as written), the
    same identity :func:`markov_lean.bridge_lemmas.canonical` gives exact and own-namespace names.  Citations of
    the theorem being proved are dropped.
    """
    amap = amap or AreaMap.load()
    idx = build_index([prem])
    res = Resolver(idx, amap)
    rows: dict[str, list] = defaultdict(list)
    for pid, step, thm, f, cited in zip(prem.proof_id, prem.step, prem.theorem, prem.file_path, prem.cited):
        if not isinstance(cited, str) or not cited:
            continue
        ns = str(thm).split(".")[:-1]
        for pos, n in enumerate(cited.split()):
            full = None
            for k in range(len(ns), 0, -1):
                c = ".".join(ns[:k]) + "." + n
                if c in idx:
                    full = c
                    break
            if full is None and n in idx:
                full = n
            if full is None or full == thm:
                continue
            for k, v in (("proof_id", pid), ("step", int(step)), ("pos", pos), ("theorem", thm), ("file", f),
                         ("name", n), ("lemma", full), ("lemma_file", idx[full])):
                rows[k].append(v)
    c = pd.DataFrame(rows)
    c["plumb"] = [lemma_plumbing(n, full, lf, amap) for n, full, lf in zip(c["name"], c["lemma"], c["lemma_file"])]
    return c, {"index_names": len(idx), "citations": len(c), "citing_steps": int(c[KEY].drop_duplicates().shape[0])}


def lemma_plumbing(name: str, full: str, lemma_file: str, amap: AreaMap) -> str:
    """Plumbing category as :func:`markov_lean.lemma_kinds.citation_plumbing`: name patterns, then a lemma filed
    in a glue folder or in a folder the area map gives no area."""
    c = plumbing_category(name, full)
    if not c and amap.area(lemma_file) is None:
        c = "glue_folder" if amap.area(lemma_file, glue=True) is not None else "no_area_folder"
    return c


def area_code(amap: AreaMap, path: Any) -> str:
    a = amap.area(path, glue=True) if isinstance(path, str) else None
    return a or ""


def lemma_table(prem: pd.DataFrame, cites: pd.DataFrame, amap: AreaMap) -> pd.DataFrame:
    """One row per traced theorem: file, proof length, area of its file, reuse counts and citing-area breadth."""
    th = prem.groupby("theorem", sort=False).agg(proof_id=("proof_id", "first"), file_path=("file_path", "first"),
                                                 n_steps=("step", "size")).reset_index()
    th["file_area"] = [area_code(amap, f) for f in th["file_path"]]
    c = cites.drop_duplicates(["proof_id", "lemma"])
    c = c.assign(cite_area=[area_code(amap, f) for f in c["file"]])
    c = c.merge(th[["theorem", "file_path", "file_area"]].rename(
        columns={"theorem": "lemma", "file_path": "lfile", "file_area": "larea"}), on="lemma", how="left")
    g = c.groupby("lemma")
    agg = pd.DataFrame({
        "reuse": g.size(),
        "reuse_other_file": g.apply(lambda d: int((d["file"] != d["lfile"]).sum()), include_groups=False),
        "reuse_other_area": g.apply(lambda d: int(((d["cite_area"] != d["larea"]) & (d["cite_area"] != "")).sum()),
                                    include_groups=False),
        "citing_areas": g["cite_area"].agg(lambda s: len({a for a in s if a})),
        "citing_folders": g["file"].agg(lambda s: len({str(f).split("/")[1] if "/" in str(f) else f for f in s})),
    })
    th = th.merge(agg, left_on="theorem", right_index=True, how="left")
    for k in agg.columns:
        th[k] = th[k].fillna(0).astype("int64")
    return th


# ----------------------------------------------------------------------------- exposures


def judge_sequences(labels: pd.DataFrame) -> pd.DataFrame:
    """Per pilot proof: labelled steps, switches, detours, lasting moves (consensus labels, step order)."""
    cons, _ = judge_areas(labels.assign(proof_id=labels.proof_id.astype(str),
                                        step=pd.to_numeric(labels.step).astype("int64")))
    cons = cons[cons.step >= 0].sort_values(KEY, kind="stable")
    rows = []
    for pid, g in cons.groupby("proof_id", sort=False):
        a = g["area"].astype(str).tolist()
        k = move_kinds(a)
        rows.append((pid, len(a), sum(x != y for x, y in zip(a, a[1:])), k.count("detour"), k.count("lasting"),
                     len(set(a)), a[0] != a[-1]))
    return pd.DataFrame(rows, columns=["proof_id", "n_lab", "n_switch", "n_detour", "n_lasting", "n_areas",
                                       "ends_elsewhere"])


def premise_sequences(prem: pd.DataFrame, col: str = "premise_strict") -> pd.DataFrame:
    """Per traced proof: premise-labelled steps and switches between consecutive ones (judge-free)."""
    p = prem[["proof_id", "step", col]].copy()
    p = p[p[col].fillna("").astype(str).str.len() > 0].sort_values(KEY, kind="stable")
    a = p[col].astype(str).to_numpy()
    pid = p["proof_id"].to_numpy()
    same = np.r_[False, pid[1:] == pid[:-1]]
    sw = np.r_[False, a[1:] != a[:-1]] & same
    out = pd.DataFrame({"proof_id": pid, "sw": sw, "pair": same}).groupby("proof_id", sort=False).agg(
        n_plab=("sw", "size"), n_pswitch=("sw", "sum"), n_ppairs=("pair", "sum")).reset_index()
    return out


def _bin(x: np.ndarray, edges: tuple) -> np.ndarray:
    return np.searchsorted(np.asarray(edges[1:-1]), np.asarray(x), side="right")


# ----------------------------------------------------------------------------- 1. within-file rate ratios


def standardized_ratio(y: np.ndarray, x: np.ndarray, stratum: np.ndarray, cluster: np.ndarray, W: np.ndarray | None
                       ) -> dict:
    """Mean of ``y`` among ``x`` against ``~x``, standardised to the exposed within strata.

    ``ratio = sum_s n1_s ybar1_s / sum_s n1_s ybar0_s`` and ``diff = (same) / sum_s n1_s`` over strata holding
    both groups; ``W`` is a ``(B, C)`` matrix of cluster bootstrap counts (strata nest in clusters)."""
    y, x = np.asarray(y, float), np.asarray(x, bool)
    s = pd.factorize(stratum)[0]
    S = s.max() + 1
    n1 = np.bincount(s, weights=x, minlength=S)
    n0 = np.bincount(s, weights=~x, minlength=S)
    y1 = np.bincount(s, weights=y * x, minlength=S)
    y0 = np.bincount(s, weights=y * ~x, minlength=S)
    ok = (n1 > 0) & (n0 > 0)
    num = np.where(ok, y1, 0.0)
    den = np.where(ok, n1 * np.divide(y0, n0, out=np.zeros(S), where=n0 > 0), 0.0)
    wts = np.where(ok, n1, 0.0)
    out = {"n_exposed": int(x.sum()), "n_unexposed": int((~x).sum()), "n_exposed_matched": int(wts.sum()),
           "strata_used": int(ok.sum()), "mean_exposed_matched": float(num.sum() / max(wts.sum(), 1)),
           "mean_unexposed_matched": float(den.sum() / max(wts.sum(), 1)),
           "ratio": float(num.sum() / den.sum()) if den.sum() > 0 else float("nan"),
           "diff": float((num.sum() - den.sum()) / max(wts.sum(), 1))}
    if W is not None:
        sc = np.zeros(S, np.int64)
        sc[s] = cluster
        C = W.shape[1]
        N = np.bincount(sc, weights=num, minlength=C)
        D = np.bincount(sc, weights=den, minlength=C)
        K = np.bincount(sc, weights=wts, minlength=C)
        bn, bd, bk = W @ N, W @ D, W @ K
        out["ratio_ci"] = interval(bn / np.where(bd > 0, bd, np.nan))
        out["diff_ci"] = interval((bn - bd) / np.where(bk > 0, bk, np.nan))
    return out


def raw_ratio(y: np.ndarray, x: np.ndarray, cluster: np.ndarray, W: np.ndarray | None) -> dict:
    return standardized_ratio(y, x, np.zeros(len(y), np.int64), np.zeros(len(y), np.int64),
                              None) | ({} if W is None else _raw_ci(y, x, cluster, W))


def _raw_ci(y, x, cluster, W) -> dict:
    y, x = np.asarray(y, float), np.asarray(x, bool)
    C = W.shape[1]
    a1 = W @ np.bincount(cluster, weights=y * x, minlength=C)
    n1 = W @ np.bincount(cluster, weights=x.astype(float), minlength=C)
    a0 = W @ np.bincount(cluster, weights=y * ~x, minlength=C)
    n0 = W @ np.bincount(cluster, weights=(~x).astype(float), minlength=C)
    m1, m0 = a1 / np.where(n1 > 0, n1, np.nan), a0 / np.where(n0 > 0, n0, np.nan)
    return {"ratio_ci": interval(m1 / np.where(m0 > 0, m0, np.nan)), "diff_ci": interval(m1 - m0)}


def reuse_effects(lem: pd.DataFrame, n_boot: int, seed: int) -> dict:
    """Rate ratios of reuse for crossing vs single-area lemmas, judge and premise exposures."""
    out: dict[str, Any] = {}
    files, fidx = np.unique(lem["file_path"].to_numpy(str), return_inverse=True)
    W = proof_bootstrap(len(files), n_boot, seed)
    exposures = {
        "judge_switch": ("n_lab", PILOT_LEN_BINS, lem["n_switch"] > 0, lem["n_lab"].notna() & (lem["n_lab"] >= 2)),
        "judge_detour": ("n_lab", PILOT_LEN_BINS, lem["n_detour"] > 0,
                         lem["n_lab"].notna() & (lem["n_lab"] >= 2) & ((lem["n_detour"] > 0) | (lem["n_switch"] == 0))),
        "judge_ends_elsewhere": ("n_lab", PILOT_LEN_BINS, lem["ends_elsewhere"] == True,
                                 lem["n_lab"].notna() & (lem["n_lab"] >= 2) &
                                 ((lem["ends_elsewhere"] == True) | (lem["n_switch"] == 0))),
        "premise_switch": ("n_plab", PREMISE_LEN_BINS, lem["n_pswitch"] > 0, lem["n_plab"] >= 2),
    }
    outcomes = {"reuse": lem["reuse"], "reuse_other_file": lem["reuse_other_file"],
                "reuse_other_area": lem["reuse_other_area"], "cited_any": (lem["reuse"] > 0).astype(float),
                "citing_areas": lem["citing_areas"]}
    for name, (lcol, edges, expo, keep) in exposures.items():
        keep = keep.fillna(False).to_numpy(bool)
        x = expo.fillna(False).to_numpy(bool)[keep]
        lb = _bin(lem[lcol].fillna(0).to_numpy()[keep], edges)
        strat = fidx[keep] * 10 + lb
        res = {"n": int(keep.sum()), "share_exposed": float(x.mean()) if keep.any() else float("nan")}
        for oname, y in outcomes.items():
            yv = y.to_numpy(float)[keep]
            res[oname] = {"raw": raw_ratio(yv, x, fidx[keep], W),
                          "within_file": standardized_ratio(yv, x, strat, fidx[keep], W)}
        out[name] = res
    return out


# ----------------------------------------------------------------------------- 2. cited at switches


def moves_with_citations(labels: pd.DataFrame, cites: pd.DataFrame, lem: pd.DataFrame) -> pd.DataFrame:
    """Pilot labelled moves (consecutive labelled steps), each joined to the lemmas its first step cites."""
    cons, _ = judge_areas(labels.assign(proof_id=labels.proof_id.astype(str),
                                        step=pd.to_numeric(labels.step).astype("int64")))
    cons = cons[cons.step >= 0].sort_values(KEY, kind="stable").reset_index(drop=True)
    same = np.r_[cons.proof_id.to_numpy()[1:] == cons.proof_id.to_numpy()[:-1], False]
    nxt = np.r_[cons["area"].astype(str).to_numpy()[1:], [""]]
    cons["switch"] = np.where(same, cons["area"].astype(str).to_numpy() != nxt, np.nan)
    mv = cons[same][KEY + ["switch"]].copy()
    mv["switch"] = mv["switch"].astype(bool)
    reuse = lem.set_index("theorem")["reuse"]
    c = cites.merge(mv, on=KEY, how="inner")
    c["reuse"] = c["lemma"].map(reuse).fillna(0).astype("int64")
    c["reuse_other"] = c["reuse"] - 1                       # the citing proof itself is one of the citers
    c["plumbing"] = c["plumb"].astype(str).str.len() > 0
    c["rbin"] = _bin(c["reuse_other"].clip(lower=0).to_numpy(), REUSE_BINS)
    return mv, c


def switch_share_by_reuse(mv: pd.DataFrame, c: pd.DataFrame, n_boot: int, seed: int) -> dict:
    proofs, pidx = np.unique(mv["proof_id"].to_numpy(str), return_inverse=True)
    P = len(proofs)
    W = proof_bootstrap(P, n_boot, seed)
    pmap = {p: i for i, p in enumerate(proofs)}
    cp = c["proof_id"].map(pmap).to_numpy()

    def share(mask_p: np.ndarray, y: np.ndarray, rows: np.ndarray) -> dict:
        n = np.bincount(rows[mask_p], minlength=P).astype(float)
        k = np.bincount(rows[mask_p], weights=y[mask_p].astype(float), minlength=P)
        est = float(k.sum() / max(n.sum(), 1))
        bn, bk = W @ n, W @ k
        return {"n": int(n.sum()), "share": est, "ci": interval(bk / np.where(bn > 0, bn, np.nan))}

    sw_c = c["switch"].to_numpy(bool)
    out: dict[str, Any] = {"all_moves": share(np.ones(len(mv), bool), mv["switch"].to_numpy(bool), pidx)}
    cited_steps = set(map(tuple, c[KEY].drop_duplicates().to_numpy()))
    no_cite = np.array([(p, s) not in cited_steps for p, s in zip(mv.proof_id, mv.step)])
    out["moves_citing_nothing_resolved"] = share(no_cite, mv["switch"].to_numpy(bool), pidx)
    out["by_reuse"] = []
    for plumb in (False, True):
        for b, nm in enumerate(REUSE_NAMES):
            m = (c["plumbing"].to_numpy() == plumb) & (c["rbin"].to_numpy() == b)
            out["by_reuse"].append({"plumbing": plumb, "reuse_bin": nm, **share(m, sw_c, cp)})
    # geometric mean reuse at switches vs stays, non-plumbing citations
    for plumb in (False, True):
        m = c["plumbing"].to_numpy() == plumb
        lr = np.log1p(c["reuse_other"].clip(lower=0).to_numpy(float))
        def gm(sel):
            n = np.bincount(cp[sel], minlength=P).astype(float)
            s = np.bincount(cp[sel], weights=lr[sel], minlength=P)
            return n, s
        n1, s1 = gm(m & sw_c)
        n0, s0 = gm(m & ~sw_c)
        est = math.exp(s1.sum() / max(n1.sum(), 1) - s0.sum() / max(n0.sum(), 1))
        b = np.exp((W @ s1) / (W @ n1) - (W @ s0) / (W @ n0))
        out[f"geo_reuse_ratio_{'plumbing' if plumb else 'other'}"] = {
            "ratio": est, "ci": interval(b), "n_switch": int(n1.sum()), "n_stay": int(n0.sum()),
            "geo_mean_switch": math.expm1(s1.sum() / max(n1.sum(), 1)),
            "geo_mean_stay": math.expm1(s0.sum() / max(n0.sum(), 1))}
    return out


# ----------------------------------------------------------------------------- 3. bridges and area flow


def bridge_table(lem: pd.DataFrame, c_moves: pd.DataFrame, amap: AreaMap, min_reuse: int = 10, top: int = 20
                 ) -> pd.DataFrame:
    """Non-plumbing lemmas cited from the most areas, with their switch citations in the pilot."""
    t = lem[(lem["reuse"] >= min_reuse)].copy()
    t["plumbing"] = [bool(lemma_plumbing(n.split(".")[-1], n, f, amap)) for n, f in zip(t["theorem"], t["file_path"])]
    t = t[~t["plumbing"]]
    sw = c_moves.groupby("lemma")["switch"].agg(["sum", "size"])
    t = t.merge(sw.rename(columns={"sum": "pilot_switch_cites", "size": "pilot_cites"}), left_on="theorem",
                right_index=True, how="left").fillna({"pilot_switch_cites": 0, "pilot_cites": 0})
    t["export_share"] = t["reuse_other_area"] / t["reuse"].clip(lower=1)
    t = t.sort_values(["citing_areas", "reuse_other_area", "reuse"], ascending=False)
    cols = ["theorem", "file_path", "file_area", "n_steps", "reuse", "reuse_other_area", "export_share",
            "citing_areas", "citing_folders", "pilot_cites", "pilot_switch_cites", "n_switch", "n_lab"]
    return t[cols].head(top).reset_index(drop=True)


def area_flow(cites: pd.DataFrame, amap: AreaMap) -> pd.DataFrame:
    """Citations by area of the cited lemma's file (rows) and of the citing proof's file (columns), non-plumbing."""
    c = cites[cites["plumb"].astype(str).str.len() == 0]
    a = pd.DataFrame({"from": [area_code(amap, f) for f in c["lemma_file"]],
                      "to": [area_code(amap, f) for f in c["file"]]})
    a = a[(a["from"] != "") & (a["to"] != "")]
    return pd.crosstab(a["from"], a["to"])


def flow_summary(flow: pd.DataFrame, min_cites: int = 500) -> list[dict]:
    rows = []
    for a in flow.index:
        out_tot = int(flow.loc[a].sum())
        own = int(flow.loc[a, a]) if a in flow.columns else 0
        if out_tot < min_cites:
            continue
        top = flow.loc[a].drop(a, errors="ignore").sort_values(ascending=False).head(3)
        rows.append({"area": a, "citations_of_its_lemmas": out_tot, "exported_share": 1 - own / out_tot,
                     "top_importers": [(k, int(v)) for k, v in top.items() if v > 0]})
    return sorted(rows, key=lambda r: -r["exported_share"])


# ----------------------------------------------------------------------------- 4. history and depth


def history_groups(meta: pd.DataFrame) -> pd.DataFrame:
    m = meta.copy()
    yr = m["copyright_year"].astype("float")
    m["g_year"] = np.where(yr.notna(), np.searchsorted(np.asarray(YEAR_BINS[1:-1]), yr.fillna(0), side="right"), -1)
    for col, g in (("depth", "g_depth"), ("n_dependents", "g_dependents")):
        q = m[col].rank(method="first", pct=True)
        m[g] = np.minimum((q * 3).astype(int), 2)
    return m


def history_matched(labels_path, steps_path, premise_path, meta: pd.DataFrame, n_boot: int, seed: int, log=print
                    ) -> tuple[dict, pd.DataFrame]:
    """Within-proof matched ratio and switch statistics by file history group (pilot, judge consensus)."""
    from .confound import Pairs, build_matrices, load_pilot, matched_ratio

    D = load_pilot(labels_path, steps_path, premise_path)
    st = D["steps"]
    M = build_matrices(st, log)
    pr = Pairs(st, st.consensus.to_numpy(object), M)
    W = proof_bootstrap(pr.P, n_boot, seed)
    r = matched_ratio(pr.switch, pr.lag, pr.cells("all3"), pr.proof, pr.P, W=W)   # the paper's headline cells
    A, N, F, _ = r["_per_proof"]
    adj = pr.lag == 1
    nsw = np.bincount(pr.proof[adj], weights=pr.switch[adj].astype(float), minlength=pr.P)
    nadj = np.bincount(pr.proof[adj], minlength=pr.P).astype(float)
    seqs = judge_sequences(pd.read_parquet(labels_path)).set_index("proof_id")
    pf = st.drop_duplicates("proof_id").set_index("proof_id")["file_path"]
    files = pf.reindex(pr.proof_ids).to_numpy(str)
    g = history_groups(meta).set_index("file_path")
    det = seqs["n_detour"].reindex(pr.proof_ids).fillna(0).to_numpy(float)
    las = seqs["n_lasting"].reindex(pr.proof_ids).fillna(0).to_numpy(float)
    out: dict[str, Any] = {"headline": {k: r[k] for k in ("ratio_wp", "ratio_wp_ci", "n_proofs_matched")},
                           "proofs": int(pr.P), "proofs_with_file_meta": int(pd.Series(files).isin(g.index).sum())}
    rows = []
    for gcol, names in (("g_year", YEAR_NAMES), ("g_depth", ("shallow", "middle", "deep")),
                        ("g_dependents", ("few dependents", "middle", "many dependents"))):
        gv = g[gcol].reindex(files).fillna(-1).to_numpy(int)
        rr = []
        for k, nm in enumerate(names):
            m = (gv == k).astype(float)
            def stat(w):
                a, f = w @ (A * m), w @ (F * m)
                return a / np.where(f > 0, f, np.nan)
            ratio = float((A * m).sum() / (F * m).sum()) if (F * m).sum() > 0 else float("nan")
            swr = float((nsw * m).sum() / max((nadj * m).sum(), 1))
            dshare = float((det * m).sum() / max(((det + las) * m).sum(), 1))
            bs = W @ (nsw * m) / np.where(W @ (nadj * m) > 0, W @ (nadj * m), np.nan)
            bd = W @ (det * m) / np.where(W @ ((det + las) * m) > 0, W @ ((det + las) * m), np.nan)
            row = {"grouping": gcol[2:], "group": nm, "proofs": int(m.sum()), "ratio_wp": ratio,
                   "ratio_wp_ci": interval(stat(W)), "adjacent_switch_rate": swr, "switch_rate_ci": interval(bs),
                   "detour_share": dshare, "detour_share_ci": interval(bd), "_m": m}
            rr.append(row)
        lo, hi = rr[0]["_m"], rr[-1]["_m"]
        def dif(w, num, den):
            a = (w @ (num * hi)) / (w @ (den * hi))
            b = (w @ (num * lo)) / (w @ (den * lo))
            return a - b
        out[gcol[2:] + "_top_minus_bottom"] = {
            "ratio_wp": rr[-1]["ratio_wp"] - rr[0]["ratio_wp"], "ratio_wp_ci": interval(dif(W, A, F)),
            "switch_rate": rr[-1]["adjacent_switch_rate"] - rr[0]["adjacent_switch_rate"],
            "switch_rate_ci": interval(dif(W, nsw, nadj)),
            "detour_share": rr[-1]["detour_share"] - rr[0]["detour_share"],
            "detour_share_ci": interval(dif(W, det, det + las))}
        for x in rr:
            x.pop("_m")
        rows += rr
    # year groups with the depth mix held fixed: the switch rate standardised to all proofs' depth terciles
    yv = g["g_year"].reindex(files).fillna(-1).to_numpy(int)
    dv = g["g_depth"].reindex(files).fillna(-1).to_numpy(int)
    mix = np.bincount(dv[dv >= 0], minlength=3).astype(float)
    mix /= mix.sum()
    adj_rows = []
    for k, nm in enumerate(YEAR_NAMES):
        def rate(w):
            tot = 0.0
            for d in range(3):
                m = ((yv == k) & (dv == d)).astype(float)
                tot = tot + mix[d] * (w @ (nsw * m)) / np.where(w @ (nadj * m) > 0, w @ (nadj * m), np.nan)
            return tot
        adj_rows.append({"group": nm, "proofs": int((yv == k).sum()),
                         "adjacent_switch_rate": float(np.atleast_1d(rate(np.ones((1, pr.P))))[0]),
                         "switch_rate_ci": interval(rate(W))})
    out["year_depth_adjusted"] = adj_rows
    return out, pd.DataFrame(rows)


def history_premise(prem: pd.DataFrame, meta: pd.DataFrame, n_boot: int, seed: int) -> pd.DataFrame:
    """Judge-free: premise switch rate of every traced proof by history group, standardised to one mix.

    The mix is the all-proof distribution of premise-labelled length bins (and, for the ``year | depth`` rows, of
    length bin x import-depth tercile), so a group's rate is what it would be with every group's length (and
    depth) mix.
    """
    ps = premise_sequences(prem)
    ps = ps[ps["n_ppairs"] > 0].reset_index(drop=True)
    f = prem.drop_duplicates("proof_id").set_index("proof_id")["file_path"]
    ps["file_path"] = ps["proof_id"].map(f)
    g = history_groups(meta).set_index("file_path")
    lb = _bin(ps["n_plab"].to_numpy(), PREMISE_LEN_BINS)
    dg = g["g_depth"].reindex(ps["file_path"]).fillna(-1).to_numpy(int)
    have = dg >= 0
    P = len(ps)
    W = proof_bootstrap(P, n_boot, seed)
    nsw, npair = ps["n_pswitch"].to_numpy(float), ps["n_ppairs"].to_numpy(float)
    rows = []
    for gcol, names, adjust in (("g_year", YEAR_NAMES, None), ("g_depth", ("shallow", "middle", "deep"), None),
                                ("g_dependents", ("few dependents", "middle", "many dependents"), None),
                                ("g_year", YEAR_NAMES, "depth")):
        strata = lb * 3 + np.maximum(dg, 0) if adjust else lb
        S = int(strata.max()) + 1
        mix = np.bincount(strata[have], minlength=S).astype(float)
        mix /= mix.sum()
        gv = g[gcol].reindex(ps["file_path"]).fillna(-1).to_numpy(int)
        for k, nm in enumerate(names):
            m = (gv == k) & have

            def rate(w):
                tot, wsum = 0.0, 0.0
                for b in range(S):
                    sel = (m & (strata == b)).astype(float)
                    if not sel.any() or mix[b] == 0:
                        continue
                    num, den = w @ (nsw * sel), w @ (npair * sel)
                    tot = tot + mix[b] * num / np.where(den > 0, den, np.nan)
                    wsum += mix[b]
                return tot / wsum
            est = float(np.atleast_1d(rate(np.ones((1, P))))[0])
            rows.append({"grouping": gcol[2:] + (f" | {adjust}" if adjust else ""), "group": nm, "proofs": int(m.sum()),
                         "premise_switch_rate": est, "ci": interval(rate(W))})
    return pd.DataFrame(rows)


def reuse_by_history(lem: pd.DataFrame, meta: pd.DataFrame) -> pd.DataFrame:
    g = history_groups(meta).set_index("file_path")
    t = lem.copy()
    rows = []
    for gcol, names in (("g_year", YEAR_NAMES), ("g_depth", ("shallow", "middle", "deep")),
                        ("g_dependents", ("few dependents", "middle", "many dependents"))):
        gv = g[gcol].reindex(t["file_path"]).fillna(-1).to_numpy(int)
        for k, nm in enumerate(names):
            d = t[gv == k]
            rows.append({"grouping": gcol[2:], "group": nm, "lemmas": len(d), "mean_reuse": float(d["reuse"].mean()),
                         "cited_any": float((d["reuse"] > 0).mean()),
                         "export_share": float(d["reuse_other_area"].sum() / max(d["reuse"].sum(), 1))})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- figures


def _forest(ax, rows: list[tuple[str, float, list, str]], ref: float, xlabel: str, log: bool = True):
    from . import style
    y = np.arange(len(rows))[::-1]
    for yi, (lab, est, ci, role) in zip(y, rows):
        col, mk = style.ROLE[role]
        ax.errorbar(est, yi, xerr=[[est - ci[0]], [ci[1] - est]], fmt=mk, color=col, ms=4.5, capsize=2, lw=1.2)
    if ref is not None:
        ax.axvline(ref, **style.REFERENCE_LINE)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows])
    if log:
        ax.set_xscale("log")
        from matplotlib.ticker import FuncFormatter, LogLocator
        ax.xaxis.set_major_locator(LogLocator(subs=(1.0, 2.0, 5.0)))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        ax.xaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
    ax.set_xlabel(xlabel)


def draw_reuse(S: dict):
    import matplotlib.pyplot as plt

    from . import style
    R = S["reuse"]
    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.7), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.0, 1.15]})
        rows = []
        for key, lab in (("judge_switch", "Judges: any switch"), ("judge_detour", "Judges: a detour"),
                         ("judge_ends_elsewhere", "Judges: ends elsewhere"),
                         ("premise_switch", "Cited lemmas: any switch")):
            w = R[key]["reuse"]["within_file"]
            rows.append((lab, w["ratio"], w["ratio_ci"], "result" if key.startswith("judge") else "baseline"))
        _forest(axes[0], rows, 1.0, "Reuse ratio, crossing / one-area\n(within file)")
        if axes[0].get_xscale() == "log":
            from matplotlib.ticker import FixedLocator, NullLocator
            axes[0].xaxis.set_major_locator(FixedLocator([0.8, 1.0, 1.25]))
            axes[0].xaxis.set_minor_locator(NullLocator())
            axes[0].xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}"))
        ax = axes[1]
        br = pd.DataFrame(S["cited_at_switches"]["by_reuse"])
        x = np.arange(len(REUSE_NAMES))
        for plumb, role, lab, dx in ((False, "result", "Other lemmas", -0.08), (True, "context", "Plumbing", 0.08)):
            d = br[br.plumbing == plumb]
            col, mk = style.ROLE[role]
            ci = np.array(d["ci"].tolist())
            ax.errorbar(x + dx, d["share"], yerr=[d["share"] - ci[:, 0], ci[:, 1] - d["share"]], fmt=mk + "-",
                        color=col, ms=4, capsize=2, lw=1.2, label=lab)
        base = S["cited_at_switches"]["all_moves"]["share"]
        ax.axhline(base, label="All citations", **style.REFERENCE_LINE)
        ax.set_xticks(x)
        ax.set_xticklabels(REUSE_NAMES)
        ax.set_xlabel("Other proofs citing the lemma")
        ax.set_ylabel("Share of citations at a switch")
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
        ax.legend(frameon=False, loc="upper left")
        style.panel_labels(axes, xs=[-0.62, -0.16])
    return fig


def draw_history(S: dict):
    import matplotlib.pyplot as plt

    from . import style
    H = pd.DataFrame(S["history"]["groups"])
    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.9), layout="constrained")
        labels = {"year": "Written", "depth": "Import depth", "dependents": "Dependents"}
        for ax, col, cicol, xl, ref, log in (
                (axes[0], "ratio_wp", "ratio_wp_ci", "Within-proof matched ratio", S["history"]["headline"]["ratio_wp"],
                 False),
                (axes[1], "adjacent_switch_rate", "switch_rate_ci", "Adjacent switch rate", None, False)):
            rows = []
            for _, r in H.iterrows():
                role = {"year": "result", "depth": "baseline", "dependents": "control"}[r["grouping"]]
                rows.append((f"{labels[r['grouping']]}: {r['group']}", r[col], r[cicol], role))
            _forest(ax, rows, ref, xl, log=log)
            if ax is axes[1]:
                ax.set_yticklabels([])
                ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
        style.panel_labels(axes, xs=[-0.75, -0.06])
    return fig


# ----------------------------------------------------------------------------- report


def _f(x, d=2, sign=False):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def _ci(c, d=2, pct=False):
    if not c or any(v is None or (isinstance(v, float) and math.isnan(v)) for v in c):
        return "[n/a]"
    return f"[{c[0]:.{d}%}, {c[1]:.{d}%}]" if pct else f"[{c[0]:.{d}f}, {c[1]:.{d}f}]"


def render(S: dict, bridges: pd.DataFrame) -> str:
    R = S["reuse"]
    L = ["# Lemma reuse and Mathlib history", "", S["inputs"], "",
         "Every interval is a 95% percentile bootstrap interval (files for lemma comparisons, proofs for step and "
         "proof comparisons). Effect sizes, no tests.", "",
         "## 1. Are lemmas whose proofs switch area reused more?", "",
         "Reuse = other traced proofs citing the lemma. Within file = strata of file x proof-length bin, "
         "standardised to the crossing lemmas.", "",
         "| exposure | lemmas | crossing share | outcome | raw ratio [CI] | within-file ratio [CI] | within-file "
         "difference [CI] |", "|---|---|---|---|---|---|---|"]
    names = {"judge_switch": "judges: any switch (vs none)", "judge_detour": "judges: a detour (vs no switch)",
             "judge_ends_elsewhere": "judges: ends in another area (vs no switch)",
             "premise_switch": "cited-lemma areas: any switch (vs none)"}
    for k, nm in names.items():
        for o in ("reuse", "reuse_other_file", "reuse_other_area", "cited_any", "citing_areas"):
            r, w = R[k][o]["raw"], R[k][o]["within_file"]
            L.append(f"| {nm} | {R[k]['n']} | {R[k]['share_exposed']:.1%} | {o} | {_f(r['ratio'])} {_ci(r['ratio_ci'])}"
                     f" | {_f(w['ratio'])} {_ci(w['ratio_ci'])} | {_f(w['diff'], 3, True)} {_ci(w['diff_ci'], 3)} |")
    C = S["cited_at_switches"]
    L += ["", "## 2. Are lemmas cited at switches more reused?", "",
          f"Switch share of all pilot labelled moves: {C['all_moves']['share']:.1%} {_ci(C['all_moves']['ci'], 1, True)};"
          f" of moves citing no resolved lemma: {C['moves_citing_nothing_resolved']['share']:.1%} "
          f"{_ci(C['moves_citing_nothing_resolved']['ci'], 1, True)}.", "",
          "| lemma kind | other citing proofs | citations | share at a switch [CI] |", "|---|---|---|---|"]
    for r in C["by_reuse"]:
        L.append(f"| {'plumbing' if r['plumbing'] else 'other'} | {r['reuse_bin']} | {r['n']} | {r['share']:.1%} "
                 f"{_ci(r['ci'], 1, True)} |")
    for k in ("other", "plumbing"):
        g = C[f"geo_reuse_ratio_{k}"]
        L.append(f"\nGeometric-mean reuse of {k} lemmas cited at switches / at stays: {g['ratio']:.2f} {_ci(g['ci'])} "
                 f"({g['geo_mean_switch']:.1f} vs {g['geo_mean_stay']:.1f} other citing proofs; {g['n_switch']} and "
                 f"{g['n_stay']} citations).")
    L += ["", "## 3. Bridges: non-plumbing lemmas cited from the most areas", "",
          "| lemma | file area | reuse | from other areas | areas citing | pilot citations (at switches) |",
          "|---|---|---|---|---|---|"]
    for _, r in bridges.iterrows():
        L.append(f"| `{r['theorem']}` | {r['file_area']} | {r['reuse']} | {r['reuse_other_area']} | "
                 f"{r['citing_areas']} | {int(r['pilot_cites'])} ({int(r['pilot_switch_cites'])}) |")
    L += ["", "Area flow (non-plumbing citations; share of an area's lemma citations made by proofs filed in another "
          "area):", "", "| area | citations of its lemmas | exported share | top importing areas |", "|---|---|---|---|"]
    for r in S["area_flow"]:
        L.append(f"| {r['area']} | {r['citations_of_its_lemmas']} | {r['exported_share']:.1%} | "
                 + ", ".join(f"{a} ({n})" for a, n in r["top_importers"]) + " |")
    H = S["history"]
    L += ["", "## 4. Mathlib history and import depth", "",
          f"Pilot proofs: {H['proofs']} ({H['proofs_with_file_meta']} with file metadata). Headline within-proof "
          f"matched ratio {_f(H['headline'].get('ratio_wp'), 3)} {_ci(H['headline'].get('ratio_wp_ci'), 3)}.", "",
          "| grouping | group | proofs | matched ratio [CI] | adjacent switch rate [CI] | detour share of switches [CI] |",
          "|---|---|---|---|---|---|"]
    for r in H["groups"]:
        L.append(f"| {r['grouping']} | {r['group']} | {r['proofs']} | {r['ratio_wp']:.3f} {_ci(r['ratio_wp_ci'], 3)} | "
                 f"{r['adjacent_switch_rate']:.1%} {_ci(r['switch_rate_ci'], 1, True)} | {r['detour_share']:.1%} "
                 f"{_ci(r['detour_share_ci'], 1, True)} |")
    L += ["", "| grouping | top minus bottom: matched ratio [CI] | switch rate [CI] | detour share [CI] |",
          "|---|---|---|---|"]
    for g in ("year", "depth", "dependents"):
        d = H.get(f"{g}_top_minus_bottom")
        if not d:
            continue
        L.append(f"| {g} | {d['ratio_wp']:+.3f} {_ci(d['ratio_wp_ci'], 3)} | {d['switch_rate']:+.1%} "
                 f"{_ci(d['switch_rate_ci'], 1, True)} | {d['detour_share']:+.1%} {_ci(d['detour_share_ci'], 1, True)} |")
    if H.get("year_depth_adjusted"):
        L += ["", "Adjacent judge switch rate by year with the import-depth mix held at the all-proof mix:", "",
              "| year | proofs | switch rate [CI] |", "|---|---|---|"]
        for r in H["year_depth_adjusted"]:
            L.append(f"| {r['group']} | {r['proofs']} | {r['adjacent_switch_rate']:.1%} "
                     f"{_ci(r['switch_rate_ci'], 1, True)} |")
    L += ["", "Judge-free premise switch rate of every traced proof (standardised to the all-proof length mix):", "",
          "| grouping | group | proofs | premise switch rate [CI] |", "|---|---|---|---|"]
    for r in H["premise"]:
        L.append(f"| {r['grouping']} | {r['group']} | {r['proofs']} | {r['premise_switch_rate']:.1%} "
                 f"{_ci(r['ci'], 1, True)} |")
    L += ["", "Reuse by file history (all traced lemmas):", "",
          "| grouping | group | lemmas | mean reuse | cited at least once | share of citations from other areas |",
          "|---|---|---|---|---|---|"]
    for r in H["reuse"]:
        L.append(f"| {r['grouping']} | {r['group']} | {r['lemmas']} | {r['mean_reuse']:.2f} | {r['cited_any']:.1%} | "
                 f"{r['export_share']:.1%} |")
    return "\n".join(L) + "\n"


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


# ----------------------------------------------------------------------------- run


def run(premise=DEFAULT_PREMISE, labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, mathlib=DEFAULT_MATHLIB, out=DEFAULT_OUT,
        figures=DEFAULT_FIGURES, n_boot: int = 2000, seed: int = 0, skip_history_matched: bool = False,
        log=print) -> dict:
    from . import mathlib_meta

    t0 = time.time()
    out, figures = Path(out), Path(figures)
    out.mkdir(parents=True, exist_ok=True)
    amap = AreaMap.load()
    prem = pd.read_parquet(premise)
    prem = prem.assign(proof_id=prem.proof_id.astype(str), step=pd.to_numeric(prem.step).astype("int64"))
    lab = pd.read_parquet(labels)
    meta = mathlib_meta.load(mathlib)
    cites, cnotes = resolve_citations(prem, amap)
    log(f"citations: {cnotes}")
    lem = lemma_table(prem, cites, amap)
    js = judge_sequences(lab)
    js["theorem"] = js["proof_id"].str.split(":", n=1).str[1]
    ps = premise_sequences(prem)
    lem = lem.merge(js.drop(columns="proof_id"), on="theorem", how="left")
    lem = lem.merge(ps, on="proof_id", how="left").fillna({"n_plab": 0, "n_pswitch": 0, "n_ppairs": 0})
    lem = lem.merge(meta[["file_path", "copyright_year", "depth", "n_dependents"]], on="file_path", how="left")
    S: dict[str, Any] = {"seed": seed, "n_boot": n_boot, "citations": cnotes,
                         "mathlib_commit": mathlib_meta.LEANDOJO_MATHLIB_COMMIT}
    S["inputs"] = (f"Inputs: `{premise}`, `{labels}`, `{steps}`, `{mathlib}` (Mathlib "
                   f"{mathlib_meta.LEANDOJO_MATHLIB_COMMIT[:10]}, the commit LeanDojo traced). {len(lem)} traced "
                   f"lemmas, {cnotes['citations']} exactly placed citations; {n_boot} bootstrap draws, seed {seed}.")
    S["lemmas"] = {"n": len(lem), "cited_any": float((lem.reuse > 0).mean()), "mean_reuse": float(lem.reuse.mean()),
                   "median_reuse_if_cited": float(lem.loc[lem.reuse > 0, "reuse"].median()),
                   "pilot_lemmas": int(lem["n_lab"].notna().sum()),
                   "premise_lemmas": int((lem["n_plab"] >= 2).sum())}
    log("1. reuse effects")
    S["reuse"] = reuse_effects(lem, n_boot, seed)
    log("2. cited at switches")
    mv, cm = moves_with_citations(lab, cites, lem)
    S["cited_at_switches"] = switch_share_by_reuse(mv, cm, n_boot, seed)
    log("3. bridges and flow")
    br = bridge_table(lem, cm, amap)
    flow = area_flow(cites, amap)
    S["area_flow"] = flow_summary(flow)
    log("4. history")
    hist_groups = pd.DataFrame()
    if not skip_history_matched:
        S["history"], hist_groups = history_matched(labels, steps, premise, meta, n_boot, seed, log)
    else:
        S["history"] = {"proofs": 0, "proofs_with_file_meta": 0, "headline": {"ratio_wp": float("nan")}}
    S["history"]["groups"] = hist_groups.to_dict("records")
    S["history"]["premise"] = history_premise(prem, meta, min(n_boot, 500), seed).to_dict("records")
    S["history"]["reuse"] = reuse_by_history(lem, meta).to_dict("records")
    S["history"]["meta"] = {"files": len(meta), "max_depth": int(meta.depth.max()),
                            "copyright_year_range": [int(meta.copyright_year.min()), int(meta.copyright_year.max())],
                            "year_counts_files": {nm: int(((meta.copyright_year.astype(float) >= lo) &
                                                           (meta.copyright_year.astype(float) < hi)).sum())
                                                  for nm, lo, hi in zip(YEAR_NAMES, YEAR_BINS[:-1], YEAR_BINS[1:])}}
    S["seconds"] = time.time() - t0
    lem.to_csv(out / "lemmas.csv.gz", index=False)
    br.to_csv(out / "bridges.csv", index=False)
    flow.to_csv(out / "area_flow.csv")
    hist_groups.to_csv(out / "history.csv", index=False)
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(render(_jsonable(S), br))
    from . import style
    fig = draw_reuse(S)
    style.save(fig, figures / "lemma_reuse")
    style.check(fig, out / "lemma_reuse")
    if len(hist_groups):
        fig = draw_history(S)
        style.save(fig, figures / "library_history")
        style.check(fig, out / "library_history")
    log(f"done in {time.time() - t0:.0f}s")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--premise", default=DEFAULT_PREMISE)
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--mathlib", default=DEFAULT_MATHLIB)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures-dir", default=DEFAULT_FIGURES)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skip-history-matched", action="store_true")
    a = ap.parse_args(argv)
    run(a.premise, a.labels, a.steps, a.mathlib, a.out, a.figures_dir, a.n_boot, a.seed, a.skip_history_matched)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

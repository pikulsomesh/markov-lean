"""Bridge lemmas and premise retrieval: does the goal stay in its area while the cited lemmas move?

``python -m markov_lean.bridge_lemmas --premise <labels.parquet> --labels <judge_labels.parquet>
--steps <sample_steps.parquet> --out <dir>``

The paper reads two facts together.  Judge labels on the goal before each step
switch area less often than a within-proof shuffle, while the areas of the
lemmas a step cites (premise labels from Mathlib folders) switch about as often
as a shuffle.  The proposed reading is that Mathlib compiles cross-area jumps
into *bridge lemmas*, so cross-area knowledge sits in premise retrieval rather
than in the goal state.  This module tests that reading on the steps the judges
labelled.  It makes no API call.

**Inputs.**

* ``--premise``: the per-step table of ``markov-lean premise-labels``
  (``labels.parquet``: ``proof_id, step, theorem, file_path, cited, ...``).  Its
  ``cited`` names are re-resolved here with :class:`premise_areas.Resolver` over
  the index of every theorem in that table, so each cited lemma gets its own
  area, resolution tier and, where the name resolves to a file, its canonical
  full name (the lemma identity).  The re-resolution reproduces the stored
  ``premise_areas`` column exactly (checked at run time).
* ``--labels``: judge labels; the step goal area is the two judges' consensus
  (:func:`bridges.judge_areas`), and the proof label (``step == -1``) the same
  rule on proof rows.
* ``--steps``: the steps the judges saw (the step universe).

**Citations.**  One row per (step, cited lemma) with an area.  Variants:
``main`` (all resolver tiers, glue folders give no area), ``strict`` (only
``exact`` and ``namespace_open`` names), ``glue`` (glue folders keep their code).

**Analyses** (95% percentile intervals from bootstraps over whole proofs):

1. ``validation``: on steps with 2+ resolved premises that all sit in one area,
   how often the judge consensus label equals that area (accuracy, Cohen's
   kappa, confusion of the top areas, by judge confidence), and the same against
   the area of the theorem's file.
2. ``cross_area``: share of steps whose cited lemmas include one from another
   area than the goal, split by whether the move to the next step stays in the
   judge area or switches; a conservative count (lemma area differs from the
   goal, the theorem file's area and the proof label) and a same-taxonomy
   control (lemma area against file area).
3. ``coupling``: over consecutive premise-labelled steps, P(judge switch |
   premise-majority area changes) against P(judge switch | it does not), odds
   ratio; ``destination``: at judge switches a -> b, how often the tactic cites a
   lemma from b, against the rate of citing b at moves that stay in a.
4. ``concentration``: per lemma, citations from goals of another area (cross)
   and of its own area (within); Gini and the number of lemmas carrying 50% and
   80% of each, against a null that thins every lemma's citations with one
   common cross-area rate (so only popularity concentrates them); entropy of the
   goal areas citing each lemma; the top bridge lemmas.
5. ``retrieval``: a retriever restricted to the goal's area, or to it plus its
   k most co-cited areas (ranked on the other half of the proofs), loses at
   least one cited premise on what share of steps, and what share of citations
   fall outside; anchored on the judge goal, the theorem file area and the proof
   label.

**Outputs** in ``--out``: ``summary.json`` (everything), ``REPORT.md``,
``top_bridge_lemmas.csv`` (top lemmas per variant), ``bridge_lemmas.{pdf,png}``;
the PDF is also written to ``--figures-dir`` as ``bridge_lemmas.pdf``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
from scipy import sparse

from .bridges import judge_areas, read_table
from .msc import CODES, MSC2020_TOP
from .premise_areas import STRICT_TIERS, AreaMap, Resolver, build_index

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PREMISE = "results/premise-switches/all_proofs/labels.parquet"
DEFAULT_LABELS = "data/pilot3/judge_labels.parquet"
DEFAULT_STEPS = "data/pilot3/sample_steps.parquet"
DEFAULT_OUT = "results/review2/bridge_lemmas"
DEFAULT_FIGURES = ROOT / "paper" / "figures"
KEY = ["proof_id", "step"]
CODE_INDEX = {c: i for i, c in enumerate(CODES)}
K = len(CODES)
VARIANTS = ("main", "strict", "no_suffix", "glue")
VARIANT_NOTES = {
    "main": "all resolver tiers; glue folders (logic, sets, basic order, basic algebra identities) give no area",
    "strict": "only names resolved exactly or inside the theorem's own namespaces",
    "no_suffix": "all tiers but the suffix tier (bare names placed by the one area of the indexed names they end)",
    "glue": "all tiers, glue folders keep their MSC code",
}
CONF_BINS = (0.0, 0.6, 0.7, 0.8, 1.01)
KS = (0, 1, 2, 3, 4, 5)


def _code(c: Any) -> int:
    if c is None or (isinstance(c, float) and math.isnan(c)):
        return -1
    return CODE_INDEX.get(str(c).zfill(2), -1)


def area_name(i: int, width: int = 28) -> str:
    if i < 0:
        return ""
    c = CODES[i]
    t = MSC2020_TOP.get(c, "").split(";")[0].split(",")[0]
    if len(t) > width:
        t = t[:width].rsplit(" ", 1)[0] + "…"
    return f"{c} {t}"


# --------------------------------------------------------------------------- inputs


@dataclass
class Data:
    """Steps the judges saw and the citations they make, all area codes as ints into ``msc.CODES`` (-1: none).

    ``steps``: ``pidx, proof_id, step, goal, conf, goal_next, move`` (0 no next label, 1 stay, 2 switch),
    ``file_area, proof_area``.  ``cites``: ``sidx`` (row of ``steps``), ``pidx, pos, name, lemma, tier,
    file, area, area_glue``.  ``proofs``: proof ids in ``pidx`` order.
    """

    steps: pd.DataFrame
    cites: pd.DataFrame
    proofs: list[str]
    notes: dict


def canonical_names(resolver: Resolver) -> dict[str, list[str]]:
    by_last: dict[str, list[str]] = defaultdict(list)
    for n in resolver.index:
        by_last[n.split(".")[-1]].append(n)
    return by_last


def canonical(resolver: Resolver, by_last: dict[str, list[str]], name: str, theorem: str, tier: str | None
              ) -> tuple[str, str | None]:
    """The lemma identity of a cited name, and its defining file when known.

    Exact and own-namespace names give the full indexed name (``sum_comm`` in ``Finset.foo`` ->
    ``Finset.sum_comm``); a bare name placed by the suffix tier gives the one indexed name it ends,
    when there is exactly one; otherwise the cited text stands for the lemma.
    """
    ns = theorem.split(".")[:-1]
    for k in range(len(ns), 0, -1):
        cand = ".".join(ns[:k]) + "." + name
        if cand in resolver.index:
            return cand, resolver.index[cand]
    if name in resolver.index:
        return name, resolver.index[name]
    if tier == "suffix" and len(by_last.get(name, ())) == 1:
        full = by_last[name][0]
        return full, resolver.index[full]
    return name, None


def judge_tables(labels: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Step goal areas with the consensus confidence, and proof labels, under the rule of ``bridges.judge_areas``."""
    lab = labels.assign(proof_id=labels["proof_id"].astype(str), step=pd.to_numeric(labels["step"]).astype("int64"))
    goal, used = judge_areas(lab)
    judges = list(dict.fromkeys(lab["judge"].astype(str)))
    conf = None
    if len(judges) >= 2 and "consensus" not in judges:
        from .judge import consensus

        c = consensus(lab[lab["step"] >= 0], judges[0], judges[1])
        conf = c.assign(proof_id=c["proof_id"].astype(str), step=c["step"].astype("int64"))[KEY + ["confidence"]]
    elif "confidence" in lab.columns:
        conf = lab[lab["step"] >= 0].drop_duplicates(KEY)[KEY + ["confidence"]]
    goal = goal.merge(conf, on=KEY, how="left") if conf is not None else goal.assign(confidence=np.nan)
    pr = lab[lab["step"] == -1].assign(step=0)
    proof, _ = judge_areas(pr) if len(pr) else (pd.DataFrame(columns=KEY + ["area"]), "")
    proof = proof[["proof_id", "area"]].rename(columns={"area": "proof_area"})
    return goal.rename(columns={"area": "goal", "confidence": "conf"}), proof, used


def load(premise: pd.DataFrame, labels: pd.DataFrame, steps: pd.DataFrame, amap: AreaMap | None = None,
         verify: bool = True) -> Data:
    """Join judge areas, the theorem file area and every resolved citation on the judged steps."""
    amap = amap or AreaMap.load()
    prem = premise.assign(proof_id=premise["proof_id"].astype(str), step=pd.to_numeric(premise["step"]).astype("int64"))
    resolver = Resolver(build_index([prem]), amap)
    by_last = canonical_names(resolver)
    goal, proof, used = judge_tables(labels)
    st = steps.assign(proof_id=steps["proof_id"].astype(str), step=pd.to_numeric(steps["step"]).astype("int64"))
    st = st[KEY].drop_duplicates().sort_values(KEY, kind="stable")
    cols = [c for c in ("theorem", "file_path", "cited", "premise_areas") if c in prem.columns]
    st = st.merge(prem[KEY + cols].drop_duplicates(KEY), on=KEY, how="left")
    st = st.merge(goal, on=KEY, how="left").merge(proof, on="proof_id", how="left")
    st = st.reset_index(drop=True)
    proofs = list(dict.fromkeys(st["proof_id"]))
    pid = {p: i for i, p in enumerate(proofs)}
    st["pidx"] = st["proof_id"].map(pid).astype("int64")
    st["goal"] = [_code(c) for c in st["goal"]]
    st["proof_area"] = [_code(c) for c in st["proof_area"]]
    st["file_area"] = [_code(amap.area(f, glue=True)) if isinstance(f, str) else -1 for f in st["file_path"]]
    nxt = st[KEY + ["goal"]].assign(step=st["step"] - 1).rename(columns={"goal": "goal_next"})
    st = st.merge(nxt, on=KEY, how="left")
    st["goal_next"] = st["goal_next"].fillna(-1).astype("int64")
    st["move"] = np.where((st["goal"] >= 0) & (st["goal_next"] >= 0), np.where(st["goal"] == st["goal_next"], 1, 2), 0)

    rows: dict[str, list] = defaultdict(list)
    mismatched = 0
    for sidx, (pi, cited, thm, stored) in enumerate(zip(st["pidx"], st["cited"].fillna(""), st["theorem"].fillna(""),
                                                       st["premise_areas"].fillna(""))):
        names = cited.split() if cited else []
        rec = []
        for pos, n in enumerate(names):
            r = resolver.areas(n, thm)
            a, tier = r[(False, "msc")]
            ag = r[(True, "msc")][0]
            if a:
                rec.append(a)
            if not tier and not ag:
                continue
            lemma, f = canonical(resolver, by_last, n, thm, tier)
            for k, v in (("sidx", sidx), ("pidx", pi), ("pos", pos), ("name", n), ("lemma", lemma),
                         ("tier", tier or r[(True, "msc")][1] or ""), ("file", f or ""), ("area", _code(a)),
                         ("area_glue", _code(ag))):
                rows[k].append(v)
        if verify and " ".join(rec) != stored:
            mismatched += 1
    cites = pd.DataFrame(rows, columns=["sidx", "pidx", "pos", "name", "lemma", "tier", "file", "area", "area_glue"])
    for c in ("sidx", "pidx", "pos", "area", "area_glue"):
        cites[c] = cites[c].astype("int64")
    notes = {"judge": used, "steps": int(len(st)), "proofs": len(proofs),
             "steps_with_goal": int((st["goal"] >= 0).sum()),
             "moves": int((st["move"] > 0).sum()), "judge_switch_rate": float((st["move"] == 2).sum() /
                                                                             max(1, (st["move"] > 0).sum())),
             "premise_areas_reproduced": mismatched == 0, "premise_areas_mismatched_steps": mismatched,
             "index_names": len(resolver.index)}
    return Data(st.drop(columns=[c for c in ("cited", "premise_areas") if c in st.columns]), cites, proofs, notes)


def variant_cites(data: Data, variant: str) -> pd.DataFrame:
    """Citations with an area under ``variant``, column ``area`` set to that variant's area."""
    c = data.cites
    if variant == "glue":
        c = c.assign(area=c["area_glue"])
    elif variant == "strict":
        c = c[c["tier"].isin(STRICT_TIERS)]
    elif variant == "no_suffix":
        c = c[c["tier"] != "suffix"]
    elif variant != "main":
        raise ValueError(f"unknown variant {variant}")
    return c[c["area"] >= 0].reset_index(drop=True)


def step_premises(steps: pd.DataFrame, cites: pd.DataFrame) -> pd.DataFrame:
    """Per step: resolved premises, distinct areas, the majority area (ties to the first cited), unanimity."""
    n = len(steps)
    out = pd.DataFrame({"n_res": np.zeros(n, int), "maj": -np.ones(n, int), "n_areas": np.zeros(n, int)})
    if cites.empty:
        return out
    g = cites.groupby(["sidx", "area"]).agg(cnt=("pos", "size"), first=("pos", "min")).reset_index()
    g = g.sort_values(["sidx", "cnt", "first"], ascending=[True, False, True])
    top = g.drop_duplicates("sidx")
    out.loc[top["sidx"].values, "maj"] = top["area"].values
    nr = cites.groupby("sidx").size()
    out.loc[nr.index.values, "n_res"] = nr.values
    na = g.groupby("sidx").size()
    out.loc[na.index.values, "n_areas"] = na.values
    return out


# --------------------------------------------------------------------------- bootstrap


class Boot:
    """Bootstrap over proofs: ``W[b, p]`` is how often proof ``p`` is drawn in resample ``b``."""

    def __init__(self, n_proofs: int, n_boot: int = 2000, seed: int = 0):
        rng = np.random.default_rng(seed)
        self.P, self.B = n_proofs, n_boot
        self.W = np.empty((n_boot, n_proofs), np.float32)
        for b in range(n_boot):
            self.W[b] = np.bincount(rng.integers(0, n_proofs, n_proofs), minlength=n_proofs)

    def per_proof(self, pidx: np.ndarray, values: np.ndarray | None = None) -> np.ndarray:
        return np.bincount(np.asarray(pidx, int), weights=None if values is None else np.asarray(values, float),
                           minlength=self.P)

    def sums(self, pidx, values=None) -> tuple[float, np.ndarray]:
        v = self.per_proof(pidx, values)
        return float(v.sum()), self.W @ v.astype(np.float32)

    def sparse_sums(self, rows: np.ndarray, cols: np.ndarray, n_cols: int, values=None) -> tuple[np.ndarray, np.ndarray]:
        """Totals and bootstrap totals of a proof x column count table (dense ``B x n_cols``)."""
        vals = np.ones(len(rows), np.float32) if values is None else np.asarray(values, np.float32)
        M = sparse.csr_matrix((vals, (np.asarray(rows, int), np.asarray(cols, int))), shape=(self.P, n_cols))
        tot = np.asarray(M.sum(axis=0)).ravel()
        return tot, np.asarray((M.T @ self.W.T).T)

    def ratio(self, pidx, num, den=None) -> dict:
        """Ratio of sums ``sum(num) / sum(den)`` (den: one per row) with a percentile interval."""
        pidx = np.asarray(pidx, int)
        n, nb = self.sums(pidx, num)
        d, db = self.sums(pidx, den)
        out = interval(n / d if d else float("nan"), _div(nb, db))
        out.update({"num": n, "den": d, "_boot": _div(nb, db)})
        return out


def _sdiv(a: float, b: float) -> float:
    return float(a) / float(b) if b else float("nan")


def _div(a, b):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.asarray(a, float) / np.asarray(b, float)


def interval(est: float, boot: np.ndarray) -> dict:
    b = np.asarray(boot, float)
    b = b[np.isfinite(b)]
    lo, hi = (np.percentile(b, [2.5, 97.5]) if len(b) else (np.nan, np.nan))
    return {"est": float(est), "lo": float(lo), "hi": float(hi)}


def public(d: Any) -> Any:
    """Drop the private bootstrap arrays (keys starting with ``_``) before writing JSON."""
    if isinstance(d, dict):
        return {k: public(v) for k, v in d.items() if not str(k).startswith("_")}
    if isinstance(d, (list, tuple)):
        return [public(v) for v in d]
    if isinstance(d, (np.integer,)):
        return int(d)
    if isinstance(d, (np.floating,)):
        return None if not np.isfinite(d) else float(d)
    if isinstance(d, float) and not math.isfinite(d):
        return None
    return d


def kappa(conf: np.ndarray) -> np.ndarray:
    """Cohen's kappa of confusion matrices (``... x K x K``)."""
    n = conf.sum(axis=(-1, -2))
    po = np.trace(conf, axis1=-2, axis2=-1) / n
    pe = (conf.sum(axis=-1) * conf.sum(axis=-2)).sum(axis=-1) / n ** 2
    return (po - pe) / (1 - pe)


def agreement(boot: Boot, pidx, a, b) -> dict:
    """Accuracy and Cohen's kappa of two label arrays, with bootstrap intervals."""
    pidx, a, b = (np.asarray(x, int) for x in (pidx, a, b))
    if len(a) == 0:
        return {"n": 0}
    acc = boot.ratio(pidx, (a == b).astype(float))
    tot, bt = boot.sparse_sums(pidx, a * K + b, K * K)
    k_est = float(kappa(tot.reshape(K, K)))
    k_boot = kappa(bt.reshape(-1, K, K).astype(float))
    return {"n": int(len(a)), "n_proofs": int(len(np.unique(pidx))), "accuracy": public(acc),
            "kappa": interval(k_est, k_boot)}


def confusion(a: np.ndarray, b: np.ndarray, top: int = 8) -> dict:
    """Row-normalised confusion of the ``top`` most common ``a`` areas (others pooled as 'other')."""
    order = [i for i, _ in Counter(a.tolist()).most_common(top)]
    lab = lambda x: CODES[x] if x in order else "other"  # noqa: E731
    t = pd.crosstab(pd.Series([lab(x) for x in a], name="premise"), pd.Series([lab(x) for x in b], name="judge"))
    names = [CODES[i] for i in order] + (["other"] if "other" in t.index or "other" in t.columns else [])
    t = t.reindex(index=[n for n in names if n in t.index], columns=names, fill_value=0)
    share = t.div(t.sum(axis=1), axis=0)
    return {"rows": list(t.index), "cols": list(t.columns), "counts": t.values.tolist(),
            "row_share": np.round(share.values, 3).tolist()}


# --------------------------------------------------------------------------- 1. validation


def validation(st: pd.DataFrame, sp: pd.DataFrame, boot: Boot) -> dict:
    goal, fa = st["goal"].to_numpy(), st["file_area"].to_numpy()
    pidx = st["pidx"].to_numpy()
    una = (sp["n_res"] >= 2).to_numpy() & (sp["n_areas"] == 1).to_numpy()
    maj = sp["maj"].to_numpy()
    sel = una & (goal >= 0)
    out: dict[str, Any] = {"definition": "steps with 2+ resolved premises, all in one area, and a judge consensus label"}
    out["judge_vs_premise"] = agreement(boot, pidx[sel], maj[sel], goal[sel])
    out["confusion_premise_rows_judge_cols"] = confusion(maj[sel], goal[sel])
    conf = st["conf"].to_numpy(float)
    bins = []
    for lo, hi in zip(CONF_BINS[:-1], CONF_BINS[1:]):
        m = sel & (conf >= lo) & (conf < hi)
        bins.append({"confidence": f"[{lo:.1f}, {min(hi, 1.0):.1f})", **agreement(boot, pidx[m], maj[m], goal[m])})
    out["by_confidence"] = bins
    one = (sp["n_res"] == 1).to_numpy() & (goal >= 0)
    mixed = (sp["n_areas"] >= 2).to_numpy() & (goal >= 0)
    out["single_premise_steps"] = agreement(boot, pidx[one], maj[one], goal[one])
    out["mixed_premise_steps_majority"] = agreement(boot, pidx[mixed], maj[mixed], goal[mixed])
    s2 = sel & (fa >= 0)
    out["judge_vs_file_on_unanimous"] = agreement(boot, pidx[s2], fa[s2], goal[s2])
    s3 = (goal >= 0) & (fa >= 0)
    out["judge_vs_file_all_steps"] = agreement(boot, pidx[s3], fa[s3], goal[s3])
    s4 = una & (fa >= 0)
    out["premise_vs_file_on_unanimous"] = agreement(boot, pidx[s4], maj[s4], fa[s4])
    return out


# --------------------------------------------------------------------------- 2. cross-area citation


def cross_area(st: pd.DataFrame, cites: pd.DataFrame, sp: pd.DataFrame, boot: Boot) -> dict:
    goal = st["goal"].to_numpy()
    c = cites.assign(goal=goal[cites["sidx"]], file_area=st["file_area"].to_numpy()[cites["sidx"]],
                     proof_area=st["proof_area"].to_numpy()[cites["sidx"]])
    c = c[c["goal"] >= 0]
    out_c = (c["area"] != c["goal"]).to_numpy()
    cons = out_c & (c["area"] != c["file_area"]).to_numpy() & (c["area"] != c["proof_area"]).to_numpy()
    n = len(st)
    any_out = np.bincount(c["sidx"], weights=out_c, minlength=n) > 0
    any_cons = np.bincount(c["sidx"], weights=cons, minlength=n) > 0
    n_out = np.bincount(c["sidx"], weights=out_c, minlength=n)
    base = (goal >= 0) & (sp["n_res"] >= 1).to_numpy()
    pidx, move, nres = st["pidx"].to_numpy(), st["move"].to_numpy(), sp["n_res"].to_numpy()
    res: dict[str, Any] = {"definition": "steps with a judge goal area and 1+ resolved cited lemma"}
    groups = {"all": base, "stay": base & (move == 1), "switch": base & (move == 2), "no_next_label": base & (move == 0)}
    for name, m in groups.items():
        res[name] = {"n_steps": int(m.sum()),
                     "share_steps_citing_other_area": boot.ratio(pidx[m], any_out[m].astype(float)),
                     "share_citations_other_area": boot.ratio(pidx[m], n_out[m], nres[m]),
                     "share_steps_conservative": boot.ratio(pidx[m], any_cons[m].astype(float))}
    d = res["switch"]["share_steps_citing_other_area"]["_boot"] - res["stay"]["share_steps_citing_other_area"]["_boot"]
    res["switch_minus_stay_steps"] = interval(res["switch"]["share_steps_citing_other_area"]["est"]
                                              - res["stay"]["share_steps_citing_other_area"]["est"], d)
    fa = st["file_area"].to_numpy()
    cf = cites[fa[cites["sidx"]] >= 0]
    fout = np.bincount(cf["sidx"], weights=(cf["area"].to_numpy() != fa[cf["sidx"]]), minlength=n) > 0
    mf = (fa >= 0) & (nres >= 1)
    res["same_taxonomy_file_area"] = {
        "definition": "steps with a file area and 1+ resolved lemma; lemma area against the theorem file's area",
        "n_steps": int(mf.sum()), "share_steps_citing_other_area": boot.ratio(pidx[mf], fout[mf].astype(float)),
        "stay": boot.ratio(pidx[mf & (move == 1)], fout[mf & (move == 1)].astype(float)),
        "switch": boot.ratio(pidx[mf & (move == 2)], fout[mf & (move == 2)].astype(float))}
    tiers = {}
    for t, g in c.assign(out=out_c).groupby("tier"):
        tiers[t] = {"citations": int(len(g)), "share_cross": float(g["out"].mean()),
                    "share_of_all_cross": float(g["out"].sum() / max(1, out_c.sum()))}
    res["by_tier"] = tiers
    m2 = (nres >= 2)
    res["within_step_premise_mix"] = {
        "definition": "steps with 2+ resolved lemmas whose lemmas span 2+ areas (no judge involved)",
        "n_steps": int(m2.sum()), "share": boot.ratio(pidx[m2], (sp["n_areas"].to_numpy()[m2] >= 2).astype(float))}
    return res


# --------------------------------------------------------------------------- 3. coupling


def coupling(st: pd.DataFrame, sp: pd.DataFrame, boot: Boot) -> dict:
    lab = st.assign(maj=sp["maj"].to_numpy())
    lab = lab[(lab["maj"] >= 0) & (lab["goal"] >= 0)].sort_values(["pidx", "step"])
    same = lab["pidx"].to_numpy()[1:] == lab["pidx"].to_numpy()[:-1]
    pc = (lab["maj"].to_numpy()[1:] != lab["maj"].to_numpy()[:-1])[same]
    js = (lab["goal"].to_numpy()[1:] != lab["goal"].to_numpy()[:-1])[same]
    adj = (lab["step"].to_numpy()[1:] - lab["step"].to_numpy()[:-1] == 1)[same]
    pidx = lab["pidx"].to_numpy()[1:][same]
    out = {"definition": "pairs of consecutive steps that both have a premise label and a judge label "
                         "(premise-labelled sequence; 'adjacent' keeps pairs one step apart)"}
    for name, m in (("all_pairs", np.ones(len(pc), bool)), ("adjacent", adj)):
        out[name] = _two_by_two(boot, pidx[m], pc[m], js[m])
    out["against_shuffle"] = against_shuffle(lab, boot)
    return out


def shuffle_expected(pidx: np.ndarray, area: np.ndarray, P: int) -> np.ndarray:
    """Expected switches per proof when its labels are put in a random order: (n - 1) (1 - sum n_a (n_a - 1) / n (n - 1))."""
    d = pd.DataFrame({"p": pidx, "a": area})
    na = d.groupby(["p", "a"]).size()
    same = (na * (na - 1)).groupby(level=0).sum()
    n = d.groupby("p").size()
    e = ((n - 1) * (1 - same.reindex(n.index) / (n * (n - 1)).where(n > 1))).fillna(0.0)
    return e.reindex(range(P), fill_value=0.0).to_numpy()


def against_shuffle(lab: pd.DataFrame, boot: Boot) -> dict:
    """Switch rates over the premise-labelled, judge-labelled sequence of each proof, against a within-proof
    shuffle of the same labels (exact expectation), for the premise majority area and the judge area."""
    pidx = lab["pidx"].to_numpy()
    same = np.r_[False, pidx[1:] == pidx[:-1]]
    pairs = np.bincount(pidx, weights=same, minlength=boot.P)
    out = {"definition": "pooled over consecutive steps that carry both labels; shuffle = exact expectation of a "
                         "random order of each proof's labels", "n_pairs": int(pairs.sum())}
    for nm, col in (("premise", "maj"), ("judge", "goal")):
        a = lab[col].to_numpy()
        sw_ = np.r_[False, a[1:] != a[:-1]] & same
        obs = np.bincount(pidx, weights=sw_, minlength=boot.P)
        exp = shuffle_expected(pidx, a, boot.P)
        o, ob = obs.sum(), boot.W @ obs.astype(np.float32)
        e, eb = exp.sum(), boot.W @ exp.astype(np.float32)
        n, nb = pairs.sum(), boot.W @ pairs.astype(np.float32)
        out[nm] = {"switch_rate": interval(_sdiv(o, n), _div(ob, nb)), "shuffle": interval(_sdiv(e, n), _div(eb, nb)),
                   "ratio_to_shuffle": interval(_sdiv(o, e), _div(ob, eb))}
    return out


def _two_by_two(boot: Boot, pidx, x, y) -> dict:
    cells = {}
    for nm, m in (("a", x & y), ("b", x & ~y), ("c", ~x & y), ("d", ~x & ~y)):
        cells[nm] = boot.sums(pidx, m.astype(float))
    a, b, c, d = (cells[k][0] for k in "abcd")
    ab, bb, cb, db = (cells[k][1].astype(float) for k in "abcd")
    p1 = boot.ratio(pidx[x], y[x].astype(float)) if x.any() else {"est": np.nan}
    p0 = boot.ratio(pidx[~x], y[~x].astype(float)) if (~x).any() else {"est": np.nan}
    or_boot = _div(ab * db, bb * cb)
    out = {"n_pairs": int(len(x)), "share_premise_change": boot.ratio(pidx, x.astype(float)),
           "share_judge_switch": boot.ratio(pidx, y.astype(float)),
           "p_judge_switch_given_premise_change": p1, "p_judge_switch_given_no_premise_change": p0,
           "odds_ratio": interval(a * d / (b * c) if b * c else np.nan, or_boot),
           "risk_difference": interval(p1["est"] - p0["est"], p1.get("_boot", np.nan) - p0.get("_boot", np.nan)),
           "counts": {"change_switch": a, "change_stay": b, "same_switch": c, "same_stay": d}}
    pj1 = boot.ratio(pidx[y], x[y].astype(float)) if y.any() else {"est": np.nan}
    out["p_premise_change_given_judge_switch"] = pj1
    out["p_premise_change_given_judge_stay"] = boot.ratio(pidx[~y], x[~y].astype(float)) if (~y).any() else {}
    return out


def destination(st: pd.DataFrame, cites: pd.DataFrame, sp: pd.DataFrame, boot: Boot) -> dict:
    """At judge switches a -> b, does the tactic cite a lemma from b more than moves that stay in a do?"""
    goal, nxt, move = st["goal"].to_numpy(), st["goal_next"].to_numpy(), st["move"].to_numpy()
    pidx, nres = st["pidx"].to_numpy(), sp["n_res"].to_numpy()
    pairs = cites[["sidx", "area"]].drop_duplicates()
    cited = set(zip(pairs["sidx"].tolist(), pairs["area"].tolist()))
    stay = np.flatnonzero((move == 1) & (nres >= 1))
    sw_ = np.flatnonzero((move == 2) & (nres >= 1))
    if len(sw_) == 0 or len(stay) == 0:
        return {"n_switch_moves": int(len(sw_))}
    # stay moves from a: counts N_a, and per (a, b) how many cite a lemma in b
    na_tot, na_b = boot.sparse_sums(pidx[stay], goal[stay], K)
    ps = pairs[np.isin(pairs["sidx"], stay)]
    c_tot, c_b = boot.sparse_sums(pidx[ps["sidx"]], goal[ps["sidx"]] * K + ps["area"].to_numpy(), K * K)
    hit = np.array([(s, nxt[s]) in cited for s in sw_], float)
    src = np.array([(s, goal[s]) in cited for s in sw_], float)
    ab = goal[sw_] * K + nxt[sw_]
    s_tot, s_b = boot.sparse_sums(pidx[sw_], ab, K * K)
    h_tot, h_b = boot.sums(pidx[sw_], hit)
    rate = _div(c_tot, np.repeat(na_tot, K))
    rate_b = _div(c_b, np.repeat(na_b, K, axis=1))
    exp_tot = np.nansum(s_tot * rate)
    exp_b = np.nansum(s_b * rate_b, axis=1)
    src_stay = boot.ratio(pidx[stay], np.array([(s, goal[s]) in cited for s in stay], float))
    return {"definition": "judge switch moves a->b whose tactic cites 1+ resolved lemma; expected = rate of "
                          "citing a lemma in b at moves that stay in a",
            "n_switch_moves": int(len(sw_)), "n_stay_moves": int(len(stay)),
            "share_citing_destination": boot.ratio(pidx[sw_], hit),
            "expected_share_from_stay_moves": interval(exp_tot / len(sw_), exp_b / boot.W[:, pidx[sw_]].sum(axis=1)),
            "lift_destination": interval(_sdiv(h_tot, exp_tot), _div(h_b, exp_b)),
            "share_citing_source_at_switch": boot.ratio(pidx[sw_], src),
            "share_citing_source_at_stay": src_stay}


# --------------------------------------------------------------------------- 4. concentration


def gini_rows(x: np.ndarray) -> np.ndarray:
    """Gini of each row of non-negative counts."""
    x = np.sort(np.atleast_2d(np.asarray(x, float)), axis=1)
    n = x.shape[1]
    s = x.sum(axis=1)
    i = np.arange(1, n + 1)
    return _div(2 * (x * i).sum(axis=1), n * s) - (n + 1) / n


def cover_rows(x: np.ndarray, share: float) -> np.ndarray:
    """Fewest items (largest first) whose counts reach ``share`` of each row's total."""
    x = -np.sort(-np.atleast_2d(np.asarray(x, float)), axis=1)
    c = np.cumsum(x, axis=1)
    tgt = share * c[:, -1:]
    return (c < tgt - 1e-9).sum(axis=1) + 1


def lorenz_top(x: np.ndarray, n_points: int = 200) -> pd.DataFrame:
    """Share of the total carried by the top fraction of items (for the figure)."""
    x = -np.sort(-np.asarray(x, float))
    c = np.concatenate([[0.0], np.cumsum(x)]) / max(x.sum(), 1e-12)
    f = np.unique(np.geomspace(1, len(x), n_points).round().astype(int))
    return pd.DataFrame({"top_lemmas": f / len(x), "n_lemmas": f, "share": c[f]})


def entropy_bits(counts: np.ndarray) -> float:
    p = counts[counts > 0] / counts.sum()
    return float(-(p * np.log2(p)).sum())


def held_out(pidx: np.ndarray, lem: np.ndarray, cross: np.ndarray, L: int, P: int, *, n_splits: int = 200,
             seed: int = 0, tops: Iterable[int] = (25, 100, 500)) -> dict:
    """Split the proofs in half at random; rank lemmas on one half and measure the other.

    ``cross_by_cross``: share of the held-out half's cross-area citations carried by the top-N lemmas by
    cross-area count in the ranking half (the bridge lemmas); ``cross_by_popularity``: the same top-N chosen by
    total citations instead; ``within_by_within``: same-area citations by same-area rank.  Bands are the 2.5 and
    97.5 percentiles over random splits.
    """
    rng = np.random.default_rng([seed, 7])
    Mx = sparse.csr_matrix((cross.astype(float), (pidx, lem)), shape=(P, L))
    Mw = sparse.csr_matrix(((~cross).astype(float), (pidx, lem)), shape=(P, L))
    tops = list(tops)
    acc: dict[str, list] = defaultdict(list)
    for _ in range(n_splits):
        half = rng.integers(0, 2, P).astype(float)
        ax, bx_ = Mx.T @ half, Mx.T @ (1 - half)
        aw, bw_ = Mw.T @ half, Mw.T @ (1 - half)
        ox = np.argsort(-(ax + 1e-6 * (ax + aw)), kind="stable")
        op = np.argsort(-(ax + aw), kind="stable")
        ow = np.argsort(-aw, kind="stable")
        for n in tops:
            acc[f"cross_by_cross_top{n}"].append(bx_[ox[:n]].sum() / max(bx_.sum(), 1))
            acc[f"cross_by_popularity_top{n}"].append(bx_[op[:n]].sum() / max(bx_.sum(), 1))
            acc[f"within_by_within_top{n}"].append(bw_[ow[:n]].sum() / max(bw_.sum(), 1))
    return {"n_splits": n_splits, **{k: {"est": float(np.mean(v)), "lo": float(np.percentile(v, 2.5)),
                                         "hi": float(np.percentile(v, 97.5))} for k, v in acc.items()}}


def concentration(st: pd.DataFrame, cites: pd.DataFrame, boot: Boot, *, n_null: int = 200, seed: int = 0,
                  top: int = 25, min_proofs: int = 2) -> tuple[dict, pd.DataFrame, dict]:
    goal = st["goal"].to_numpy()
    c = cites.assign(goal=goal[cites["sidx"]])
    c = c[c["goal"] >= 0].reset_index(drop=True)
    if c.empty:
        return {"n_citations": 0}, pd.DataFrame(), {}
    lem_codes, lem = np.unique(c["lemma"].to_numpy(), return_inverse=True)
    L = len(lem_codes)
    cross = (c["area"] != c["goal"]).to_numpy()
    pidx = c["pidx"].to_numpy()
    tot_x = np.bincount(lem, weights=cross, minlength=L)
    tot_w = np.bincount(lem, weights=~cross, minlength=L)
    n_cite = tot_x + tot_w
    p_bar = tot_x.sum() / n_cite.sum()
    rng = np.random.default_rng(seed)
    null = rng.binomial(n_cite.astype(int)[None, :].repeat(n_null, 0), p_bar)
    stats: dict[str, Any] = {"definition": "citations from steps with a judge goal area; cross = lemma area differs",
                             "n_citations": int(len(c)), "n_lemmas": int(L), "n_cross": int(tot_x.sum()),
                             "share_cross": float(p_bar),
                             "note": "Gini and cover counts are point values over all cited lemmas (a bootstrap over "
                                     "proofs is biased for them); compare with the thinning null and the held-out "
                                     "split-half shares"}
    for nm, tot in (("cross", tot_x), ("within", tot_w), ("all", n_cite)):
        e: dict[str, Any] = {"gini": float(gini_rows(tot)[0])}
        for s in (0.5, 0.8):
            k = int(cover_rows(tot, s)[0])
            e[f"lemmas_for_{int(s * 100)}pct"] = k
            e[f"share_of_lemmas_for_{int(s * 100)}pct"] = k / L
        e["lemmas_with_any"] = int((tot > 0).sum())
        stats[nm] = e
    g_null = gini_rows(null)
    stats["cross_null_thinning"] = {
        "definition": "each lemma's citations made cross-area with one common probability (share_cross); "
                      f"{n_null} draws",
        "gini_mean": float(g_null.mean()), "gini_95": [float(x) for x in np.percentile(g_null, [2.5, 97.5])],
        "lemmas_for_50pct_mean": float(cover_rows(null, 0.5).mean()),
        "lemmas_for_80pct_mean": float(cover_rows(null, 0.8).mean()),
        "lemmas_with_any_mean": float((null > 0).sum(axis=1).mean())}
    stats["gini_cross_minus_null"] = float(stats["cross"]["gini"] - g_null.mean())
    stats["held_out"] = held_out(pidx, lem, cross, L, boot.P, seed=seed)
    # dispersion: lemmas with 10+ citations whose cross share is above one half
    big = n_cite >= 10
    if big.any():
        obs = float((tot_x[big] / n_cite[big] > 0.5).mean())
        nul = float((null[:, big] / n_cite[big] > 0.5).mean())
        stats["lemmas_10plus_mostly_cross"] = {"n_lemmas": int(big.sum()), "observed_share": obs, "null_share": nul}
    # per-lemma table
    area_of = c.groupby(lem)["area"].agg(lambda s: s.mode().iat[0]).to_numpy()
    g = pd.DataFrame({"lem": lem, "goal": c["goal"].to_numpy(), "cross": cross, "pidx": pidx})
    goal_counts = g.groupby(["lem", "goal"]).size().unstack(fill_value=0)
    ent = np.array([entropy_bits(r) for r in goal_counts.reindex(range(L), fill_value=0).to_numpy()])
    n_proofs = g.groupby("lem")["pidx"].nunique().reindex(range(L), fill_value=0).to_numpy()
    n_proofs_x = g[g["cross"]].groupby("lem")["pidx"].nunique().reindex(range(L), fill_value=0).to_numpy()
    first = c.drop_duplicates("lemma").set_index("lemma")
    tab = pd.DataFrame({"lemma": lem_codes, "area": [CODES[a] for a in area_of], "n_cite": n_cite.astype(int),
                        "n_cross": tot_x.astype(int), "cross_share": tot_x / n_cite, "n_proofs": n_proofs,
                        "n_proofs_cross": n_proofs_x, "goal_entropy_bits": ent,
                        "n_goal_areas": (goal_counts.reindex(range(L), fill_value=0).to_numpy() > 0).sum(axis=1),
                        "tier": first.reindex(lem_codes)["tier"].to_numpy(),
                        "file": first.reindex(lem_codes)["file"].to_numpy()})
    cg = goal_counts.copy()
    tops = []
    for li in range(L):
        row = cg.loc[li] if li in cg.index else pd.Series(dtype=int)
        row = row[row > 0].sort_values(ascending=False)
        tops.append(", ".join(f"{CODES[int(a)]}:{int(v)}" for a, v in row.head(4).items() if int(a) != area_of[li]))
    tab["top_citing_other_areas"] = tops
    ranked = tab[tab["n_proofs_cross"] >= min_proofs].sort_values(["n_cross", "n_cite"], ascending=[False, False])
    top_tab = ranked.head(top).reset_index(drop=True)
    top_tab.insert(0, "rank", np.arange(1, len(top_tab) + 1))
    m5 = tab["n_cite"] >= 5
    stats["entropy_bits"] = {"lemmas_5plus": int(m5.sum()),
                             "median_all_5plus": float(tab.loc[m5, "goal_entropy_bits"].median()) if m5.any() else None,
                             "median_top": float(top_tab["goal_entropy_bits"].median()) if len(top_tab) else None,
                             "median_goal_areas_all_5plus": float(tab.loc[m5, "n_goal_areas"].median())
                             if m5.any() else None,
                             "median_goal_areas_top": float(top_tab["n_goal_areas"].median()) if len(top_tab) else None}
    stats["top_share_of_cross"] = float(top_tab["n_cross"].sum() / max(1, tot_x.sum()))
    null_sorted = -np.sort(-null.astype(float), axis=1).mean(axis=0)
    curves = {"cross": lorenz_top(tot_x), "within": lorenz_top(tot_w), "null": lorenz_top(null_sorted)}
    return stats, top_tab, curves


# --------------------------------------------------------------------------- 5. retrieval


def neighbours(anchor: np.ndarray, area: np.ndarray, kmax: int) -> dict[int, list[int]]:
    """For each anchor area, the other areas ranked by how often lemmas in them are cited from it."""
    m = (anchor >= 0) & (anchor != area)
    c = pd.DataFrame({"g": anchor[m], "a": area[m]}).value_counts().reset_index(name="n")
    c = c.sort_values(["g", "n", "a"], ascending=[True, False, True])
    return {int(g): d["a"].astype(int).tolist()[:kmax] for g, d in c.groupby("g")}


def retrieval(st: pd.DataFrame, cites: pd.DataFrame, sp: pd.DataFrame, boot: Boot, *, ks: Iterable[int] = KS,
              seed: int = 0) -> dict:
    ks = list(ks)
    kmax = max(ks)
    rng = np.random.default_rng(seed)
    fold = rng.integers(0, 2, st["pidx"].max() + 1)
    pidx_s, move, nres = st["pidx"].to_numpy(), st["move"].to_numpy(), sp["n_res"].to_numpy()
    n = len(st)
    out: dict[str, Any] = {"definition": "steps with an anchor area and 1+ resolved lemma; allowed areas = anchor "
                                         "plus its k most co-cited areas, ranked on the other half of the proofs",
                           "ks": ks}
    for anchor_name in ("goal", "file_area", "proof_area"):
        anc = st[anchor_name].to_numpy()
        c_anc = anc[cites["sidx"]]
        c_area = cites["area"].to_numpy()
        c_fold = fold[cites["pidx"].to_numpy()]
        nb = {f: neighbours(c_anc[c_fold != f], c_area[c_fold != f], kmax) for f in (0, 1)}
        base = (anc >= 0) & (nres >= 1)
        res = {"n_steps": int(base.sum()), "k": {}}
        for k in ks:
            allowed = np.array([(a == g) or (a in nb[f].get(g, [])[:k]) if g >= 0 else True
                                for a, g, f in zip(c_area, c_anc, c_fold)], bool)
            lost = np.bincount(cites["sidx"], weights=~allowed, minlength=n)
            e = {"share_steps_losing_premise": boot.ratio(pidx_s[base], (lost[base] > 0).astype(float)),
                 "share_citations_out": boot.ratio(pidx_s[base], lost[base], nres[base])}
            if anchor_name == "goal":
                for mv, code in (("stay", 1), ("switch", 2)):
                    m = base & (move == code)
                    e[f"share_steps_losing_premise_{mv}"] = boot.ratio(pidx_s[m], (lost[m] > 0).astype(float))
            res["k"][k] = e
        out[anchor_name] = res
    return out


# --------------------------------------------------------------------------- run


def run_variant(data: Data, variant: str, boot: Boot, *, seed: int = 0, n_null: int = 200, top: int = 25,
                say=print) -> tuple[dict, pd.DataFrame, dict]:
    t0 = time.time()
    cites = variant_cites(data, variant)
    sp = step_premises(data.steps, cites)
    st = data.steps
    cov = {"citations": int(len(cites)), "steps_with_resolved": int((sp["n_res"] >= 1).sum()),
           "steps_with_resolved_and_goal": int(((sp["n_res"] >= 1) & (st["goal"] >= 0)).sum()),
           "share_judged_steps_with_resolved": float((sp["n_res"] >= 1).mean()),
           "distinct_lemmas": int(cites["lemma"].nunique()),
           "tiers": {k: int(v) for k, v in cites["tier"].value_counts().items()}}
    res: dict[str, Any] = {"note": VARIANT_NOTES[variant], "coverage": cov}
    res["validation"] = validation(st, sp, boot)
    res["cross_area"] = cross_area(st, cites, sp, boot)
    res["coupling"] = coupling(st, sp, boot)
    res["destination"] = destination(st, cites, sp, boot)
    conc, top_tab, curves = concentration(st, cites, boot, n_null=n_null, seed=seed, top=top)
    res["concentration"] = conc
    res["retrieval"] = retrieval(st, cites, sp, boot, seed=seed)
    say(f"bridge-lemmas: {variant}: {len(cites)} citations, {cov['distinct_lemmas']} lemmas "
        f"({time.time() - t0:.0f}s)")
    return res, top_tab, curves


def run(premise: str | Path = DEFAULT_PREMISE, labels: str | Path = DEFAULT_LABELS, steps: str | Path = DEFAULT_STEPS,
        out: str | Path = DEFAULT_OUT, figures_dir: str | Path | None = DEFAULT_FIGURES, *, n_boot: int = 2000,
        n_null: int = 200, seed: int = 0, variants: Iterable[str] = VARIANTS, figures: bool = True,
        verbose: bool = True, data: Data | None = None) -> dict:
    say = print if verbose else (lambda *a, **k: None)
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if data is None:
        say("bridge-lemmas: reading inputs and resolving citations")
        data = load(read_table(premise), read_table(labels), read_table(steps))
    say(f"bridge-lemmas: {data.notes['steps']} steps in {data.notes['proofs']} proofs; "
        f"premise areas reproduced: {data.notes['premise_areas_reproduced']}")
    boot = Boot(len(data.proofs), n_boot, seed)
    summary: dict[str, Any] = {"inputs": {"premise": str(premise), "labels": str(labels), "steps": str(steps)},
                               "settings": {"n_boot": n_boot, "n_null": n_null, "seed": seed,
                                            "resampling_unit": "proof", "ks": list(KS),
                                            "confidence_bins": list(CONF_BINS)},
                               "data": data.notes, "variants": {}}
    tops, curves_all = [], {}
    for v in variants:
        r, t, cv = run_variant(data, v, boot, seed=seed, n_null=n_null, say=say)
        summary["variants"][v] = r
        tops.append(t.assign(variant=v))
        curves_all[v] = cv
    top = pd.concat(tops, ignore_index=True)
    top["area_name"] = [area_name(CODE_INDEX.get(a, -1)) for a in top["area"]]
    top = top[["variant", "rank", "lemma", "area", "area_name", "n_cite", "n_cross", "cross_share", "n_proofs",
               "n_proofs_cross", "goal_entropy_bits", "n_goal_areas", "top_citing_other_areas", "tier", "file"]]
    top["cross_share"] = top["cross_share"].round(3)
    top["goal_entropy_bits"] = top["goal_entropy_bits"].round(2)
    top.to_csv(out / "top_bridge_lemmas.csv", index=False)
    summary["runtime_seconds"] = round(time.time() - t0, 1)
    pub = public(summary)
    (out / "summary.json").write_text(json.dumps(pub, indent=1, default=str))
    (out / "REPORT.md").write_text(render_report(pub, top))
    if figures:
        cv = curves_all.get("strict") or curves_all.get("main") or {}
        fig = draw_figure(cv, pub["variants"])
        _save(fig, out / "bridge_lemmas", figures_dir)
    say(f"bridge-lemmas: wrote {out} ({time.time() - t0:.0f}s)")
    return pub


# --------------------------------------------------------------------------- figure


def draw_figure(curves: dict, variants: dict):
    """(a) Share of citations carried by the top lemmas (``curves``: the strict variant in ``run``), cross-area
    against same-area and the thinning null; (b) steps losing a cited premise under area-restricted retrieval, by
    the number k of neighbouring areas allowed."""
    import matplotlib
    import matplotlib.pyplot as plt

    from .figures import CATEGORICAL, COLUMN_WIDTH, OTHER, paper_rc

    with matplotlib.rc_context(paper_rc()):
        fig, axes = plt.subplots(1, 2, figsize=(COLUMN_WIDTH, 1.75), layout="constrained")
        ax = axes[0]
        for key, lab, col, ls in (("cross", "Cross-area", CATEGORICAL[1], "-"),
                                  ("within", "Same-area", CATEGORICAL[0], "-"),
                                  ("null", "Cross, null", OTHER, "--")):
            if key in curves:
                d = curves[key]
                ax.plot(d["top_lemmas"], d["share"], color=col, ls=ls, lw=1.2, label=lab)
        ax.set_xscale("log")
        ax.set_xlim(1e-3, 1)
        ax.set_xticks([1e-3, 1e-2, 1e-1, 1], ["0.1%", "1%", "10%", "100%"])
        ax.set_yticks([0, 0.5, 1], ["0", "50%", "100%"])
        ax.set_ylim(0, 1.02)
        ax.set_xlabel("Top lemmas")
        ax.set_ylabel("Share of citations")
        ax.legend(frameon=False, loc="upper left", handlelength=1.4, borderaxespad=0.0, labelspacing=0.25)
        ax.text(-0.3, 1.04, "a", transform=ax.transAxes, fontweight="bold", va="bottom", ha="right")
        ax = axes[1]
        series = [("main", "goal", "Goal, all tiers", CATEGORICAL[1], "-", "o"),
                  ("strict", "goal", "Goal, strict", CATEGORICAL[1], "--", "s"),
                  ("strict", "file_area", "File, strict", CATEGORICAL[0], ":", "^")]
        for v, anc, lab, col, ls, mk in series:
            if v not in variants:
                continue
            items = sorted(variants[v]["retrieval"][anc]["k"].items(), key=lambda t: int(t[0]))[:4]
            ks = [int(k) for k, _ in items]
            e = [x["share_steps_losing_premise"] for _, x in items]
            y = np.array([x["est"] for x in e])
            lo, hi = np.array([x["lo"] for x in e]), np.array([x["hi"] for x in e])
            ax.errorbar(ks, y, yerr=[y - lo, hi - y], color=col, ls=ls, marker=mk, ms=3, lw=1.0, capsize=1.5,
                        label=lab)
        ax.set_xticks(range(4))
        ax.set_xlabel("Areas added, $k$")
        ax.set_ylabel("Steps losing a premise")
        ax.set_ylim(0, 0.62)
        ax.set_yticks([0, 0.2, 0.4, 0.6], ["0", "20%", "40%", "60%"])
        ax.legend(frameon=False, loc="upper right", handlelength=1.8, borderaxespad=0.0, labelspacing=0.25)
        ax.text(-0.3, 1.04, "b", transform=ax.transAxes, fontweight="bold", va="bottom", ha="right")
    return fig


def _save(fig, stem: Path, figures_dir: str | Path | None) -> list[Path]:
    import matplotlib
    import matplotlib.pyplot as plt

    from .figures import paper_rc, save_pdf

    paths = [save_pdf(fig, stem.with_suffix(".pdf"))]
    with matplotlib.rc_context(paper_rc()):
        fig.savefig(stem.with_suffix(".png"), dpi=300)
    paths.append(stem.with_suffix(".png"))
    if figures_dir is not None:
        paths.append(save_pdf(fig, Path(figures_dir) / f"{stem.name}.pdf"))
    plt.close(fig)
    return paths


# --------------------------------------------------------------------------- report


def _f(e: Any, pct: bool = True, nd: int = 1) -> str:
    if not isinstance(e, dict) or e.get("est") is None:
        return "n/a"
    s = 100 if pct else 1
    if pct:
        return f"{e['est'] * s:.{nd}f}% [{e['lo'] * s:.{nd}f}, {e['hi'] * s:.{nd}f}]"
    return f"{e['est']:.{nd}f} [{e['lo']:.{nd}f}, {e['hi']:.{nd}f}]"


def _n(x: Any, spec: str = ".3f") -> str:
    """A number for the report, or 'n/a' when missing."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    return format(x, spec)


def render_report(s: dict, top: pd.DataFrame) -> str:
    d = s["data"]
    L = ["# Bridge lemmas and premise retrieval", "",
         f"Steps the judges saw: {d['steps']:,} in {d['proofs']:,} proofs; judge rule: {d['judge']}; "
         f"{d['steps_with_goal']:,} steps with a goal area; {d['moves']:,} moves, judge switch rate "
         f"{d['judge_switch_rate']:.3f}. Premise areas reproduced from the cited names: "
         f"{d['premise_areas_reproduced']}. 95% intervals: {s['settings']['n_boot']} bootstraps over proofs.", ""]
    for v, r in s["variants"].items():
        c = r["coverage"]
        L += [f"## Variant `{v}`", "", f"{r['note']}. {c['citations']:,} citations of {c['distinct_lemmas']:,} lemmas; "
              f"{c['steps_with_resolved_and_goal']:,} steps with a goal area and a resolved lemma "
              f"({c['share_judged_steps_with_resolved']:.1%} of judged steps have a resolved lemma).", ""]
        va = r["validation"]
        jp = va["judge_vs_premise"]
        L += ["### 1. Step-level judge validation", "",
              "| comparison | steps | accuracy | kappa |", "|---|---|---|---|"]
        for key, lab in (("judge_vs_premise", "judge vs unanimous premise area (2+ premises)"),
                         ("single_premise_steps", "judge vs the single premise's area"),
                         ("mixed_premise_steps_majority", "judge vs majority of mixed premises"),
                         ("judge_vs_file_on_unanimous", "judge vs file area (unanimous steps)"),
                         ("judge_vs_file_all_steps", "judge vs file area (all steps)"),
                         ("premise_vs_file_on_unanimous", "unanimous premise area vs file area")):
            e = va[key]
            if e.get("n"):
                L.append(f"| {lab} | {e['n']:,} | {_f(e['accuracy'])} | {_f(e['kappa'], False, 3)} |")
        L += ["", "By judge consensus confidence (judge vs unanimous premise area):", "",
              "| confidence | steps | accuracy | kappa |", "|---|---|---|---|"]
        for b in va["by_confidence"]:
            if b.get("n"):
                L.append(f"| {b['confidence']} | {b['n']:,} | {_f(b['accuracy'])} | {_f(b['kappa'], False, 3)} |")
        cf = va["confusion_premise_rows_judge_cols"]
        L += ["", "Confusion (rows: unanimous premise area, columns: judge; row shares):", "",
              "| premise \\ judge | " + " | ".join(cf["cols"]) + " |", "|---" * (len(cf["cols"]) + 1) + "|"]
        for rn, row in zip(cf["rows"], cf["row_share"]):
            L.append(f"| {rn} | " + " | ".join(f"{x:.2f}" for x in row) + " |")
        ca = r["cross_area"]
        L += ["", "### 2. Cross-area citation while the goal stays", "",
              "| steps | n | cite another area | citations out of area | conservative |", "|---|---|---|---|---|"]
        for g in ("all", "stay", "switch", "no_next_label"):
            e = ca[g]
            L.append(f"| {g} | {e['n_steps']:,} | {_f(e['share_steps_citing_other_area'])} | "
                     f"{_f(e['share_citations_other_area'])} | "
                     f"{_f(e['share_steps_conservative'])} |")
        st_ = ca["same_taxonomy_file_area"]
        L += ["", f"Switch minus stay: {_f(ca['switch_minus_stay_steps'])} points. Same-taxonomy control "
              f"(lemma area vs theorem file area): {_f(st_['share_steps_citing_other_area'])} of steps "
              f"(stay {_f(st_['stay'])}, switch {_f(st_['switch'])}). Steps with 2+ lemmas spanning 2+ areas: "
              f"{_f(ca['within_step_premise_mix']['share'])}.", "",
              "Cross-area share by resolver tier: " + "; ".join(
                  f"{t} {e['share_cross']:.1%} of {e['citations']:,} citations ({e['share_of_all_cross']:.1%} of all cross)"
                  for t, e in sorted(ca["by_tier"].items(), key=lambda kv: -kv[1]["citations"])) + ".", ""]
        cp = r["coupling"]
        L += ["### 3. Coupling of judge switches and premise-area changes", "",
              "| pairs | n | P(premise change) | P(switch \\| change) | P(switch \\| no change) | odds ratio |",
              "|---|---|---|---|---|---|"]
        for g in ("all_pairs", "adjacent"):
            e = cp[g]
            L.append(f"| {g} | {e['n_pairs']:,} | {_f(e['share_premise_change'])} | "
                     f"{_f(e['p_judge_switch_given_premise_change'])} | "
                     f"{_f(e['p_judge_switch_given_no_premise_change'])} | {_f(e['odds_ratio'], False, 2)} |")
        sh = cp["against_shuffle"]
        L += ["", f"Against a within-proof shuffle on the same {sh['n_pairs']:,} pairs: premise switch rate "
              f"{_f(sh['premise']['switch_rate'], False, 3)} vs shuffle {_f(sh['premise']['shuffle'], False, 3)} "
              f"(ratio {_f(sh['premise']['ratio_to_shuffle'], False, 3)}); judge {_f(sh['judge']['switch_rate'], False, 3)}"
              f" vs {_f(sh['judge']['shuffle'], False, 3)} (ratio {_f(sh['judge']['ratio_to_shuffle'], False, 3)})."]
        de = r["destination"]
        if "share_citing_destination" in de:
            L += ["", f"At {de['n_switch_moves']:,} judge switches a→b with a resolved lemma, the tactic cites a "
                  f"lemma from b in {_f(de['share_citing_destination'])} of moves, against "
                  f"{_f(de['expected_share_from_stay_moves'])} expected from moves that stay in a "
                  f"(lift {_f(de['lift_destination'], False, 2)}). It cites a lemma from a in "
                  f"{_f(de['share_citing_source_at_switch'])} of switches and {_f(de['share_citing_source_at_stay'])} "
                  "of stays.", ""]
        co = r["concentration"]
        if co.get("n_citations"):
            nl = co["cross_null_thinning"]
            L += ["### 4. Concentration of cross-area citations", "",
                  f"{co['n_citations']:,} citations of {co['n_lemmas']:,} lemmas from steps with a goal area; "
                  f"{co['share_cross']:.1%} cross-area.", "",
                  "| citations | Gini | lemmas for 50% | lemmas for 80% | lemmas with any |", "|---|---|---|---|---|"]
            for g in ("cross", "within", "all"):
                e = co[g]
                L.append(f"| {g} | {_n(e['gini'])} | {_n(e['lemmas_for_50pct'], ',')} | "
                         f"{_n(e['lemmas_for_80pct'], ',')} | {e['lemmas_with_any']:,} |")
            L.append(f"| cross, thinning null | {_n(nl['gini_mean'])} [{_n(nl['gini_95'][0])}, {_n(nl['gini_95'][1])}] "
                     f"| {_n(nl['lemmas_for_50pct_mean'], '.0f')} | {_n(nl['lemmas_for_80pct_mean'], '.0f')} | "
                     f"{_n(nl['lemmas_with_any_mean'], '.0f')} |")
            mc = co.get("lemmas_10plus_mostly_cross", {})
            en = co["entropy_bits"]
            ho = co["held_out"]
            L += ["", f"Gini of cross minus null: {_n(co['gini_cross_minus_null'])}. "
                  f"Lemmas with 10+ citations that are mostly cross-area: {_n(mc.get('observed_share'), '.1%')} "
                  f"(null {_n(mc.get('null_share'), '.1%')}, {mc.get('n_lemmas', 0)} lemmas). "
                  f"Top {len(top[top['variant'] == v])} bridge lemmas carry {co['top_share_of_cross']:.1%} of cross "
                  f"citations. Goal-area entropy, median: {_n(en['median_all_5plus'], '.2f')} bits (lemmas with 5+ "
                  f"citations), {_n(en['median_top'], '.2f')} bits (top list); distinct citing goal areas, median "
                  f"{_n(en['median_goal_areas_all_5plus'], '.0f')} and {_n(en['median_goal_areas_top'], '.0f')}.", "",
                  f"Held out ({ho['n_splits']} random half splits of the proofs; rank on one half, count on the other):",
                  "", "| top N | cross by cross rank | cross by popularity rank | within by within rank |",
                  "|---|---|---|---|"]
            for n in (25, 100, 500):
                L.append(f"| {n} | {_f(ho[f'cross_by_cross_top{n}'])} | {_f(ho[f'cross_by_popularity_top{n}'])} | "
                         f"{_f(ho[f'within_by_within_top{n}'])} |")
            L.append("")
        rt = r["retrieval"]
        L += ["### 5. Area-restricted premise retrieval", "",
              "| anchor | k | steps losing a premise | citations out | stay | switch |", "|---|---|---|---|---|---|"]
        for anc in ("goal", "file_area", "proof_area"):
            for k, e in rt[anc]["k"].items():
                L.append(f"| {anc} | {k} | {_f(e['share_steps_losing_premise'])} | {_f(e['share_citations_out'])} | "
                         f"{_f(e.get('share_steps_losing_premise_stay'))} | "
                         f"{_f(e.get('share_steps_losing_premise_switch'))} |")
        t = top[top["variant"] == v].head(25)
        if len(t):
            L += ["", "### Top bridge lemmas", "", "| # | lemma | area | cites | cross | share | proofs | top other citing areas |",
                  "|---|---|---|---|---|---|---|---|"]
            for x in t.itertuples():
                L.append(f"| {x.rank} | `{x.lemma}` | {x.area} | {x.n_cite} | {x.n_cross} | {x.cross_share:.2f} | "
                         f"{x.n_proofs} | {x.top_citing_other_areas} |")
        L.append("")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m markov_lean.bridge_lemmas", description=__doc__.split("\n\n")[0])
    p.add_argument("--premise", default=DEFAULT_PREMISE, help="labels.parquet of markov-lean premise-labels")
    p.add_argument("--labels", default=DEFAULT_LABELS, help="judge labels (consensus rule of bridges.judge_areas)")
    p.add_argument("--steps", default=DEFAULT_STEPS, help="the steps the judges saw")
    p.add_argument("--out", default=DEFAULT_OUT)
    p.add_argument("--figures-dir", default=str(DEFAULT_FIGURES), help="also write the PDF here ('' to skip)")
    p.add_argument("--n-boot", type=int, default=2000)
    p.add_argument("--n-null", type=int, default=200)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--variants", nargs="+", default=list(VARIANTS), choices=VARIANTS)
    p.add_argument("--no-figures", action="store_true")
    a = p.parse_args(argv)
    run(a.premise, a.labels, a.steps, a.out, a.figures_dir or None, n_boot=a.n_boot, n_null=a.n_null, seed=a.seed,
        variants=a.variants, figures=not a.no_figures)
    return 0


if __name__ == "__main__":
    sys.exit(main())

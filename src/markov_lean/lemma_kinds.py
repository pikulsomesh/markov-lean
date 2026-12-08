"""Which lemmas a proof cites when it changes area for good, when it makes a detour, and when it stays.

    python -m markov_lean.lemma_kinds --premise results/premise-switches/all_proofs/labels.parquet \\
        --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet \\
        --out results/robustness/lemma_kinds --text results/robustness/lemma_kinds/notes.json

No API call; under a minute on a 4-vCPU cloud machine (``--text`` adds the interpretation paragraphs).  The question comes from a reviewer: are the
"cross-area" lemmas that the paper counts mostly library plumbing (casts, coercions, scalar actions,
algebra maps) rather than knowledge from another field?

**Steps and kinds.**  Each proof is read as its sequence of consensus-labelled steps (steps where the two
Claude judges give the same two-digit MSC 2020 code, in step order), the same sequences as the paper's
switch statistics.  The tactic at labelled step t carries the move from the area of t to the area of the
next labelled step.  The move is a *stay* when the two areas agree.  A switch from area A to area B is a
*detour* when A appears again later in the proof (the proof stepped out, for instance to settle a side
condition, and came back) and a *lasting move* when A never reappears.  The last labelled step of a proof
has no move (kind ``end``).

**Citations.**  The lemma names a tactic cites, parsed from its text and placed in Mathlib files by the
resolver of :mod:`markov_lean.premise_areas` (via :func:`markov_lean.bridge_lemmas.load`).  Two tier sets:
``strict`` (the name is indexed as written or inside the theorem's own namespaces; the paper's headline
retrieval number uses it) and ``all`` (adds the two heuristic tiers, which place a name by its namespace or
by the one area of the indexed names it ends).  A lemma's area is the MSC code of its Mathlib folder
(``configs/premise_msc.yaml``); glue folders and no-area folders give none.

**Plumbing** (:data:`PLUMBING`, :func:`plumbing_category`): a citation is plumbing when its cited text or
its resolved name matches one of the written name patterns (casts and coercions, scalar actions, algebra
maps, homomorphism laws, unfolding and logic lemmas, extensionality and membership, basic ring and order
identities, trivial-value simp lemmas), or when it resolves into a glue folder or a no-area folder of the
folder map.  The *narrow* definition keeps only the reviewer's own list: casts and coercions, scalar
actions, algebra maps.

**Analyses** (95% percentile intervals from 2,000 bootstraps over proofs, the resampling of
:mod:`markov_lean.bridge_lemmas`, so the paper's interval is reproduced exactly):

1. per kind, the share of steps that cite any name, a resolved lemma, a non-plumbing lemma, only plumbing;
2. lemma enrichment by weighted log-odds with an informative Dirichlet prior (Monroe, Colaresi and Quinn,
   2008): lasting moves against stays, detours against stays, lasting moves against detours;
3. interface lemmas: at lasting moves and detours A to B, how often a cited lemma's own area is B, A or
   neither, against the rate at which stays in A cite a lemma from B;
4. the reviewer's retrieval question: the share of steps citing a lemma from another area than the goal,
   with plumbing kept (the paper's number) and with narrow or broad plumbing removed, overall and by kind;
5. worked examples of lasting moves carried by a lemma from the destination area.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``enrichment.csv``, ``plumbing_top.csv``,
``examples.csv``.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd
from scipy import sparse

KEY = ["proof_id", "step"]
KINDS = ("stay", "detour", "lasting")
STRICT = frozenset({"annotated", "exact", "namespace_open"})
TIER_SETS = ("strict", "all")
PRIOR_STRENGTH = 1000.0
MIN_CITES = 10

DEFAULT_PREMISE = "results/premise-switches/all_proofs/labels.parquet"
DEFAULT_LABELS = "data/pilot3/judge_labels.parquet"
DEFAULT_STEPS = "data/pilot3/sample_steps.parquet"
DEFAULT_OUT = "results/robustness/lemma_kinds"

# ----------------------------------------------------------------------------- kinds


def move_kinds(areas: Sequence[Any]) -> list[str]:
    """Kind of the move out of each position of one proof's labelled area sequence.

    ``stay`` when the next area is the same, ``detour`` when the area left reappears anywhere later,
    ``lasting`` when it never does, ``end`` at the last position.
    """
    a = list(areas)
    out = []
    for i in range(len(a)):
        if i == len(a) - 1:
            out.append("end")
        elif a[i] == a[i + 1]:
            out.append("stay")
        elif a[i] in a[i + 1:]:
            out.append("detour")
        else:
            out.append("lasting")
    return out


def kind_table(steps: pd.DataFrame) -> pd.DataFrame:
    """Kinds for every labelled step (``goal >= 0``) of ``steps`` (columns ``pidx, step, goal``).

    Adds ``kind``, ``nxt`` (area of the next labelled step, -1 at the end), ``adjacent`` (the next labelled
    step is the next tactic step) and ``room`` (labelled steps after the next one, so a lasting move with
    room 0 goes into the proof's last labelled step and could not have returned).  Unlabelled steps get
    kind ``none``.
    """
    st = steps.copy()
    st["kind"], st["nxt"], st["adjacent"], st["room"] = "none", -1, False, -1
    lab = st[st["goal"] >= 0].sort_values(["pidx", "step"], kind="stable")
    kinds, nxt, adj, room = [], [], [], []
    for _, g in lab.groupby("pidx", sort=False):
        a, s = g["goal"].tolist(), g["step"].tolist()
        n = len(a)
        kinds += move_kinds(a)
        nxt += a[1:] + [-1]
        adj += [s[i + 1] == s[i] + 1 for i in range(n - 1)] + [False]
        room += [n - i - 2 for i in range(n - 1)] + [-1]
    st.loc[lab.index, "kind"] = kinds
    st.loc[lab.index, "nxt"] = nxt
    st.loc[lab.index, "adjacent"] = adj
    st.loc[lab.index, "room"] = room
    st["nxt"] = st["nxt"].astype("int64")
    st["room"] = st["room"].astype("int64")
    st["adjacent"] = st["adjacent"].astype(bool)
    return st


# ----------------------------------------------------------------------------- plumbing

_ARITH = r"(?:mul|add|sub|neg|div|inv|pow|sq|smul|nsmul|zsmul|one|zero|two|tsub|abs|half)"
# (category, narrow?, description, pattern on a name's last component or, for "full", on the whole name)
PLUMBING: tuple[tuple[str, bool, str, str, str], ...] = (
    ("cast", True, "casts and coercions between number systems or types (Nat.cast_add, coe_mk, ofReal_re, "
     "toReal_nonneg)", "full",
     r"[cC]ast|coe(?!ff)|Coe|ofNat|OfNat|ofReal|toReal|toNNReal|ofNNReal|toENNReal|ofENNReal|toNat|ofInt|natAbs_cast"),
    ("scalar_action", True, "scalar actions (smul_eq_mul, norm_smul, nsmul_eq_mul, IsScalarTower)", "full",
     r"smul|SMul|IsScalarTower"),
    ("algebra_map", True, "algebra maps (algebraMap_eq, Algebra.smul_def)", "full",
     r"algebraMap|algebra_map|(^|\.)Algebra\.|^Algebra\b"),
    ("morphism_law", False, "homomorphism laws (map_add, map_pow, map_sum)", "last",
     r"^map_(add|sub|mul|neg|zero|one|pow|sum|prod|inv|div|smul|nsmul|zsmul|natCast|intCast|ofNat|finset_sum|"
     r"finset_prod|list_prod|list_sum|multiset_sum|multiset_prod|sub_\w+|add_\w+|mul_\w+)'?$"),
    ("unfolding", False, "unfolding and definitional lemmas (foo_def, foo_apply, foo_mk, id_eq, comp_apply, "
     "Function.*)", "full",
     r"(_def|_apply|_mk|_eq_def|_toFun|_coe_fn)'?$|(^|\.)(id_eq|comp_apply|funext|congrArg|congr_arg|congrFun|"
     r"congr_fun|eq_rec_constant|cast_eq|rfl)$|^Function\.|^(Eq|Iff|And|Or|Ne|Not|HEq|Exists)\."),
    ("logic", False, "propositional logic and if-then-else (if_pos, not_lt, and_comm, exists_prop, ne_eq)",
     "full",
     r"(^|\.)(if_pos|if_neg|dif_pos|dif_neg|ite_true|ite_false|ite_eq_\w+|ne_eq|eq_self_iff_true|eq_comm|ne_comm|"
     r"of_eq_true|eq_true|eq_false|true_and|and_true|false_or|or_false|imp_self|iff_self|by_contra|"
     r"not_(lt|le|and|or|not|forall|exists|true|false|imp|iff|ne)\w*|(and|or|iff|imp)_\w+|"
     r"(exists|forall)_(eq|prop|const|and|imp|true|false|or|apply_eq|eq')\w*)$|^(Classical|Decidable|Bool)\."),
    ("ext_mem", False, "extensionality and membership (ext_iff, Set.mem_setOf_eq, Finset.mem_univ, add_mem)",
     "last", r"(^|_)ext(_iff)?'?$|(^|_)mem(_|'|$)"),
    ("ring_identity", False, "basic ring identities (mul_comm, pow_succ, two_mul, div_div, sub_self)", "last",
     rf"^{_ARITH}_(comm|assoc|left_comm|right_comm|add|mul|sub|neg|div|inv|one|zero|self|two|pow|succ|sq|"
     r"cancel\w*|eq_\w+|div_\w+|mul_\w+|add_\w+|sub_\w+|neg_\w+|inv_\w+|pow_\w+|one_\w+|zero_\w+|self_\w+|"
     r"right_inj|left_inj|right_comm|comm_\w+)'?₀?'?$|^(sq|pow_two|two_mul|mul_two)$"),
    ("order_identity", False, "basic order and inequality facts (le_trans, lt_of_le_of_lt, le_max_left, "
     "mul_le_mul, div_pos, half_pos, sq_nonneg)", "last",
     r"^(le|lt|ge|gt)_(refl|rfl|trans|antisymm|irrefl|total|asymm|of_(lt|le|eq|not_le|not_lt|pow)\w*|succ\w*|or_\w+|iff_\w+|max_\w+|"
     r"min_\w+|sup_\w+|inf_\w+|add_\w+|mul_\w+|div_\w+|sub_\w+|trans\w*|imp_\w+|not_\w+)'?$|"
     r"^(max|min|sup|inf)_\w+$|^(le_rfl|le_refl|ge_iff_le|gt_iff_lt|eq_or_lt_of_le|lt_or_le|le_or_lt|"
     r"lt_trichotomy|lt_asymm|le_total)$|"
     rf"^{_ARITH}_(pos|nonneg|neg|nonpos|lt\w*|le\w*|ne_zero\w*|pos_\w+|nonneg_\w+|mono\w*|strictMono\w*|"
     r"lt_\w+|le_\w+)'?₀?$|^(zero|one)_(lt|le)_\w+$"),
    ("trivial_value", False, "trivial-value simp lemmas of norm_num style (pow_zero, norm_one, sub_self, "
     "two_ne_zero, Nat.succ_eq_add_one)", "last",
     r"(_zero|_one|_self|_ne_zero|_succ)'?$|^(zero|one|succ|pred)_\w+|(^|_)(succ|pred)_"),
)
NARROW = frozenset(c for c, narrow, *_ in PLUMBING if narrow)
FOLDER_CATEGORIES = {"glue_folder": "lemma resolves into a glue folder of the folder map (logic, sets, basic "
                                    "order, ordered-ring inequalities, basic group and ring identities)",
                     "no_area_folder": "lemma resolves into a folder the map gives no area (Init, Tactic, most "
                                       "of Data)"}
_COMPILED = [(c, scope, re.compile(p)) for c, _, _, scope, p in PLUMBING]


_PROJECTION = re.compile(r"\.(\d+|mp|mpr|le|lt|ne|ne'|ge|gt|symm|trans|trans_le|trans_lt|elim|out|mt|resolve_left|"
                         r"resolve_right|not_lt|not_le)$")


def strip_projections(name: str) -> str:
    """Drop trailing projections and dot-notation uses of a lemma (``foo_iff.1``, ``pi_pos.le``) to get the lemma."""
    prev = None
    while prev != name and "." in name:
        prev, name = name, _PROJECTION.sub("", name)
    return name


def plumbing_category(name: str, full: str | None = None) -> str:
    """First matching plumbing category of a cited name (and its resolved full name), or ``''``.

    Trailing projections (``.1``, ``.mpr``, ``.le``) are dropped first.  ``scope == 'last'`` patterns are
    matched on the last dotted component, ``'full'`` patterns on the whole name; both names are tried.
    """
    names = [strip_projections(n) for n in dict.fromkeys([name, full]) if n]
    for cat, scope, rx in _COMPILED:
        for n in names:
            target = n.split(".")[-1] if scope == "last" else n
            if rx.search(target):
                return cat
    return ""


def citation_plumbing(cites: pd.DataFrame) -> pd.Series:
    """Plumbing category per citation row (``name, lemma, area, area_glue``): name patterns, then folders."""
    cache: dict = {}
    cats = []
    for n, lem, a, ag in zip(cites["name"], cites["lemma"], cites["area"], cites["area_glue"]):
        k = (n, lem)
        if k not in cache:
            cache[k] = plumbing_category(n, lem)
        c = cache[k]
        if not c and a < 0:
            c = "glue_folder" if ag >= 0 else "no_area_folder"
        cats.append(c)
    return pd.Series(cats, index=cites.index, dtype=object)


def is_narrow(cat: str) -> bool:
    return cat in NARROW


# ----------------------------------------------------------------------------- bootstrap


class Boot:
    """Bootstrap over proofs, the same draws as :class:`markov_lean.bridge_lemmas.Boot` for a given seed."""

    def __init__(self, n_proofs: int, n_boot: int = 2000, seed: int = 0):
        rng = np.random.default_rng(seed)
        self.P, self.B = n_proofs, n_boot
        self.W = np.empty((n_boot, n_proofs), np.float32)
        for b in range(n_boot):
            self.W[b] = np.bincount(rng.integers(0, n_proofs, n_proofs), minlength=n_proofs)

    def sums(self, pidx, values=None) -> tuple[float, np.ndarray]:
        v = np.bincount(np.asarray(pidx, int), weights=None if values is None else np.asarray(values, float),
                        minlength=self.P)
        return float(v.sum()), self.W @ v.astype(np.float32)

    def ratio(self, pidx, num, den=None) -> dict:
        n, nb = self.sums(pidx, num)
        d, db = self.sums(pidx, den)
        with np.errstate(divide="ignore", invalid="ignore"):
            b = nb.astype(float) / db.astype(float)
        out = interval(n / d if d else float("nan"), b)
        out.update({"num": n, "den": d, "_boot": b})
        return out

    def table(self, rows, cols, n_cols, values=None) -> tuple[np.ndarray, np.ndarray]:
        """Totals and bootstrap totals of a proof x column count table."""
        vals = np.ones(len(rows), np.float32) if values is None else np.asarray(values, np.float32)
        M = sparse.csr_matrix((vals, (np.asarray(rows, int), np.asarray(cols, int))), shape=(self.P, n_cols))
        return np.asarray(M.sum(axis=0)).ravel(), np.asarray((M.T @ self.W.T).T)


def interval(est: float, boot: np.ndarray) -> dict:
    b = np.asarray(boot, float)
    b = b[np.isfinite(b)]
    lo, hi = np.percentile(b, [2.5, 97.5]) if len(b) else (np.nan, np.nan)
    return {"est": float(est), "lo": float(lo), "hi": float(hi)}


def diff(a: dict, b: dict) -> dict:
    return interval(a["est"] - b["est"], a["_boot"] - b["_boot"])


def public(d: Any) -> Any:
    if isinstance(d, dict):
        return {str(k): public(v) for k, v in d.items() if not str(k).startswith("_")}
    if isinstance(d, (list, tuple)):
        return [public(v) for v in d]
    if isinstance(d, np.integer):
        return int(d)
    if isinstance(d, (np.floating, float)):
        return None if not math.isfinite(float(d)) else float(d)
    if isinstance(d, np.bool_):
        return bool(d)
    return d


# ----------------------------------------------------------------------------- log-odds


def log_odds(y1: np.ndarray, y2: np.ndarray, prior: np.ndarray, n1: float | None = None,
             n2: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Weighted log-odds ratio with an informative Dirichlet prior (Monroe, Colaresi and Quinn, 2008).

    ``y1, y2``: counts per item in the two groups; ``prior``: Dirichlet pseudo-counts per item (alpha_w);
    ``n1, n2``: group totals (default: the sums of ``y1, y2``).  Returns ``(delta, z)`` where
    ``delta_w = log((y1+a)/(n1+a0-y1-a)) - log((y2+a)/(n2+a0-y2-a))`` and
    ``z_w = delta_w / sqrt(1/(y1+a) + 1/(y2+a))``; positive z means more frequent in group 1.
    """
    y1, y2, a = (np.asarray(x, float) for x in (y1, y2, prior))
    n1 = float(y1.sum()) if n1 is None else float(n1)
    n2 = float(y2.sum()) if n2 is None else float(n2)
    a0 = float(a.sum())
    delta = np.log((y1 + a) / (n1 + a0 - y1 - a)) - np.log((y2 + a) / (n2 + a0 - y2 - a))
    z = delta / np.sqrt(1.0 / (y1 + a) + 1.0 / (y2 + a))
    return delta, z


# ----------------------------------------------------------------------------- data


def lemma_identity(name: str, lemma: str, tier: str) -> str:
    """The resolved full name for exactly placed names, the cited text for the heuristic tiers.

    The heuristic tiers can attach a bare root name to the one namespaced lemma of the index that ends with
    it (``smul_eq_mul`` as ``Ordinal.smul_eq_mul``), so their resolved names are not trusted as identities.
    """
    return lemma if tier in STRICT else name


def mathlib_folder(path: str, depth: int = 2) -> str:
    if not isinstance(path, str) or not path:
        return ""
    p = path.split("Mathlib/", 1)[-1] if "Mathlib/" in path else path
    parts = p.replace(".lean", "").split("/")
    return "/".join(parts[:min(depth, len(parts) - 1)]) or parts[0]


def load_data(premise: str | Path, labels: str | Path, steps: str | Path) -> tuple[pd.DataFrame, pd.DataFrame, list,
                                                                                     dict]:
    """Steps with kinds and citations with plumbing categories (lazy import: the loader needs the full package)."""
    from .bridge_lemmas import load

    prem = pd.read_parquet(premise)
    lab = pd.read_parquet(labels)
    stp = pd.read_parquet(steps, columns=["proof_id", "step", "tactic"])
    data = load(prem, lab, stp)
    st = kind_table(data.steps)
    prem = prem.assign(proof_id=prem["proof_id"].astype(str), step=pd.to_numeric(prem["step"]).astype("int64"))
    stp = stp.assign(proof_id=stp["proof_id"].astype(str), step=pd.to_numeric(stp["step"]).astype("int64"))
    st = st.merge(prem[KEY + ["cited"]].drop_duplicates(KEY), on=KEY, how="left")
    st = st.merge(stp[KEY + ["tactic"]].drop_duplicates(KEY), on=KEY, how="left")
    st["n_cited"] = [len(c.split()) if isinstance(c, str) else 0 for c in st["cited"]]
    st["any_name_nonplumb"] = [any(not plumbing_category(n) for n in c.split()) if isinstance(c, str) else False
                               for c in st["cited"]]
    c = data.cites.copy()
    c["ident"] = [lemma_identity(n, lem, t) for n, lem, t in zip(c["name"], c["lemma"], c["tier"])]
    c["plumb"] = citation_plumbing(c)
    c["strict"] = c["tier"].isin(STRICT)
    c["folder"] = [mathlib_folder(f) for f in c["file"]]
    return st, c, data.proofs, data.notes


# ----------------------------------------------------------------------------- 1. coverage by kind


def _flags(n: int, cites: pd.DataFrame, mask: np.ndarray) -> np.ndarray:
    return np.bincount(cites["sidx"].to_numpy()[mask], minlength=n) > 0


def coverage(st: pd.DataFrame, cites: pd.DataFrame, boot: Boot) -> dict:
    """Per kind: shares of steps citing any name, a resolved lemma, a non-plumbing lemma, only plumbing."""
    n = len(st)
    pidx, kind = st["pidx"].to_numpy(), st["kind"].to_numpy()
    out: dict[str, Any] = {}
    for ts in TIER_SETS:
        c = cites if ts == "all" else cites[cites["strict"]]
        pl = c["plumb"].to_numpy()
        res = _flags(n, c, np.ones(len(c), bool))
        nonpl = _flags(n, c, pl == "")
        non_narrow = _flags(n, c, ~np.isin(pl, list(NARROW)))
        area_np = _flags(n, c, (pl == "") & (c["area"].to_numpy() >= 0))
        tab = {}
        for k in KINDS + ("switch", "all_moves"):
            m = (kind == k) if k in KINDS else (np.isin(kind, ["detour", "lasting"]) if k == "switch"
                                                  else np.isin(kind, KINDS))
            mr = m & res
            tab[k] = {"steps": int(m.sum()),
                      "cites_any_name": boot.ratio(pidx[m], (st["n_cited"].to_numpy()[m] > 0).astype(float)),
                      "cites_nonplumbing_name_any_tier_or_unresolved": boot.ratio(
                          pidx[m], st["any_name_nonplumb"].to_numpy()[m].astype(float)),
                      "cites_resolved": boot.ratio(pidx[m], res[m].astype(float)),
                      "cites_nonplumbing": boot.ratio(pidx[m], nonpl[m].astype(float)),
                      "cites_non_narrow": boot.ratio(pidx[m], non_narrow[m].astype(float)),
                      "cites_nonplumbing_with_area": boot.ratio(pidx[m], area_np[m].astype(float)),
                      "only_plumbing_among_citing": boot.ratio(pidx[mr], (~nonpl[mr]).astype(float)),
                      "only_narrow_among_citing": boot.ratio(pidx[mr], (~non_narrow[mr]).astype(float))}
        for a, b in (("lasting", "stay"), ("detour", "stay"), ("lasting", "detour")):
            tab[f"{a}_minus_{b}"] = {k: diff(tab[a][k], tab[b][k]) for k in
                                     ("cites_resolved", "cites_nonplumbing", "only_plumbing_among_citing")}
        km = np.isin(kind, KINDS)
        names_total = int(st.loc[km, "n_cited"].sum())
        ck = c[km[c["sidx"].to_numpy()]]
        cats = ck["plumb"].replace("", "not plumbing").value_counts()
        out[ts] = {"by_kind": tab,
                   "names_cited_on_move_steps": names_total,
                   "citations_resolved": int(len(ck)),
                   "share_names_resolved": len(ck) / max(1, names_total),
                   "citation_categories": {k: int(v) for k, v in cats.items()}}
    return out


# ----------------------------------------------------------------------------- 2. enrichment


def enrichment(st: pd.DataFrame, cites: pd.DataFrame, *, min_cites: int = MIN_CITES,
               prior_strength: float = PRIOR_STRENGTH, min_room: int = 0) -> pd.DataFrame:
    """Per lemma identity: distinct-step citation counts by kind and log-odds z for three comparisons.

    Counts one citation per (step, lemma).  The prior is ``prior_strength`` times each lemma's share of all
    citations on move steps.  ``min_room`` restricts switches to those with at least that many labelled
    steps after the destination (a position check; stays are kept whole).
    """
    kind = st["kind"].to_numpy()
    room = st["room"].to_numpy()
    c = cites.assign(kind=kind[cites["sidx"]], room=room[cites["sidx"]])
    c = c[c["kind"].isin(KINDS)]
    if min_room:
        c = c[(c["kind"] == "stay") | (c["room"] >= min_room)]
    c = c.drop_duplicates(["sidx", "ident"])
    cnt = c.groupby(["ident", "kind"]).size().unstack(fill_value=0).reindex(columns=list(KINDS), fill_value=0)
    totals = cnt.sum(axis=0)
    prior = cnt.sum(axis=1) / cnt.to_numpy().sum() * prior_strength
    res = cnt.copy()
    for a, b in (("lasting", "stay"), ("detour", "stay"), ("lasting", "detour")):
        _, z = log_odds(cnt[a], cnt[b], prior, totals[a], totals[b])
        res[f"z_{a}_vs_{b}"] = z
    res["total"] = cnt.sum(axis=1)
    res = res[res["total"] >= min_cites].copy()
    # descriptors: plumbing category, area, folder, tier, most common move among its switch citations
    first = c.sort_values("strict", ascending=False).drop_duplicates("ident").set_index("ident")
    res["plumbing"] = first["plumb"].reindex(res.index).fillna("")
    res["area"] = first["area"].reindex(res.index)
    res["folder"] = first["folder"].reindex(res.index).fillna("")
    res["strict_tier"] = first["strict"].reindex(res.index).fillna(False)
    gl = st["goal"].to_numpy()
    nx = st["nxt"].to_numpy()
    c2 = c.assign(src=gl[c["sidx"]], dst=nx[c["sidx"]])
    for k in ("lasting", "detour"):
        s = c2[c2["kind"] == k]
        top = s.groupby(["ident", "src", "dst"]).size().reset_index(name="n").sort_values(
            ["ident", "n", "src", "dst"], ascending=[True, False, True, True]).drop_duplicates("ident")
        res[f"top_pair_{k}"] = top.set_index("ident").reindex(res.index).apply(
            lambda r: (int(r["src"]), int(r["dst"]), int(r["n"])) if pd.notna(r["n"]) else None, axis=1)
    return res.reset_index().rename(columns={"ident": "lemma"})


# ----------------------------------------------------------------------------- 3. interface lemmas


def _codes() -> int:
    from .msc import CODES

    return len(CODES)


def interface(st: pd.DataFrame, cites: pd.DataFrame, boot: Boot) -> dict:
    """At switches A to B with an area-bearing lemma: shares citing a lemma from B, from A, from neither."""
    K = _codes()
    n = len(st)
    pidx, kind, goal, nxt = (st[c].to_numpy() for c in ("pidx", "kind", "goal", "nxt"))
    out: dict[str, Any] = {}
    for ts in TIER_SETS:
        for mode in ("all_lemmas", "non_plumbing", "non_narrow"):
            c = cites if ts == "all" else cites[cites["strict"]]
            c = c[c["area"] >= 0]
            if mode == "non_plumbing":
                c = c[c["plumb"] == ""]
            elif mode == "non_narrow":
                c = c[~c["plumb"].isin(list(NARROW))]
            si, ar = c["sidx"].to_numpy(), c["area"].to_numpy()
            has = np.bincount(si, minlength=n) > 0
            in_dst = np.bincount(si, weights=(ar == nxt[si]), minlength=n) > 0
            in_src = np.bincount(si, weights=(ar == goal[si]), minlength=n) > 0
            other = np.bincount(si, weights=(ar != nxt[si]) & (ar != goal[si]), minlength=n) > 0
            # expected rate of citing area B from stays in A (per proof tables, bootstrapped)
            ms = (kind == "stay") & has
            cs = c[ms[si]]
            pair = goal[cs["sidx"]] * K + cs["area"].to_numpy()
            cs = pd.DataFrame({"s": cs["sidx"].to_numpy(), "pair": pair}).drop_duplicates()
            hit_tot, hit_b = boot.table(pidx[cs["s"]], cs["pair"], K * K)
            den_tot, den_b = boot.table(pidx[ms], goal[ms], K)
            res: dict[str, Any] = {}
            room2 = st["room"].to_numpy() >= 2
            for k in ("lasting", "detour", "lasting_room2"):
                mk = (kind == "lasting") & room2 if k == "lasting_room2" else kind == k
                m = mk & has
                r = {"steps": int(m.sum()), "kind_steps": int(mk.sum()),
                     "destination_of_all_kind_steps": boot.ratio(pidx[mk], in_dst[mk].astype(float)),
                     "lemma_in_destination": boot.ratio(pidx[m], in_dst[m].astype(float)),
                     "lemma_in_origin": boot.ratio(pidx[m], in_src[m].astype(float)),
                     "lemma_in_other_area": boot.ratio(pidx[m], other[m].astype(float)),
                     "destination_only": boot.ratio(pidx[m], (in_dst & ~in_src)[m].astype(float)),
                     "origin_not_destination": boot.ratio(pidx[m], (in_src & ~in_dst)[m].astype(float)),
                     "neither": boot.ratio(pidx[m], (~in_src & ~in_dst)[m].astype(float))}
                sw_tot, sw_b = boot.table(pidx[m], goal[m] * K + nxt[m], K * K)
                with np.errstate(divide="ignore", invalid="ignore"):
                    p = np.nan_to_num(hit_tot / np.repeat(den_tot, K))
                    pb = np.nan_to_num(hit_b / np.repeat(den_b, K, axis=1))
                exp_tot = float((sw_tot * p).sum() / max(1, sw_tot.sum()))
                exp_b = (sw_b * pb).sum(axis=1) / np.maximum(1, sw_b.sum(axis=1))
                r["expected_destination_from_stays"] = interval(exp_tot, exp_b)
                obs = r["lemma_in_destination"]
                with np.errstate(divide="ignore", invalid="ignore"):
                    r["destination_lift"] = interval(obs["est"] / exp_tot if exp_tot else float("nan"),
                                                     obs["_boot"] / exp_b)
                res[k] = r
            res["lasting_minus_detour"] = {x: diff(res["lasting"][x], res["detour"][x]) for x in
                                           ("lemma_in_destination", "lemma_in_origin", "neither")}
            m = (kind == "stay") & has
            res["stay"] = {"steps": int(m.sum()),
                           "lemma_in_own_area": boot.ratio(pidx[m], in_src[m].astype(float)),
                           "lemma_in_other_area": boot.ratio(pidx[m], other[m].astype(float))}
            out[f"{ts}/{mode}"] = res
    return out


# ----------------------------------------------------------------------------- 4. retrieval loss


def retrieval_loss(st: pd.DataFrame, cites: pd.DataFrame, boot: Boot) -> dict:
    """Share of steps citing a lemma from another area than the goal, plumbing kept or removed.

    Base: steps with a goal area and at least one area-bearing lemma under the paper's definition (glue
    folders give no area), as in ``bridge_lemmas.retrieval`` at k = 0.  ``kept_base`` divides instead by
    the steps that still cite an area-bearing lemma after the removal.
    """
    n = len(st)
    pidx, kind, goal = st["pidx"].to_numpy(), st["kind"].to_numpy(), st["goal"].to_numpy()
    adj = st["adjacent"].to_numpy()
    groups = {"all steps with a goal area": goal >= 0, "stay": kind == "stay", "detour": kind == "detour",
              "lasting": kind == "lasting", "end (no next label)": kind == "end",
              "switch, adjacent steps only": np.isin(kind, ["detour", "lasting"]) & adj,
              "lasting, room 2+": (kind == "lasting") & (st["room"].to_numpy() >= 2)}
    out: dict[str, Any] = {}
    for ts in TIER_SETS:
        c0 = cites if ts == "all" else cites[cites["strict"]]
        base = (goal >= 0) & (np.bincount(c0.loc[c0["area"] >= 0, "sidx"], minlength=n) > 0)
        res = {}
        ca = c0[(c0["area"] >= 0) & (goal[c0["sidx"]] >= 0)]
        cross = ca[ca["area"].to_numpy() != goal[ca["sidx"]]]
        cp = pidx[cross["sidx"]]
        res["cross_citations"] = {"n": int(len(cross)),
                                  "share_narrow_plumbing": boot.ratio(cp, cross["plumb"].isin(list(NARROW)).to_numpy()
                                                                      .astype(float)),
                                  "share_plumbing": boot.ratio(cp, (cross["plumb"] != "").to_numpy().astype(float))}
        for mode in ("glue folders kept", "paper", "no narrow plumbing", "no plumbing"):
            if mode == "glue folders kept":
                c = c0.assign(area=c0["area_glue"])
            else:
                c = c0
            c = c[c["area"] >= 0]
            if mode == "no narrow plumbing":
                c = c[~c["plumb"].isin(list(NARROW))]
            elif mode == "no plumbing":
                c = c[c["plumb"] == ""]
            si = c["sidx"].to_numpy()
            kept = np.bincount(si, minlength=n) > 0
            lost = np.bincount(si, weights=c["area"].to_numpy() != goal[si], minlength=n) > 0
            row = {}
            for g, gm in groups.items():
                m = base & gm & (goal >= 0)
                mk = gm & (goal >= 0) & kept
                row[g] = {"steps": int(m.sum()), "share": boot.ratio(pidx[m], lost[m].astype(float)),
                          "kept_base_steps": int(mk.sum()),
                          "share_kept_base": boot.ratio(pidx[mk], lost[mk].astype(float))}
            row["of_all_goal_steps"] = boot.ratio(pidx[goal >= 0], lost[goal >= 0].astype(float))
            res[mode] = row
        for g in groups:
            res.setdefault("paper_minus_no_plumbing", {})[g] = diff(res["paper"][g]["share"],
                                                                    res["no plumbing"][g]["share"])
        res["lasting_minus_stay"] = {mode: diff(res[mode]["lasting"]["share"], res[mode]["stay"]["share"])
                                     for mode in ("paper", "no narrow plumbing", "no plumbing")}
        out[ts] = res
    return out


# ----------------------------------------------------------------------------- 5. examples


def examples(st: pd.DataFrame, cites: pd.DataFrame, enr: pd.DataFrame, n: int = 5) -> pd.DataFrame:
    """Lasting moves carried by a lemma from the destination area, picked by a fixed rule.

    Lemmas that are not plumbing and are placed exactly (strict tiers), in decreasing z of lasting moves
    against stays; for each, the first such move by (proof id, step) whose file is not used yet; one
    example per lemma, ``n`` examples.
    """
    kind, goal, nxt = st["kind"].to_numpy(), st["goal"].to_numpy(), st["nxt"].to_numpy()
    c = cites[(cites["plumb"] == "") & cites["strict"] & (cites["area"] >= 0)]
    c = c[(kind[c["sidx"]] == "lasting") & (c["area"].to_numpy() == nxt[c["sidx"]])]
    order = enr[(enr["plumbing"] == "") & enr["strict_tier"]].sort_values("z_lasting_vs_stay", ascending=False)
    used: set = set()
    rows = []
    for lem, z in zip(order["lemma"], order["z_lasting_vs_stay"]):
        cand = c[c["ident"] == lem]
        if cand.empty:
            continue
        s = st.loc[cand["sidx"].unique()].sort_values(KEY)
        s = s[~s["file_path"].isin(used)]
        if s.empty:
            continue
        r = s.iloc[0]
        used.add(r["file_path"])
        rows.append({"lemma": lem, "z_lasting_vs_stay": float(z), "theorem": r["theorem"], "file": r["file_path"],
                     "step": int(r["step"]), "from_area": int(goal[r.name]), "to_area": int(nxt[r.name]),
                     "tactic": str(r["tactic"])})
        if len(rows) >= n:
            break
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- report


def _area(i: Any, width: int = 26) -> str:
    from .msc import CODES, MSC2020_TOP

    if i is None or (isinstance(i, float) and math.isnan(i)) or int(i) < 0:
        return ""
    c = CODES[int(i)]
    t = MSC2020_TOP.get(c, "").split(";")[0].split(",")[0]
    if len(t) > width:
        t = t[:width].rsplit(" ", 1)[0] + "..."
    return f"{c} {t}"


def _code(i: Any) -> str:
    from .msc import CODES

    return "" if i is None or (isinstance(i, float) and math.isnan(i)) or int(i) < 0 else CODES[int(i)]


def _ci(e: dict, pct: bool = True, nd: int = 1) -> str:
    if not e or e.get("est") is None or not math.isfinite(e["est"]):
        return "n/a"
    f = 100.0 if pct else 1.0
    return f"{f * e['est']:.{nd}f} [{f * e['lo']:.{nd}f}, {f * e['hi']:.{nd}f}]"


def _pair(p: Any) -> str:
    if not isinstance(p, tuple):
        return ""
    return f"{_code(p[0])} to {_code(p[1])} ({p[2]})"


def plumbing_table(cites: pd.DataFrame, st: pd.DataFrame, top: int = 5) -> pd.DataFrame:
    kind = st["kind"].to_numpy()
    c = cites[np.isin(kind[cites["sidx"]], KINDS)]
    rows = []
    for cat, g in c[c["plumb"] != ""].groupby("plumb"):
        vc = g["ident"].value_counts()
        rows.append({"category": cat, "narrow": cat in NARROW, "citations": int(len(g)),
                     "examples": ", ".join(vc.index[:top])})
    return pd.DataFrame(rows).sort_values("citations", ascending=False)


def render(s: dict, enr: pd.DataFrame, enr_room: pd.DataFrame, ptab: pd.DataFrame, ex: pd.DataFrame) -> str:
    d = s["data"]
    L = ["# Lemmas at lasting moves, detours and stays", "",
         "This report answers a reviewer who suspects that the lemmas the paper counts as coming from another "
         "area are mostly library plumbing (casts, coercions, scalar actions, algebra maps). No API call; "
         f"command line at the end. {d['proofs']:,} proofs, {d['labelled_steps']:,} steps with a consensus area "
         f"(both Claude judges give the same two-digit code of the Mathematics Subject Classification, MSC 2020), "
         f"{d['moves']:,} moves between consecutive labelled steps.", ""]
    L += s["text"].get("summary", [])
    L += ["## Definitions", "",
         "- **Move kinds.** Read each proof as its sequence of consensus-labelled steps. The tactic at a "
         "labelled step carries the move to the next labelled step. A *stay* keeps the area. A switch from "
         "area A to area B is a *detour* when A appears again later in the proof (the proof went out, often "
         "to settle a side condition, and came back) and a *lasting move* when A never appears again. The "
         "last labelled step of a proof has no move (*end*).",
         f"- **Counts.** {d['stay']:,} stays, {d['detour']:,} detours, {d['lasting']:,} lasting moves. "
         f"{100 * d['lasting_room0']:.0f}% of lasting moves go into the proof's last labelled step, where a "
         f"return was impossible; {100 * d['adjacent_switch']:.0f}% of switches join two adjacent tactic steps "
         "(the others skip steps the judges did not agree on).",
         "- **Cited lemmas.** Names parsed from the tactic text and placed in Mathlib files by the resolver of "
         "the premise-label pipeline. *Strict* tiers keep names found as written or inside the theorem's own "
         "namespaces; *all* tiers add two heuristics (a name's namespace, or the one area of indexed names "
         "ending with it), which can misplace bare root names (for example `le_refl` as "
         "`ManyOneDegree.le_refl`). A lemma's *area* is the MSC code of its Mathlib folder. The paper's "
         "retrieval number uses the strict tiers.",
         "- **Plumbing.** A citation is plumbing when its cited or resolved name matches one of the written "
         "patterns below, or when it resolves into a *glue folder* (logic, sets, basic order, ordered-ring "
         "inequalities, basic group and ring identities; listed in `configs/premise_msc.yaml`) or a folder "
         "that the map gives no area. *Narrow plumbing* is the reviewer's own list only: casts and "
         "coercions, scalar actions, algebra maps. The patterns are in `PLUMBING` in "
         "`src/markov_lean/lemma_kinds.py`.",
         "- **Intervals.** 95% percentile intervals from 2,000 bootstrap resamples of whole proofs (the "
         "resampling of `bridge_lemmas.py`, same seed).", "",
         "Plumbing categories on move steps (all tiers; first matching category; examples are the most cited):",
         "", "| category | narrow | citations | most cited |", "|---|---|---|---|"]
    for r in ptab.itertuples():
        L.append(f"| {r.category} | {'yes' if r.narrow else ''} | {r.citations:,} | {r.examples} |")
    cv = s["coverage"]
    L += ["", f"Of the {cv['all']['names_cited_on_move_steps']:,} names cited on move steps, "
          f"{100 * cv['all']['share_names_resolved']:.1f}% resolve to a Mathlib file under all tiers and "
          f"{100 * cv['strict']['share_names_resolved']:.1f}% under the strict tiers. Unresolved names (many of "
          "them root identities such as `mul_comm`, which the index of tactic-proved theorems lacks) carry no "
          "area, so they never count as cross-area.", "",
          "## 1. What each kind of step cites", "",
          "Shares of steps (all tiers, then strict tiers):", "",
          "| tiers | kind | steps | cites any name | cites a resolved lemma | cites a non-plumbing lemma | "
          "only plumbing, among citing | only narrow plumbing, among citing |", "|---|---|---|---|---|---|---|---|"]
    for ts in TIER_SETS:
        for k in KINDS + ("switch",):
            r = cv[ts]["by_kind"][k]
            L.append(f"| {ts} | {k} | {r['steps']:,} | {_ci(r['cites_any_name'])} | {_ci(r['cites_resolved'])} | "
                     f"{_ci(r['cites_nonplumbing'])} | {_ci(r['only_plumbing_among_citing'])} | "
                     f"{_ci(r['only_narrow_among_citing'])} |")
    a = cv["all"]["by_kind"]
    L += ["", "Differences in percentage points (all tiers):", "",
          "| comparison | cites a resolved lemma | cites a non-plumbing lemma | only plumbing, among citing |",
          "|---|---|---|---|"]
    for k in ("lasting_minus_stay", "detour_minus_stay", "lasting_minus_detour"):
        r = a[k]
        L.append(f"| {k.replace('_', ' ')} | {_ci(r['cites_resolved'])} | {_ci(r['cites_nonplumbing'])} | "
                 f"{_ci(r['only_plumbing_among_citing'])} |")
    L += ["", "Without the resolver: the share of steps with at least one cited name, resolved or not, that "
          "matches no plumbing pattern: " + ", ".join(
              f"{k} {_ci(a[k]['cites_nonplumbing_name_any_tier_or_unresolved'])}" for k in KINDS) + ".", ""]
    L += s["text"]["coverage"]

    def _folder(r) -> str:
        if not r.folder:
            return "(namespace guess)"
        return r.folder if r.strict_tier else f"{r.folder} (suffix guess)"

    def enr_table(df: pd.DataFrame, col: str, asc: bool, pair_kind: str | None, n: int = 25) -> list[str]:
        t = df.sort_values(col, ascending=asc).head(n)
        out = ["| # | lemma | stay | detour | lasting | z | plumbing | area | folder | most common move |",
               "|---|---|---|---|---|---|---|---|---|---|"]
        for i, r in enumerate(t.itertuples(), 1):
            pair = _pair(getattr(r, f"top_pair_{pair_kind}")) if pair_kind else ""
            out.append(f"| {i} | `{r.lemma}` | {r.stay} | {r.detour} | {r.lasting} | {getattr(r, col):+.1f} | "
                       f"{r.plumbing} | {_code(r.area)} | {_folder(r)} | {pair} |")
        return out

    e = s["enrichment"]
    L += ["", "## 2. Lemma enrichment", "",
          "The *weighted log-odds ratio with an informative Dirichlet prior* (Monroe, Colaresi and Quinn, 2008) "
          "compares how often a lemma is cited in two groups of steps. For lemma w with counts y1, y2 in groups "
          "of n1, n2 citations, and prior pseudo-counts a_w (summing to a0), delta_w = log((y1+a_w)/(n1+a0-y1-a_w)) "
          "- log((y2+a_w)/(n2+a0-y2-a_w)), and z_w = delta_w / sqrt(1/(y1+a_w) + 1/(y2+a_w)). The prior shrinks "
          "rare lemmas toward no difference; here a_w is "
          f"{PRIOR_STRENGTH:.0f} times the lemma's share of all citations on move steps. A citation is one "
          "(step, lemma) pair, all tiers; the lemma is the resolved full name for strict tiers and the cited "
          f"text otherwise. {e['lemmas_kept']:,} lemmas cited at least {MIN_CITES} times are kept "
          f"({e['lemmas_kept_with_switch']:,} of them cited at a switch). The z is a ranking score, not a test: "
          "with this many lemmas, |z| near 2 arises by chance, and most switch counts are under 20. Folder: the "
          "Mathlib folder of the resolved file; a *suffix guess* is a file found by the heuristic suffix tier, which "
          "can be the wrong lemma of the same name, and a *namespace guess* has only an area. Plumbing: the "
          "category, empty when the lemma is not plumbing. Most common move: the area pair the lemma most often accompanies, with its count.",
          "", f"Share of the top 25 that is plumbing: lasting vs stays {e['top25_plumbing']['lasting_vs_stay']}, "
          f"detours vs stays {e['top25_plumbing']['detour_vs_stay']}, lasting vs detours "
          f"{e['top25_plumbing']['lasting_vs_detour']}; among the 25 most stay-leaning lemmas (against lasting "
          f"moves) {e['top25_plumbing']['stay_vs_lasting']}.", "",
          "### Lasting moves against stays (top 25 toward lasting)", ""]
    L += enr_table(enr, "z_lasting_vs_stay", False, "lasting")
    L += ["", "### Detours against stays (top 25 toward detours)", ""]
    L += enr_table(enr, "z_detour_vs_stay", False, "detour")
    L += ["", "### Lasting moves against detours (top 25 toward lasting)", ""]
    L += enr_table(enr, "z_lasting_vs_detour", False, "lasting")
    L += ["", "### Lasting moves against detours (top 25 toward detours)", ""]
    L += enr_table(enr, "z_lasting_vs_detour", True, "detour")
    L += ["", "### Lasting moves against stays (top 25 toward stays)", ""]
    L += enr_table(enr, "z_lasting_vs_stay", True, None)
    L += ["", "### Detours against stays (top 25 toward stays)", ""]
    L += enr_table(enr, "z_detour_vs_stay", True, None)
    npl = enr[enr["plumbing"] == ""]
    L += ["", "### Non-plumbing lemmas only", "",
          "The same scores restricted to lemmas that are not plumbing (top 15 toward lasting moves against "
          "stays, toward detours against stays, and toward lasting moves against detours).", "",
          "Toward lasting moves, against stays:", ""]
    L += enr_table(npl, "z_lasting_vs_stay", False, "lasting", 15)
    L += ["", "Toward detours, against stays:", ""]
    L += enr_table(npl, "z_detour_vs_stay", False, "detour", 15)
    L += ["", "Toward lasting moves, against detours:", ""]
    L += enr_table(npl, "z_lasting_vs_detour", False, "lasting", 15)
    L += ["", "Position check. Lasting moves sit late in proofs by construction (a move into the last labelled "
          "step cannot be followed by a return), so a lemma that closes proofs could look lasting for that "
          "reason alone. Restricting switches to those with 2 or more labelled steps after the destination "
          f"keeps {e['room2']['lasting']:,} lasting moves and {e['room2']['detour']:,} detours. Of the top 25 "
          f"lemmas toward lasting moves (against stays), {e['room2']['top25_overlap']} stay in the top 25 and "
          f"the rank correlation of z over lemmas cited at a switch is {e['room2']['spearman']:.2f}.", ""]
    L += s["text"]["enrichment"]
    it = s["interface"]
    L += ["", "## 3. Interface lemmas: does a lemma from the destination carry the move?", "",
          "At a switch from area A to area B, among steps that cite at least one lemma with an area: the share "
          "citing a lemma whose own area is B (destination), A (origin), or neither. *Expected* is the rate at "
          "which stays in A cite a lemma from B, averaged over the same A to B pairs; *lift* is observed over "
          "expected. *Of all* is the share of every move of that kind (with or without a cited lemma) that cites a "
          "lemma from the destination area. *Lasting, room 2+* keeps lasting moves with 2 or more labelled steps "
          "after the destination, so a return was possible.", "",
          "| tiers / lemmas | kind | steps | destination | origin | only other areas | expected destination | lift | "
          "destination, of all |", "|---|---|---|---|---|---|---|---|---|"]
    for key in ("strict/all_lemmas", "strict/non_plumbing", "all/all_lemmas", "all/non_plumbing",
                "all/non_narrow"):
        for k in ("lasting", "lasting_room2", "detour"):
            r = it[key][k]
            L.append(f"| {key.replace('/', ', ').replace('_', ' ')} | {k.replace('_room2', ', room 2+')} | "
                     f"{r['steps']:,} | {_ci(r['lemma_in_destination'])} | {_ci(r['lemma_in_origin'])} | "
                     f"{_ci(r['neither'])} | {_ci(r['expected_destination_from_stays'])} | "
                     f"{_ci(r['destination_lift'], False, 2)} | {_ci(r['destination_of_all_kind_steps'])} |")
    L += ["", "Stays, for scale (share citing a lemma from their own area): " + "; ".join(
        f"{key.replace('/', ', ').replace('_', ' ')} {_ci(it[key]['stay']['lemma_in_own_area'])}"
        for key in ("strict/all_lemmas", "all/non_plumbing")) + ".", "",
          "Lasting minus detour, percentage points: " + "; ".join(
              f"{key.replace('/', ', ').replace('_', ' ')}: destination "
              f"{_ci(it[key]['lasting_minus_detour']['lemma_in_destination'])}, origin "
              f"{_ci(it[key]['lasting_minus_detour']['lemma_in_origin'])}"
              for key in ("strict/non_plumbing", "all/non_plumbing")) + ".", ""]
    L += s["text"]["interface"]
    rl = s["retrieval"]
    L += ["", "## 4. The reviewer's question: retrieval restricted to the goal's area", "",
          "The share of steps citing at least one lemma whose area differs from the step's consensus area: "
          "a retriever that only offers lemmas from the goal's own area would miss a cited premise on these "
          "steps. Base: steps with a consensus area and at least one area-bearing lemma under the paper's "
          "definition (glue folders give no area). Rows remove plumbing from the numerator only, so the base "
          "is the same in every row; the second number divides instead by the steps that still cite an "
          "area-bearing lemma after the removal.", ""]
    for ts in TIER_SETS:
        L += [f"**{ts} tiers.**", "",
              "| lemmas counted | all steps | stay | detour | lasting | end | switch, adjacent only | "
              "of all goal steps | kept base, all steps |", "|---|---|---|---|---|---|---|---|---|"]
        for mode in ("glue folders kept", "paper", "no narrow plumbing", "no plumbing"):
            r = rl[ts][mode]
            L.append(f"| {mode} | {_ci(r['all steps with a goal area']['share'])} | {_ci(r['stay']['share'])} | "
                     f"{_ci(r['detour']['share'])} | {_ci(r['lasting']['share'])} | "
                     f"{_ci(r['end (no next label)']['share'])} | {_ci(r['switch, adjacent steps only']['share'])} | "
                     f"{_ci(r['of_all_goal_steps'])} | {_ci(r['all steps with a goal area']['share_kept_base'])} |")
        r = rl[ts]["paper"]
        cc = rl[ts]["cross_citations"]
        L += ["", f"Of the {cc['n']:,} cross-area citations under the paper's definition, "
              f"{_ci(cc['share_narrow_plumbing'])}% are narrow plumbing and {_ci(cc['share_plumbing'])}% are "
              "plumbing under the broad definition. Lasting moves with room 2+: paper "
              f"{_ci(rl[ts]['paper']['lasting, room 2+']['share'])}, no plumbing "
              f"{_ci(rl[ts]['no plumbing']['lasting, room 2+']['share'])}.", "",
              f"Base steps: all {r['all steps with a goal area']['steps']:,}, stay {r['stay']['steps']:,}, "
              f"detour {r['detour']['steps']:,}, lasting {r['lasting']['steps']:,}, end "
              f"{r['end (no next label)']['steps']:,}. Paper minus no plumbing (all steps): "
              f"{_ci(rl[ts]['paper_minus_no_plumbing']['all steps with a goal area'])} points. Lasting minus stay: "
              + "; ".join(f"{m} {_ci(v)}" for m, v in rl[ts]["lasting_minus_stay"].items()) + " points.", ""]
    L += s["text"]["retrieval"]
    L += ["", "## 5. Worked examples", "",
          "Rule: take lemmas that are not plumbing and are placed by the strict tiers, in decreasing z of "
          "lasting moves against stays; for each, the first lasting move (by proof id, then step) where the "
          "lemma's own area is the destination area, skipping files already used; one example per lemma, "
          "five examples.", ""]
    for i, r in enumerate(ex.itertuples(), 1):
        tac = " ".join(str(r.tactic).split())
        if len(tac) > 220:
            tac = tac[:217] + "..."
        L += [f"{i}. `{r.theorem}` ({r.file.split('Mathlib/', 1)[-1]}, step {r.step}): from "
              f"{_area(r.from_area, 60)} to {_area(r.to_area, 60)}. Lemma `{r.lemma}` (z = {r.z_lasting_vs_stay:+.1f}). "
              f"Tactic: `{tac}`", ""]
    L += s["text"]["examples"]
    L += ["", "## Reproduce", "", "```", s["command"], "```", "",
          f"Runtime {s['seconds']:.0f} s. Inputs: {s['inputs']}.", ""]
    return "\n".join(L)


# ----------------------------------------------------------------------------- run


def run(premise: str | Path = DEFAULT_PREMISE, labels: str | Path = DEFAULT_LABELS, steps: str | Path = DEFAULT_STEPS,
        out: str | Path = DEFAULT_OUT, *, n_boot: int = 2000, seed: int = 0, text: dict | None = None,
        verbose: bool = True) -> dict:
    say = print if verbose else (lambda *a, **k: None)
    t0 = time.time()
    st, cites, proofs, notes = load_data(premise, labels, steps)
    say(f"lemma-kinds: loaded {len(st):,} steps, {len(cites):,} citations ({time.time() - t0:.0f}s)")
    boot = Boot(len(proofs), n_boot, seed)
    kind = st["kind"]
    sw = kind.isin(["detour", "lasting"])
    data = {"proofs": len(proofs), "labelled_steps": int((st["goal"] >= 0).sum()),
            "moves": int(kind.isin(KINDS).sum()), **{k: int((kind == k).sum()) for k in KINDS},
            "lasting_room0": float((st.loc[kind == "lasting", "room"] == 0).mean()),
            "adjacent_switch": float(st.loc[sw, "adjacent"].mean()), "loader": notes}
    cov = coverage(st, cites, boot)
    say(f"lemma-kinds: coverage ({time.time() - t0:.0f}s)")
    enr = enrichment(st, cites)
    enr_room = enrichment(st, cites, min_room=2)
    swc = enr[(enr["lasting"] + enr["detour"]) > 0]
    j = swc.set_index("lemma")[["z_lasting_vs_stay"]].join(enr_room.set_index("lemma")[["z_lasting_vs_stay"]].add_suffix("_room"),
                                                           how="inner")
    top = set(enr.nlargest(25, "z_lasting_vs_stay")["lemma"])
    top_r = set(enr_room.nlargest(25, "z_lasting_vs_stay")["lemma"])

    def plumb_share(col: str, asc: bool) -> str:
        t = enr.sort_values(col, ascending=asc).head(25)
        return f"{int((t['plumbing'] != '').sum())}/25"

    enr_sum = {"lemmas_kept": int(len(enr)), "lemmas_kept_with_switch": int(len(swc)),
               "prior_strength": PRIOR_STRENGTH, "min_cites": MIN_CITES,
               "top25_plumbing": {"lasting_vs_stay": plumb_share("z_lasting_vs_stay", False),
                                  "detour_vs_stay": plumb_share("z_detour_vs_stay", False),
                                  "lasting_vs_detour": plumb_share("z_lasting_vs_detour", False),
                                  "detour_vs_lasting": plumb_share("z_lasting_vs_detour", True),
                                  "stay_vs_lasting": plumb_share("z_lasting_vs_stay", True)},
               "room2": {"lasting": int(((kind == "lasting") & (st["room"] >= 2)).sum()),
                         "detour": int(((kind == "detour") & (st["room"] >= 2)).sum()),
                         "top25_overlap": len(top & top_r),
                         "spearman": float(j.corr(method="spearman").iloc[0, 1]) if len(j) > 2 else float("nan")}}
    say(f"lemma-kinds: enrichment ({time.time() - t0:.0f}s)")
    itf = interface(st, cites, boot)
    say(f"lemma-kinds: interface ({time.time() - t0:.0f}s)")
    rl = retrieval_loss(st, cites, boot)
    say(f"lemma-kinds: retrieval ({time.time() - t0:.0f}s)")
    ex = examples(st, cites, enr)
    ptab = plumbing_table(cites, st)
    summary = {"inputs": {"premise": str(premise), "labels": str(labels), "steps": str(steps)}, "data": data,
               "coverage": cov, "enrichment": enr_sum, "interface": itf, "retrieval": rl,
               "plumbing_patterns": [{"category": c, "narrow": nw, "description": desc, "scope": sc, "pattern": p}
                                     for c, nw, desc, sc, p in PLUMBING] + [
                   {"category": k, "narrow": False, "description": v, "scope": "folder", "pattern": ""}
                   for k, v in FOLDER_CATEGORIES.items()],
               "command": (f"PYTHONPATH=src python -m markov_lean.lemma_kinds --premise {premise} --labels {labels} "
                           f"--steps {steps} --out {out}" + (" --text results/robustness/lemma_kinds/notes.json" if text else "")),
               "text": {k: (text or {}).get(k, []) for k in ("summary", "coverage", "enrichment", "interface", "retrieval",
                                                          "examples")}}
    summary["seconds"] = time.time() - t0
    o = Path(out)
    o.mkdir(parents=True, exist_ok=True)
    cols = ["lemma", "stay", "detour", "lasting", "total", "z_lasting_vs_stay", "z_detour_vs_stay",
            "z_lasting_vs_detour", "plumbing", "area", "folder", "strict_tier", "top_pair_lasting", "top_pair_detour"]
    e2 = enr[cols].copy()
    e2["area"] = [_code(a) for a in e2["area"]]
    for k in ("lasting", "detour"):
        e2[f"top_pair_{k}"] = [_pair(p) for p in e2[f"top_pair_{k}"]]
    e2.sort_values("z_lasting_vs_stay", ascending=False).to_csv(o / "enrichment.csv", index=False)
    ptab.to_csv(o / "plumbing_top.csv", index=False)
    ex.assign(from_area=[_code(a) for a in ex.get("from_area", [])],
              to_area=[_code(a) for a in ex.get("to_area", [])]).to_csv(o / "examples.csv", index=False)
    (o / "summary.json").write_text(json.dumps(public(summary), indent=1))
    (o / "REPORT.md").write_text(render(public(summary), enr, enr_room, ptab, ex))
    say(f"lemma-kinds: wrote {o} ({time.time() - t0:.0f}s)")
    summary["_enr"], summary["_ex"], summary["_st"], summary["_cites"] = enr, ex, st, cites
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--premise", default=DEFAULT_PREMISE)
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--text", default=None, help="JSON file of interpretation paragraphs per section")
    a = ap.parse_args(argv)
    text = json.loads(Path(a.text).read_text()) if a.text else None
    s = run(a.premise, a.labels, a.steps, a.out, n_boot=a.n_boot, seed=a.seed, text=text)
    print(json.dumps({"out": a.out, "seconds": round(s["seconds"], 1)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Edge types of the goal tree, a goal-preserving relabel null, and the trace ratio under other linearisations.

    PYTHONPATH=src python -m markov_lean.tree_edges --out results/reframe/tree_edges

``goal_tree`` rebuilds each proof's goal tree from the traced states and measures area switches on its edges.
This module reuses that tree (``goal_tree.build_tree``, ``goal_tree.LabelledTree``), its pairs
(``goal_tree.union_pairs``), its goal-similarity cells (``goal_tree.Content``, the paper's ``all three`` cells
with quantile edges fixed on the trace pairs) and its matched ratio (``goal_tree.ratio_row``), and asks five
further questions.  Areas are the two judges' consensus labels; only labelled steps enter.

1. **Edge types.**  Pairs of labelled steps of one proof, by their place in the labelled tree (each labelled
   step hangs under its nearest labelled ancestor):
   A *continuation* (a tree edge whose parent made one goal), B *split* (a tree edge whose parent made several),
   C *siblings* (two children of one labelled parent), D *same branch* (one step an ancestor of the other, two to
   ten edges apart), E *different branches* (neither an ancestor of the other, three to ten edges apart:
   cousins and aunt-niece pairs), F *trace-adjacent, not a tree edge* (consecutive labelled steps in the printed
   trace that are not a tree edge).  A to E do not overlap; F is a trace category and overlaps C to E.  For
   each type: pairs, raw switch rate, and the matched ratio against pairs 3 to 10 tree edges apart in the same
   proof and the same goal-similarity cell.  The reference set is the same for every type: every pair 3 to 10
   edges apart, whatever its relation (a pair of type D or E is used both as a pair of its type and as a
   reference pair).  The goal-only classifier (``goal_focus.classifier_labels``) gives the same ratio on the
   same pairs, and the calibrated ratio divides the two.  A last row compares D with E directly, inside the
   same proof, cell and tree distance.
2. **Goal-preserving relabel null.**  Within each proof the area labels are permuted among labelled steps
   that share a tree depth and a goal-similarity bin (the target-token Jaccard bin of the step's goal against
   its labelled parent's goal, as in the cells; the root has its own bin).  Goals, the tree, branch sizes,
   proof length and the proof's area counts stay fixed; only which step carries which area changes.  The
   tree-edge ratio (A and B against pairs 3 to 10 edges apart) and the paper's trace ratio are recomputed for
   each permutation.  Coarser variants (depth only, similarity bin only, the whole proof) show how much the
   constraint matters.
3. **Strata.**  The tree-edge ratio by the size of the child's labelled subtree and by proof length (labelled
   steps, tertiles of proofs).
4. **Linearisations.**  The paper's ``rho_wp`` (consecutive labelled steps against labelled steps 3 to 10
   positions apart, same proof and cell; cells fixed at the trace's edges) recomputed on other ways of writing
   the same tree down: the LeanDojo trace (the paper's), the author depth-first order of ``goal_tree``,
   depth-first with the largest subtree first, breadth-first, and random topological orders (each next step
   drawn uniformly from the steps whose parent is already written).  Unlinked steps hang under their trace
   predecessor, as in ``goal_tree.OrderNull``.  Tree edges do not depend on the order, so their ratio is the
   same under every linearisation.
5. **Matched-pair coverage of the headline.**  Of the trace's adjacent labelled pairs, those whose stratum
   (proof and cell) also holds a far pair enter ``rho_wp``; the rest do not.  Excluded and included pairs are
   compared by proof length, raw switch rate, goal-similarity bin and Mathlib folder.

Intervals: 95% percentile bootstrap over proofs.  Outputs in ``--out``: ``REPORT.md``, ``summary.json``,
``edge_types.csv``, ``strata.csv``, ``relabel_null.csv``, ``linearisations.csv``, ``random_topological.csv``,
``coverage_folders.csv``, ``coverage_similarity.csv`` and ``tree_edges.{pdf,png}``.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

from . import confound as cf
from . import goal_tree as gt
from .context_free import interval, proof_bootstrap
from .goal_focus import classifier_labels, load

DEFAULT_OUT = "results/reframe/tree_edges"
FAR_LO, FAR_HI = gt.FAR_MIN, gt.MAX_TREE
TYPES = (("A", "continuation (parent made one goal)"),
         ("B", "split (parent made several goals)"),
         ("C", "siblings"),
         ("D", "same branch, 2-10 edges apart"),
         ("E", "different branches, 3-10 edges apart"),
         ("F", "trace-adjacent, not a tree edge"))
BRANCH_BINS = ((1, 1, "1 (leaf)"), (2, 3, "2-3"), (4, 9, "4-9"), (10, 10 ** 9, "10 or more"))
NULLS = (("depth_similarity", "tree depth and similarity bin"), ("depth", "tree depth only"),
         ("similarity", "similarity bin only"), ("proof", "whole proof"))
LINEARISATIONS = (("trace", "LeanDojo trace (the paper's)"), ("author", "author depth-first"),
                  ("dfs_largest", "depth-first, largest subtree first"), ("bfs", "breadth-first"),
                  ("topo_random", "random topological order"))
ROOT_BIN = 5


# --------------------------------------------------------------------------- tree structure


def depth_and_size(LT: gt.LabelledTree) -> tuple[np.ndarray, np.ndarray]:
    """Depth of each labelled step in the labelled tree and the number of labelled steps in its subtree."""
    cp = LT.cpar
    n = len(cp)
    assert np.all(cp < np.arange(n)), "a labelled parent comes before its child in the trace"
    depth = np.zeros(n, np.int64)
    for k in range(n):
        if cp[k] >= 0:
            depth[k] = depth[cp[k]] + 1
    size = np.ones(n, np.int64)
    for k in range(n - 1, -1, -1):
        if cp[k] >= 0:
            size[cp[k]] += size[k]
    return depth, size


def pair_types(LT: gt.LabelledTree, i, j, d, sib, lag, in_trace, depth) -> dict[str, np.ndarray]:
    """Masks of the edge types A-F, of the tree edges and of the reference pairs (3-10 tree edges apart)."""
    within = d <= FAR_HI
    anc = within & (d == depth[j] - depth[i])          # i < j in the trace, so only i can be the ancestor
    edge = (d == 1) & LT.real[j] & (LT.cpar[j] == i)
    return {"A": edge & ~LT.split[j], "B": edge & LT.split[j], "C": (d == 2) & sib,
            "D": anc & (d >= 2), "E": within & ~anc & (d >= 3), "F": in_trace & (lag == 1) & ~edge,
            "edge": edge, "far": (d >= FAR_LO) & within}


def step_similarity_bin(LT: gt.LabelledTree, content: gt.Content) -> np.ndarray:
    """Target-token Jaccard bin of each labelled step's goal against its labelled parent's goal (``ROOT_BIN``
    for a step with no labelled parent)."""
    b = np.full(len(LT.cpar), ROOT_BIN, np.int64)
    k = np.flatnonzero(LT.cpar >= 0)
    if len(k):
        b[k] = content.measures(LT.rows[k], LT.rows[LT.cpar[k]])[2]
    return b


# --------------------------------------------------------------------------- matched ratios


def stacked_ratio(name, adj, far, sw, cls_sw, cell, proof, P, W, stratum_extra=None) -> dict:
    """``goal_tree.ratio_row`` with the adjacent and the reference pairs stacked, so that a pair may be both."""
    ia, ifr = np.flatnonzero(adj), np.flatnonzero(far)
    idx = np.r_[ia, ifr]
    a = np.r_[np.ones(len(ia), bool), np.zeros(len(ifr), bool)]
    c = cell[idx] if stratum_extra is None else cell[idx] * (int(stratum_extra.max()) + 1) + stratum_extra[idx]
    r = gt.ratio_row(name, sw[idx], None if cls_sw is None else cls_sw[idx], a, ~a, c, proof[idx], P, W)
    r.pop("mh_z", None)
    return r


class Matched:
    """Per-proof parts (``A`` adjacent switches, ``F`` matched expectation) of the within-proof matched ratio for
    fixed pairs and cells, recomputed fast for new labels."""

    def __init__(self, ai, aj, fi, fj, acell, fcell, aproof, fproof, P: int):
        self.ai, self.aj, self.fi, self.fj, self.P = ai, aj, fi, fj, P
        s = cf._strata(np.r_[aproof, fproof], np.r_[acell, fcell])
        na = len(ai)
        sa, sf = s[:na], s[na:]
        S = int(s.max()) + 1 if len(s) else 0
        nA = np.bincount(sa, minlength=S).astype(float)
        nF = np.bincount(sf, minlength=S).astype(float)
        ok = (nA > 0) & (nF > 0)
        self.ka, self.kf = ok[sa], ok[sf]
        self.wf = (nA / np.maximum(nF, 1))[sf][self.kf]
        self.pa, self.pf = aproof[self.ka], fproof[self.kf]
        self.n_matched = int(self.ka.sum())

    def parts(self, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        swa = (y[self.ai[self.ka]] != y[self.aj[self.ka]]).astype(float)
        swf = (y[self.fi[self.kf]] != y[self.fj[self.kf]]) * self.wf
        return (np.bincount(self.pa, weights=swa, minlength=self.P),
                np.bincount(self.pf, weights=swf, minlength=self.P))


def boot_ratio(W, A, F):
    return (W @ A) / np.where(W @ F > 0, W @ F, np.nan)


def contrast(W, A1, F1, A0, F0) -> dict:
    v1, v0 = A1.sum() / F1.sum(), A0.sum() / F0.sum()
    b1, b0 = boot_ratio(W, A1, F1), boot_ratio(W, A0, F0)
    return {"value": float(v1 - v0), "ci": interval(b1 - b0), "ratio": float(v1 / v0), "ratio_ci": interval(b1 / b0)}


# --------------------------------------------------------------------------- relabel null


def permute_within(y: np.ndarray, group: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """``y`` with its values shuffled inside each group."""
    base = np.argsort(group, kind="stable")
    shuf = np.lexsort((rng.random(len(y)), group))
    out = y.copy()
    out[base] = y[shuf]
    return out


def relabel_null(y, groups: dict, stats: dict, n_perm: int, seed: int, W, log=print) -> dict:
    """For each grouping, ``n_perm`` within-group permutations of ``y``; each statistic (a ``Matched``) against
    the mean of its permuted parts."""
    out = {}
    for gname, g in groups.items():
        rng = np.random.default_rng(seed)
        sizes = np.bincount(np.unique(g, return_inverse=True)[1])
        movable = sizes[np.unique(g, return_inverse=True)[1]] >= 2
        acc = {k: [np.zeros(m.P), np.zeros(m.P)] for k, m in stats.items()}
        draws = {k: [] for k in stats}
        changed = 0.0
        t0 = time.time()
        for _ in range(n_perm):
            yp = permute_within(y, g, rng)
            changed += float((yp != y).mean())
            for k, m in stats.items():
                A, F = m.parts(yp)
                acc[k][0] += A
                acc[k][1] += F
                draws[k].append(A.sum() / F.sum())
        r = {"share_steps_movable": float(movable.mean()), "share_labels_changed": changed / n_perm,
             "seconds": time.time() - t0}
        for k, m in stats.items():
            A1, F1 = m.parts(y)
            A0, F0 = acc[k][0] / n_perm, acc[k][1] / n_perm
            dr = np.asarray(draws[k])
            obs = float(A1.sum() / F1.sum())
            r[k] = {"observed": obs, "observed_ci": interval(boot_ratio(W, A1, F1)),
                    "null_mean": float(A0.sum() / F0.sum()), "null_spread": interval(dr),
                    "share_null_at_or_below_observed": float((dr <= obs).mean()),
                    "observed_minus_null": contrast(W, A1, F1, A0, F0), "draws": dr.tolist()}
        out[gname] = r
        log(f"  relabel null by {gname}: {n_perm} permutations ({r['seconds']:.0f}s)")
    return out


# --------------------------------------------------------------------------- linearisations


class Linearisations(gt.OrderNull):
    """``goal_tree.OrderNull`` with three more orders (``dfs_largest``, ``bfs``, ``topo_random``) and, per proof,
    a matrix marking which labelled pairs are tree edges."""

    def __init__(self, T: pd.DataFrame, LT: gt.LabelledTree, content: gt.Content, extra_labels: dict | None = None):
        super().__init__(T, LT, content, extra_labels)
        for q in self.proofs:
            s = int(np.searchsorted(LT.pidx, q["pidx"]))
            n = q["cell"].shape[0]
            cp = LT.cpar[s:s + n]
            ok = np.flatnonzero((cp >= 0) & LT.real[s:s + n])
            E = np.zeros((n, n), bool)
            E[ok, cp[ok] - s] = E[cp[ok] - s, ok] = True
            q["edge"] = E
            ch = q["children"]
            m = len(ch)
            par = np.full(m, -1, np.int64)
            for u, c in enumerate(ch):
                par[c] = u
            size = np.ones(m, np.int64)
            for t in range(m - 1, 0, -1):
                size[par[t]] += size[t]
            q["largest"] = [sorted(c, key=lambda t: (-size[t], t)) for c in q["author"]]
        self.seen: list = []

    @staticmethod
    def bfs(children: list[list[int]]) -> list[int]:
        out, queue = [], deque([0])
        while queue:
            x = queue.popleft()
            out.append(x)
            queue.extend(children[x])
        return out

    @staticmethod
    def topo_random(children: list[list[int]], rng: np.random.Generator) -> list[int]:
        out, front = [], [0]
        while front:
            k = int(rng.integers(len(front)))
            x = front[k]
            front[k] = front[-1]
            front.pop()
            out.append(x)
            front.extend(children[x])
        return out

    def sequences(self, how: str, rng: np.random.Generator | None = None):
        self.seen = []
        if how in ("dfs_largest", "bfs", "topo_random"):
            def gen():
                for q in self.proofs:
                    if how == "dfs_largest":
                        order = self.dfs(q["largest"])
                    elif how == "bfs":
                        order = self.bfs(q["author"])
                    else:
                        order = self.topo_random(q["children"], rng)
                    lo = q["local"][np.asarray(order)]
                    yield q, lo[lo >= 0]
            it = gen()
        else:
            it = super().sequences(how, rng)
        for q, lo in it:
            self.seen.append((q, lo))
            yield q, lo

    def order_stats(self, how: str, rng=None) -> dict:
        s = self.stats(how, rng)
        E1 = np.zeros(self.P)
        for q, lo in self.seen:
            E1[q["pidx"]] += q["edge"][lo[:-1], lo[1:]].sum()
        s["E1"] = E1
        return s


def linearisation_effects(L: Linearisations, n_topo: int, seed: int, W, log=print) -> dict:
    """``rho_wp`` and the adjacent switch rate of each order, with the classifier's ratio, the calibrated ratio and
    the share of adjacent pairs that are tree edges; random topological orders averaged over ``n_topo`` draws."""
    rng = np.random.default_rng(seed)
    obs = {}
    for h, _ in LINEARISATIONS[:-1]:
        obs[h] = L.order_stats(h)
    t0 = time.time()
    keys = ("A", "F", "S1")
    acc = {ls: {k: np.zeros(L.P) for k in keys} for ls in L.label_sets}
    accE = np.zeros(L.P)
    draws = {ls: [] for ls in L.label_sets}
    draws_rate, draws_edge = [], []
    for _ in range(n_topo):
        s = L.order_stats("topo_random", rng)
        for ls in L.label_sets:
            for k in keys:
                acc[ls][k] += s[ls][k]
            draws[ls].append(s[ls]["rho"])
        accE += s["E1"]
        draws_rate.append(s["judges"]["rate"])
        draws_edge.append(float(s["E1"].sum() / s["judges"]["N1"].sum()))
    log(f"  {n_topo} random topological orders ({time.time() - t0:.0f}s)")
    N1 = obs["trace"]["judges"]["N1"]
    mean = {ls: {k: v / n_topo for k, v in d.items()} for ls, d in acc.items()}
    obs["topo_random"] = {ls: {**mean[ls], "N1": N1} for ls in L.label_sets}
    obs["topo_random"]["E1"] = accE / n_topo
    tr = obs["trace"]["judges"]
    out = {"orders": {}, "n_topo": n_topo,
           "topo_draws": {"rho_judges": draws["judges"], "switch_rate": draws_rate, "share_tree_edges": draws_edge}}
    if "classifier" in L.label_sets:
        out["topo_draws"]["rho_classifier"] = draws["classifier"]
    for h, name in LINEARISATIONS:
        o = obs[h]
        j = o["judges"]
        r = {"name": name, "rho": float(j["A"].sum() / j["F"].sum()), "rho_ci": interval(boot_ratio(W, j["A"], j["F"])),
             "switch_rate": float(j["S1"].sum() / N1.sum()), "switch_rate_ci": interval(boot_ratio(W, j["S1"], N1)),
             "share_tree_edges": float(o["E1"].sum() / N1.sum()),
             "share_tree_edges_ci": interval(boot_ratio(W, o["E1"], N1)),
             "minus_trace": contrast(W, j["A"], j["F"], tr["A"], tr["F"])}
        if "classifier" in L.label_sets:
            c = o["classifier"]
            r["classifier_rho"] = float(c["A"].sum() / c["F"].sum())
            r["classifier_rho_ci"] = interval(boot_ratio(W, c["A"], c["F"]))
            r["calibrated"] = r["rho"] / r["classifier_rho"]
            r["calibrated_ci"] = interval(boot_ratio(W, j["A"], j["F"]) / boot_ratio(W, c["A"], c["F"]))
        if h == "topo_random":
            r["draw_spread"] = interval(np.asarray(draws["judges"]))
        out["orders"][h] = r
    return out


# --------------------------------------------------------------------------- coverage


def coverage(adj, far, sw, cell, proof, length, folder, jbin, edge, P, W) -> dict:
    """Which adjacent pairs enter the within-proof matched estimate (stratum also holds a far pair)."""
    use = adj | far
    s = np.full(len(adj), -1, np.int64)
    s[use] = cf._strata(proof[use], cell[use])
    S = int(s.max()) + 1
    has_far = np.bincount(s[far], minlength=S) > 0
    inc = adj & has_far[np.maximum(s, 0)]
    exc = adj & ~inc
    n_adj, n_inc = int(adj.sum()), int(inc.sum())

    def rate(m):
        n = np.bincount(proof[m], minlength=P).astype(float)
        k = np.bincount(proof[m], weights=sw[m].astype(float), minlength=P)
        return n, k

    ni, ki = rate(inc)
    ne, ke = rate(exc)
    bi, be = boot_ratio(W, ki, ni), boot_ratio(W, ke, ne)
    proofs_with_adj = np.bincount(proof[adj], minlength=P) > 0
    proofs_none = proofs_with_adj & (ni == 0)
    out = {"adjacent_pairs": n_adj, "included": n_inc, "excluded": n_adj - n_inc,
           "share_excluded": float(1 - n_inc / n_adj),
           "share_excluded_ci": interval(1 - (W @ ni) / (W @ (ni + ne))),
           "switch_rate_included": float(ki.sum() / ni.sum()), "switch_rate_included_ci": interval(bi),
           "switch_rate_excluded": float(ke.sum() / ne.sum()), "switch_rate_excluded_ci": interval(be),
           "switch_rate_difference": float(ke.sum() / ne.sum() - ki.sum() / ni.sum()),
           "switch_rate_difference_ci": interval(be - bi),
           "length_included_mean": float(length[proof[inc]].mean()),
           "length_excluded_mean": float(length[proof[exc]].mean()),
           "length_included_median": float(np.median(length[proof[inc]])),
           "length_excluded_median": float(np.median(length[proof[exc]])),
           "proofs_with_adjacent": int(proofs_with_adj.sum()), "proofs_without_matched": int(proofs_none.sum()),
           "length_proofs_without_matched_median": float(np.median(length[proofs_none])) if proofs_none.any() else None,
           "length_proofs_with_matched_median": float(np.median(length[proofs_with_adj & ~proofs_none])),
           "tree_edge_share_included": float(edge[inc].mean()), "tree_edge_share_excluded": float(edge[exc].mean())}
    sim = []
    for b in range(5):
        m = adj & (jbin == b)
        if m.any():
            sim.append({"similarity_bin": cf.BIN_NAMES[b], "adjacent_pairs": int(m.sum()),
                        "share_of_adjacent": float(m.mean() / adj.mean()),
                        "coverage": float(inc[m].mean()), "switch_rate": float(sw[m].mean()),
                        "share_of_excluded": float((exc & m).sum() / max(exc.sum(), 1))})
    fol = []
    for f in pd.Series(folder[adj]).value_counts().index:
        m = adj & (folder == f)
        fol.append({"folder": f, "adjacent_pairs": int(m.sum()), "coverage": float(inc[m].mean()),
                    "share_of_included": float((inc & m).sum() / n_inc),
                    "share_of_excluded": float((exc & m).sum() / max(exc.sum(), 1)),
                    "switch_rate_included": float(sw[inc & m].mean()) if (inc & m).any() else None,
                    "switch_rate_excluded": float(sw[exc & m].mean()) if (exc & m).any() else None})
    out["by_similarity"] = sim
    out["by_folder"] = fol
    return out


# --------------------------------------------------------------------------- analysis


def analyse(st: pd.DataFrame, T: pd.DataFrame, cls_lab: np.ndarray | None, *, n_boot: int = 1000, n_perm: int = 200,
            n_topo: int = 50, seed: int = 0, log=print) -> dict:
    """Every section on steps ``st`` (sorted by proof, step; ``consensus`` labels; ``state_before``, ``tactic``,
    ``file_path``) with their goal tree ``T`` and, optionally, the goal-only classifier's label per step row."""
    S: dict = {"seed": seed, "n_boot": n_boot, "n_perm": n_perm, "n_topo": n_topo}
    t0 = time.time()
    _log = log

    def log(msg):
        _log(f"[{time.time() - t0:.0f}s] {msg}")

    LT = gt.LabelledTree(T, st.consensus.to_numpy(object))
    P = LT.P
    depth, size = depth_and_size(LT)
    i, j, d, sib, lag, tr = gt.union_pairs(LT)
    M = cf.build_matrices(st, log)
    content = gt.Content(M).fit(LT.rows[i[tr]], LT.rows[j[tr]])
    cell = content.cells(LT.rows[i], LT.rows[j], own_edges=False)
    proof = LT.pidx[i]
    sw = (LT.y[i] != LT.y[j]).astype(np.int8)
    lc = None if cls_lab is None else np.asarray(cls_lab, dtype=object)[LT.rows]
    cls_y = None if lc is None else pd.factorize(lc.astype(str))[0]
    cls_sw = None if cls_y is None else (cls_y[i] != cls_y[j]).astype(np.int8)
    W = proof_bootstrap(P, n_boot, seed)
    m = pair_types(LT, i, j, d, sib, lag, tr, depth)
    length = np.bincount(LT.pidx, minlength=P)
    S["counts"] = {"labelled_steps": int(len(LT.rows)), "proofs": int(P), "tree_edges": int(m["edge"].sum()),
                   "reference_pairs": int(m["far"].sum()),
                   "trace_adjacent": int((tr & (lag == 1)).sum()),
                   "one_edge_apart_through_unlinked_step": int(((d == 1) & ~m["edge"]).sum())}
    log("edge types")
    rows = []
    for key, name in TYPES:
        r = stacked_ratio(name, m[key], m["far"], sw, cls_sw, cell, proof, P, W)
        rows.append({"type": key, **r})
    r = stacked_ratio("tree edges (A and B)", m["edge"], m["far"], sw, cls_sw, cell, proof, P, W)
    rows.append({"type": "A+B", **r})
    r = stacked_ratio("same branch against different branches, same tree distance", m["D"] & (d >= FAR_LO), m["E"],
                      sw, cls_sw, cell, proof, P, W, stratum_extra=d)
    rows.append({"type": "D vs E", **r})
    S["edge_types"] = rows
    # ---- strata
    log("strata")
    strata = []
    for lo, hi, name in BRANCH_BINS:
        sel = m["edge"] & (size[j] >= lo) & (size[j] <= hi)
        strata.append({"stratum": "child subtree size", "bin": name,
                       **stacked_ratio(name, sel, m["far"], sw, cls_sw, cell, proof, P, W)})
    q = np.quantile(length, [1 / 3, 2 / 3])
    tert = np.searchsorted(q, length, side="left")           # per proof: 0 (at most the first cut), 1, 2
    for k in range(3):
        keep = tert[proof] == k
        lens = length[tert == k]
        if not len(lens):
            continue
        name = f"tertile {k + 1} ({lens.min()}-{lens.max()} labelled steps, {len(lens)} proofs)"
        strata.append({"stratum": "proof length", "bin": name,
                       **stacked_ratio(name, m["edge"] & keep, m["far"] & keep, sw, cls_sw, cell, proof, P, W)})
    S["strata"] = strata
    # ---- relabel null
    log("relabel null")
    jb = step_similarity_bin(LT, content)
    pid = LT.pidx.astype(np.int64)
    D1 = int(depth.max()) + 1
    groups = {"depth_similarity": (pid * D1 + depth) * 6 + jb, "depth": pid * D1 + depth,
              "similarity": pid * 6 + jb, "proof": pid}
    ea, fa = np.flatnonzero(m["edge"]), np.flatnonzero(m["far"])
    move = tr & (lag == 1)
    tf = tr & (lag >= FAR_LO)
    ma, mf = np.flatnonzero(move), np.flatnonzero(tf)
    stats = {"tree_edges": Matched(i[ea], j[ea], i[fa], j[fa], cell[ea], cell[fa], proof[ea], proof[fa], P),
             "trace": Matched(i[ma], j[ma], i[mf], j[mf], cell[ma], cell[mf], proof[ma], proof[mf], P)}
    S["relabel_null"] = relabel_null(LT.y, groups, stats, n_perm, seed, W, log)
    # ---- linearisations
    log("linearisations")
    L = Linearisations(T, LT, content, None if lc is None else {"classifier": lc})
    S["linearisations"] = linearisation_effects(L, n_topo, seed, W, log)
    # ---- coverage of the headline
    log("coverage")
    S["coverage"] = coverage(move, tf, sw, cell, proof, length, M["folder"][LT.rows[i]],
                             content.measures(LT.rows[i], LT.rows[j])[2], m["edge"], P, W)
    return S


def run(labels=gt.DEFAULT_LABELS, steps=gt.DEFAULT_STEPS, out=DEFAULT_OUT, *, n_boot: int = 1000, n_perm: int = 200,
        n_topo: int = 50, seed: int = 0, classifier: bool = True, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = load(labels, steps)
    log(f"{len(st)} steps, {st.proof_id.nunique()} proofs")
    T = gt.build_tree(st, log)
    cls_lab = None
    if classifier:
        log("cross-fitting the goal-only classifier")
        cls_lab = classifier_labels(st, seed, log)
    S = analyse(st, T, cls_lab, n_boot=n_boot, n_perm=n_perm, n_topo=n_topo, seed=seed, log=log)
    S["command"] = (f"PYTHONPATH=src python -m markov_lean.tree_edges --labels {labels} --steps {steps} --out {out} "
                    f"--n-boot {n_boot} --n-perm {n_perm} --n-topo {n_topo} --seed {seed}"
                    + ("" if classifier else " --skip-classifier"))
    S["inputs"] = (f"Inputs: `{labels}`, `{steps}`. {len(st)} tactic steps of {st.proof_id.nunique()} pilot proofs; "
                   f"{S['counts']['labelled_steps']} consensus-labelled steps in {S['counts']['proofs']} proofs with "
                   f"two or more labelled steps. {n_boot} bootstrap resamples over proofs, {n_perm} relabel "
                   f"permutations per grouping, {n_topo} random topological orders, seed {seed}.")
    S["seconds"] = time.time() - t0
    write(S, out, log)
    return S


# --------------------------------------------------------------------------- report


def _ci(v, pct=False, d=3):
    if not v or v[0] is None or not all(np.isfinite(v)):
        return "[n/a]"
    return f"[{v[0]:.1%}, {v[1]:.1%}]" if pct else f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def headline(S: dict) -> list[str]:
    E = {r["type"]: r for r in S["edge_types"]}
    ab, f = E["A+B"], E["F"]
    nl = S["relabel_null"]["depth_similarity"]
    nt, nr = nl["tree_edges"], nl["trace"]
    lin = S["linearisations"]["orders"]
    cv = S["coverage"]
    H = [f"Tree edges (A and B, {ab['pairs']} pairs) switch area at a rate of {ab['switch_rate']:.3f} "
         f"{_ci(ab['switch_rate_ci'])}; their matched ratio against pairs 3-10 tree edges apart is {ab['rho']:.3f} "
         f"{_ci(ab['rho_ci'])}" + (f", calibrated by the goal-only classifier {ab['calibrated']:.3f} "
                                   f"{_ci(ab['calibrated_ci'])}." if "calibrated" in ab else ".")]
    parts = []
    for k in "ABCDE":
        r = E[k]
        parts.append(f"{k} {r['rho']:.3f} {_ci(r['rho_ci'])}")
    H.append("Matched ratio by edge type: " + ", ".join(parts) + f"; trace-adjacent pairs that are not tree edges "
             f"(F) {f['rho']:.3f} {_ci(f['rho_ci'])}, with raw switch rate {f['switch_rate']:.3f} against "
             f"{ab['switch_rate']:.3f} on tree edges.")
    dv = E["D vs E"]
    H.append(f"At the same tree distance, proof and goal-similarity cell, pairs on one branch switch "
             f"{dv['rho']:.3f} {_ci(dv['rho_ci'])} times as often as pairs on different branches.")
    H.append(f"Goal-preserving relabel null (labels permuted within proof, tree depth and similarity bin; "
             f"{nl['share_steps_movable']:.1%} of labelled steps can move, {nl['share_labels_changed']:.1%} change "
             f"label per permutation): the tree-edge ratio is {nt['observed']:.3f} against a null mean of "
             f"{nt['null_mean']:.3f} (range of the middle 95% of {S['n_perm']} permutations "
             f"{_ci(nt['null_spread'])}; observed over null {nt['observed_minus_null']['ratio']:.3f} "
             f"{_ci(nt['observed_minus_null']['ratio_ci'])}). The trace ratio is {nr['observed']:.3f} against "
             f"{nr['null_mean']:.3f} {_ci(nr['null_spread'])}.")
    tp = lin["topo_random"]
    H.append(f"Linearisations: rho_wp is {lin['trace']['rho']:.3f} {_ci(lin['trace']['rho_ci'])} on the LeanDojo "
             f"trace, "
             f"{lin['author']['rho']:.3f} {_ci(lin['author']['rho_ci'])} author depth-first, "
             f"{lin['dfs_largest']['rho']:.3f} {_ci(lin['dfs_largest']['rho_ci'])} depth-first largest subtree first, "
             f"{lin['bfs']['rho']:.3f} {_ci(lin['bfs']['rho_ci'])} breadth-first and {tp['rho']:.3f} "
             f"{_ci(tp['rho_ci'])} for random topological orders (draws spread {_ci(tp['draw_spread'])}); the share "
             f"of adjacent pairs that are tree edges is {lin['trace']['share_tree_edges']:.1%}, "
             f"{lin['author']['share_tree_edges']:.1%}, {lin['dfs_largest']['share_tree_edges']:.1%}, "
             f"{lin['bfs']['share_tree_edges']:.1%}, {tp['share_tree_edges']:.1%} in the same order, while the "
             f"tree-edge ratio is {ab['rho']:.3f} under every order.")
    H.append(f"Headline coverage: of {cv['adjacent_pairs']} adjacent labelled trace pairs, {cv['included']} "
             f"({1 - cv['share_excluded']:.1%}) enter rho_wp and {cv['excluded']} ({cv['share_excluded']:.1%} "
             f"{_ci(cv['share_excluded_ci'], True)}) do not. Excluded pairs switch at {cv['switch_rate_excluded']:.3f} "
             f"{_ci(cv['switch_rate_excluded_ci'])} against {cv['switch_rate_included']:.3f} "
             f"{_ci(cv['switch_rate_included_ci'])} for included pairs, and sit in shorter proofs (median "
             f"{cv['length_excluded_median']:.0f} against {cv['length_included_median']:.0f} labelled steps).")
    return H


def reading(S: dict) -> list[str]:
    """Plain-language reading of the numbers (every figure quoted is in the tables below)."""
    E = {r["type"]: r for r in S["edge_types"]}
    ab, c, f, dv = E["A+B"], E["C"], E["F"], E["D vs E"]
    nl = S["relabel_null"]
    n1, n4 = nl["depth_similarity"]["tree_edges"], nl["proof"]["tree_edges"]
    lin = S["linearisations"]["orders"]
    rhos = {h: lin[h]["rho"] for h, _ in LINEARISATIONS}
    lo, hi = min(rhos, key=rhos.get), max(rhos, key=rhos.get)
    cv = S["coverage"]
    ident = next((r for r in cv["by_similarity"] if r["similarity_bin"] == cf.BIN_NAMES[4]), None)
    fol = [r["coverage"] for r in cv["by_folder"][:10]]
    R = [f"Area coherence sits on the tree edges. A step and its parent goal switch area at {ab['rho']:.3f} times the "
         f"rate of matched pairs 3-10 edges apart, whether the parent made one goal or several. Siblings are much "
         f"closer to the reference ({c['rho']:.3f} {_ci(c['rho_ci'])}; calibrated {_f(c.get('calibrated'))}), and "
         f"so are trace neighbours that are not tree edges ({f['rho']:.3f} {_ci(f['rho_ci'])}). At equal tree "
         f"distance, pairs on one branch and pairs on different branches differ little for the judges "
         f"({dv['rho']:.3f} {_ci(dv['rho_ci'])}); the goal-only classifier finds same-branch pairs less coherent "
         f"({_f(dv.get('classifier_rho'))}), so the calibrated contrast is {_f(dv.get('calibrated'))} "
         f"{_ci(dv.get('calibrated_ci'))}.",
         f"The goal-preserving relabel null moves few labels: holding tree depth and similarity bin fixed, "
         f"{nl['depth_similarity']['share_steps_movable']:.1%} of labelled steps share a group with another step and "
         f"{nl['depth_similarity']['share_labels_changed']:.1%} of labels change per permutation (with depth alone "
         f"{nl['depth']['share_steps_movable']:.1%} and {nl['depth']['share_labels_changed']:.1%}). It therefore "
         f"keeps much of the observed "
         f"structure (null mean {n1['null_mean']:.3f}), "
         f"and the observed tree-edge ratio {n1['observed']:.3f} lies below all {S['n_perm']} permutations. Free "
         f"shuffles within the proof give a null mean of {n4['null_mean']:.3f}.",
         f"The trace ratio depends on how the tree is written down: from {rhos[lo]:.3f} "
         f"({dict(LINEARISATIONS)[lo]}) to {rhos[hi]:.3f} ({dict(LINEARISATIONS)[hi]}), while the tree-edge ratio is "
         f"the same {ab['rho']:.3f} under every order. The share of adjacent pairs that are tree edges does not by "
         f"itself set the trace ratio: breadth-first has {lin['bfs']['share_tree_edges']:.1%} tree edges and "
         f"{lin['bfs']['rho']:.3f}, depth-first with the largest subtree first "
         f"{lin['dfs_largest']['share_tree_edges']:.1%} and {lin['dfs_largest']['rho']:.3f}.",
         f"The headline estimate uses {1 - cv['share_excluded']:.1%} of the adjacent trace pairs. The excluded "
         f"pairs are mostly tree edges ({cv['tree_edge_share_excluded']:.1%} against "
         f"{cv['tree_edge_share_included']:.1%}), have more similar goals"
         + (f" (identical-target pairs are {ident['share_of_excluded']:.1%} of them, with coverage "
            f"{ident['coverage']:.1%})" if ident else "")
         + f", switch less often ({cv['switch_rate_excluded']:.3f} against {cv['switch_rate_included']:.3f}) and come "
         f"from shorter proofs; across the ten largest Mathlib folders coverage ranges from {min(fol):.1%} to "
         f"{max(fol):.1%}."]
    return R


TABLE_HEAD = ("| type | relation | pairs | proofs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | "
              "classifier rho | calibrated [95% CI] |")


def _row(key, r):
    return (f"| {key} | {r['relation']} | {r['pairs']} | {r['proofs_with_pair']} | {r['switch_rate']:.3f} "
            f"{_ci(r['switch_rate_ci'])} | {r['matched_pairs']} ({r['coverage']:.1%}) | {_f(r['rho'])} "
            f"{_ci(r['rho_ci'])} | {_f(r.get('classifier_rho'))} | {_f(r.get('calibrated'))} "
            f"{_ci(r.get('calibrated_ci'))} |")


def markdown(S: dict) -> str:
    L = ["# Goal-tree edge types, a relabel null and linearisations", "", S["inputs"], "", "Command:", "",
         "```", S["command"], "```", "", "## Headline", ""]
    L += [f"- {h}" for h in S["headline"]]
    L += ["", "## Reading", ""] + [f"- {r}" for r in reading(S)]
    c = S["counts"]
    L += ["", "## 1. Edge types", "",
          f"{c['tree_edges']} tree edges between labelled steps; {c['reference_pairs']} reference pairs (3-10 tree "
          f"edges apart); {c['trace_adjacent']} trace-adjacent labelled pairs. "
          f"{c['one_edge_apart_through_unlinked_step']} pairs are one edge apart in the labelled tree only through a "
          f"step that no rule linked; they are in no "
          f"type. Every ratio below is against the same reference pairs, matched within proof and goal-similarity "
          f"cell; the last row instead compares type D with type E inside the same proof, cell and tree distance.",
          "", TABLE_HEAD, "|---|---|---|---|---|---|---|---|---|"]
    for r in S["edge_types"]:
        L.append(_row(r["type"], r))
    L += ["", "## 2. Goal-preserving relabel null", "",
          "Labels are permuted inside each proof among labelled steps of one group; goals, tree and the proof's "
          "area counts stay fixed. 'Observed over null' divides the observed ratio by the ratio of the "
          "permutation-averaged parts, with a proof bootstrap interval.", "",
          "| grouping | steps that can move | labels changed per permutation | statistic | observed [95% CI] | "
          "null mean | middle 95% of permutations | observed over null [95% CI] | permutations at or below observed |",
          "|---|---|---|---|---|---|---|---|---|"]
    for g, gname in NULLS:
        r = S["relabel_null"][g]
        for k, kname in (("tree_edges", "tree edges"), ("trace", "trace (rho_wp)")):
            x = r[k]
            o = x["observed_minus_null"]
            L.append(f"| {gname} | {r['share_steps_movable']:.1%} | {r['share_labels_changed']:.1%} | {kname} | "
                     f"{x['observed']:.3f} {_ci(x['observed_ci'])} | {x['null_mean']:.3f} | {_ci(x['null_spread'])} | "
                     f"{o['ratio']:.3f} {_ci(o['ratio_ci'])} | {x['share_null_at_or_below_observed']:.1%} |")
    L += ["", "## 3. Strata of the tree-edge ratio", "",
          "| stratum | bin | pairs | switch rate [95% CI] | matched pairs (coverage) | rho [95% CI] | classifier rho | "
          "calibrated [95% CI] |", "|---|---|---|---|---|---|---|---|"]
    for r in S["strata"]:
        L.append(f"| {r['stratum']} | {r['bin']} | {r['pairs']} | {r['switch_rate']:.3f} {_ci(r['switch_rate_ci'])} | "
                 f"{r['matched_pairs']} ({r['coverage']:.1%}) | {_f(r['rho'])} {_ci(r['rho_ci'])} | "
                 f"{_f(r.get('classifier_rho'))} | {_f(r.get('calibrated'))} {_ci(r.get('calibrated_ci'))} |")
    lin = S["linearisations"]
    ab = next(r for r in S["edge_types"] if r["type"] == "A+B")
    L += ["", "## 4. Linearisations", "",
          f"The tree-edge ratio does not depend on the order: {ab['rho']:.3f} {_ci(ab['rho_ci'])} under every row. "
          f"Random topological orders: {lin['n_topo']} draws; their row averages the per-proof parts over draws, and "
          f"the spread of single draws is {_ci(lin['orders']['topo_random']['draw_spread'])}.", "",
          "| order | rho_wp [95% CI] | minus trace [95% CI] | adjacent switch rate [95% CI] | adjacent pairs that are "
          "tree edges [95% CI] | classifier rho_wp | calibrated [95% CI] |", "|---|---|---|---|---|---|---|"]
    for h, _ in LINEARISATIONS:
        r = lin["orders"][h]
        mt = r["minus_trace"]
        L.append(f"| {r['name']} | {r['rho']:.3f} {_ci(r['rho_ci'])} | {mt['value']:+.3f} {_ci(mt['ci'])} | "
                 f"{r['switch_rate']:.4f} {_ci(r['switch_rate_ci'], d=4)} | {r['share_tree_edges']:.1%} "
                 f"{_ci(r['share_tree_edges_ci'], True)} | {_f(r.get('classifier_rho'))} | "
                 f"{_f(r.get('calibrated'))} {_ci(r.get('calibrated_ci'))} |")
    cv = S["coverage"]
    L += ["", "## 5. Matched-pair coverage of the headline (trace order, lag 1)", "",
          f"- Adjacent consensus-labelled trace pairs: {cv['adjacent_pairs']}.",
          f"- Enter the matched estimate (their proof-and-cell stratum also holds a pair 3-10 positions apart): "
          f"{cv['included']}; excluded {cv['excluded']} ({cv['share_excluded']:.1%} "
          f"{_ci(cv['share_excluded_ci'], True)}).",
          f"- Raw switch rate: included {cv['switch_rate_included']:.3f} {_ci(cv['switch_rate_included_ci'])}, "
          f"excluded {cv['switch_rate_excluded']:.3f} {_ci(cv['switch_rate_excluded_ci'])}, difference "
          f"{cv['switch_rate_difference']:+.3f} {_ci(cv['switch_rate_difference_ci'])}.",
          f"- Proof length (labelled steps) of the pair's proof: included mean {cv['length_included_mean']:.1f}, "
          f"median {cv['length_included_median']:.0f}; excluded mean {cv['length_excluded_mean']:.1f}, median "
          f"{cv['length_excluded_median']:.0f}. {cv['proofs_without_matched']} of {cv['proofs_with_adjacent']} proofs "
          f"contribute no matched pair (median length {_f(cv['length_proofs_without_matched_median'], 0)} against "
          f"{_f(cv['length_proofs_with_matched_median'], 0)}).",
          f"- Share that are tree edges: included {cv['tree_edge_share_included']:.1%}, excluded "
          f"{cv['tree_edge_share_excluded']:.1%}.", "",
          "By goal-similarity bin (target-token Jaccard of the two goals):", "",
          "| bin | adjacent pairs | share of adjacent | coverage | switch rate | share of excluded |",
          "|---|---|---|---|---|---|"]
    for r in cv["by_similarity"]:
        L.append(f"| {r['similarity_bin']} | {r['adjacent_pairs']} | {r['share_of_adjacent']:.1%} | "
                 f"{r['coverage']:.1%} | {r['switch_rate']:.3f} | {r['share_of_excluded']:.1%} |")
    L += ["", "By Mathlib folder (largest ten; all in `coverage_folders.csv`):", "",
          "| folder | adjacent pairs | coverage | share of included | share of excluded | switch rate included | "
          "switch rate excluded |", "|---|---|---|---|---|---|---|"]
    for r in cv["by_folder"][:10]:
        L.append(f"| {r['folder']} | {r['adjacent_pairs']} | {r['coverage']:.1%} | {r['share_of_included']:.1%} | "
                 f"{r['share_of_excluded']:.1%} | {_f(r['switch_rate_included'])} | {_f(r['switch_rate_excluded'])} |")
    L += ["", f"Run time {S['seconds'] / 60:.1f} minutes.", "", "## Method", "",
          __doc__.split("\n\n", 2)[2].split("Intervals:")[0].strip(), "",
          "Intervals: 95% percentile bootstrap over proofs (the same resamples for every row).", ""]
    return "\n".join(L)


def _jsonable(o):
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.integer, np.bool_)):
        return o.item()
    if isinstance(o, np.floating):
        return float(o)
    return o


def _flat(rows: list[dict]) -> pd.DataFrame:
    out = []
    for r in rows:
        row = {}
        for k, v in r.items():
            if isinstance(v, list) and len(v) == 2:
                row[f"{k}_lo"], row[f"{k}_hi"] = v
            elif isinstance(v, dict):
                for kk, vv in v.items():
                    if isinstance(vv, list) and len(vv) == 2:
                        row[f"{k}_{kk}_lo"], row[f"{k}_{kk}_hi"] = vv
                    elif not isinstance(vv, list):
                        row[f"{k}_{kk}"] = vv
            elif not isinstance(v, list):
                row[k] = v
        out.append(row)
    return pd.DataFrame(out)


def write(S: dict, out: Path, log=print) -> None:
    S["headline"] = headline(S)
    S = _jsonable(S)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    _flat(S["edge_types"]).to_csv(out / "edge_types.csv", index=False)
    _flat(S["strata"]).to_csv(out / "strata.csv", index=False)
    rn = []
    for g, _ in NULLS:
        for k in ("tree_edges", "trace"):
            for t, v in enumerate(S["relabel_null"][g][k]["draws"]):
                rn.append({"grouping": g, "statistic": k, "permutation": t, "ratio": v})
    pd.DataFrame(rn).to_csv(out / "relabel_null.csv", index=False)
    lin = S["linearisations"]
    _flat([{"order": h, **lin["orders"][h]} for h, _ in LINEARISATIONS]).to_csv(out / "linearisations.csv", index=False)
    pd.DataFrame({"draw": range(lin["n_topo"]), **lin["topo_draws"]}).to_csv(out / "random_topological.csv",
                                                                           index=False)
    pd.DataFrame(S["coverage"]["by_folder"]).to_csv(out / "coverage_folders.csv", index=False)
    pd.DataFrame(S["coverage"]["by_similarity"]).to_csv(out / "coverage_similarity.csv", index=False)
    try:
        draw(S, out)
    except Exception as e:  # pragma: no cover - a figure problem must not lose the numbers
        log(f"figure not drawn: {e!r}")
    for h in S["headline"]:
        log(h)


# --------------------------------------------------------------------------- figure


def _err(ax, x, v, ci, role, **kw):
    from . import style
    c, mk = style.ROLE[role]
    lo, hi = (ci if ci and all(np.isfinite(ci)) else (v, v))
    ax.errorbar(x, v, yerr=[[v - lo], [hi - v]], fmt=mk, color=c, ms=kw.pop("ms", 5), capsize=2, **kw)


def draw(S: dict, out: Path) -> None:
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    from . import style

    E = {r["type"]: r for r in S["edge_types"]}
    with style.context():
        fig, axes = plt.subplots(2, 2, figsize=(style.TEXT_WIDTH, 4.6), layout="constrained")
        axes = axes.ravel()
        # A: edge types
        ax = axes[0]
        keys = ["A", "B", "C", "D", "E", "F"]
        for k, key in enumerate(keys):
            r = E[key]
            _err(ax, k - 0.14, r["rho"], r["rho_ci"], "result" if key in "AB" else "baseline")
            if r.get("classifier_rho_ci"):
                _err(ax, k + 0.14, r["classifier_rho"], r["classifier_rho_ci"], "control", ms=4, mfc="white")
        ax.axhline(1, **style.REFERENCE_LINE)
        ax.set_xticks(range(len(keys)),
                      ["cont.", "split", "sib.", "branch,\n2-10", "diff.\nbranch", "trace,\nnot tree"])
        # v26: plain "matched ratio"; rho alone is the raw ratio in the paper (Table estimands)
        ax.set_ylabel("matched ratio")
        ax.set_xlim(-0.5, len(keys) - 0.5)
        ax.legend([Line2D([], [], marker="o", color=style.HERO, ls=""),
                   Line2D([], [], marker="D", color=style.COLORS["gray_dark"], mfc="white", ls="")],
                  ["judges", "goal-only classifier"], frameon=False, loc="lower right", handletextpad=0.2)
        # B: relabel null
        ax = axes[1]
        nl = S["relabel_null"]["depth_similarity"]
        for k, col, ls, lab in (("tree_edges", style.HERO, "-", "tree edges"),
                                ("trace", style.CONTRAST, ":", "trace (rho_wp)")):
            x = nl[k]
            ax.hist(x["draws"], bins=20, color=style.COLORS["red_light" if k == "tree_edges" else "blue_light"],
                    edgecolor="white", lw=0.4)
            ax.axvline(x["observed"], color=col, lw=1.6, ls=ls)
        top = ax.get_ylim()[1] * 1.3
        ax.set_ylim(0, top)
        # v21: a legend names the two observed lines (no text on the panel)
        ax.legend([Line2D([], [], color=style.HERO, lw=1.6, ls="-"), Line2D([], [], color=style.CONTRAST, lw=1.6,
                                                                             ls=":")],
                  ["observed, tree edges", "observed, trace"], frameon=False, loc="upper center",
                  handlelength=1.8, borderaxespad=0.1)
        ax.set_xlabel("matched ratio")
        ax.set_ylabel("relabel permutations")
        # C: linearisations
        ax = axes[2]
        lin = S["linearisations"]["orders"]
        ab = E["A+B"]
        ax.axhspan(*ab["rho_ci"], color=style.COLORS["red_light"], alpha=0.35, lw=0)
        ax.axhline(ab["rho"], color=style.HERO, lw=1.2)
        for k, (h, _) in enumerate(LINEARISATIONS):
            r = lin[h]
            _err(ax, k, r["rho"], r["rho_ci"], "baseline")
        ax.axhline(1, **style.REFERENCE_LINE)
        # r24: plain names; "largest subtree first" is depth-first with the largest child subtree visited first
        ax.set_xticks(range(len(LINEARISATIONS)),
                      ["trace", "inferred\nauthor", "largest\nsubtree\nfirst", "breadth\nfirst", "random"])
        ax.set_ylabel(r"$\rho_{\mathrm{wp}}$ of the order")
        ax.set_xlim(-0.5, len(LINEARISATIONS) - 0.5)
        # v21: the band is named in a legend, not by text on the panel
        from matplotlib.patches import Patch
        c_b, m_b = style.ROLE["baseline"]
        ax.legend([Line2D([], [], marker=m_b, color=c_b, ls=""),
                   (Patch(color=style.COLORS["red_light"], alpha=0.35, lw=0), Line2D([], [], color=style.HERO, lw=1.2))],
                  ["trace pairs, each order", "tree edges, any order"], frameon=False, loc="lower right",
                  bbox_to_anchor=(1.0, 0.19),
                  handletextpad=0.4, borderaxespad=0.1)
        # D: strata
        ax = axes[3]
        st = S["strata"]
        labels = []
        for k, r in enumerate(st):
            _err(ax, k, r["rho"], r["rho_ci"], "result" if r["stratum"] == "child subtree size" else "secondary")
            labels.append(r["bin"].split(" (")[0].replace("tertile ", "T") if r["stratum"] == "proof length"
                          else r["bin"].replace(" (leaf)", "").replace(" or more", "+"))
        ax.axhline(1, **style.REFERENCE_LINE)
        ax.set_xticks(range(len(st)), labels)
        nb = len(BRANCH_BINS)
        ax.axvline(nb - 0.5, color=style.COLORS["gray_light"], lw=0.6)
        ax.text((nb - 1) / 2, 1.0, "child subtree size", transform=ax.get_xaxis_transform(), ha="center", va="bottom")
        ax.text(nb + 1, 1.0, "proof length", transform=ax.get_xaxis_transform(), ha="center", va="bottom")
        ax.set_ylabel("tree-edge ratio")
        ax.set_xlim(-0.5, len(st) - 0.5)
        style.panel_labels(axes, xs=[-0.16, -0.16, -0.16, -0.16])
    style.save(fig, out / "tree_edges")
    style.check(fig, out / "tree_edges")
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--labels", default=gt.DEFAULT_LABELS)
    ap.add_argument("--steps", default=gt.DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--n-perm", type=int, default=200)
    ap.add_argument("--n-topo", type=int, default=50)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skip-classifier", action="store_true")
    ap.add_argument("--rewrite", action="store_true",
                    help="only rewrite the report, CSVs and figure from --out/summary.json")
    a = ap.parse_args(argv)
    if a.rewrite:
        write(json.loads((Path(a.out) / "summary.json").read_text()), Path(a.out))
        return 0
    run(a.labels, a.steps, a.out, n_boot=a.n_boot, n_perm=a.n_perm, n_topo=a.n_topo, seed=a.seed,
        classifier=not a.skip_classifier)
    return 0


if __name__ == "__main__":
    sys.exit(main())

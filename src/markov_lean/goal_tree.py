"""Area switches along the goal tree, and a sibling-order null.

    python -m markov_lean.goal_tree --labels data/repro/pilot_judge_labels.parquet \\
        --steps data/repro/pilot_steps.parquet --out results/robustness/goal_tree

The paper's statistics read a proof as the sequence of its traced tactic steps.  Lean does not build a proof
as a sequence: a tactic acts on one goal and leaves zero, one or several new goals, so the proof is a *goal
tree*, and the traced sequence is one way of writing that tree down.  This module rebuilds the tree from the
traced states, measures area switches on its edges, and asks whether the order in which the steps are written
carries area information beyond the tree itself.

**Goal tree.**  Each traced step ``t`` acts on the first goal block of its ``state_before`` (its *goal*).  A
step *creates* the goal blocks of its ``state_after`` that were not waiting, unchanged, in its ``state_before``.
The *parent* of step ``t`` is the step that created its goal.  Links are made by four rules, tried in order:

1. ``exact``: the goal block, character for character, is one that an earlier step created (the latest such
   step whose copy is not yet used by another step; failing that, the latest);
2. ``shown``: the goal block appears in an earlier step's ``state_after`` without having been created there
   (a goal that waited while a sibling was closed);
3. ``hypothesis``: the goal's target equals the type of a hypothesis that an earlier step added (``have h : P
   := by ...``: LeanDojo lists the nested ``by`` block after the enclosing block, and its first goal is ``P``);
4. ``target``: the goal's target, without its hypotheses, equals a goal target an earlier step left.

Steps that no rule links (goals made inside terms, such as ``(by positivity)`` or ``<;>`` children) have no
parent edge.  For the order null only, each is hung under the step just before it in the trace, so that every
tree is connected; those fallback edges never enter an edge statistic.

**Edges and pairs.**  Areas are the two judges' consensus labels, as in the paper.  A *tree edge* joins a
labelled step to its nearest labelled ancestor (most parents are labelled; about 48 steps a proof were sent to
the judges).  Edges are split by the parent's number of children: a *continuation* (the parent created one
goal) or a *split child* (the parent created several).  Two further kinds of pair are reported: *siblings*
(labelled steps whose nearest labelled ancestors coincide and that sit on different children of a split, first
steps of consecutive child subtrees) and the paper's *trace moves* (consecutive labelled steps of the trace),
split into those that are tree edges and those that are not.

**Matched ratio on the tree.**  ``rho_tree`` is the paper's within-proof matched ratio with tree distance in
place of trace distance: the switch rate on tree edges over the switch rate of pairs of the same proof that are
3 to 10 edges apart in the tree, compared inside the same proof and the same goal-similarity cell (the paper's
``all three`` cells: TF-IDF cosine distance of the full state and of the target, token Jaccard of the targets),
``confound.matched_ratio``.  A variant keeps the paper's far pairs (3 to 10 labelled positions apart in the
trace).  The goal-only classifier (a linear classifier that reads one goal, cross-fitted by file) gives the same
ratio on the same pairs; the *calibrated* ratio divides the two.  Intervals: 95% percentile bootstrap over
proofs.

**Prevalence on the tree.**  The share of proofs with at least one switch on a tree edge (an area change along
some root-to-leaf path), next to the paper's share of proofs with a switch between consecutive trace steps.

**Sibling-order null.**  Fix each tree and its labels and change only the order of sibling subtrees.  A
*linearisation* writes the tree depth first: a step, then the subtrees of its children one after another.  The
*author order* takes children in trace order; the null draws the children of every node in a uniformly random
order, keeping fixed any group of siblings in which a goal shows a metavariable (``?``), since reordering those
can change how Lean elaborates them.  For each order the statistics are recomputed exactly as in the paper on
that sequence: the switch rate of consecutive labelled steps and ``rho_wp`` (content cells held at the edges
from the trace's own pairs).  The effect is author minus null mean (and the ratio), with a proof bootstrap
interval; the Monte Carlo spread of the null is reported too.  The trace itself is not a depth-first order
(LeanDojo lists an enclosing ``by`` block before the blocks nested in it), so the trace's own numbers are
reported next to the author-order depth-first numbers.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``links.csv``, ``relations.csv``, ``order_null.csv``,
``tree_steps.parquet`` (parent of each step and its link rule), ``goal_tree.{pdf,png}`` (and
``--figures/fig_goal_tree.pdf``).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from . import confound as cf
from .context_free import interval, proof_bootstrap, row_cosine_distance
from .goal_focus import classifier_labels, goal_blocks, load, target
from .switches import KEY

DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_OUT = "results/robustness/goal_tree"
DEFAULT_FIGURES = "paper/figures"
RULES = ("exact", "shown", "hypothesis", "target", "none")
MAX_TREE, FAR_MIN = 10, 3
_WS = re.compile(r"\s+")
_HYP = re.compile(r"^(.+?) :(?: |$)(.*)$")
_META = re.compile(r"\?[A-Za-z_]")


# --------------------------------------------------------------------------- goals and hypotheses


def norm(x: str) -> str:
    return _WS.sub(" ", x).strip()


def target_text(block: str) -> str:
    return norm(target(block)[1:])


def hypotheses(block: str) -> dict[str, str]:
    """Hypothesis name -> normalised type, from the lines above the turnstile (continuation lines indented)."""
    out: list[tuple[str, list[str]]] = []
    cur = None
    for ln in block.split("\n"):
        if ln.startswith("⊢"):
            break
        if ln.startswith("case "):
            cur = None
            continue
        if ln.startswith(" ") and cur is not None:
            cur[1].append(ln)
            continue
        m = _HYP.match(ln)
        if m:
            cur = (m.group(1), [m.group(2)])
            out.append(cur)
        else:
            cur = None
    res = {}
    for names, parts in out:
        ty = norm(" ".join(parts))
        for n in names.split():
            res[n] = ty
    return res


# --------------------------------------------------------------------------- tree


def link_proof(sb: list, sa: list) -> tuple[np.ndarray, list[str], np.ndarray, np.ndarray]:
    """Parent step, link rule, child slot (index of the goal among the parent's created goals) and number of
    goals each step created, for one proof's states in trace order."""
    n = len(sb)
    parent = np.full(n, -1, np.int64)
    rule = ["root"] + ["none"] * (n - 1)
    slot = np.zeros(n, np.int64)
    before = [goal_blocks(x) for x in sb]
    after = [goal_blocks(x) for x in sa]
    created: list[list[str]] = []
    for u in range(n):
        waiting = set(before[u][1:])
        created.append([b for b in after[u] if b not in waiting])
    ncreated = np.array([len(c) for c in created], np.int64)
    used: dict[tuple[int, int], int] = defaultdict(int)
    tg_after = [[target_text(b) for b in A] for A in after]
    new_hyp: list[set[str] | None] = [None] * n
    for t in range(1, n):
        if not before[t]:
            continue
        g = before[t][0]
        hit = None
        cands = [(u, k) for u in range(t - 1, -1, -1) for k, b in enumerate(created[u]) if b == g]
        if cands:
            free = [c for c in cands if used[c] == 0]
            hit = (free or cands)[0]
            used[hit] += 1
            parent[t], slot[t], rule[t] = hit[0], hit[1], "exact"
            continue
        for u in range(t - 1, -1, -1):
            if g in after[u]:
                parent[t], rule[t] = u, "shown"
                hit = u
                break
        if hit is not None:
            continue
        T = target_text(g)
        for u in range(t - 1, -1, -1):
            if new_hyp[u] is None:
                hb = hypotheses(before[u][0]) if before[u] else {}
                ha = hypotheses(after[u][0]) if after[u] else {}
                new_hyp[u] = {v for k, v in ha.items() if hb.get(k) != v}
            if T in new_hyp[u]:
                parent[t], rule[t] = u, "hypothesis"
                slot[t] = len(created[u])          # after the goals the step created
                hit = u
                break
        if hit is not None:
            continue
        for u in range(t - 1, -1, -1):
            if T in tg_after[u]:
                parent[t], rule[t] = u, "target"
                slot[t] = tg_after[u].index(T)
                break
    return parent, rule, slot, ncreated


def build_tree(st: pd.DataFrame, log=print) -> pd.DataFrame:
    """Per step row (``st`` sorted by proof, step): parent row, link rule, slot, created goals, depth, whether
    the goal shows a metavariable."""
    t0 = time.time()
    pid = st.proof_id.to_numpy()
    start = np.r_[0, np.flatnonzero(pid[1:] != pid[:-1]) + 1]
    end = np.r_[start[1:], len(st)]
    sb = st.state_before.to_numpy(object)
    sa = st.state_after.to_numpy(object)
    par = np.full(len(st), -1, np.int64)
    rule = np.empty(len(st), object)
    slot = np.zeros(len(st), np.int64)
    ncr = np.zeros(len(st), np.int64)
    for s, e in zip(start, end):
        p, r, k, c = link_proof(list(sb[s:e]), list(sa[s:e]))
        par[s:e] = np.where(p >= 0, p + s, -1)
        rule[s:e] = r
        slot[s:e] = k
        ncr[s:e] = c
    meta = np.array([bool(_META.search(target(b[0]))) if (b := goal_blocks(x)) else False for x in sb])
    T = pd.DataFrame({"proof_id": pid, "step": st.step.to_numpy(), "parent": par, "rule": rule, "slot": slot,
                      "created": ncr, "meta": meta})
    log(f"  goal trees for {len(start)} proofs ({time.time() - t0:.0f}s)")
    return T


def full_parents(T: pd.DataFrame) -> np.ndarray:
    """Parent row with unlinked steps hung under the step just before them in the trace (for distances and
    orders only; ``T.parent`` keeps the real links)."""
    par = T.parent.to_numpy().copy()
    pid = T.proof_id.to_numpy()
    first = np.r_[True, pid[1:] != pid[:-1]]
    fix = (par < 0) & ~first
    par[fix] = np.flatnonzero(fix) - 1
    return par


class LabelledTree:
    """The tree contracted to labelled steps: each labelled step's parent is its nearest labelled ancestor.
    ``rows`` are the labelled rows of proofs with two or more labelled steps, in (proof, step) order.
    ``hang_unlinked=False`` makes every unlinked step the root of a tree of its own (a forest per proof) instead
    of hanging it under its trace predecessor; pairs in different trees then have no tree distance."""

    def __init__(self, T: pd.DataFrame, label: np.ndarray, hang_unlinked: bool = True):
        lab = pd.Series(np.asarray(label, dtype=object))
        ok = lab.notna().to_numpy() & (lab.astype(str).str.len() > 0).to_numpy()
        pid_all = T.proof_id.to_numpy()
        rows = np.flatnonzero(ok)
        cnt = pd.Series(pid_all[rows]).map(pd.Series(pid_all[rows]).value_counts()).to_numpy()
        rows = rows[cnt >= 2]
        self.rows = rows
        self.proof_ids, self.pidx = np.unique(pid_all[rows], return_inverse=True)
        self.P = len(self.proof_ids)
        self.y = pd.factorize(lab.to_numpy()[rows].astype(str))[0]
        par_real = T.parent.to_numpy()
        par_full = full_parents(T) if hang_unlinked else par_real
        nchild = np.bincount(par_real[par_real >= 0], minlength=len(T))
        pos = np.full(len(T), -1, np.int64)
        pos[rows] = np.arange(len(rows))
        # nearest labelled ancestor along the full tree; the edge is real when every hop is a real link
        self.cpar = np.full(len(rows), -1, np.int64)
        self.real = np.zeros(len(rows), bool)
        self.split = np.zeros(len(rows), bool)
        self.hops = np.zeros(len(rows), np.int64)
        for k, r in enumerate(rows):
            x, real, split, h = r, True, False, 0
            while True:
                p = par_full[x]
                if p < 0:
                    break
                h += 1
                real &= par_real[x] == p
                split |= nchild[p] >= 2
                if pos[p] >= 0:
                    self.cpar[k], self.real[k], self.split[k], self.hops[k] = pos[p], real, split, h
                    break
                x = p
        self.nchild = nchild

    def pairs(self, max_d: int = MAX_TREE):
        """Every pair (i < j in trace order) of labelled steps of one proof up to ``max_d`` contracted-tree
        edges apart, with the tree distance and the relation of distance-two pairs (siblings or not)."""
        I, J, D, SIB = [], [], [], []
        start = np.r_[0, np.flatnonzero(np.diff(self.pidx)) + 1]
        end = np.r_[start[1:], len(self.pidx)]
        for s, e in zip(start, end):
            n = e - s
            cp = self.cpar[s:e] - s
            anc = []                                   # ancestors with depth, per node
            depth = np.zeros(n, np.int64)
            for k in range(n):
                a, d = [k], 0
                x = cp[k]
                while x >= 0:
                    a.append(x)
                    x = cp[x]
                anc.append({v: i for i, v in enumerate(a)})
                depth[k] = len(a) - 1
            for i in range(n):
                ai = anc[i]
                for j in range(i + 1, n):
                    aj = anc[j]
                    if i in aj:
                        d = aj[i]
                        sib = False
                    else:
                        # lowest common ancestor: first ancestor of j that is an ancestor of i
                        d = None
                        for v, dj in aj.items():
                            if v in ai:
                                d = dj + ai[v]
                                sib = dj == 1 and ai[v] == 1
                                break
                        if d is None:                  # different roots (should not happen)
                            continue
                    if d <= max_d:
                        I.append(s + i); J.append(s + j); D.append(d); SIB.append(sib)
        return (np.asarray(I, np.int64), np.asarray(J, np.int64), np.asarray(D, np.int64),
                np.asarray(SIB, bool))


# --------------------------------------------------------------------------- content of pairs


def edges_of(x: np.ndarray, k: int) -> np.ndarray:
    return np.unique(np.quantile(x, np.linspace(0, 1, k + 1)[1:-1])) if k > 1 else np.array([])


class Content:
    """Goal-similarity measures of arbitrary pairs of step rows, and the paper's ``all three`` cells with
    quantile edges fixed once from a reference pair set."""

    def __init__(self, M: dict):
        self.M = M
        self.e_full = self.e_targ = None

    def measures(self, ri: np.ndarray, rj: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        M = self.M
        dfull = row_cosine_distance(M["Xf"], ri, rj)
        dtarg = row_cosine_distance(M["Xt"], ri, rj)
        jac = cf.pair_jaccard(M["B"], ri, rj, M["bsize"])
        jb = cf.jaccard_bin(jac, M["thash"][ri] == M["thash"][rj])
        return dfull, dtarg, jb

    def fit(self, ri: np.ndarray, rj: np.ndarray) -> "Content":
        dfull, dtarg, _ = self.measures(ri, rj)
        self.e_full, self.e_targ = edges_of(dfull, 10), edges_of(dtarg, 5)
        return self

    def cells(self, ri: np.ndarray, rj: np.ndarray, own_edges: bool = True) -> np.ndarray:
        dfull, dtarg, jb = self.measures(ri, rj)
        ef = edges_of(dfull, 10) if own_edges else self.e_full
        et = edges_of(dtarg, 5) if own_edges else self.e_targ
        return (np.searchsorted(ef, dfull, side="right") * 6 + np.searchsorted(et, dtarg, side="right")) * 5 + jb


# --------------------------------------------------------------------------- estimands


def ratio_row(name: str, sw: np.ndarray, cls_sw: np.ndarray | None, adj: np.ndarray, far: np.ndarray,
              cell: np.ndarray, proof: np.ndarray, P: int, W: np.ndarray) -> dict:
    """Switch rate of the ``adj`` pairs and their matched ratio against the ``far`` pairs (within proof and
    content cell), with the goal-only classifier's ratio and the calibrated ratio."""
    lag = np.where(adj, 1, FAR_MIN)
    res = cf.matched_ratio(sw, lag, cell, proof, P, adj=adj, far=far, W=W)
    n = np.bincount(proof[adj], minlength=P).astype(float)
    s = np.bincount(proof[adj], weights=sw[adj].astype(float), minlength=P)
    r = {"relation": name, "pairs": int(adj.sum()), "switches": int(sw[adj].sum()),
         "switch_rate": float(s.sum() / max(n.sum(), 1)), "switch_rate_ci": interval((W @ s) / (W @ n)),
         "proofs_with_pair": int((n > 0).sum()), "matched_pairs": res["n_adjacent_matched"],
         "coverage": res["coverage"], "far_rate_matched": res["far_rate_matched"],
         "rho": res["ratio_wp"], "rho_ci": res.get("ratio_wp_ci"), "mh_z": res["mh_z"]}
    if cls_sw is not None:
        rc = cf.matched_ratio(cls_sw, lag, cell, proof, P, adj=adj, far=far, W=W)
        c = cf.paired_ratio(res, rc, W)
        r.update({"classifier_rho": rc["ratio_wp"], "classifier_rho_ci": rc.get("ratio_wp_ci"),
                  "calibrated": c["ratio"], "calibrated_ci": c["ci"]})
    return r


def prevalence(sw_edge: np.ndarray, proof_edge: np.ndarray, sw_lin: np.ndarray, proof_lin: np.ndarray, P: int,
               W: np.ndarray) -> dict:
    ht = (np.bincount(proof_edge, weights=sw_edge.astype(float), minlength=P) > 0).astype(float)
    hl = (np.bincount(proof_lin, weights=sw_lin.astype(float), minlength=P) > 0).astype(float)
    Ws = W.sum(1)
    both = ht * hl
    return {"tree": float(ht.mean()), "tree_ci": interval((W @ ht) / Ws),
            "trace": float(hl.mean()), "trace_ci": interval((W @ hl) / Ws),
            "difference": float(ht.mean() - hl.mean()), "difference_ci": interval((W @ (ht - hl)) / Ws),
            "tree_only": float((ht - both).mean()), "trace_only": float((hl - both).mean())}


# --------------------------------------------------------------------------- sibling-order null


class OrderNull:
    """Depth-first linearisations of each proof's full tree (unlinked steps hung under their trace
    predecessor), with the labelled steps' pairwise content cells and, for each label set (judges, goal-only
    classifier), pairwise switch matrices precomputed."""

    def __init__(self, T: pd.DataFrame, LT: LabelledTree, content: Content, extra_labels: dict | None = None):
        par = full_parents(T)
        rule = T.rule.to_numpy(object)
        meta = T.meta.to_numpy()
        pid = T.proof_id.to_numpy()
        pos = np.full(len(T), -1, np.int64)
        pos[LT.rows] = np.arange(len(LT.rows))
        ys = {"judges": LT.y}
        for k, v in (extra_labels or {}).items():
            ys[k] = pd.factorize(np.asarray(v, dtype=object).astype(str))[0]   # per labelled position
        self.label_sets = list(ys)
        start = np.r_[0, np.flatnonzero(pid[1:] != pid[:-1]) + 1]
        end = np.r_[start[1:], len(T)]
        self.proofs = []
        self.n_groups = self.n_fixed_meta = self.n_affected = 0
        for s, e in zip(start, end):
            lp = pos[s:e]
            if (lp >= 0).sum() < 2:
                continue
            m = e - s
            p = par[s:e] - s
            children = [[] for _ in range(m)]
            for t in range(1, m):
                children[p[t]].append(t)
            # author order: a `have ... := by` body (hypothesis link) comes right after the `have`, as in the
            # source, before the parent's other children; otherwise trace order
            author = [sorted(c, key=lambda t: (rule[s + t] != "hypothesis", t)) for c in children]
            lab = lp >= 0
            sub = lab.astype(np.int64)                 # labelled steps in each subtree
            for t in range(m - 1, 0, -1):
                sub[p[t]] += sub[t]
            free = []
            for u in range(m):
                c = children[u]
                if len(c) < 2:
                    continue
                self.n_groups += 1
                if meta[s + np.asarray(c)].any():
                    self.n_fixed_meta += 1
                    continue
                free.append(u)
            affected = any((sub[np.asarray(children[u])] > 0).sum() >= 2 for u in free)
            self.n_affected += affected
            L = lp[lab]                               # labelled positions (global), in trace order
            local = np.full(m, -1, np.int64)
            local[lab] = np.arange(lab.sum())
            n = len(L)
            ii, jj = np.triu_indices(n, 1)
            rr = LT.rows[L]
            cell = np.zeros((n, n), np.int64)
            c = content.cells(rr[ii], rr[jj], own_edges=False)
            cell[ii, jj] = c
            cell[jj, ii] = c
            sw = {}
            for k, y in ys.items():
                yy = y[L]
                M = np.zeros((n, n), np.int8)
                M[ii, jj] = M[jj, ii] = (yy[ii] != yy[jj])
                sw[k] = M
            self.proofs.append({"pidx": int(LT.pidx[L[0]]), "children": children, "author": author, "free": free,
                                "local": local, "cell": cell, "sw": sw, "affected": affected})
        self.P = LT.P

    @staticmethod
    def dfs(children: list[list[int]]) -> list[int]:
        out, stack = [], [0]
        while stack:
            x = stack.pop()
            out.append(x)
            stack.extend(reversed(children[x]))
        return out

    def sequences(self, how: str, rng: np.random.Generator | None = None):
        """Labelled local indices of every proof in the order ``how``: ``trace``, ``author`` (depth first,
        source order), ``dfs_trace_children`` (depth first, children in trace order) or ``random`` (depth first,
        reorderable sibling groups shuffled)."""
        for q in self.proofs:
            if how == "trace":
                order = np.arange(len(q["local"]))
            else:
                ch = q["children"] if how == "dfs_trace_children" else q["author"]
                if how == "random":
                    ch = list(ch)
                    for u in q["free"]:
                        ch[u] = list(rng.permutation(ch[u]))
                order = np.asarray(self.dfs(ch))
            lo = q["local"][order]
            yield q, lo[lo >= 0]

    def stats(self, how: str, rng=None) -> dict:
        """Per label set: per-proof matched-ratio parts and raw adjacent switches of the order ``how``."""
        SW = {k: [] for k in self.label_sets}
        LAG, CELL, PR = [], [], []
        for q, lo in self.sequences(how, rng):
            n = len(lo)
            for d in range(1, min(MAX_TREE, n - 1) + 1):
                a, b = lo[:-d], lo[d:]
                for k in self.label_sets:
                    SW[k].append(q["sw"][k][a, b])
                CELL.append(q["cell"][a, b])
                LAG.append(np.full(n - d, d)); PR.append(np.full(n - d, q["pidx"]))
        lag, cell, pr = (np.concatenate(x) for x in (LAG, CELL, PR))
        adj = lag == 1
        N1 = np.bincount(pr[adj], minlength=self.P).astype(float)
        out = {}
        for k in self.label_sets:
            sw = np.concatenate(SW[k])
            res = cf.matched_ratio(sw, lag, cell, pr, self.P)
            A, N, F, _ = res["_per_proof"]
            S1 = np.bincount(pr[adj], weights=sw[adj].astype(float), minlength=self.P)
            out[k] = {"A": A, "F": F, "N": N, "S1": S1, "N1": N1, "rho": res["ratio_wp"],
                      "rate": float(S1.sum() / N1.sum())}
        return out


ORDERS = ("author", "dfs_trace_children", "trace")


def order_effect(null: OrderNull, K: int, seed: int, W: np.ndarray, log=print) -> dict:
    """Each written order against the mean of ``K`` random sibling orders, for every label set, with the
    calibrated contrast (judges' ratio over the classifier's) when the classifier is present."""
    rng = np.random.default_rng(seed)
    obs = {h: null.stats(h) for h in ORDERS}
    t0 = time.time()
    keys = ("A", "F", "S1")
    acc = {ls: {k: np.zeros(null.P) for k in keys} for ls in null.label_sets}
    draws = {ls: {"rho": [], "rate": []} for ls in null.label_sets}
    for k in range(K):
        s = null.stats("random", rng)
        for ls in null.label_sets:
            for kk in keys:
                acc[ls][kk] += s[ls][kk]
            draws[ls]["rho"].append(s[ls]["rho"])
            draws[ls]["rate"].append(s[ls]["rate"])
        if k == 0:
            log(f"  one random order: {time.time() - t0:.1f}s")
    mean = {ls: {k: v / K for k, v in d.items()} for ls, d in acc.items()}
    N1 = obs["author"]["judges"]["N1"]
    affected = np.zeros(null.P, bool)
    for q in null.proofs:
        affected[q["pidx"]] = q["affected"]

    def boot_ratio(A, F, mask):
        w = W * mask
        return (w @ A) / (w @ F)

    def contrast(b1, b0, v1, v0):
        return {"value": float(v1 - v0), "ci": interval(b1 - b0), "ratio": float(v1 / v0), "ratio_ci": interval(b1 / b0)}

    out = {"K": K, "seed": seed, "n_proofs": int(null.P), "n_affected": int(affected.sum()),
           "share_affected": float(affected.mean()), "n_groups": null.n_groups,
           "n_groups_fixed_metavariable": null.n_fixed_meta, "label_sets": null.label_sets}
    for name, mask in (("all", np.ones(null.P, bool)), ("affected", affected)):
        r = {}
        for ls in null.label_sets:
            m0 = mean[ls]
            v0 = m0["A"][mask].sum() / m0["F"][mask].sum()
            b0 = boot_ratio(m0["A"], m0["F"], mask)
            q0 = m0["S1"][mask].sum() / N1[mask].sum()
            bq0 = boot_ratio(m0["S1"], N1, mask)
            r[ls] = {"null_rho": float(v0), "null_rho_ci": interval(b0), "null_rate": float(q0)}
            bo = {}
            for h in ORDERS:
                o = obs[h][ls]
                v1 = o["A"][mask].sum() / o["F"][mask].sum()
                b1 = boot_ratio(o["A"], o["F"], mask)
                q1 = o["S1"][mask].sum() / N1[mask].sum()
                bq1 = boot_ratio(o["S1"], N1, mask)
                r[ls][h] = {"rho": float(v1), "rho_ci": interval(b1), "rate": float(q1),
                            "minus_null_rho": contrast(b1, b0, v1, v0), "minus_null_rate": contrast(bq1, bq0, q1, q0)}
                bo[h] = (b1, v1)
            r[ls]["trace_minus_author_rho"] = contrast(bo["trace"][0], bo["author"][0], bo["trace"][1], bo["author"][1])
        if "classifier" in null.label_sets:
            J, C = "judges", "classifier"
            cal = {}
            mj, mc = mean[J], mean[C]
            c0v = (mj["A"][mask].sum() / mj["F"][mask].sum()) / (mc["A"][mask].sum() / mc["F"][mask].sum())
            c0b = boot_ratio(mj["A"], mj["F"], mask) / boot_ratio(mc["A"], mc["F"], mask)
            cal["null"] = {"calibrated": float(c0v), "ci": interval(c0b)}
            for h in ORDERS:
                oj, oc = obs[h][J], obs[h][C]
                v = (oj["A"][mask].sum() / oj["F"][mask].sum()) / (oc["A"][mask].sum() / oc["F"][mask].sum())
                b = boot_ratio(oj["A"], oj["F"], mask) / boot_ratio(oc["A"], oc["F"], mask)
                cal[h] = {"calibrated": float(v), "ci": interval(b), "minus_null": contrast(b, c0b, v, c0v)}
            r["calibrated"] = cal
        out[name] = r
    for ls in null.label_sets:
        rh, ra = np.asarray(draws[ls]["rho"]), np.asarray(draws[ls]["rate"])
        out[f"draws_{ls}"] = {"rho": rh.tolist(), "rate": ra.tolist(), "rho_spread": interval(rh),
                              "rate_spread": interval(ra),
                              "share_rho_at_most_author": float((rh <= obs["author"][ls]["rho"]).mean()),
                              "share_rho_at_least_trace": float((rh >= obs["trace"][ls]["rho"]).mean())}
    out["seconds"] = time.time() - t0
    return out


# --------------------------------------------------------------------------- run


def union_pairs(LT: LabelledTree):
    """Tree pairs (up to ``MAX_TREE`` edges apart) and trace pairs (up to 10 labelled positions apart) of one
    proof, with tree distance ``d`` (99 when more than ``MAX_TREE``), trace lag and sibling flag."""
    I, J, D, SIB = LT.pairs()
    # trace pairs
    n = len(LT.pidx)
    TI, TJ = [], []
    for g in range(1, cf.MAX_LAG + 1):
        i = np.arange(n - g)
        ok = LT.pidx[i] == LT.pidx[i + g]
        TI.append(i[ok]); TJ.append(i[ok] + g)
    TI, TJ = np.concatenate(TI), np.concatenate(TJ)
    key_t = TI * n + TJ
    key_d = I * n + J
    keys = np.union1d(key_t, key_d)
    i, j = keys // n, keys % n
    d = np.full(len(keys), 99, np.int64)
    sib = np.zeros(len(keys), bool)
    loc = np.searchsorted(keys, key_d)
    d[loc] = D
    sib[loc] = SIB
    lag = j - i
    in_trace = np.isin(keys, key_t)
    return i, j, d, sib, lag, in_trace


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, out=DEFAULT_OUT, figures=DEFAULT_FIGURES, *, n_boot: int = 2000,
        n_perm: int = 200, seed: int = 0, classifier: bool = True, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = load(labels, steps)
    log(f"{len(st)} steps, {st.proof_id.nunique()} proofs")
    T = build_tree(st, log)
    S: dict = {"seed": seed, "n_boot": n_boot, "n_perm": n_perm}
    # ---- links
    first = np.r_[True, T.proof_id.to_numpy()[1:] != T.proof_id.to_numpy()[:-1]]
    rc = T.rule[~first].value_counts()
    gap = (np.arange(len(T)) - T.parent.to_numpy())[(T.parent >= 0).to_numpy()]
    S["links"] = {"n_steps_after_first": int((~first).sum()),
                  "by_rule": {r: int(rc.get(r, 0)) for r in RULES},
                  "share_by_rule": {r: float(rc.get(r, 0) / (~first).sum()) for r in RULES},
                  "trace_gap": {"1": int((gap == 1).sum()), "2-3": int(((gap >= 2) & (gap <= 3)).sum()),
                                ">3": int((gap > 3).sum())},
                  "steps_creating_several_goals": int((T.created >= 2).sum()),
                  "goals_with_metavariable": float(T.meta.mean())}
    lab = st.consensus.to_numpy(object)
    LT = LabelledTree(T, lab)
    P = LT.P
    real_edge = (LT.cpar >= 0) & LT.real
    S["edges"] = {"labelled_steps": int(len(LT.rows)), "proofs": int(P),
                  "contracted_edges": int((LT.cpar >= 0).sum()), "real_edges": int(real_edge.sum()),
                  "continuation_edges": int((real_edge & ~LT.split).sum()),
                  "split_edges": int((real_edge & LT.split).sum()),
                  "edges_skipping_unlabelled_steps": int((real_edge & (LT.hops > 1)).sum())}
    log("pairs and content")
    i, j, d, sib, lag, in_trace = union_pairs(LT)
    M = cf.build_matrices(st, log)
    content = Content(M)
    tr = in_trace
    content.fit(LT.rows[i[tr]], LT.rows[j[tr]])
    cell = content.cells(LT.rows[i], LT.rows[j], own_edges=False)
    proof = LT.pidx[i]
    sw = (LT.y[i] != LT.y[j]).astype(np.int8)
    edge = (d == 1) & real_edge[j] & (LT.cpar[j] == i)
    cls_sw = None
    if classifier:
        log("cross-fitting the goal-only classifier")
        lc = classifier_labels(st, seed, log)[LT.rows]
        cls_sw = (lc[i] != lc[j]).astype(np.int8)
    W = proof_bootstrap(P, n_boot, seed)
    tree_far = (d >= FAR_MIN) & (d <= MAX_TREE)
    trace_far = tr & (lag >= FAR_MIN)
    move = tr & (lag == 1)
    rel = [
        ("tree", "tree edges", edge, tree_far),
        ("tree", "continuation edges (parent made one goal)", edge & ~LT.split[j], tree_far),
        ("tree", "split edges (parent made several goals)", edge & LT.split[j], tree_far),
        ("tree", "siblings (first steps of two child subtrees)", (d == 2) & sib, tree_far),
        ("tree", "two edges along one branch", (d == 2) & ~sib, tree_far),
        ("trace", "trace moves (the paper's pairs)", move, trace_far),
        ("trace", "trace moves that are tree edges", move & edge, trace_far),
        ("trace", "trace moves that are not tree edges", move & ~edge, trace_far),
        ("trace", "tree edges at any trace distance", edge, trace_far),
    ]
    linked = pd.Series(T.rule.to_numpy() == "none").groupby(T.proof_id.to_numpy()).any()
    all_linked = ~linked.reindex(LT.proof_ids).to_numpy()[proof]
    rel.append(("tree", "tree edges, proofs with every goal linked", edge & all_linked, tree_far & all_linked))
    log("relations")
    rows = []
    for frame, name, a, f in rel:
        r = ratio_row(name, sw, cls_sw, a, f, cell, proof, P, W)
        r["far"] = "tree distance 3-10" if frame == "tree" else "trace lag 3-10"
        r["frame"] = frame
        rows.append(r)
    S["relations"] = rows
    nm = move.sum()
    S["trace_moves"] = {"moves": int(nm), "share_tree_edges": float((move & edge).sum() / nm),
                        "share_of_switches_on_tree_edges": float(sw[move & edge].sum() / sw[move].sum())}
    S["prevalence"] = prevalence(sw[edge], proof[edge], sw[move], proof[move], P, W)
    # ---- order null
    log("sibling-order null")
    null = OrderNull(T, LT, content, {"classifier": lc} if classifier else None)
    S["dfs_equals_trace"] = float(np.mean([
        list(null.dfs(q["author"])) == list(range(len(q["local"]))) for q in null.proofs]))
    S["order"] = order_effect(null, n_perm, seed, W, log)
    S["inputs"] = (f"Inputs: `{labels}`, `{steps}`. {len(st)} tactic steps of {st.proof_id.nunique()} pilot proofs; "
                   f"{len(LT.rows)} consensus-labelled steps in {P} proofs with two or more labelled steps. "
                   f"{n_boot} bootstrap resamples over proofs, {n_perm} random sibling orders, seed {seed}.")
    S["headline"] = headline(S)
    S["seconds"] = time.time() - t0
    T.to_parquet(out / "tree_steps.parquet", index=False)
    _write(S, out, figures, log)
    return S


def _rel(S, name):
    return next(r for r in S["relations"] if r["relation"] == name)


def _ci(v, pct=False, d=3):
    if not v or not all(np.isfinite(v)):
        return "[n/a]"
    return f"[{v[0]:.1%}, {v[1]:.1%}]" if pct else f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"


def headline(S: dict) -> list[str]:
    L, E, O = S["links"], S["edges"], S["order"]
    te, co, sp, sb = (_rel(S, n) for n in ("tree edges", "continuation edges (parent made one goal)",
                                            "split edges (parent made several goals)",
                                            "siblings (first steps of two child subtrees)"))
    mv, mve, mvn = (_rel(S, n) for n in ("trace moves (the paper's pairs)", "trace moves that are tree edges",
                                          "trace moves that are not tree edges"))
    pv = S["prevalence"]
    lk = L["share_by_rule"]
    H = [f"Goal links: {lk['exact']:.1%} of steps after the first link exactly to the step that created their goal, "
         f"{lk['hypothesis']:.1%} to a step that added the hypothesis they prove, {lk['target']:.1%} by target only; "
         f"{lk['none']:.1%} stay unlinked (goals made inside terms).",
         f"{E['real_edges']} tree edges between labelled steps ({E['continuation_edges']} continuations, "
         f"{E['split_edges']} split edges); {S['trace_moves']['share_tree_edges']:.1%} of the paper's trace moves are "
         f"tree edges and they carry {S['trace_moves']['share_of_switches_on_tree_edges']:.1%} of its switches.",
         f"Switch rate on tree edges {te['switch_rate']:.3f} {_ci(te['switch_rate_ci'])}; continuation "
         f"{co['switch_rate']:.3f}, split {sp['switch_rate']:.3f}, siblings {sb['switch_rate']:.3f}; trace moves that "
         f"are not tree edges {mvn['switch_rate']:.3f}.",
         f"rho_tree (tree edges against pairs 3-10 edges apart, matched within proof and goal similarity) "
         f"{te['rho']:.3f} {_ci(te['rho_ci'])}; continuation {co['rho']:.3f} {_ci(co['rho_ci'])}, split "
         f"{sp['rho']:.3f} {_ci(sp['rho_ci'])}, siblings {sb['rho']:.3f} {_ci(sb['rho_ci'])}."]
    if "calibrated" in te:
        H.append(f"Calibrated by the goal-only classifier: tree edges {te['calibrated']:.3f} "
                 f"{_ci(te['calibrated_ci'])}, siblings {sb['calibrated']:.3f} {_ci(sb['calibrated_ci'])}; the paper's "
                 f"trace moves {mv['rho']:.3f} {_ci(mv['rho_ci'])} (calibrated {mv['calibrated']:.3f}), of which tree "
                 f"edges {mve['rho']:.3f} {_ci(mve['rho_ci'])} and other moves {mvn['rho']:.3f} {_ci(mvn['rho_ci'])}.")
    H.append(f"Proofs with an area change on some tree edge {pv['tree']:.1%} {_ci(pv['tree_ci'], True)} against "
             f"{pv['trace']:.1%} {_ci(pv['trace_ci'], True)} with a switch between consecutive trace steps.")
    a, f = O["all"]["judges"], O["affected"]["judges"]
    am, fm = a["author"]["minus_null_rho"], f["author"]["minus_null_rho"]
    H.append(f"Sibling-order null ({O['K']} random orders; {O['share_affected']:.1%} of proofs have sibling subtrees "
             f"that hold labelled steps and can be reordered): rho_wp author order {a['author']['rho']:.3f} against "
             f"{a['null_rho']:.3f} for random sibling orders, difference {am['value']:+.3f} {_ci(am['ci'])} (ratio "
             f"{am['ratio']:.3f} {_ci(am['ratio_ci'])}); in the affected proofs {fm['value']:+.3f} {_ci(fm['ci'])}. "
             f"Consecutive-step switch rate {a['author']['rate']:.4f} against {a['null_rate']:.4f}, difference "
             f"{a['author']['minus_null_rate']['value']:+.4f} {_ci(a['author']['minus_null_rate']['ci'], d=4)}.")
    if "calibrated" in O["all"]:
        c = O["all"]["calibrated"]
        H.append(f"Calibrated by the goal-only classifier under the same orders: author {c['author']['calibrated']:.3f} "
                 f"{_ci(c['author']['ci'])}, random sibling order {c['null']['calibrated']:.3f} {_ci(c['null']['ci'])}, "
                 f"difference {c['author']['minus_null']['value']:+.3f} {_ci(c['author']['minus_null']['ci'])}; "
                 f"classifier rho_wp author {O['all']['classifier']['author']['rho']:.3f} against "
                 f"{O['all']['classifier']['null_rho']:.3f}.")
    H.append(f"The trace order (LeanDojo's) gives rho_wp {a['trace']['rho']:.3f}; it equals the author depth-first order "
             f"in {S['dfs_equals_trace']:.1%} of proofs; trace minus author {a['trace_minus_author_rho']['value']:+.3f} "
             f"{_ci(a['trace_minus_author_rho']['ci'])}.")
    return H


def markdown(S: dict) -> str:
    L = ["# Area switches along the goal tree, and a sibling-order null", "", S["inputs"], "", "## Headline", ""]
    L += [f"- {h}" for h in S["headline"]] + ["", "## Goal links", "",
                                               "| rule | steps | share |", "|---|---|---|"]
    for r in RULES:
        L.append(f"| {r} | {S['links']['by_rule'][r]} | {S['links']['share_by_rule'][r]:.1%} |")
    g = S["links"]["trace_gap"]
    L += ["", f"Distance in the trace from parent to child (linked steps): 1 step {g['1']}, 2-3 steps {g['2-3']}, "
          f"more than 3 {g['>3']}. Steps that create several goals: {S['links']['steps_creating_several_goals']}. "
          f"Goals that show a metavariable: {S['links']['goals_with_metavariable']:.1%}.", "",
          f"Labelled tree: {S['edges']}", "", "## Switch rates and matched ratios by relation", "",
          "| relation | far pairs | pairs | switch rate [95% CI] | matched coverage | rho [CI] | classifier rho | "
          "calibrated [CI] |", "|---|---|---|---|---|---|---|---|"]
    for r in S["relations"]:
        L.append(f"| {r['relation']} | {r['far']} | {r['pairs']} | {r['switch_rate']:.3f} {_ci(r['switch_rate_ci'])} | "
                 f"{r['coverage']:.1%} | {r['rho']:.3f} {_ci(r['rho_ci'])} | {r.get('classifier_rho', float('nan')):.3f} | "
                 f"{r.get('calibrated', float('nan')):.3f} {_ci(r.get('calibrated_ci'))} |")
    pv = S["prevalence"]
    L += ["", "## Prevalence", "",
          f"- Some tree edge changes area: {pv['tree']:.1%} {_ci(pv['tree_ci'], True)} of proofs.",
          f"- Some pair of consecutive trace steps changes area: {pv['trace']:.1%} {_ci(pv['trace_ci'], True)}.",
          f"- Difference {pv['difference']:+.1%} {_ci(pv['difference_ci'], True)}; tree only {pv['tree_only']:.1%}, "
          f"trace only {pv['trace_only']:.1%}.", "", "## Sibling-order null", ""]
    O = S["order"]
    dj = O["draws_judges"]
    L += [f"{O['n_groups']} nodes with two or more children; {O['n_groups_fixed_metavariable']} kept in their order "
          f"because a goal shows a metavariable. {O['n_affected']} of {O['n_proofs']} proofs "
          f"({O['share_affected']:.1%}) have a reorderable group whose subtrees hold labelled steps in two or more "
          f"children. Random orders: {O['K']}. Monte Carlo spread of the judges' rho_wp over random orders "
          f"{_ci(dj['rho_spread'])}; share of random orders with rho_wp at most the author order's "
          f"{dj['share_rho_at_most_author']:.1%}.", "",
          "| proofs | labels | order | rho_wp [CI] | minus null [CI] | ratio to null [CI] | switch rate | minus null [CI] |",
          "|---|---|---|---|---|---|---|---|"]
    for k in ("all", "affected"):
        for ls in O["label_sets"]:
            r = O[k][ls]
            for h in ORDERS:
                o = r[h]
                dr, ds = o["minus_null_rho"], o["minus_null_rate"]
                L.append(f"| {k} | {ls} | {h} | {o['rho']:.3f} {_ci(o['rho_ci'])} | {dr['value']:+.3f} {_ci(dr['ci'])} | "
                         f"{dr['ratio']:.3f} {_ci(dr['ratio_ci'])} | {o['rate']:.4f} | {ds['value']:+.4f} "
                         f"{_ci(ds['ci'], d=4)} |")
            L.append(f"| {k} | {ls} | random sibling order (mean) | {r['null_rho']:.3f} {_ci(r['null_rho_ci'])} | | | "
                     f"{r['null_rate']:.4f} | |")
    if "calibrated" in O["all"]:
        L += ["", "Calibrated (judges' rho_wp over the classifier's, same order):", "",
              "| proofs | order | calibrated [CI] | minus null [CI] |", "|---|---|---|---|"]
        for k in ("all", "affected"):
            c = O[k]["calibrated"]
            for h in ORDERS:
                L.append(f"| {k} | {h} | {c[h]['calibrated']:.3f} {_ci(c[h]['ci'])} | "
                         f"{c[h]['minus_null']['value']:+.3f} {_ci(c[h]['minus_null']['ci'])} |")
            L.append(f"| {k} | random sibling order (mean) | {c['null']['calibrated']:.3f} {_ci(c['null']['ci'])} | |")
    L += ["", f"Author depth-first order equals the trace in {S['dfs_equals_trace']:.1%} of proofs.", "",
          "## Method", "", __doc__.split("\n\n", 2)[2].split("Outputs in")[0].strip(), ""]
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


def _write(S: dict, out: Path, figures, log=print) -> None:
    S = _jsonable(S)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    pd.DataFrame([{"rule": r, "steps": S["links"]["by_rule"][r], "share": S["links"]["share_by_rule"][r]}
                  for r in RULES]).to_csv(out / "links.csv", index=False)
    flat = []
    for r in S["relations"]:
        row = {}
        for c, v in r.items():
            if isinstance(v, list):
                row[f"{c}_lo"], row[f"{c}_hi"] = (v + [None, None])[:2]
            else:
                row[c] = v
        flat.append(row)
    pd.DataFrame(flat).to_csv(out / "relations.csv", index=False)
    O = S["order"]
    D = {"draw": range(O["K"])}
    for ls in O["label_sets"]:
        D[f"rho_wp_{ls}"] = O[f"draws_{ls}"]["rho"]
        D[f"switch_rate_{ls}"] = O[f"draws_{ls}"]["rate"]
    pd.DataFrame(D).to_csv(out / "order_null.csv", index=False)
    try:
        draw(S, out, figures)
    except Exception as e:  # pragma: no cover - a figure problem must not lose the numbers
        log(f"figure failed: {e!r}")
    for h in S["headline"]:
        log(h)


FIG_RELATIONS = [("continuation edges (parent made one goal)", "one\nchild"),
                 ("split edges (parent made several goals)", "several\nchildren"),
                 ("siblings (first steps of two child subtrees)", "sib-\nlings"),
                 ("trace moves that are tree edges", "trace:\ntree"),
                 ("trace moves that are not tree edges", "trace:\nother")]


def draw(S: dict, out: Path, figures) -> None:
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    from . import style

    rows = {r["relation"]: r for r in S["relations"]}
    x = np.arange(len(FIG_RELATIONS))
    lab = [b for _, b in FIG_RELATIONS]
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.3), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.15, 1.15, 0.9]})
        ax = axes[0]
        for k, (name, _) in enumerate(FIG_RELATIONS):
            r = rows[name]
            c, mk = style.ROLE["result"] if k < 3 else style.ROLE["baseline"]
            v, ci = r["switch_rate"], r["switch_rate_ci"]
            ax.errorbar(k, v, yerr=[[v - ci[0]], [ci[1] - v]], fmt=mk, color=c, ms=5, capsize=2)
        ax.set_xticks(x, lab, fontsize=7)
        ax.set_ylabel("switch rate")
        ax.set_xlim(-0.5, len(x) - 0.5)
        ax.set_ylim(0, None)
        ax = axes[1]
        for k, (name, _) in enumerate(FIG_RELATIONS):
            r = rows[name]
            c, mk = style.ROLE["result"] if k < 3 else style.ROLE["baseline"]
            v, ci = r["rho"], r["rho_ci"]
            ax.errorbar(k - 0.13, v, yerr=[[v - ci[0]], [ci[1] - v]], fmt=mk, color=c, ms=5, capsize=2)
            if r.get("classifier_rho_ci"):
                cc, mm = style.ROLE["control"]
                v2, c2 = r["classifier_rho"], r["classifier_rho_ci"]
                ax.errorbar(k + 0.13, v2, yerr=[[v2 - c2[0]], [c2[1] - v2]], fmt=mm, color=cc, ms=4, capsize=2,
                            mfc="white")
        ax.axhline(1, **style.REFERENCE_LINE)
        ax.set_xticks(x, lab, fontsize=7)
        ax.set_ylabel(r"matched ratio $\rho$")
        ax.set_xlim(-0.5, len(x) - 0.5)
        ax.legend([Line2D([], [], marker="o", color=style.HERO, ls=""),
                   Line2D([], [], marker="D", color=style.COLORS["gray_dark"], mfc="white", ls="")],
                  ["judges", "goal-only"], frameon=False, loc="lower right", handletextpad=0.2, borderaxespad=0.1)
        ax = axes[2]
        O = S["order"]
        dr = O["draws_judges"]["rho"]
        ax.hist(dr, bins=20, color=style.COLORS["gray"], edgecolor="white", lw=0.4)
        a = O["all"]["judges"]
        ar, trr = a["author"]["rho"], a["trace"]["rho"]
        hmax = ax.get_ylim()[1]   # v21: the two lines stop below the legend, which sits above the histogram
        ax.vlines(ar, 0, hmax, color=style.HERO, lw=1.6)
        ax.vlines(trr, 0, hmax, color=style.COLORS["blue"], lw=1.6, ls=":")
        ax.set_xlabel(r"$\rho_{\mathrm{wp}}$ of the written order")
        ax.set_ylabel("random sibling orders")
        top = hmax * 1.6
        ax.set_ylim(0, top)
        # v21: a legend names the lines and the histogram (no text on the panel)
        from matplotlib.patches import Patch
        ax.legend([Line2D([], [], color=style.HERO, lw=1.6), Line2D([], [], color=style.COLORS["blue"], lw=1.6, ls=":"),
                   Patch(color=style.COLORS["gray"], lw=0)],
                  ["author order", "LeanDojo trace", "random sibling orders"], frameon=False, loc="upper center",
                  fontsize=7, handlelength=1.6, handletextpad=0.3, borderaxespad=0.0, labelspacing=0.2)
        lo = min(min(dr), ar, trr)
        hi = max(max(dr), ar, trr)
        ax.set_xlim(lo - 0.06, hi + 0.06)
        style.panel_labels(axes, xs=[-0.2, -0.2, -0.22])
    style.save(fig, out / "goal_tree")
    style.check(fig, out / "goal_tree")
    if figures:
        style.save(fig, Path(figures) / "fig_goal_tree", png=False)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES, help="also write fig_goal_tree.pdf here ('' to skip)")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--n-perm", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skip-classifier", action="store_true")
    ap.add_argument("--redraw", action="store_true", help="only redraw the figure from --out/summary.json")
    a = ap.parse_args(argv)
    if a.redraw:
        draw(json.loads((Path(a.out) / "summary.json").read_text()), Path(a.out), a.figures or None)
        return 0
    run(a.labels, a.steps, a.out, a.figures or None, n_boot=a.n_boot, n_perm=a.n_perm, seed=a.seed,
        classifier=not a.skip_classifier)
    return 0


if __name__ == "__main__":
    sys.exit(main())

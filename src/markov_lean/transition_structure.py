"""Structure of the area transition matrix: clusters, hubs and bridges, mixing, predictability and direction.

    python -m markov_lean.transition_structure \\
        --mathlib-labels data/pilot3/judge_labels.parquet --mathlib-steps data/pilot3/sample_steps.parquet \\
        --cases-root data/case_labels/results --nim-root data/case_labels \\
        --out results/robustness/transition_structure --figures paper/figures

No API call and no deep learning: counting, eigenvalues and k-means in numpy, scipy and scikit-learn, about
15 minutes on a 4-vCPU cloud machine. It uses existing labels only.

Terms (each is defined again where the report uses it).

* An *area* is the top-level (two-digit) code of the Mathematics Subject Classification (MSC 2020) that a
  judge gives a proof step's goal. A *labelled sequence* is a proof's areas in step order, keeping the steps
  that have an area (for the *consensus*, the steps where the two Claude judges give the same code; for a
  single judge, every step it labelled). A *move* is a pair of consecutive labelled steps; a *switch* is a
  move whose two areas differ.
* The *transition matrix* P has entry P[a, b] = the share of moves out of area a that go to area b; its
  diagonal holds the chance of staying. The *switch matrix* Q drops the diagonal and renormalises each row:
  Q[a, b] is where a proof goes when it leaves a.
* *Shuffle control*: each proof's own areas put in a random order (10 shuffles), so the proof's mix of
  areas is kept and only their order is lost. A statistic minus its shuffle value is the part that order
  carries.

Analyses (95% intervals from 1,000 bootstrap resamples of proofs unless stated):

1. **Predictability.** Entropy of the area marginal H, conditional entropy of the next area given the
   current one (the *entropy rate* of the first-order chain, in bits per move), their difference (the
   *mutual information* I between consecutive areas) and I / H; the *destination entropy* (entropy of where
   a switch goes, given where it comes from) and its exponential, the effective number of destinations.
   Per area: chance of staying, mean dwell 1 / (1 - P[a, a]) in labelled steps, and destination entropy.
2. **Mixing.** Second eigenvalue modulus of P, the *relaxation time* -1 / ln |lambda_2| (moves for the
   chain to forget its start by a factor e), Kemeny's constant, and an empirical mixing curve: for lag k,
   the average total-variation distance between the area k labelled steps later (given the current area)
   and the overall mix of areas, observed, predicted by the first-order chain (P^k) and under the shuffle.
3. **Direction.** *Irreversibility*: the share of switches that are net flow, sum over pairs |N[a,b] -
   N[b,a]| / sum of all switches; and the *entropy production* per switch, sum over pairs (f_ab - f_ba)
   log2(f_ab / f_ba), zero for a chain that looks the same run backwards. A *potential* per area from a
   least-squares (Hodge) decomposition of the pairwise log-odds log(N[a,b] / N[b,a]) (pairs with 20+
   switches): phi_b - phi_a approximates how much more often proofs move a -> b than b -> a, so a high
   potential marks an area proofs flow *into* (downstream). Its share of the pairwise asymmetry (weighted
   R^2) says how much of the direction is one consistent ordering and how much is cycles. Next to it, each
   area's share of proof ends over its share of proof starts.
4. **Clusters.** Spectral clustering of the symmetrised switch counts among the *core* areas (0.5% or more
   of labelled steps), with the number of clusters k (2 to 8) that maximises *modularity* (the share of
   switches inside clusters minus the share expected from the areas' switch totals alone). Stability:
   co-clustering frequency over 200 bootstrap resamples, the adjusted Rand index (ARI; 1 = same partition,
   0 = chance agreement) between resamples, between judges, against the shuffle-control clusters and against
   the MSC's own five conventional sections (foundations and discrete 00-08, algebra and number theory
   11-22, analysis 26-49, geometry and topology 51-58, probability and applied 60-97).
5. **Hubs and bridges.** Per core area: *switch share* (its share of all switch endpoints; a hub has a
   large one), *participation coefficient* 1 - sum_c (s_ac / s_a)^2 over clusters c (0 when all of an area's
   switches stay in its cluster; near 1 when they spread over clusters; a bridge has a high one), *relay
   rate* (the share of an area's visits that sit between two visits to areas of two different clusters, A
   -> area -> C, against the shuffle), and betweenness on the directed switch graph with edge length
   -log Q[a, b] (the share of most-probable paths between other areas that pass through it).
6. **Corpora and judges.** Sections 1-3 for Mathlib (two Claude judges alone and their consensus), the
   human-written research projects pooled, the AI-written projects pooled and the mixed Riemann hypothesis
   project, under the Claude judges and the NVIDIA-hosted judges (Nemotron, Step, GLM) where they labelled
   the project; proofs of 8 or more tactics, all lengths, and projects reweighted to Mathlib's mix of
   tactic counts (length control).

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``corpora.csv``, ``areas.csv``, ``clusters.csv``,
``mixing.csv``, ``coclustering.csv``; figures ``transition_structure.{pdf,png}`` and
``transition_dynamics.{pdf,png}`` in ``--figures``.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
from scipy import sparse

KEY = ["proof_id", "step"]
LOG2 = np.log(2.0)
CORE_SHARE = 0.005
MIN_PAIR = 20
MIN_PROOFS = 100          # a corpus with fewer proofs (8+ tactics) is left out of the tables
LAGS = tuple(range(1, 11))
TACTIC_BINS = [(8, 11), (12, 15), (16, 31), (32, 10 ** 6)]
BIN_NAMES = ["8-11", "12-15", "16-31", "32+"]
SECTIONS = [(0, 8, "Foundations and discrete"), (11, 22, "Algebra and number theory"), (26, 49, "Analysis"),
            (51, 58, "Geometry and topology"), (60, 97, "Probability and applied")]
HUMAN = ["pnt", "carleson", "sphere_packing", "pfr"]
AI = ["navier_stokes", "euler"]
NIM = {"Nemotron": "nvidia_nemotron-3.5-super-vl-120b-a12b", "Step": "stepfun-ai_step-5-preview",
       "GLM": "z-ai_glm-5.3-flash"}
NIM_SIDE = {"pnt": "human", "carleson": "human", "sphere_packing": "human", "navier_stokes": "ai", "euler": "ai",
            "rh": "mixed"}


def section(code: str) -> str:
    n = int(code)
    for lo, hi, name in SECTIONS:
        if lo <= n <= hi:
            return name
    return "Other"


# ----------------------------------------------------------------------------- corpora

@dataclass
class Corpus:
    """Labelled sequences of one set of proofs under one judge."""
    name: str
    judge: str
    seqs: list            # list of lists of area codes (length 2 or more)
    ntac: np.ndarray      # tactic count of each proof (kept steps)
    meta: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.seqs)

    def filter(self, keep: np.ndarray, name: str | None = None) -> Corpus:
        idx = np.flatnonzero(keep)
        return Corpus(name or self.name, self.judge, [self.seqs[i] for i in idx], self.ntac[idx], dict(self.meta))

    def __add__(self, other: Corpus) -> Corpus:
        return Corpus(self.name, self.judge, self.seqs + other.seqs, np.concatenate([self.ntac, other.ntac]),
                      dict(self.meta))


def _seqs(st: pd.DataFrame, col: str) -> tuple[list, np.ndarray]:
    s = st[st[col] != ""]
    g = s.groupby("proof_id", sort=True)
    seq = g[col].apply(list)
    nt = g["n_tactics"].first()
    keep = seq.map(len) >= 2
    return [list(x) for x in seq[keep]], nt[keep].to_numpy(int)


def claude_corpora(name: str, cases_root, mathlib: dict, log=print) -> dict:
    """Consensus, Haiku and Sonnet sequences of one project (``projects_compare`` rules: tactic steps, nested
    parents dropped)."""
    from . import projects_compare as pc

    d = pc.load_project(name, Path(cases_root), mathlib)
    if d is None:
        log(f"  {name}: no Claude labels")
        return {}
    st = pc.prepare(d["steps"], d["labels"])
    out = {}
    for col, judge in (("consensus", "Claude consensus"), ("haiku", "Haiku"), ("sonnet", "Sonnet")):
        s, nt = _seqs(st, col)
        out[judge] = Corpus(name, judge, s, nt)
    log(f"  {name}: {out['Claude consensus'].n} proofs with 2+ consensus steps")
    return out


def nim_corpora(nim_root, log=print) -> dict:
    """{(project, judge): Corpus} for the NVIDIA-hosted judges, on the steps tables they read (nested parents
    dropped)."""
    from .case_study import nested_parents

    nim_root = Path(nim_root)
    out = {}
    steps_cache = {}
    for judge, folder in NIM.items():
        for side in ("ai", "human", "mixed"):
            lp = nim_root / "results" / "ai_vs_human_nim" / folder / side / "labels.parquet"
            sp = nim_root / "data" / "cases" / "nim" / f"{side}_steps.parquet"
            if not lp.exists() or not sp.exists():
                continue
            if side not in steps_cache:
                s = pd.read_parquet(sp, columns=["proof_id", "step", "tactic"] + (
                    ["nested_parent"] if "nested_parent" in pd.read_parquet(sp).columns else []))
                s["proof_id"] = s["proof_id"].astype(str)
                s["step"] = pd.to_numeric(s["step"]).astype("int64")
                s = s[s["step"] >= 0].drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
                nest = s["nested_parent"].fillna(False).astype(bool).to_numpy() if "nested_parent" in s else \
                    nested_parents(s)
                steps_cache[side] = s[~nest].reset_index(drop=True)
            s = steps_cache[side]
            lab = pd.read_parquet(lp)
            lab = lab[["proof_id", "step", "msc"]].copy()
            lab["proof_id"] = lab["proof_id"].astype(str)
            lab["step"] = pd.to_numeric(lab["step"]).astype("int64")
            lab = lab[(lab["step"] >= 0) & lab["msc"].notna()].drop_duplicates(KEY)
            lab["msc"] = lab["msc"].astype(str).str.strip().str.zfill(2)
            lab = lab[lab["msc"].str.fullmatch(r"\d\d")]
            judged = set(lab["proof_id"])
            ss = s[s["proof_id"].isin(judged)].copy()
            ss["n_tactics"] = ss.groupby("proof_id")["step"].transform("size").astype(int)
            ss = ss.merge(lab, on=KEY, how="left")
            ss["area"] = ss["msc"].fillna("").astype(str)
            ss["case"] = ss["proof_id"].str.split(":").str[0]
            for case, g in ss.groupby("case"):
                sq, nt = _seqs(g, "area")
                if len(sq) >= 30:
                    out[(case, judge)] = Corpus(case, judge, sq, nt)
                    log(f"  {case} / {judge}: {len(sq)} proofs")
    return out


def pooled(corpora: dict, projects: list, judge: str, name: str) -> Corpus | None:
    parts = [corpora[(p, judge)] for p in projects if (p, judge) in corpora]
    if not parts:
        return None
    c = parts[0]
    for p in parts[1:]:
        c = c + p
    c.name = name
    c.meta["projects"] = [p for p in projects if (p, judge) in corpora]
    return c


# ----------------------------------------------------------------------------- per-proof counts

@dataclass
class Counts:
    """Per-proof count matrices (rows = proofs) over a fixed list of areas."""
    areas: list
    trans: sparse.csr_matrix      # (n, K*K) moves a -> b
    start: sparse.csr_matrix      # (n, K) first labelled area
    end: sparse.csr_matrix        # (n, K) last labelled area
    lag: dict                     # k -> (n, K*K) pairs k labelled steps apart

    @property
    def K(self) -> int:
        return len(self.areas)

    def total(self, w: np.ndarray | None = None) -> dict:
        def agg(M):
            return np.asarray(M.sum(0)).ravel() if w is None else np.asarray(M.T @ w).ravel()
        K = self.K
        return {"N": agg(self.trans).reshape(K, K), "start": agg(self.start), "end": agg(self.end)}


def encode(seqs: list, areas: list) -> list:
    idx = {a: i for i, a in enumerate(areas)}
    return [np.array([idx[x] for x in s], dtype=np.int64) for s in seqs]


def counts(seqs_idx: list, K: int, lags=()) -> Counts:
    rows, cols = [], []
    srow, scol, erow, ecol = [], [], [], []
    lr = {k: ([], []) for k in lags}
    for p, s in enumerate(seqs_idx):
        if len(s) < 2:
            continue
        rows.append(np.full(len(s) - 1, p))
        cols.append(s[:-1] * K + s[1:])
        srow.append(p), scol.append(s[0]), erow.append(p), ecol.append(s[-1])
        for k in lags:
            if len(s) > k:
                lr[k][0].append(np.full(len(s) - k, p))
                lr[k][1].append(s[:-k] * K + s[k:])
    n = len(seqs_idx)

    def mk(r, c, width):
        r = np.concatenate(r) if r and isinstance(r[0], np.ndarray) else np.asarray(r, int)
        c = np.concatenate(c) if c and isinstance(c[0], np.ndarray) else np.asarray(c, int)
        return sparse.csr_matrix((np.ones(len(r)), (r, c)), shape=(n, width))

    lag = {k: mk(*lr[k], K * K) for k in lags}
    return Counts(list(range(K)), mk(rows, cols, K * K), mk(srow, scol, K), mk(erow, ecol, K), lag)


def shuffled(seqs_idx: list, rng: np.random.Generator) -> list:
    return [rng.permutation(s) for s in seqs_idx]


def boot_weights(n: int, B: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.multinomial(n, np.full(n, 1 / n), size=B).astype(np.float64)


def length_weights(ntac: np.ndarray, target_mix: np.ndarray) -> np.ndarray:
    """Weights that give these proofs the target mix of tactic-count bins (proofs under 8 tactics get 0)."""
    b = tactic_bin(ntac)
    own = np.array([(b == i).mean() for i in range(len(TACTIC_BINS))])
    w = np.zeros(len(ntac))
    for i in range(len(TACTIC_BINS)):
        if own[i] > 0:
            w[b == i] = target_mix[i] / own[i]
    return w * len(ntac) / max(w.sum(), 1e-12)


def tactic_bin(n: np.ndarray) -> np.ndarray:
    out = np.full(len(n), -1)
    for i, (lo, hi) in enumerate(TACTIC_BINS):
        out[(n >= lo) & (n <= hi)] = i
    return out


# ----------------------------------------------------------------------------- statistics of one count matrix

def _H(p: np.ndarray) -> float:
    p = p[p > 0]
    p = p / p.sum()
    return float(-(p * np.log2(p)).sum())


def row_norm(M: np.ndarray) -> np.ndarray:
    s = M.sum(1, keepdims=True)
    return np.divide(M, s, out=np.zeros_like(M, dtype=float), where=s > 0)


def chain_stats(N: np.ndarray, start: np.ndarray | None = None, end: np.ndarray | None = None) -> dict:
    """Scalar statistics of one matrix of move counts N[a, b]."""
    N = np.asarray(N, float)
    tot = N.sum()
    if tot <= 0:
        return {}
    F = N / tot
    rowm, colm = F.sum(1), F.sum(0)
    P = row_norm(N)
    with np.errstate(divide="ignore", invalid="ignore"):
        hc = -np.nansum(np.where(F > 0, F * np.log2(np.where(P > 0, P, 1)), 0.0))
    Hm = _H(colm)
    off = N.copy()
    np.fill_diagonal(off, 0)
    sw = off.sum()
    out = {"moves": tot, "switch_share": sw / tot, "H_marginal": Hm, "H_rate": hc, "MI": Hm - hc,
           "MI_norm": (Hm - hc) / Hm if Hm > 0 else np.nan, "areas_used": int((rowm > 0).sum())}
    if sw > 0:
        Q = row_norm(off)
        fo = off / sw
        with np.errstate(divide="ignore", invalid="ignore"):
            hd = -np.nansum(np.where(fo > 0, fo * np.log2(np.where(Q > 0, Q, 1)), 0.0))
        out["H_destination"] = hd
        out["eff_destinations"] = 2 ** hd
        iu = np.triu_indices(len(N), 1)
        a, b = off[iu], off.T[iu]
        out["irreversibility"] = float(np.abs(a - b).sum() / sw)
        both = (a > 0) & (b > 0)
        out["entropy_production"] = float(((a[both] - b[both]) / sw * np.log2(a[both] / b[both])).sum())
    # spectral quantities on the core areas (CORE_SHARE of moves or more), largest strongly connected part
    sub = spectral_core(N)
    if len(sub) >= 3:
        Pk = row_norm(N[np.ix_(sub, sub)])
        try:
            ev = np.linalg.eigvals(Pk)
            mod = np.sort(np.abs(ev))[::-1]
            l2 = float(mod[1])
            out["lambda2"] = l2
            out["relaxation_time"] = float(-1 / np.log(l2)) if 0 < l2 < 1 else np.nan
            re = np.sort(ev.real)[::-1][1:]
            out["kemeny"] = float(np.sum(1 / (1 - re[re < 1 - 1e-12])))
        except np.linalg.LinAlgError:
            pass
    if start is not None and end is not None and start.sum() > 0:
        out["start_end_tv"] = 0.5 * float(np.abs(start / start.sum() - end / end.sum()).sum())
    return out


def spectral_core(N: np.ndarray, share: float = CORE_SHARE) -> np.ndarray:
    """Indices of the areas with ``share`` or more of the moves that form the largest strongly connected
    component of the switch graph among them (the part of the chain on which mixing is defined)."""
    from scipy.sparse.csgraph import connected_components

    N = np.asarray(N, float)
    rs = N.sum(1)
    cand = np.flatnonzero(rs / max(rs.sum(), 1e-12) >= share)
    if len(cand) < 2:
        return cand
    A = N[np.ix_(cand, cand)].copy()
    np.fill_diagonal(A, 0)
    _, lab = connected_components(sparse.csr_matrix(A > 0), directed=True, connection="strong")
    big = np.bincount(lab).argmax()
    return cand[lab == big]


def hodge_potential(N: np.ndarray, pairs: list | None = None, min_pair: int = MIN_PAIR) -> tuple[np.ndarray, float, list]:
    """Least-squares potential phi with phi_b - phi_a ~ log((N_ab + 0.5) / (N_ba + 0.5)), weighted by N_ab +
    N_ba, over pairs with ``min_pair`` or more switches (or the given ``pairs``); returns phi (NaN for areas in
    no pair; weighted mean 0), the weighted R^2 of the fit (share of the pairwise asymmetry that one ordering
    explains), and the pairs used."""
    K = len(N)
    if pairs is None:
        pairs = [(i, j) for i in range(K) for j in range(i + 1, K) if N[i, j] + N[j, i] >= min_pair]
    if not pairs:
        return np.full(K, np.nan), np.nan, pairs
    nodes = sorted({i for p in pairs for i in p})
    pos = {a: k for k, a in enumerate(nodes)}
    A = np.zeros((len(pairs), len(nodes)))
    y = np.zeros(len(pairs))
    w = np.zeros(len(pairs))
    for r, (i, j) in enumerate(pairs):
        A[r, pos[j]], A[r, pos[i]] = 1, -1
        y[r] = np.log((N[i, j] + 0.5) / (N[j, i] + 0.5))
        w[r] = N[i, j] + N[j, i]
    sw = np.sqrt(w)
    # pin the weighted mean to zero with one extra row of large weight
    nw = np.array([w[[r for r, p in enumerate(pairs) if a in p]].sum() for a in nodes])
    A2 = np.vstack([A * sw[:, None], 1e3 * nw / nw.sum()])
    y2 = np.concatenate([y * sw, [0.0]])
    phi_n, *_ = np.linalg.lstsq(A2, y2, rcond=None)
    fit = A @ phi_n
    ss_tot = float((w * y ** 2).sum())
    r2 = 1 - float((w * (y - fit) ** 2).sum()) / ss_tot if ss_tot > 0 else np.nan
    phi = np.full(K, np.nan)
    phi[nodes] = phi_n
    return phi, r2, pairs


def area_stats(N: np.ndarray, start: np.ndarray, end: np.ndarray) -> dict:
    """Per-area vectors: share of moves out, stay chance, mean dwell, destination entropy, ends over starts."""
    N = np.asarray(N, float)
    P = row_norm(N)
    stay = np.diag(P)
    off = N.copy()
    np.fill_diagonal(off, 0)
    Q = row_norm(off)
    with np.errstate(divide="ignore", invalid="ignore"):
        hd = -np.where(Q > 0, Q * np.log2(np.where(Q > 0, Q, 1)), 0).sum(1)
        dwell = 1 / (1 - stay)
        es = (end / end.sum()) / (start / start.sum())
    sw_share = (off.sum(0) + off.sum(1)) / (2 * off.sum())
    return {"share": N.sum(1) / N.sum(), "stay": stay, "dwell": dwell, "H_destination": hd,
            "end_over_start": es, "switch_share": sw_share}


# ----------------------------------------------------------------------------- clusters, hubs and bridges

def sym_switch(N: np.ndarray) -> np.ndarray:
    S = np.asarray(N, float) + np.asarray(N, float).T
    np.fill_diagonal(S, 0)
    return S


def modularity(S: np.ndarray, lab: np.ndarray) -> float:
    m2 = S.sum()
    if m2 <= 0:
        return np.nan
    s = S.sum(1)
    same = lab[:, None] == lab[None, :]
    return float(((S / m2 - np.outer(s, s) / m2 ** 2) * same).sum())


def spectral_partition(S: np.ndarray, k: int, seed: int = 0) -> np.ndarray:
    from sklearn.cluster import KMeans

    s = S.sum(1)
    d = np.where(s > 0, 1 / np.sqrt(np.maximum(s, 1e-12)), 0)
    M = d[:, None] * S * d[None, :]
    w, v = np.linalg.eigh(M)
    X = v[:, np.argsort(w)[::-1][:k]]
    X = X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-12)
    km = KMeans(n_clusters=k, n_init=30, random_state=seed).fit(X)
    return canonical(km.labels_, s)


def canonical(lab: np.ndarray, weight: np.ndarray) -> np.ndarray:
    """Relabel clusters 0..k-1 by decreasing total weight, so labels are comparable between runs."""
    ks = sorted(set(lab), key=lambda c: -weight[lab == c].sum())
    m = {c: i for i, c in enumerate(ks)}
    return np.array([m[c] for c in lab])


def best_partition(S: np.ndarray, ks=range(2, 9), seed: int = 0) -> tuple[np.ndarray, dict]:
    qs, labs = {}, {}
    for k in ks:
        if k >= len(S):
            break
        labs[k] = spectral_partition(S, k, seed)
        qs[k] = modularity(S, labs[k])
    kb = max(qs, key=qs.get)
    return labs[kb], qs


def participation(S: np.ndarray, lab: np.ndarray) -> np.ndarray:
    s = S.sum(1)
    k = lab.max() + 1
    sc = np.stack([S[:, lab == c].sum(1) for c in range(k)], 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        return 1 - ((sc / s[:, None]) ** 2).sum(1)


def betweenness(Q: np.ndarray) -> np.ndarray:
    """Weighted betweenness (Brandes 2001) on the directed graph with edge length -log Q[a, b] (Q > 0):
    for each area, the share of most-probable paths between ordered pairs of other areas that pass through
    it (normalised by (K-1)(K-2))."""
    import heapq

    K = len(Q)
    L = np.where(Q > 0, -np.log(np.where(Q > 0, Q, 1)), np.inf)
    cb = np.zeros(K)
    for s in range(K):
        S_, P = [], [[] for _ in range(K)]
        sigma = np.zeros(K)
        sigma[s] = 1
        dist = np.full(K, np.inf)
        dist[s] = 0
        heap = [(0.0, s)]
        done = np.zeros(K, bool)
        while heap:
            dv, v = heapq.heappop(heap)
            if done[v]:
                continue
            done[v] = True
            S_.append(v)
            for w in np.flatnonzero(np.isfinite(L[v])):
                if w == v:
                    continue
                nd = dv + L[v, w]
                if nd < dist[w] - 1e-12:
                    dist[w], sigma[w], P[w] = nd, sigma[v], [v]
                    heapq.heappush(heap, (nd, w))
                elif abs(nd - dist[w]) <= 1e-12:
                    sigma[w] += sigma[v]
                    P[w].append(v)
        delta = np.zeros(K)
        for w in reversed(S_):
            for v in P[w]:
                delta[v] += sigma[v] / sigma[w] * (1 + delta[w])
            if w != s:
                cb[w] += delta[w]
    return cb / max((K - 1) * (K - 2), 1)


def relay_counts(seqs_idx: list, lab_of_area: np.ndarray, K: int) -> tuple[sparse.csr_matrix, sparse.csr_matrix]:
    """Per proof and area: interior runs (a run of one area with a different area on both sides) and, of
    those, runs whose two neighbours lie in two different clusters (cross-cluster relays)."""
    r1, c1, r2, c2 = [], [], [], []
    for p, s in enumerate(seqs_idx):
        if len(s) < 3:
            continue
        ch = np.flatnonzero(np.diff(s) != 0)
        runs = np.concatenate([[s[0]], s[ch + 1]])
        if len(runs) < 3:
            continue
        mid, a, c = runs[1:-1], runs[:-2], runs[2:]
        ok = lab_of_area[a] >= 0
        ok &= lab_of_area[c] >= 0
        ok &= lab_of_area[mid] >= 0
        r1.append(np.full(ok.sum(), p)), c1.append(mid[ok])
        cross = ok & (lab_of_area[a] != lab_of_area[c])
        r2.append(np.full(cross.sum(), p)), c2.append(mid[cross])
    n = len(seqs_idx)

    def mk(r, c):
        r = np.concatenate(r) if r else np.zeros(0, int)
        c = np.concatenate(c) if c else np.zeros(0, int)
        return sparse.csr_matrix((np.ones(len(r)), (r, c)), shape=(n, K))

    return mk(r1, c1), mk(r2, c2)


def ari(a: np.ndarray, b: np.ndarray) -> float:
    from sklearn.metrics import adjusted_rand_score

    return float(adjusted_rand_score(a, b))


# ----------------------------------------------------------------------------- mixing

def slow_modes(N: np.ndarray, areas: list, n: int = 3, jump: bool = False) -> list:
    """The slowest relaxation modes of the first-order chain on the spectral core: each mode's implied
    timescale -1 / ln|lambda| (in labelled steps) and the areas at the two ends of its left eigenvector
    (scaled by the stationary mix), i.e. the two groups of areas between which probability moves slowest."""
    sub = spectral_core(N)
    M = np.asarray(N, float)[np.ix_(sub, sub)].copy()
    if jump:
        np.fill_diagonal(M, 0)
    P = row_norm(M)
    w, vl = np.linalg.eig(P.T)
    order = np.argsort(-np.abs(w))
    pi = np.abs(vl[:, order[0]].real)
    pi = pi / pi.sum()
    out = []
    for r in order[1:n + 1]:
        lam = w[r]
        v = (vl[:, r] / np.maximum(pi, 1e-12)).real
        o = np.argsort(v)
        out.append({"lambda": float(abs(lam)), "timescale": float(-1 / np.log(abs(lam))) if 0 < abs(lam) < 1 else None,
                    "low": [areas[sub[i]] for i in o[:4]], "high": [areas[sub[i]] for i in o[::-1][:4]]})
    return out


def mixing_curve(lagN: dict, P: np.ndarray) -> pd.DataFrame:
    """Average total-variation distance from the overall mix of areas, k labelled steps on, observed (from
    lag-k pair counts) and predicted by the first-order chain P^k; weights = share of lag-k pairs per
    current area."""
    rows = []
    for k, Nk in sorted(lagN.items()):
        Nk = np.asarray(Nk, float)
        if Nk.sum() <= 0:
            continue
        w = Nk.sum(1) / Nk.sum()
        pi = Nk.sum(0) / Nk.sum()
        obs = 0.5 * np.abs(row_norm(Nk) - pi).sum(1)
        Pk = np.linalg.matrix_power(P, k)
        pred = 0.5 * np.abs(Pk - pi).sum(1)
        rows.append({"lag": k, "observed": float((w * obs).sum()), "chain": float((w * pred).sum())})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- one corpus, all statistics

SCALARS = ["switch_share", "H_marginal", "H_rate", "MI", "MI_norm", "H_destination", "eff_destinations",
           "irreversibility", "entropy_production", "lambda2", "relaxation_time", "kemeny", "start_end_tv"]


def _basic(point, x) -> list:
    """Bias-corrected percentile interval: the 2.5% and 97.5% bootstrap quantiles shifted by the bootstrap's
    mean bias (mean of the resamples minus the estimate). Resampling proofs with replacement shifts
    non-linear statistics (entropies, irreversibility) by about as much as their spread, so the plain
    percentile interval can miss the estimate; the shifted one keeps the bootstrap's width around it."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if not np.isfinite(point) or not len(x):
        return [np.nan, np.nan]
    bias = float(x.mean() - point)
    lo, hi = _q(x)
    return [lo - bias, hi - bias]


def _q(x) -> list:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return [float(np.quantile(x, 0.025)), float(np.quantile(x, 0.975))] if len(x) else [np.nan, np.nan]


def corpus_scalars(c: Corpus, *, n_boot: int, n_shuffle: int, seed: int, weights: np.ndarray | None = None) -> dict:
    """Every scalar of ``chain_stats`` for the corpus and its shuffle control, with bootstrap intervals for
    the observed value and for observed minus shuffle (the same resample of proofs for both)."""
    areas = sorted({a for s in c.seqs for a in s})
    K = len(areas)
    enc = encode(c.seqs, areas)
    obs = counts(enc, K)
    rng = np.random.default_rng(seed + 7)
    shf = [counts(shuffled(enc, rng), K) for _ in range(n_shuffle)]
    n_inner = min(n_shuffle, 3)      # shuffles per resample for the observed-minus-shuffle interval
    w0 = np.ones(c.n) if weights is None else weights
    t = obs.total(w0)
    point = chain_stats(t["N"], t["start"], t["end"])
    sh_points = [chain_stats(**{k: v for k, v in s.total(w0).items() if k == "N"}) for s in shf]
    point_sh = {k: (float(np.nanmean([p[k] for p in sh_points if k in p])) if any(k in p for p in sh_points)
                    else np.nan) for k in SCALARS}
    W = boot_weights(c.n, n_boot, seed) * w0[None, :]
    Tb = np.asarray(obs.trans.T @ W.T).T.reshape(n_boot, K, K)
    Sb = np.asarray(obs.start.T @ W.T).T
    Eb = np.asarray(obs.end.T @ W.T).T
    Shb = [np.asarray(s.trans.T @ W.T).T.reshape(n_boot, K, K) for s in shf[:n_inner]]
    boots = {k: np.full(n_boot, np.nan) for k in SCALARS}
    dboots = {k: np.full(n_boot, np.nan) for k in SCALARS}
    for b in range(n_boot):
        o = chain_stats(Tb[b], Sb[b], Eb[b])
        sh = [chain_stats(x[b]) for x in Shb]
        for k in SCALARS:
            boots[k][b] = o.get(k, np.nan)
            v = [s[k] for s in sh if k in s]
            dboots[k][b] = o.get(k, np.nan) - np.mean(v) if v else np.nan
    out = {"corpus": c.name, "judge": c.judge, "proofs": c.n, "moves": point["moves"], "areas": K}
    for k in SCALARS:
        out[k] = point.get(k, np.nan)
        out[k + "_ci"] = _basic(point.get(k, np.nan), boots[k])
        out[k + "_shuffle"] = point_sh.get(k, np.nan)
        out[k + "_minus_shuffle"] = point.get(k, np.nan) - point_sh.get(k, np.nan)
        out[k + "_minus_shuffle_ci"] = _basic(out[k + "_minus_shuffle"], dboots[k])
    return out


@dataclass
class Structure:
    """Area-level structure of one corpus (core areas only)."""
    areas: list
    labels: np.ndarray
    k: int
    modularity: dict
    table: pd.DataFrame
    co: np.ndarray
    boot_ari: list
    extra: dict
    S: np.ndarray = None      # symmetric switch counts among the core areas


def structure(c: Corpus, *, core_share: float = CORE_SHARE, n_boot: int = 1000, n_boot_cluster: int = 200,
              n_shuffle: int = 10, seed: int = 0, log=print) -> Structure:
    """Clusters, potential, hubs and bridges of the core areas, with bootstrap intervals."""
    allc = Counter(a for s in c.seqs for a in s)
    tot = sum(allc.values())
    core = sorted(a for a, v in allc.items() if v / tot >= core_share)
    K = len(core)
    # sequences over core areas only: non-core steps are dropped (a move across one joins its neighbours)
    seqs = [[a for a in s if a in set(core)] for s in c.seqs]
    keep = np.array([len(s) >= 2 for s in seqs])
    seqs = [s for s, k in zip(seqs, keep) if k]
    enc = encode(seqs, core)
    obs = counts(enc, K, lags=LAGS)
    t = obs.total()
    N = t["N"]
    S = sym_switch(N)
    lab, qs = best_partition(S, seed=seed)
    k = int(lab.max() + 1)
    phi, r2, pairs = hodge_potential(N)
    A = area_stats(N, t["start"], t["end"])
    part = participation(S, lab)
    off = N.copy()
    np.fill_diagonal(off, 0)
    bet = betweenness(row_norm(off))
    rel_all, rel_cross = relay_counts(enc, lab, K)
    rng = np.random.default_rng(seed + 11)
    shf_enc = [shuffled(enc, rng) for _ in range(n_shuffle)]
    shf_rel = [relay_counts(e, lab, K) for e in shf_enc]
    relay = np.asarray(rel_cross.sum(0)).ravel() / np.maximum(np.asarray(rel_all.sum(0)).ravel(), 1)
    relay_sh = np.mean([np.asarray(b.sum(0)).ravel() / np.maximum(np.asarray(a.sum(0)).ravel(), 1)
                        for a, b in shf_rel], 0)
    shf_N = [counts(e, K).total()["N"] for e in shf_enc]
    lab_sh, qs_sh = best_partition(sum(sym_switch(x) for x in shf_N), seed=seed)
    # bootstrap of per-area quantities
    W = boot_weights(len(enc), n_boot, seed)
    Tb = np.asarray(obs.trans.T @ W.T).T.reshape(n_boot, K, K)
    Sb = np.asarray(obs.start.T @ W.T).T
    Eb = np.asarray(obs.end.T @ W.T).T
    RAb = np.asarray(rel_all.T @ W.T).T
    RCb = np.asarray(rel_cross.T @ W.T).T
    keys = ["phi", "share", "stay", "dwell", "H_destination", "end_over_start", "switch_share", "participation",
            "relay", "betweenness"]
    bv = {kk: np.full((n_boot, K), np.nan) for kk in keys}
    r2b = np.full(n_boot, np.nan)
    co = np.zeros((K, K))
    bari = []
    for b in range(n_boot):
        Nb = Tb[b]
        ph, r2b[b], _ = hodge_potential(Nb, pairs=pairs)
        bv["phi"][b] = ph
        ab = area_stats(Nb, Sb[b], Eb[b])
        for kk in ("share", "stay", "dwell", "H_destination", "end_over_start", "switch_share"):
            bv[kk][b] = ab[kk]
        Sbb = sym_switch(Nb)
        bv["participation"][b] = participation(Sbb, lab)
        bv["relay"][b] = RCb[b] / np.maximum(RAb[b], 1)
        if b < n_boot_cluster:
            ob = Nb.copy()
            np.fill_diagonal(ob, 0)
            bv["betweenness"][b] = betweenness(row_norm(ob))
            lb = spectral_partition(Sbb, k, seed=seed)
            co += lb[:, None] == lb[None, :]
            bari.append(ari(lb, lab))
    co /= min(n_boot, n_boot_cluster)
    from . import msc

    rows = []
    for i, a in enumerate(core):
        r = {"area": a, "name": msc.short_title(a, with_code=False), "section": section(a), "cluster": int(lab[i]),
             "cluster_shuffle": int(lab_sh[i]), "phi": phi[i], "share": A["share"][i], "stay": A["stay"][i],
             "dwell": A["dwell"][i], "H_destination": A["H_destination"][i],
             "end_over_start": A["end_over_start"][i], "switch_share": A["switch_share"][i],
             "participation": part[i], "relay": relay[i], "relay_shuffle": relay_sh[i], "betweenness": bet[i]}
        for kk in keys:
            r[kk + "_lo"], r[kk + "_hi"] = _basic(r[kk], bv[kk][:, i])
        rows.append(r)
    tab = pd.DataFrame(rows)
    mix = mixing_curve({kk: obs.lag[kk].sum(0).reshape(K, K) for kk in LAGS}, row_norm(N))
    shf_lag = [counts(e, K, lags=LAGS) for e in shf_enc[:3]]
    mix["shuffle"] = [np.mean([mixing_curve({kk: np.asarray(s.lag[kk].sum(0)).reshape(K, K)}, row_norm(N))
                               ["observed"].iloc[0] for s in shf_lag]) for kk in mix["lag"]]
    # bootstrap the observed mixing curve
    mb = np.full((min(n_boot, 300), len(LAGS)), np.nan)
    for b in range(mb.shape[0]):
        lagb = {kk: np.asarray(obs.lag[kk].T @ W[b]).reshape(K, K) for kk in LAGS}
        mb[b] = mixing_curve(lagb, row_norm(Tb[b]))["observed"].to_numpy()
    ci = [_basic(v, mb[:, i]) for i, v in enumerate(mix["observed"].to_numpy())]
    mix["observed_lo"], mix["observed_hi"] = [c[0] for c in ci], [c[1] for c in ci]
    sec = np.array([section(a) for a in core])
    extra = {"_N": N, "slow_modes": slow_modes(N, core), "slow_modes_switches": slow_modes(N, core, jump=True), "pairs_in_potential": len(pairs), "potential_r2": r2, "potential_r2_ci": _basic(r2, r2b),
             "core_share_of_steps": sum(allc[a] for a in core) / tot, "k": k,
             "modularity": qs, "modularity_shuffle": qs_sh, "k_shuffle": int(lab_sh.max() + 1),
             "ari_msc_sections": ari(lab, sec), "ari_shuffle_clusters": ari(lab, lab_sh),
             "boot_ari_median": float(np.median(bari)), "boot_ari_ci": _q(bari),
             "spearman_phi_end_over_start": float(pd.Series(phi).corr(pd.Series(np.log(A["end_over_start"])),
                                                                       method="spearman")),
             "mixing": mix.to_dict(orient="list"),
             "within_cluster_switch_share": float((S * (lab[:, None] == lab[None, :])).sum() / S.sum()),
             "within_cluster_switch_share_shuffle": float(
                 (sum(sym_switch(x) for x in shf_N) * (lab[:, None] == lab[None, :])).sum()
                 / sum(sym_switch(x) for x in shf_N).sum()),
             "within_section_switch_share": float((S * (sec[:, None] == sec[None, :])).sum() / S.sum())}
    log(f"  {c.name} / {c.judge}: {K} core areas, k={k}, modularity {qs[k]:.3f}, potential R2 {r2:.2f}")
    return Structure(core, lab, k, qs, tab, co, bari, extra, S)


# ----------------------------------------------------------------------------- the whole run

def _scalars_job(args):
    c, kw = args
    return corpus_scalars(c, **kw)


def build_corpora(mathlib: dict, cases_root, nim_root, log=print) -> dict:
    """{(corpus, judge): Corpus}: Mathlib and each project under the Claude judges, plus the NVIDIA-hosted
    judges on the projects; pooled human-written and AI-written projects under each judge."""
    out = {}
    for name in ["mathlib"] + HUMAN + AI:
        for judge, c in claude_corpora(name, cases_root, mathlib, log).items():
            out[(name, judge)] = c
    if nim_root and Path(nim_root).exists():
        out.update(nim_corpora(nim_root, log))
    for judge in ["Claude consensus", "Haiku", "Sonnet"] + list(NIM):
        for group, projs in (("human projects", HUMAN), ("AI projects", AI)):
            c = pooled(out, projs, judge, group)
            if c is not None:
                out[(group, judge)] = c
    return out


def scalar_jobs(corp: dict, n_boot: int, n_shuffle: int, seed: int) -> list:
    """(label, view, Corpus, weights) for the corpus table."""
    mix = None
    m = corp.get(("mathlib", "Claude consensus"))
    if m is not None:
        b = tactic_bin(m.ntac)
        mix = np.array([(b == i).mean() for i in range(len(TACTIC_BINS))])
        mix = mix / mix.sum()
    jobs = []
    for (name, judge), c in corp.items():
        if name in HUMAN + AI and judge != "Claude consensus":
            continue
        long8 = c.ntac >= 8
        if long8.sum() >= MIN_PROOFS:
            jobs.append((name, judge, "8+ tactics", c.filter(long8), None))
        if name != "mathlib" and name in ("human projects", "AI projects", "rh") and c.n >= MIN_PROOFS:
            jobs.append((name, judge, "all lengths", c, None))
            if mix is not None and long8.sum() >= MIN_PROOFS:
                cc = c.filter(long8)
                jobs.append((name, judge, "8+, Mathlib length mix", cc, length_weights(cc.ntac, mix)))
    kw = {"n_boot": n_boot, "n_shuffle": n_shuffle, "seed": seed}
    return [(j[0], j[1], j[2], (j[3], dict(kw, weights=j[4]))) for j in jobs]


def run(mathlib_labels: str, mathlib_steps: str, cases_root: str, nim_root: str, out: str, figures: str,
        n_boot: int = 1000, n_boot_cluster: int = 200, n_shuffle: int = 10, seed: int = 0, workers: int = 4,
        command: str = "", log=print) -> dict:
    t0 = time.time()
    outp = Path(out)
    outp.mkdir(parents=True, exist_ok=True)
    mathlib = {"labels": mathlib_labels, "steps": mathlib_steps}
    log("loading corpora")
    corp = build_corpora(mathlib, cases_root, nim_root, log)

    log("corpus statistics")
    jobs = scalar_jobs(corp, n_boot, n_shuffle, seed)
    if workers > 1:
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(workers) as ex:
            res = list(ex.map(_scalars_job, [j[3] for j in jobs]))
    else:
        res = [_scalars_job(j[3]) for j in jobs]
    rows = []
    for (name, judge, view, _), r in zip(jobs, res):
        r = dict(r)
        r.update(corpus=name, judge=judge, view=view)
        rows.append(r)
    corpora = pd.DataFrame(rows)
    log(f"  {len(corpora)} rows, {time.time() - t0:.0f} s")

    log("structure")
    st = {}
    specs = [("mathlib", "Claude consensus", n_boot, n_boot_cluster), ("mathlib", "Haiku", 200, 100),
             ("mathlib", "Sonnet", 200, 100), ("human projects", "Claude consensus", 500, 100),
             ("AI projects", "Claude consensus", 500, 100), ("human projects", "Step", 200, 50),
             ("AI projects", "Step", 200, 50), ("human projects", "Nemotron", 200, 50),
             ("AI projects", "Nemotron", 200, 50), ("rh", "Step", 200, 50)]
    for name, judge, nb, nbc in specs:
        c = corp.get((name, judge))
        if c is not None:
            st[(name, judge)] = structure(c.filter(c.ntac >= 8) if name != "mathlib" else c, n_boot=nb,
                                          n_boot_cluster=nbc, n_shuffle=n_shuffle, seed=seed, log=log)
    m = corp[("mathlib", "Claude consensus")]
    for lo, hi, lab in ((8, 15, "8-15 tactics"), (16, 10 ** 6, "16+ tactics")):
        st[("mathlib", f"Claude consensus, {lab}")] = structure(m.filter((m.ntac >= lo) & (m.ntac <= hi)),
                                                               n_boot=200, n_boot_cluster=50,
                                                               n_shuffle=n_shuffle, seed=seed, log=log)
    trimmed = [x[2:-2] for x in m.seqs]
    keep = np.array([len(x) >= 2 for x in trimmed])
    mi = Corpus("mathlib", "Claude consensus", [x for x, k in zip(trimmed, keep) if k], m.ntac[keep])
    st[("mathlib", "Claude consensus, interior steps")] = structure(mi, n_boot=200, n_boot_cluster=50,
                                                                    n_shuffle=n_shuffle, seed=seed, log=log)
    comp = compare_structures(st)
    main = st[("mathlib", "Claude consensus")]

    areas = main.table.copy()
    areas.to_csv(outp / "areas.csv", index=False)
    pd.DataFrame(main.co, index=main.areas, columns=main.areas).to_csv(outp / "coclustering.csv")
    pd.DataFrame(main.extra["mixing"]).to_csv(outp / "mixing.csv", index=False)
    cl = []
    for (name, judge), s in st.items():
        for _, r in s.table.iterrows():
            cl.append({"corpus": name, "judge": judge, "area": r["area"], "name": r["name"], "cluster": r["cluster"],
                       "phi": r["phi"], "participation": r["participation"], "relay": r["relay"],
                       "switch_share": r["switch_share"]})
    pd.DataFrame(cl).to_csv(outp / "clusters.csv", index=False)
    flat = corpora.copy()
    for col in [c for c in flat.columns if c.endswith("_ci")]:
        flat[col + "_lo"] = flat[col].map(lambda v: v[0])
        flat[col + "_hi"] = flat[col].map(lambda v: v[1])
        flat = flat.drop(columns=col)
    flat.to_csv(outp / "corpora.csv", index=False)

    summary = {"command": command, "seconds": round(time.time() - t0),
               "n_boot": n_boot, "n_boot_cluster": n_boot_cluster, "n_shuffle": n_shuffle, "seed": seed,
               "corpora": {f"{n} / {j}": {"proofs": c.n, "moves": int(sum(len(s) - 1 for s in c.seqs))}
                           for (n, j), c in corp.items()},
               "structure": {f"{n} / {j}": dict({k: v for k, v in s.extra.items() if k != "_N"}, areas=s.areas, labels=s.labels.tolist(),
                                                boot_ari=s.boot_ari) for (n, j), s in st.items()},
               "comparisons": comp}
    (outp / "summary.json").write_text(json.dumps(_jsonable(summary), indent=1))
    figs = draw(main, corpora, st, Path(figures), outp / "preview")
    (outp / "REPORT.md").write_text(render(summary, corpora, st, comp, figs))
    log(f"done in {time.time() - t0:.0f} s")
    return summary


def compare_structures(st: dict) -> dict:
    """ARI between the partitions of different judges, corpora and length bins on their shared core areas
    (each partition cut to 2 clusters and to its own best k), and the rank correlation of their potentials."""
    out = {}
    keys = list(st)
    base = ("mathlib", "Claude consensus")
    for k2 in keys:
        if k2 == base:
            continue
        a, b = st[base], st[k2]
        shared = [x for x in a.areas if x in b.areas]
        if len(shared) < 4:
            continue
        ia = [a.areas.index(x) for x in shared]
        ib = [b.areas.index(x) for x in shared]
        pa = a.table.set_index("area").loc[shared, "phi"].to_numpy(float)
        pb = b.table.set_index("area").loc[shared, "phi"].to_numpy(float)
        ok = np.isfinite(pa) & np.isfinite(pb)
        out[f"{k2[0]} / {k2[1]}"] = {
            "shared_areas": len(shared), "k": b.k,
            "ari_best_k": ari(a.labels[ia], b.labels[ib]),
            "ari_k2": ari(_cut(a, 2)[ia], _cut(b, 2)[ib]),
            "spearman_phi": float(pd.Series(pa[ok]).corr(pd.Series(pb[ok]), method="spearman")) if ok.sum() >= 4
            else None,
            "phi_pairs": int(ok.sum())}
    return out


def _cut(s: Structure, k: int) -> np.ndarray:
    return s.labels if s.k == k else spectral_partition(s.S, k)


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, np.ndarray):
        return _jsonable(x.tolist())
    return x


# ----------------------------------------------------------------------------- figures

CORPUS_NAMES = {"mathlib": "Mathlib", "human projects": "Human-written projects", "AI projects": "AI-written projects",
                "rh": "Riemann hypothesis (mixed)", "pnt": "PNT+", "carleson": "Carleson",
                "sphere_packing": "Sphere packing", "pfr": "PFR", "navier_stokes": "Navier-Stokes", "euler": "Euler"}


def cluster_names(s: Structure) -> list:
    """A name per cluster from the MSC section that holds most of its steps (e.g. 'Analysis side')."""
    out = []
    for g in range(s.k):
        t = s.table[s.table["cluster"] == g]
        sec = t.groupby("section")["share"].sum().idxmax()
        out.append({"Analysis": "Analysis side", "Algebra and number theory": "Algebra side",
                    "Foundations and discrete": "Foundations side", "Geometry and topology": "Geometry side",
                    "Probability and applied": "Probability side"}.get(sec, sec))
    seen = Counter(out)
    return [f"{n} {g + 1}" if seen[n] > 1 else n for g, n in enumerate(out)]


def draw(main: Structure, corpora: pd.DataFrame, st: dict, figdir: Path, preview: Path | None = None) -> list:
    import matplotlib.pyplot as plt

    from . import style

    figdir.mkdir(parents=True, exist_ok=True)
    out = []
    tab = main.table.copy()
    names = cluster_names(main)
    roles = [style.ROLE["result"], style.ROLE["baseline"], style.ROLE["control"], style.ROLE["secondary"],
             style.ROLE["context"]] * 2
    tab["_phi"] = tab["phi"].fillna(-9)
    order = tab.sort_values(["cluster", "_phi"], ascending=[True, False]).index.to_numpy()
    areas = [main.areas[i] for i in order]
    Nf = main.extra["_N"]
    with style.context():
        fig = plt.figure(figsize=(style.TEXT_WIDTH, 3.6))
        axA = fig.add_axes([0.07, 0.15, 0.40, 0.78])
        cax = fig.add_axes([0.475, 0.30, 0.012, 0.5])
        axB = fig.add_axes([0.76, 0.15, 0.23, 0.78])
        Q = row_norm(np.asarray(Nf, float)[np.ix_(order, order)] * (1 - np.eye(len(order))))
        im = axA.imshow(np.log10(np.maximum(Q, 1e-3)), cmap=style.seq_cmap(), vmin=-3, vmax=0, aspect="auto")
        axA.set_xticks(range(len(areas)), areas, rotation=90, fontsize=7)
        axA.set_yticks(range(len(areas)), areas, fontsize=7)
        axA.set_xlabel("Area after the switch (MSC code)")
        axA.set_ylabel("Area before the switch")
        labs = main.labels[order]
        for e in np.flatnonzero(np.diff(labs)) + 0.5:
            axA.axhline(e, color="black", lw=0.8)
            axA.axvline(e, color="black", lw=0.8)
        axA.tick_params(length=1.5, pad=1)
        cb = fig.colorbar(im, cax=cax)
        cb.set_label("Share of the row's switches", fontsize=8)
        cb.set_ticks([-3, -2, -1, 0], labels=["0.1%", "1%", "10%", "100%"], fontsize=7)
        t = tab.dropna(subset=["phi"]).sort_values("phi")
        y = np.arange(len(t))
        for cl in range(main.k):
            col, mk = roles[cl]
            sel = (t["cluster"] == cl).to_numpy()
            axB.errorbar(t["phi"][sel], y[sel], xerr=[t["phi"][sel] - t["phi_lo"][sel],
                                                      t["phi_hi"][sel] - t["phi"][sel]],
                         fmt=mk, color=col, ms=3.5, lw=0.8, capsize=0, label=names[cl])
        axB.axvline(0, **style.REFERENCE_LINE)
        axB.set_yticks(y, [f"{a} {n}" for a, n in zip(t["area"], t["name"])], fontsize=7)
        axB.set_xlabel("Potential (log-odds)")
        lo = max(np.nanmin(t["phi_lo"]), -1.2)
        axB.set_xlim(lo - 0.05, np.nanmax(t["phi_hi"]) + 0.08)
        axB.legend(frameon=False, loc="upper left", fontsize=7, handletextpad=0.2, borderaxespad=0.1)
        axB.tick_params(axis="y", length=1.5, pad=1)
        fig.text(0.005, 0.97, "A", fontweight="bold", fontsize=style.LETTER_PT, va="top")
        fig.text(0.535, 0.97, "B", fontweight="bold", fontsize=style.LETTER_PT, va="top")
        out += style.save(fig, figdir / "transition_structure")
        style.check(fig, Path(preview or figdir) / "transition_structure")
        plt.close(fig)
    out += draw_dynamics(main.table, main.k, pd.DataFrame(main.extra["mixing"]), corpora, figdir, preview)
    return out


def draw_dynamics(tt: pd.DataFrame, k: int, mix: pd.DataFrame, corpora: pd.DataFrame, figdir: Path,
                  preview: Path | None = None) -> list:
    """Figure transition_dynamics: mixing curve, order information per corpus and judge, hubs and bridges.

    Needs only the area table (areas.csv), the mixing curve (mixing.csv) and the corpus rows (corpora.csv), so it
    can be redrawn from the committed results with ``--redraw-dynamics``."""
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    from . import style

    figdir.mkdir(parents=True, exist_ok=True)
    out = []
    names = cluster_names(SimpleNamespace(k=k, table=tt))
    roles = [style.ROLE["result"], style.ROLE["baseline"], style.ROLE["control"], style.ROLE["secondary"],
             style.ROLE["context"]] * 2
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.55), layout="constrained",
                                 gridspec_kw={"width_ratios": [1, 1.25, 1]})
        ax = axes[0]
        c, m = style.ROLE["result"]
        ax.fill_between(mix["lag"], mix["observed_lo"], mix["observed_hi"], color=c, alpha=0.25, lw=0)
        ax.plot(mix["lag"], mix["observed"], marker=m, color=c, ms=3, label="Observed")
        c, m = style.ROLE["baseline"]
        ax.plot(mix["lag"], mix["chain"], marker=m, color=c, ms=3, ls="--", label="First-order chain")
        c, m = style.ROLE["control"]
        ax.plot(mix["lag"], mix["shuffle"], marker=m, color=c, ms=3, ls=":", label="Shuffled order")
        ax.set_xlabel("Lag (labelled steps)")
        ax.set_ylabel("Distance from area mix")
        ax.set_ylim(0.4, 0.86)
        ax.legend(frameon=False, fontsize=7, loc="lower left")
        ax = axes[1]
        d = corpora[(corpora["view"] == "8+ tactics") & corpora["corpus"].isin(["mathlib", "human projects",
                                                                              "AI projects"])]
        judges = ["Claude consensus", "Haiku", "Sonnet", "Nemotron", "Step", "GLM"]
        mk = dict(zip(judges, ["o", "s", "D", "^", "v", "P"]))
        cols = dict(zip(judges, [style.COLORS["red"], style.COLORS["blue"], style.COLORS["gray_dark"],
                                 style.COLORS["red_light"], style.COLORS["blue_light"], style.COLORS["gray"]]))
        cats = ["mathlib", "human projects", "AI projects"]
        for i, cat in enumerate(cats):
            dd = d[d["corpus"] == cat]
            js = [j for j in judges if j in set(dd["judge"])]
            for k, j in enumerate(js):
                r = dd[dd["judge"] == j].iloc[0]
                yy = i + (k - (len(js) - 1) / 2) * 0.13
                v, (lo, hi) = r["MI_minus_shuffle"], r["MI_minus_shuffle_ci"]
                ax.errorbar(v, yy, xerr=[[v - lo], [hi - v]], fmt=mk[j], color=cols[j], ms=3.5, lw=0.8)
        ax.set_yticks(range(len(cats)), ["Mathlib", "Human-\nwritten", "AI-\nwritten"])
        ax.set_ylim(len(cats) - 0.5, -0.5)
        ax.set_xlabel("Order information (bits per move)")
        ax.set_xlim(0, None)
        handles = [Line2D([], [], marker=mk[j], color=cols[j], ls="", ms=3.5,
                          # v26: StepFun, the name the paper uses
                          label={"Claude consensus": "Consensus", "Step": "StepFun"}.get(j, j))
                   for j in judges if j in set(d["judge"])]
        ax.legend(handles=handles, frameon=False, fontsize=6.5, loc="lower center", bbox_to_anchor=(0.5, 1.0),
                  handletextpad=0.1, ncol=3, columnspacing=0.5, borderaxespad=0.1)
        ax = axes[2]
        for cl in range(len(names)):
            col, m = roles[cl]
            sel = tt["cluster"] == cl
            ax.scatter(tt["switch_share"][sel] * 100, tt["betweenness"][sel], marker=m, color=col, s=14,
                       label=names[cl], lw=0)
        top = set(tt.nlargest(4, "switch_share")["area"]) | set(tt.nlargest(3, "betweenness")["area"])
        for _, r in tt[tt["area"].isin(top)].iterrows():
            ax.annotate(r["area"], (r["switch_share"] * 100, r["betweenness"]), fontsize=7, xytext=(2, 2),
                        textcoords="offset points")
        ax.set_xlabel("Share of switch endpoints (%)")
        ax.set_ylabel("Betweenness")
        ax.legend(frameon=False, fontsize=7, loc="upper left", handletextpad=0.1)
        style.panel_labels(axes, xs=[-0.32, -0.3, -0.36])
        out += style.save(fig, figdir / "transition_dynamics")
        style.check(fig, Path(preview or figdir) / "transition_dynamics")
        plt.close(fig)
    return out


# ----------------------------------------------------------------------------- report

def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _ci(c, d=3):
    return "" if c is None or not np.all(np.isfinite(c)) else f" [{c[0]:.{d}f}, {c[1]:.{d}f}]"


def _cl_list(s: Structure) -> list:
    from . import msc

    out = []
    for g in range(s.k):
        members = [a for a, l in zip(s.areas, s.labels) if l == g]
        out.append(f"cluster {g + 1}: " + ", ".join(f"{a} {msc.short_title(a, with_code=False)}" for a in members))
    return out


def render(S: dict, corpora: pd.DataFrame, st: dict, comp: dict, figs: list) -> str:
    main = st[("mathlib", "Claude consensus")]
    E = main.extra
    L = ["# Structure of the area transition matrix", "",
         "Existing labels only, no API call. Command: `" + S["command"] + "`. "
         f"{S['n_boot']} bootstrap resamples of proofs for corpus statistics (bias-corrected percentile intervals: "
         "the bootstrap's 2.5% and 97.5% quantiles shifted by its mean bias), "
         f"{S['n_boot_cluster']} for cluster stability, {S['n_shuffle']} within-proof shuffles for the control. "
         f"Run time {S['seconds']} s.", "",
         "Terms. An *area* is a two-digit MSC 2020 code given to a proof step's goal. A *move* is a pair of "
         "consecutive labelled steps of one proof; a *switch* is a move between two different areas. The "
         "*shuffle control* puts each proof's own areas in a random order, keeping the proof's mix of areas, so "
         "'observed minus shuffle' is what the order of the steps carries. *Core areas* are those with 0.5% or "
         "more of the labelled steps. Every other term is defined where it is first used below.", ""]
    L += ["## 1. Predictability, direction and mixing of each corpus", "",
          "*Entropy rate*: the uncertainty, in bits, about the next step's area given the current one (first-order "
          "chain). *Mutual information* (MI): how many bits the current area tells about the next one; *order "
          "information* = MI minus its shuffle value, the part that comes from the order of steps rather than "
          "from the proof's mix of areas. *Effective destinations*: 2 to the power of the entropy of where a "
          "switch goes given where it starts. *Irreversibility*: the share of switches that are net flow in one "
          "direction (sum over area pairs of |N(a to b) - N(b to a)|, over all switches); finite samples give "
          "some even for a reversible process, so the shuffle value is the floor. *Relaxation time*: -1/ln of "
          "the second-largest eigenvalue modulus of the transition matrix on the core areas, in labelled steps.", "",
          "| corpus | judge | view | proofs | moves | switch share | entropy rate (bits) | MI (bits) | order information (bits) | effective destinations | irreversibility | minus shuffle | relaxation time (steps) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    order = ["mathlib", "human projects", "AI projects", "rh"] + HUMAN + AI
    d = corpora.assign(_o=corpora["corpus"].map({k: i for i, k in enumerate(order)})).sort_values(
        ["_o", "view", "judge"])
    for _, r in d.iterrows():
        L.append(f"| {CORPUS_NAMES.get(r['corpus'], r['corpus'])} | {r['judge']} | {r['view']} | {r['proofs']:,} | "
                 f"{int(r['moves']):,} | {_f(r['switch_share'])} | {_f(r['H_rate'], 2)}{_ci(r['H_rate_ci'], 2)} | "
                 f"{_f(r['MI'], 2)} | {_f(r['MI_minus_shuffle'], 3)}{_ci(r['MI_minus_shuffle_ci'])} | "
                 f"{_f(r['eff_destinations'], 1)}{_ci(r['eff_destinations_ci'], 1)} | "
                 f"{_f(r['irreversibility'])}{_ci(r['irreversibility_ci'])} | "
                 f"{_f(r['irreversibility_minus_shuffle'])}{_ci(r['irreversibility_minus_shuffle_ci'])} | "
                 f"{_f(r['relaxation_time'], 0)}{_ci(r['relaxation_time_ci'], 0)} |")
    L += ["", "## 2. Mixing: how fast a proof forgets its current area", "",
          "Average total-variation distance between the area k labelled steps later (given the current area) "
          "and the overall mix of areas (0 = forgotten; Mathlib, consensus). The first-order chain predicts "
          "it from P^k; the shuffle keeps each proof's areas and loses their order.", "",
          "| lag k | observed [95% CI] | first-order chain | shuffled order |", "|---|---|---|---|"]
    mix = pd.DataFrame(E["mixing"])
    for _, r in mix.iterrows():
        L.append(f"| {int(r['lag'])} | {_f(r['observed'])} [{_f(r['observed_lo'])}, {_f(r['observed_hi'])}] | "
                 f"{_f(r['chain'])} | {_f(r['shuffle'])} |")
    L += ["", "Slowest relaxation modes of the chain (implied timescale in labelled steps; the areas at the two "
              "ends of the mode, between which probability flows slowest):", ""]
    for nm, key in (("with stays", "slow_modes"), ("switches only (jump chain)", "slow_modes_switches")):
        for mo in E[key]:
            L.append(f"- {nm}: timescale {_f(mo['timescale'], 1)}; {', '.join(mo['low'])} versus "
                     f"{', '.join(mo['high'])}")
    L += ["", "## 3. Clusters of areas (Mathlib, consensus)", "",
          "Spectral clustering of the symmetric switch counts among the core areas; the number of clusters k is "
          "the one with the highest *modularity* Q (share of switches inside clusters minus the share expected "
          "from each area's switch total alone; 0 for no cluster structure).", "",
          "| k | modularity, observed order | modularity, shuffled order |", "|---|---|---|"]
    for k in sorted(main.modularity, key=int):
        L.append(f"| {k} | {_f(main.modularity[k])} | {_f(E['modularity_shuffle'].get(k))} |")
    L += [""] + [f"- {x}" for x in _cl_list(main)] + [""]
    L += [f"Share of switches inside clusters: {E['within_cluster_switch_share']:.1%} (shuffled order: "
          f"{E['within_cluster_switch_share_shuffle']:.1%}); inside the MSC's own five sections: "
          f"{E['within_section_switch_share']:.1%}. Stability: median adjusted Rand index (ARI) between bootstrap "
          f"partitions and the full-data partition {_f(E['boot_ari_median'], 2)}{_ci(E['boot_ari_ci'], 2)}; "
          f"ARI with the shuffled-order clusters {_f(E['ari_shuffle_clusters'], 2)}; ARI with the MSC sections "
          f"{_f(E['ari_msc_sections'], 2)}.", "",
          "Other judges, corpora and lengths against this partition (shared core areas; ARI at each one's best k "
          "and with both cut to 2 clusters; Spearman correlation of the potentials of section 4):", "",
          "| corpus / judge | shared areas | its best k | ARI, best k | ARI, k = 2 | Spearman, potential |",
          "|---|---|---|---|---|---|"]
    for k, v in comp.items():
        L.append(f"| {k} | {v['shared_areas']} | {v['k']} | {_f(v['ari_best_k'], 2)} | {_f(v['ari_k2'], 2)} | "
                 f"{_f(v['spearman_phi'], 2)} ({v['phi_pairs']} areas) |")
    for key, s in st.items():
        if key != ("mathlib", "Claude consensus"):
            L += ["", f"{CORPUS_NAMES.get(key[0], key[0])} / {key[1]}: k = {s.k}, modularity "
                      f"{_f(s.modularity[s.k])} (shuffled {_f(s.extra['modularity_shuffle'].get(s.k))}); "
                      + "; ".join(_cl_list(s))]
    L += ["", "## 4. Areas: dwell, direction, hubs and bridges (Mathlib, consensus)", "",
          "*Dwell*: mean run length 1/(1 - P[a, a]) in labelled steps. *Potential*: from a weighted least-squares "
          "(Hodge) fit to the log-odds log(N(a to b)/N(b to a)) over area pairs with 20 or more switches; the "
          "difference of two potentials approximates the log-odds of moving one way rather than the other, so a "
          "high potential marks an area that proofs move into more than out of. *Ends/starts*: the area's share of "
          "proof ends over its share of proof starts. *Switch share*: share of all switch endpoints at the area "
          "(hubs). *Participation*: 1 - sum over clusters of (share of the area's switches to that cluster)^2 "
          "(bridges score high). *Relay rate*: share of the area's visits (runs) that sit between visits to two "
          "different clusters (A, area, C with A and C in different clusters), observed and shuffled. "
          "*Betweenness*: share of most-probable switch paths between other areas through it.", "",
          f"The potential explains {E['potential_r2']:.0%}{_ci(E['potential_r2_ci'], 2)} of the pairwise "
          f"asymmetry (weighted R^2 over {E['pairs_in_potential']} pairs); the rest is circulation (cycles). Its "
          f"Spearman correlation with log(ends/starts) is {_f(E['spearman_phi_end_over_start'], 2)}.", "",
          "| area | cluster | share of steps | dwell [95% CI] | effective destinations | potential [95% CI] | ends/starts | switch share | participation [95% CI] | relay rate (shuffle) | betweenness |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    t = main.table.sort_values("phi", ascending=False)
    for _, r in t.iterrows():
        L.append(f"| {r['area']} {r['name']} | {r['cluster'] + 1} | {r['share']:.1%} | {_f(r['dwell'], 1)} "
                 f"[{_f(r['dwell_lo'], 1)}, {_f(r['dwell_hi'], 1)}] | {_f(2 ** r['H_destination'], 1)} | "
                 f"{_f(r['phi'], 2)} [{_f(r['phi_lo'], 2)}, {_f(r['phi_hi'], 2)}] | {_f(r['end_over_start'], 2)} | "
                 f"{r['switch_share']:.1%} | {_f(r['participation'], 2)} [{_f(r['participation_lo'], 2)}, "
                 f"{_f(r['participation_hi'], 2)}] | {_f(r['relay'], 3)} ({_f(r['relay_shuffle'], 3)}) | "
                 f"{_f(r['betweenness'], 3)} |")
    L += ["", "Figures: " + ", ".join(f"`{p}`" for p in figs if str(p).endswith(".pdf")), ""]
    return "\n".join(L) + "\n"


def redraw_dynamics(out: str, figures: str) -> list:
    """Redraw transition_dynamics from the committed areas.csv, mixing.csv and corpora.csv (no data needed)."""
    outp = Path(out)
    tt = pd.read_csv(outp / "areas.csv", dtype={"area": str})
    mix = pd.read_csv(outp / "mixing.csv")
    corpora = pd.read_csv(outp / "corpora.csv")
    corpora["MI_minus_shuffle_ci"] = list(zip(corpora["MI_minus_shuffle_ci_lo"], corpora["MI_minus_shuffle_ci_hi"]))
    k = int(tt["cluster"].max()) + 1
    return draw_dynamics(tt, k, mix, corpora, Path(figures), outp / "preview")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mathlib-labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--mathlib-steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--cases-root", default="data/repro/case_labels/results", help="folder holding cases/<name>/ and pfr/")
    ap.add_argument("--nim-root", default="data/repro/case_labels", help="folder holding results/ai_vs_human_nim and data/cases/nim")
    ap.add_argument("--out", default="results/robustness/transition_structure")
    ap.add_argument("--figures", default="paper/figures")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--n-boot-cluster", type=int, default=200)
    ap.add_argument("--n-shuffle", type=int, default=10)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--redraw-dynamics", action="store_true",
                    help="only redraw transition_dynamics from the CSVs already in --out")
    a = ap.parse_args(argv)
    if a.redraw_dynamics:
        print("\n".join(map(str, redraw_dynamics(a.out, a.figures))))
        return 0
    cmd = "python -m markov_lean.transition_structure " + " ".join(argv if argv is not None else __import__("sys").argv[1:])
    run(a.mathlib_labels, a.mathlib_steps, a.cases_root, a.nim_root, a.out, a.figures, n_boot=a.n_boot,
        n_boot_cluster=a.n_boot_cluster, n_shuffle=a.n_shuffle, seed=a.seed, workers=a.workers, command=cmd,
        log=lambda m: print(m, flush=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

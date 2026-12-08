"""Does area coherence survive once goal similarity is held fixed?  (review-3 confound analysis)

    python -m markov_lean.confound --labels data/pilot3/judge_labels.parquet \\
        --steps data/pilot3/sample_steps.parquet \\
        --premise results/premise-switches/all_proofs/labels.parquet \\
        --leandojo data/leandojo --out results/review3/confound

The second mock review's main point: consecutive steps of a proof usually have near-identical goals,
so a labeller that reads one goal at a time gives them the same area, and "coherence" could be no
more than that.  Its evidence was ``coherence_checks`` section 8: where the goal target changes most
(token Jaccard < 0.25) the switch share of moves is 1.07 times the proof's *shuffle* expectation.
That comparison is not like for like: the shuffle expectation averages over all pairs of the proof,
most of which are far more similar than a low-Jaccard move.  The right null for a low-similarity
move is a *far* pair of the same proof with the *same* low similarity.

Every analysis here compares adjacent labelled steps (lag 1) with far labelled steps (lag >= 3, up
to 10) of the **same proof** in the **same goal-similarity stratum**.  Similarity is measured three
ways: token Jaccard of the goal targets (``coherence_checks.goal_targets``, the review's measure),
TF-IDF cosine distance of the full goal state and of the last target (``context_free``).

1. **Jaccard bins** (the review's table, redone): in each bin of the review's Jaccard edges (plus an
   "identical target" bin), the adjacent switch rate against far pairs of the same proof in the same
   bin and the same cosine quantile cell.  Reported next to the review's naive ratio.
2. **Within-proof matched ratio** ``rho_wp = sum_s a_s / sum_s n_s f_s``: strata ``s`` = proof x
   content cell, ``a_s`` adjacent switches, ``n_s`` adjacent pairs, ``f_s`` far switch share.  Only
   strata with both kinds of pair count.  ``rho_wp = 1`` when, at matched content inside one proof,
   neighbours switch as often as distant steps.  The pooled version (cells matched across proofs,
   as in ``context_free``) reproduces the paper's 0.78.
3. **Stratified permutation null**: adjacent/far tags permuted among the pairs of each stratum
   (so every stratum keeps its content and its count of each kind); the exact
   Mantel-Haenszel/hypergeometric z and a Monte Carlo null of ``rho_wp``.
4. **Logistic regression** of "switch" on lag (1, 2, 3-4, 5-10), natural splines of the three
   similarities, an identical-target flag, the head tactic class of the first step and a change in
   goal count, with proof fixed effects (proofs without within-proof variation dropped), proof-
   clustered bootstrap; the order effect is the lag coefficient at fixed content, and a
   standardised ratio p(lag=1) / p(lag=5-10) over the adjacent pairs.
5. **Real moves**: adjacent pairs whose tactic(s) open, close or split goals (``STRUCTURAL``) and
   those with a big goal change (Jaccard < 0.25), against the same far pairs.
6. **Robustness** of the matched ratio: by judge (Haiku, Sonnet, consensus), labelled length, Mathlib
   folder (Holm), leave one folder out.
7. **Controls**: a context-free classifier's labels (cross-fitted by file, sees one goal at a time:
   must give ~1 if the matching removes content-driven coherence), true head tactics, and
   judge-free premise-MSC labels on the pilot proofs and on all LeanDojo proofs.

Outputs in ``--out``: ``summary.json``, ``REPORT.md``, ``bins.csv``, ``matched.csv``,
``regression.csv``, ``confound.{pdf,png}`` (also ``--figures/confound.pdf``).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.stats import norm

from .bridges import judge_areas, read_table, tactic_name
from .coherence_checks import HAIKU, JACCARD_EDGES, SONNET, goal_targets
from .context_free import (count_matrix, crossfit, file_folds, full_tokens, interval, lag_pairs,
                           proof_bootstrap, row_cosine_distance, target_tokens, tfidf_all)
from .evaluate import folder_label
from .significance import holm
from .switches import KEY

DEFAULT_LABELS = "data/pilot3/judge_labels.parquet"
DEFAULT_STEPS = "data/pilot3/sample_steps.parquet"
DEFAULT_PREMISE = "results/premise-switches/all_proofs/labels.parquet"
DEFAULT_LEANDOJO = "data/leandojo"
DEFAULT_OUT = "results/review3/confound"
DEFAULT_FIGURES = "paper/figures"
MAX_LAG, FAR_MIN = 10, 3
BIN_NAMES = ("[0.00, 0.25)", "[0.25, 0.50)", "[0.50, 0.75)", "[0.75, 1.00)", "identical target")
# tactics that open, close or split goals (head tactic names, ``bridges.tactic_name``)
STRUCTURAL = frozenset({"have", "obtain", "rcases", "cases", "cases'", "induction", "induction'", "refine",
                        "refine'", "constructor", "by_cases", "split_ifs", "rintro", "use", "exists", "calc",
                        "suffices", "show", "apply", "intro", "intros", "ext", "funext", "congr", "gcongr"})
STRUCTURAL_CORE = frozenset({"have", "obtain", "rcases", "cases", "cases'", "induction", "induction'", "refine",
                             "refine'", "constructor"})
N_TACTICS = 15
LAG_CATS = ("1", "2", "3-4", "5-10")


# --------------------------------------------------------------------------- text and similarity


_WS = re.compile(r"\S+")


def target_set_matrix(states: list[str]) -> tuple[sparse.csr_matrix, np.ndarray]:
    """Binary token matrix of each state's goal targets (whitespace tokens, as ``coherence_checks.jaccard``)
    and a hash of each target string (for the identical-target flag)."""
    from sklearn.feature_extraction.text import CountVectorizer

    tg = [goal_targets(s) for s in states]
    B = CountVectorizer(tokenizer=_WS.findall, lowercase=False, token_pattern=None, binary=True,
                        min_df=1).fit_transform(tg).tocsr().astype(np.float32)
    h = np.array([hash(t) for t in tg], dtype=np.int64)
    return B, h


def pair_jaccard(B: sparse.csr_matrix, i: np.ndarray, j: np.ndarray, sizes: np.ndarray) -> np.ndarray:
    inter = np.asarray(B[i].multiply(B[j]).sum(1)).ravel()
    union = sizes[i] + sizes[j] - inter
    return np.where(union > 0, inter / np.maximum(union, 1), 1.0)


def jaccard_bin(jac: np.ndarray, identical: np.ndarray) -> np.ndarray:
    """The review's bins: ``[0, .25), [.25, .5), [.5, .75), [.75, 1]`` and identical target (4)."""
    edges = np.asarray(JACCARD_EDGES[1:-1])
    b = np.searchsorted(edges, jac, side="right")
    return np.where(identical, 4, np.minimum(b, 3))


def qbin(x: np.ndarray, k: int) -> np.ndarray:
    if k <= 1:
        return np.zeros(len(x), np.int64)
    edges = np.unique(np.quantile(x, np.linspace(0, 1, k + 1)[1:-1]))
    return np.searchsorted(edges, x, side="right").astype(np.int64)


# --------------------------------------------------------------------------- pairs of one labeller


class Pairs:
    """Every pair of labelled steps of one proof up to ``MAX_LAG`` labelled positions apart, with content
    measures.  ``rows`` are the labelled step rows in (proof, step) order; ``label`` their areas."""

    def __init__(self, steps: pd.DataFrame, label: np.ndarray, M: dict, max_lag: int = MAX_LAG):
        lab = pd.Series(np.asarray(label, dtype=object))
        ok = lab.notna().to_numpy() & (lab.astype(str).str.len() > 0).to_numpy()
        rows = np.flatnonzero(ok)
        pid = steps.proof_id.to_numpy()[rows]
        n_lab = pd.Series(pid).map(pd.Series(pid).value_counts()).to_numpy()
        rows = rows[n_lab >= 2]
        self.rows = rows
        self.proof_ids, self.pidx = np.unique(steps.proof_id.to_numpy()[rows], return_inverse=True)
        self.P = len(self.proof_ids)
        self.length = np.bincount(self.pidx, minlength=self.P)
        self.y = pd.factorize(lab.to_numpy()[rows].astype(str))[0]
        I, J, LAG = lag_pairs(rows, self.pidx, max_lag=max_lag)
        ri, rj = rows[I], rows[J]
        self.I, self.J, self.lag = I, J, LAG
        self.proof = self.pidx[I]
        self.switch = (self.y[I] != self.y[J]).astype(np.int8)
        self.dfull = row_cosine_distance(M["Xf"], ri, rj)
        self.dtarg = row_cosine_distance(M["Xt"], ri, rj)
        self.jac = pair_jaccard(M["B"], ri, rj, M["bsize"])
        self.identical = M["thash"][ri] == M["thash"][rj]
        self.jbin = jaccard_bin(self.jac, self.identical)
        tac = M["tactic"]
        struct = M["structural"]
        core = M["structural_core"]
        cs = np.concatenate([[0], np.cumsum(struct)])
        cc = np.concatenate([[0], np.cumsum(core)])
        self.structural = (cs[rj] - cs[ri]) > 0                      # any structural tactic between
        self.structural_core = (cc[rj] - cc[ri]) > 0
        self.tactic_class = tac[ri]
        self.goals_change = M["ngoals"][ri] != M["ngoals"][rj]
        self.folder = M["folder"][ri]

    def cells(self, kind: str) -> np.ndarray:
        if kind == "headline":                                  # context_free's fine cells (20 x 10)
            return qbin(self.dfull, 20) * 11 + qbin(self.dtarg, 10)
        if kind == "coarse":                                    # context_free's cells (10 x 5)
            return qbin(self.dfull, 10) * 6 + qbin(self.dtarg, 5)
        if kind == "jaccard":                                   # the review's bins x 5 x 5 cosine cells
            return self.jbin * 36 + qbin(self.dfull, 5) * 6 + qbin(self.dtarg, 5)
        if kind == "all3":                                      # 10 x 5 cosine cells x jaccard bins
            return (qbin(self.dfull, 10) * 6 + qbin(self.dtarg, 5)) * 5 + self.jbin
        raise ValueError(kind)


# --------------------------------------------------------------------------- matched ratios


def _strata(proof: np.ndarray, cell: np.ndarray) -> np.ndarray:
    C = int(cell.max()) + 1 if len(cell) else 1
    return np.unique(proof.astype(np.int64) * C + cell, return_inverse=True)[1]


def matched_ratio(sw: np.ndarray, lag: np.ndarray, cell: np.ndarray, proof: np.ndarray, P: int, *,
                  adj: np.ndarray | None = None, far: np.ndarray | None = None, keep: np.ndarray | None = None,
                  W: np.ndarray | None = None, naive_expect: np.ndarray | None = None) -> dict:
    """Adjacent switch rate over the far switch rate at matched content, within proof (strata = proof x cell)
    and pooled (cells matched across proofs).  ``adj``/``far`` restrict the two kinds of pair; ``keep``
    restricts both (e.g. a folder); ``W`` is a ``(B, P)`` matrix of proof bootstrap weights."""
    adj = (lag == 1) if adj is None else adj
    far = (lag >= FAR_MIN) if far is None else far
    if keep is not None:
        adj, far = adj & keep, far & keep
    use = adj | far
    sw, cell, proof, adj = sw[use].astype(float), cell[use], proof[use], adj[use]
    s = _strata(proof, cell)
    S = int(s.max()) + 1 if len(s) else 0
    na = np.bincount(s, weights=adj.astype(float), minlength=S)
    sa = np.bincount(s, weights=sw * adj, minlength=S)
    nf = np.bincount(s, weights=(~adj).astype(float), minlength=S)
    sf = np.bincount(s, weights=sw * (~adj), minlength=S)
    sp = np.zeros(S, np.int64)
    sp[s] = proof
    ok = (na > 0) & (nf > 0)
    fshare = np.divide(sf, nf, out=np.zeros(S), where=nf > 0)
    A = np.bincount(sp[ok], weights=sa[ok], minlength=P)            # per proof
    N = np.bincount(sp[ok], weights=na[ok], minlength=P)
    F = np.bincount(sp[ok], weights=(na * fshare)[ok], minlength=P)
    Nall = np.bincount(proof[adj], minlength=P).astype(float)
    out = {"n_adjacent": int(adj.sum()), "n_far": int((~adj).sum()), "n_adjacent_matched": int(N.sum()),
           "coverage": float(N.sum() / max(adj.sum(), 1)), "n_proofs_matched": int((N > 0).sum()),
           "adjacent_rate": float(A.sum() / max(N.sum(), 1)), "far_rate_matched": float(F.sum() / max(N.sum(), 1)),
           "ratio_wp": float(A.sum() / F.sum()) if F.sum() > 0 else float("nan")}
    # pooled: cells matched across proofs
    C = int(cell.max()) + 1 if len(cell) else 1
    def pooled_parts(w_proof):
        wa = w_proof[proof] if w_proof is not None else np.ones(len(proof))
        nac = np.bincount(cell, weights=wa * adj, minlength=C)
        sac = np.bincount(cell, weights=wa * sw * adj, minlength=C)
        nfc = np.bincount(cell, weights=wa * (~adj), minlength=C)
        sfc = np.bincount(cell, weights=wa * sw * (~adj), minlength=C)
        okc = (nac > 0) & (nfc > 0)
        num = sac[okc].sum()
        den = (nac * np.divide(sfc, nfc, out=np.zeros(C), where=nfc > 0))[okc].sum()
        return num / den if den > 0 else np.nan
    out["ratio_pooled"] = float(pooled_parts(None))
    if naive_expect is not None:                                   # the review's comparison
        e = naive_expect[proof[adj]]
        out["naive_switch_share"] = float(sw[adj].mean()) if adj.any() else float("nan")
        out["naive_shuffle"] = float(e.mean()) if adj.any() else float("nan")
        out["naive_ratio"] = float(sw[adj].sum() / e.sum()) if adj.any() and e.sum() > 0 else float("nan")
    if W is not None and len(W):
        bw = (W @ A) / np.where(W @ F > 0, W @ F, np.nan)
        out["ratio_wp_ci"] = interval(bw)
        out["ratio_wp_se"] = float(np.nanstd(bw))
        bp = np.array([pooled_parts(w) for w in W[: min(len(W), 500)]])
        out["ratio_pooled_ci"] = interval(bp)
        if naive_expect is not None and adj.any():
            sa_p = np.bincount(proof[adj], weights=sw[adj], minlength=P)
            e_p = np.bincount(proof[adj], weights=naive_expect[proof[adj]], minlength=P)
            out["naive_ratio_ci"] = interval((W @ sa_p) / np.where(W @ e_p > 0, W @ e_p, np.nan))
    # exact stratified permutation (hypergeometric / Mantel-Haenszel) test of the adjacent tag
    Nn = na + nf
    K = sa + sf
    okv = ok & (Nn > 1)
    E = (na * K / np.maximum(Nn, 1))[okv].sum()
    V = (na * K * (Nn - K) * (Nn - na) / np.maximum(Nn ** 2 * (Nn - 1), 1))[okv].sum()
    T = sa[okv].sum()
    z = (T - E) / np.sqrt(V) if V > 0 else float("nan")
    out.update({"mh_observed": float(T), "mh_expected": float(E), "mh_z": float(z),
                "mh_p_one_sided": float(norm.cdf(z)) if np.isfinite(z) else float("nan"),
                "mh_p_two_sided": float(2 * norm.sf(abs(z))) if np.isfinite(z) else float("nan")})
    out["_per_proof"] = (A, N, F, Nall)
    return out


def permutation_null(sw: np.ndarray, lag: np.ndarray, cell: np.ndarray, proof: np.ndarray, *, n_perm: int,
                     seed: int, adj: np.ndarray | None = None, far: np.ndarray | None = None,
                     chunk_log=None) -> np.ndarray:
    """Monte Carlo null of the within-proof matched ratio: adjacent/far tags permuted inside each stratum
    (proof x cell) that holds both kinds, so each stratum keeps its pairs, contents and counts."""
    adj = (lag == 1) if adj is None else adj
    far = (lag >= FAR_MIN) if far is None else far
    use = adj | far
    sw, cell, proof, adj = sw[use].astype(float), cell[use], proof[use], adj[use]
    s = _strata(proof, cell)
    S = int(s.max()) + 1
    na = np.bincount(s, weights=adj.astype(float), minlength=S)
    nf = np.bincount(s, weights=(~adj).astype(float), minlength=S)
    ok = (na > 0) & (nf > 0)
    keep = ok[s]
    sw, s = sw[keep], s[keep]
    order = np.argsort(s, kind="stable")
    sw, s = sw[order], s[order]
    start = np.searchsorted(s, np.arange(S))
    na_s = na[s]
    nf_s = nf[s]
    K = np.bincount(s, weights=sw, minlength=S)
    rng = np.random.default_rng([seed, 97])
    out = np.empty(n_perm)
    pos_in = np.arange(len(s)) - start[s]
    for b in range(n_perm):
        key = rng.random(len(s))
        o = np.lexsort((key, s))                    # random order inside each stratum
        tag = np.empty(len(s), bool)
        tag[o] = pos_in < na_s                      # the first na of each stratum become "adjacent"
        sa = np.bincount(s, weights=sw * tag, minlength=S)
        sf = K - sa
        num = sa[ok].sum()
        den = (na * np.divide(sf, nf, out=np.zeros(S), where=nf > 0))[ok].sum()
        out[b] = num / den
        if chunk_log and (b + 1) % 500 == 0:
            chunk_log(f"  permutation {b + 1}/{n_perm}")
    return out


def paired_ratio(r1: dict, r2: dict, W: np.ndarray) -> dict:
    """Ratio of two within-proof matched ratios on the same proofs and pairs (e.g. judges / a content-only
    classifier), with a paired proof bootstrap.  Below 1: the first labeller has order coherence the
    second, which reads one goal at a time, does not."""
    A1, _, F1, _ = r1["_per_proof"]
    A2, _, F2, _ = r2["_per_proof"]
    pt = (A1.sum() / F1.sum()) / (A2.sum() / F2.sum())
    b = ((W @ A1) / (W @ F1)) / ((W @ A2) / (W @ F2))
    return {"ratio": float(pt), "ci": interval(b), "p_ge_1": float((np.sum(b >= 1) + 1) / (len(b) + 1))}


def strip(r: dict) -> dict:
    return {k: v for k, v in r.items() if not k.startswith("_")}


# --------------------------------------------------------------------------- regression


def regression(pr: Pairs, *, n_boot: int, seed: int, n_jobs: int = -1, log=print) -> dict:
    """Logit of switch on lag category + content splines + tactic class + goal change, proof fixed effects."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import SplineTransformer

    lagc = np.select([pr.lag == 1, pr.lag == 2, pr.lag <= 4], [0, 1, 2], 3)
    df = pd.DataFrame({"proof": pr.proof, "sw": pr.switch, "lagc": lagc})
    g = df.groupby("proof").sw.agg(["min", "max"])
    var_proofs = g.index[g["min"] != g["max"]].to_numpy()
    keep = np.isin(pr.proof, var_proofs)
    spl = SplineTransformer(n_knots=5, degree=3, include_bias=False)
    Xc = np.hstack([spl.fit_transform(pr.jac[:, None]), spl.fit_transform(pr.dfull[:, None]),
                    spl.fit_transform(pr.dtarg[:, None]),
                    pr.identical[:, None].astype(float), pr.goals_change[:, None].astype(float)])
    tc = pd.get_dummies(pd.Series(pr.tactic_class), drop_first=True).to_numpy(float)
    L = np.eye(4)[lagc][:, 1:]
    base = np.hstack([L, Xc, tc])[keep]
    yk = pr.switch[keep]
    pk = pr.proof[keep]
    names = ["lag 2", "lag 3-4", "lag 5-10"]

    def fit(rows, proof_codes):
        Pn = int(proof_codes.max()) + 1
        FE = sparse.csr_matrix((np.ones(len(rows)), (np.arange(len(rows)), proof_codes)), shape=(len(rows), Pn))
        X = sparse.hstack([sparse.csr_matrix(base[rows]), FE]).tocsr()
        m = LogisticRegression(C=100.0, max_iter=3000, solver="lbfgs", tol=1e-6)
        m.fit(X, yk[rows])
        beta = m.coef_[0][:3]
        a = (lagc[keep][rows] == 0)
        Xa = X[a].tolil(copy=True)
        Xa[:, 0:3] = 0
        p1 = m.predict_proba(Xa.tocsr())[:, 1].mean()
        Xa[:, 2] = 1
        p5 = m.predict_proba(Xa.tocsr())[:, 1].mean()
        Xa[:, 2] = 0
        Xa[:, 1] = 1
        p3 = m.predict_proba(Xa.tocsr())[:, 1].mean()
        return beta, p1, p3, p5

    t0 = time.time()
    rows = np.arange(len(yk))
    codes = np.unique(pk, return_inverse=True)[1]
    beta, p1, p3, p5 = fit(rows, codes)
    log(f"  regression point fit {time.time() - t0:.0f}s")
    rng = np.random.default_rng([seed, 31])
    up = np.unique(pk)
    order = np.argsort(pk, kind="stable")
    bounds = np.searchsorted(pk[order], up)
    ends = np.append(bounds[1:], len(pk))
    takes = [rng.integers(0, len(up), len(up)) for _ in range(n_boot)]   # drawn up front: same draws at any n_jobs

    def one(take):
        idx = [order[bounds[t]:ends[t]] for t in take]
        return fit(np.concatenate(idx), np.repeat(np.arange(len(take)), [len(x) for x in idx]))

    B = []
    if n_boot:
        from joblib import Parallel, delayed
        step = 20
        for s0 in range(0, n_boot, step):
            B += Parallel(n_jobs=n_jobs)(delayed(one)(t) for t in takes[s0:s0 + step])
            log(f"  regression bootstrap {len(B)}/{n_boot} ({time.time() - t0:.0f}s)")
    bb = np.array([x[0] for x in B]) if B else np.zeros((0, 3))
    r15 = np.array([x[1] / x[3] for x in B]) if B else np.zeros(0)
    r13 = np.array([x[1] / x[2] for x in B]) if B else np.zeros(0)
    return {"n_pairs": int(keep.sum()), "n_proofs": int(len(up)), "n_proofs_dropped_no_variation":
            int(pr.P - len(up)), "n_boot": n_boot,
            "coef": {n: {"log_odds": float(beta[k]), "odds_ratio": float(np.exp(beta[k])),
                         "ci": interval(bb[:, k]) if len(bb) else None} for k, n in enumerate(names)},
            "p_adjacent_at_lag1": float(p1), "p_adjacent_at_lag3_4": float(p3), "p_adjacent_at_lag5_10": float(p5),
            "standardised_ratio_1_vs_5_10": float(p1 / p5), "standardised_ratio_1_vs_5_10_ci": interval(r15),
            "standardised_ratio_1_vs_3_4": float(p1 / p3), "standardised_ratio_1_vs_3_4_ci": interval(r13),
            "spec": "logit(switch) ~ lag category + B-splines (5 knots) of target Jaccard, full and target cosine "
                    "distance + identical target + goal-count change + head tactic class of the first step + "
                    "proof fixed effects (L2 C=100); proofs whose pairs all agree or all switch dropped"}


# --------------------------------------------------------------------------- loading


def build_matrices(steps: pd.DataFrame, log=print) -> dict:
    states = steps.state_before.fillna("").astype(str).tolist()
    t0 = time.time()
    Xf = tfidf_all(count_matrix(states, full_tokens))
    Xt = tfidf_all(count_matrix(states, target_tokens))
    B, h = target_set_matrix(states)
    tn = steps.tactic.map(tactic_name)
    top = tn.value_counts().index[:N_TACTICS]
    log(f"  matrices for {len(states)} steps ({time.time() - t0:.0f}s)")
    return {"Xf": Xf, "Xt": Xt, "B": B, "bsize": np.asarray(B.sum(1)).ravel(), "thash": h,
            "tactic": np.where(tn.isin(top), tn, "other").astype(object),
            "structural": tn.isin(STRUCTURAL).to_numpy(), "structural_core": tn.isin(STRUCTURAL_CORE).to_numpy(),
            "ngoals": np.array([s.count("⊢") for s in states]),
            "folder": steps.file_path.map(folder_label).fillna("other").to_numpy(object)}


def load_pilot(labels_path, steps_path, premise_path=None) -> dict:
    steps = read_table(steps_path)[["proof_id", "step", "file_path", "tactic", "state_before"]].copy()
    steps["proof_id"] = steps.proof_id.astype(str)
    steps["step"] = pd.to_numeric(steps.step).astype("int64")
    steps = steps.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    raw = read_table(labels_path)
    cons, used = judge_areas(raw)
    lab = {"consensus": cons}
    for name, j in (("haiku", HAIKU), ("sonnet", SONNET)):
        lab[name] = judge_areas(raw, judge=j)[0]
    for name, a in lab.items():
        a = a.assign(proof_id=a.proof_id.astype(str), step=pd.to_numeric(a.step).astype("int64"))
        steps = steps.merge(a.rename(columns={"area": name}), on=KEY, how="left")
    if premise_path and Path(premise_path).exists():
        p = read_table(premise_path)[["proof_id", "step", "premise"]].copy()
        p["proof_id"] = p.proof_id.astype(str)
        p["step"] = pd.to_numeric(p.step).astype("int64")
        p["premise"] = p.premise.replace("", None)
        steps = steps.merge(p, on=KEY, how="left")
    else:
        steps["premise"] = None
    return {"steps": steps.sort_values(KEY).reset_index(drop=True), "judge_used": used}


def load_leandojo_premise(premise_path, leandojo_dir) -> pd.DataFrame:
    p = read_table(premise_path)[["proof_id", "step", "premise"]].copy()
    p["proof_id"] = p.proof_id.astype(str)
    p["step"] = pd.to_numeric(p.step).astype("int64")
    p = p[p.premise.fillna("").astype(str).str.len() > 0]
    frames = []
    for f in sorted(Path(leandojo_dir).glob("leandojo_*.parquet")):
        d = pd.read_parquet(f, columns=["proof_id", "step", "file_path", "tactic", "state_before"])
        frames.append(d)
    st = pd.concat(frames, ignore_index=True)
    st["proof_id"] = st.proof_id.astype(str)
    st["step"] = pd.to_numeric(st.step).astype("int64")
    st = st.drop_duplicates(KEY).merge(p, on=KEY, how="inner")
    return st.sort_values(KEY).reset_index(drop=True)


def naive_expectation(pr: Pairs) -> np.ndarray:
    """Exact within-proof shuffle expectation of each proof's labelled sequence (``coherence_checks``)."""
    C = np.bincount(pr.pidx * (pr.y.max() + 1) + pr.y, minlength=pr.P * (pr.y.max() + 1)).reshape(pr.P, -1)
    L = pr.length.astype(float)
    return 1.0 - (C * (C - 1)).sum(1) / (L * (L - 1))


# --------------------------------------------------------------------------- report and figure


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _ci(v, d=3):
    return "n/a" if not v or not all(np.isfinite(v)) else f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"


def _pz(z):
    return "n/a" if z is None or not np.isfinite(z) else f"{z:+.1f}"


def matched_row(name: str, r: dict) -> str:
    return (f"| {name} | {r['n_proofs_matched']} | {r['n_adjacent_matched']} ({r['coverage']:.0%}) | "
            f"{_f(r['adjacent_rate'])} | {_f(r['far_rate_matched'])} | **{_f(r['ratio_wp'])}** "
            f"{_ci(r.get('ratio_wp_ci'))} | {_f(r['ratio_pooled'])} {_ci(r.get('ratio_pooled_ci'))} | "
            f"{_pz(r['mh_z'])} |")


MATCHED_HEAD = ("| set | proofs | adjacent pairs matched (coverage) | adjacent switch | matched far switch | "
                "within-proof ratio [95% CI] | pooled ratio [95% CI] | MH z |\n|---|---|---|---|---|---|---|---|")


def markdown(S: dict) -> str:
    L = ["# Area coherence at fixed goal similarity", ""]
    L.append(S["inputs"])
    L.append("")
    v = S.get("verdict")
    if v:
        L += ["## Verdict", "", v, ""]
    if "bins" in S:
        L += ["## 1. The review's Jaccard bins, redone within proof", "",
              "Naive = the review's comparison (adjacent switch share / the proof's shuffle expectation). "
              "Matched = adjacent pairs against far pairs (lag 3-10) of the same proof in the same Jaccard bin and "
              "the same 5 x 5 cosine cell.", "",
              "| Jaccard bin | adjacent pairs | naive ratio [CI] | matched adjacent switch | matched far switch | "
              "within-proof ratio [CI] | MH z | perm. p |", "|---|---|---|---|---|---|---|---|"]
        for b in S["bins"]:
            L.append(f"| {b['bin']} | {b['n_adjacent']} | {_f(b.get('naive_ratio'))} {_ci(b.get('naive_ratio_ci'))} | "
                     f"{_f(b['adjacent_rate'])} | {_f(b['far_rate_matched'])} | **{_f(b['ratio_wp'])}** "
                     f"{_ci(b.get('ratio_wp_ci'))} | {_pz(b['mh_z'])} | {_f(b.get('perm_p'), 4)} |")
        L.append("")
    if "matched" in S:
        L += ["## 2-3. Matched ratios and the stratified permutation null", "",
              "Within-proof ratio = sum of adjacent switches / sum over strata (proof x cell) of adjacent pairs times "
              "the far switch share there. Pooled = cells matched across proofs (`context_free`; the paper's 0.78). "
              "MH z: exact stratified permutation test of the adjacent tag (negative = adjacent pairs switch less).",
              "", MATCHED_HEAD]
        for k, r in S["matched"].items():
            L.append(matched_row(k, r))
        L.append("")
        for k, p in S.get("permutation", {}).items():
            L.append(f"- Permutation null ({k}, {p['n_perm']} permutations): null ratio mean {_f(p['null_mean'])} "
                     f"[{_f(p['null_q'][0])}, {_f(p['null_q'][1])}], observed {_f(p['observed'])}, "
                     f"p = {_f(p['p_one_sided'], 4)} (one-sided, (1 + #null <= obs) / (n + 1)).")
        L.append("")
    if S.get("calibrated"):
        L += ["## 7. Calibrated against content-only labellers (same proofs, same pairs, paired bootstrap)", "",
              "| comparison | ratio of within-proof ratios [95% CI] | bootstrap share >= 1 |", "|---|---|---|"]
        for k, c in S["calibrated"].items():
            L.append(f"| {k} | **{_f(c['ratio'])}** {_ci(c['ci'])} | {_f(c['p_ge_1'], 4)} |")
        L.append("")
    if "regression" in S:
        r = S["regression"]
        L += ["## 4. Logistic regression with proof fixed effects", "", r["spec"] + ".", "",
              f"{r['n_pairs']} pairs, {r['n_proofs']} proofs ({r['n_proofs_dropped_no_variation']} without variation "
              f"dropped), {r['n_boot']} proof-clustered bootstrap fits.", "",
              "| term (vs lag 1) | odds ratio [95% CI] |", "|---|---|"]
        for n, c in r["coef"].items():
            ci = c["ci"]
            L.append(f"| {n} | {np.exp(c['log_odds']):.3f} "
                     f"{_ci([np.exp(ci[0]), np.exp(ci[1])]) if ci and all(np.isfinite(ci)) else ''} |")
        L += ["", f"Standardised over adjacent pairs: p(switch | lag 1) {_f(r['p_adjacent_at_lag1'])}, "
                  f"same pairs at lag 3-4 {_f(r['p_adjacent_at_lag3_4'])}, at lag 5-10 {_f(r['p_adjacent_at_lag5_10'])}; "
                  f"ratio 1 vs 5-10 **{_f(r['standardised_ratio_1_vs_5_10'])}** {_ci(r['standardised_ratio_1_vs_5_10_ci'])}, "
                  f"1 vs 3-4 {_f(r['standardised_ratio_1_vs_3_4'])} {_ci(r['standardised_ratio_1_vs_3_4_ci'])}.", ""]
    if "folders" in S:
        L += ["## 6. Per Mathlib folder and leave one folder out (within-proof ratio, headline cells)", "",
              "| folder | proofs | ratio [CI] | MH z | Holm p | ratio without this folder [CI] |",
              "|---|---|---|---|---|---|"]
        for r in S["folders"]:
            L.append(f"| {r['folder']} | {r['n_proofs_matched']} | {_f(r['ratio_wp'])} {_ci(r.get('ratio_wp_ci'))} | "
                     f"{_pz(r['mh_z'])} | {_f(r['holm'], 4)} | {_f(r['lofo_ratio'])} {_ci(r.get('lofo_ci'))} |")
        L.append("")
    if S.get("notes"):
        L += ["## Notes", ""] + [f"- {n}" for n in S["notes"]] + [""]
    L.append(f"Total time {S.get('seconds', 0):.0f} s.")
    return "\n".join(L) + "\n"


# rows of panel B: the cell definition is in the label, or all three similarity measures (the headline) where the
# run has them; the structural and goal-change rows and the pilot premise row exist only in cosine cells
FIG_SETS = [("Consensus, cosine", "consensus", "result"), ("Consensus, Jaccard", "consensus@jaccard", "result"),
            ("Consensus, all 3", "consensus@all3", "result"), ("Haiku", "haiku@all3", "result"),
            ("Sonnet", "sonnet@all3", "result"), ("Structural, cosine", "real_moves:structural", "secondary"),
            ("Goal change, cosine", "real_moves:low_jaccard", "secondary"),
            ("Struct. + change, cos.", "real_moves:structural_low_jaccard", "secondary"),
            ("Premise, pilot, cosine", "premise_pilot", "control"),
            ("Premise, LeanDojo", "premise_leandojo@all3", "control"),
            ("Classifier control", "control:classifier@all3", "control"),
            ("Tactic control", "control:tactic@all3", "control")]
HEADLINE = "consensus@all3"


def draw(S: dict, null: np.ndarray | None):
    """Three panels at full ICML width in the shared style (``markov_lean.style``)."""
    import matplotlib.pyplot as plt
    import seaborn as sns

    from . import style

    with style.context():
        fig, ax_d = plt.subplot_mosaic("AC;BC", figsize=(style.TEXT_WIDTH, 4.8), layout="constrained",
                                       gridspec_kw={"width_ratios": [1.1, 1.0], "height_ratios": [0.9, 1.45]})
        axes = [ax_d["A"], ax_d["B"], ax_d["C"]]
        # A: the review's bins, naive vs matched
        ax = axes[0]
        bins = S.get("bins", [])
        x = np.arange(len(bins))
        for off, key, cikey, lab, role in ((-0.14, "naive_ratio", "naive_ratio_ci", "vs. proof shuffle", "baseline"),
                                           (0.14, "ratio_wp", "ratio_wp_ci", "vs. matched far steps",
                                            "result")):
            c, mk = style.ROLE[role]
            yv = np.array([b.get(key, np.nan) for b in bins], float)
            ci = np.array([b.get(cikey) or [np.nan, np.nan] for b in bins], float)
            ax.errorbar(x + off, yv, yerr=[yv - ci[:, 0], ci[:, 1] - yv], fmt=mk, ms=4, color=c, capsize=2,
                        elinewidth=1.0, mew=0.8, label=lab, mfc=c if role == "result" else "white")
        ax.axhline(1.0, **style.REFERENCE_LINE)
        ax.set_xticks(x, ["<.25", ".25–.5", ".5–.75", "≥.75", "same"], rotation=35)
        ax.set_xlabel("Goal-target Jaccard")
        ax.set_ylabel("Switch ratio")
        ax.set_ylim(0.2, 1.45)
        ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0, 1.2])
        ax.legend(frameon=False, loc="upper right", ncol=1, handlelength=0.8, borderaxespad=0.1, handletextpad=0.4,
                  labelspacing=0.2)
        # B: matched ratio across label sets and controls
        ax = axes[1]
        rows = [(lab, S["matched"][k], role) for lab, k, role in FIG_SETS if k in S.get("matched", {})]
        y = np.arange(len(rows))[::-1].astype(float)
        for yy, (lab, r, role) in zip(y, rows):
            c, mk = style.ROLE[role]
            ci = r.get("ratio_wp_ci") or [np.nan, np.nan]
            ax.errorbar(r["ratio_wp"], yy, xerr=[[r["ratio_wp"] - ci[0]], [ci[1] - r["ratio_wp"]]], fmt=mk, ms=4,
                        color=c, capsize=2, elinewidth=1.0, mew=0.8)
        ax.axvline(1.0, **style.REFERENCE_LINE)
        ax.set_yticks(y, [lab for lab, _, _ in rows])
        ax.set_ylim(-0.7, len(rows) - 0.3)
        ax.set_xlabel("Matched switch ratio")
        # C: matched ratio per Mathlib folder (cosine cells), filled where Holm-adjusted p < 0.05
        ax = axes[2]
        folders = [f for f in S.get("folders", []) if f.get("ratio_wp") is not None]
        y = np.arange(len(folders))[::-1].astype(float)
        c, mk = style.ROLE["result"]
        for yy, f in zip(y, folders):
            ci = f.get("ratio_wp_ci") or [np.nan, np.nan]
            sig = (f.get("holm") is not None) and f["holm"] < 0.05
            ax.errorbar(f["ratio_wp"], yy, xerr=[[f["ratio_wp"] - ci[0]], [ci[1] - f["ratio_wp"]]], fmt=mk, ms=4,
                        color=c, capsize=2, elinewidth=1.0, mew=0.8, mfc=c if sig else "white")
        ax.axvline(1.0, **style.REFERENCE_LINE)
        names = [re.sub(r"(?<=[a-z])(?=[A-Z])", " ", f["folder"]).replace("other", "Other folders") for f in folders]
        ax.set_yticks(y, names)
        ax.set_ylim(-0.7, len(folders) - 0.3)
        ax.set_xlabel("Matched ratio, cosine cells")
        from .figures import panel_letters

        panel_letters(fig, axes, "ABC")
    return fig


def write_figure(S: dict, null, out: Path, figures: Path | None) -> list[Path]:
    import matplotlib.pyplot as plt

    from . import style

    # draw and save inside the style context: text resolves its font at draw time, so a save after the
    # context has closed falls back to DejaVu Sans (Type 3)
    with style.context():
        fig = draw(S, null)
        paths = style.save(fig, out / "confound")
        paths += style.check(fig, out / "confound")
        if figures:
            paths += style.save(fig, Path(figures) / "confound", png=False)
    plt.close(fig)
    return paths


def redraw(out: str | Path, figures: str | Path | None = None) -> list[Path]:
    """Redraw the figure from a finished run's ``summary.json`` and saved permutation null."""
    out = Path(out)
    S = json.loads((out / "summary.json").read_text())
    npy = out / "permutation_null_consensus_all3.npy"  # the headline's null; older runs saved only cosine cells
    return write_figure(S, np.load(npy) if npy.exists() else None, out, Path(figures) if figures else None)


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


# --------------------------------------------------------------------------- run


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, premise=DEFAULT_PREMISE, leandojo=DEFAULT_LEANDOJO,
        out=DEFAULT_OUT, figures=DEFAULT_FIGURES, *, n_boot: int = 2000, n_perm: int = 2000,
        n_boot_reg: int = 100, seed: int = 0, skip_classifier: bool = False, skip_regression: bool = False,
        log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    S: dict = {"seed": seed, "n_boot": n_boot, "n_perm": n_perm, "max_lag": MAX_LAG, "far_min": FAR_MIN,
               "notes": []}

    def save():
        S["seconds"] = time.time() - t0
        (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
        (out / "REPORT.md").write_text(markdown(S))

    D = load_pilot(labels, steps, premise)
    st = D["steps"]
    S["inputs"] = (f"Inputs: `{labels}`, `{steps}`, `{premise}`, `{leandojo}`. {len(st)} steps of "
                   f"{st.proof_id.nunique()} pilot proofs; headline labels: {D['judge_used']}. Pairs of labelled steps of "
                   f"one proof up to {MAX_LAG} labelled positions apart; adjacent = lag 1, far = lag {FAR_MIN}-{MAX_LAG}. "
                   f"{n_boot} bootstrap resamples over proofs, {n_perm} stratified permutations, seed {seed}.")
    log("building matrices")
    M = build_matrices(st, log)

    pr = Pairs(st, st.consensus.to_numpy(object), M)
    W = proof_bootstrap(pr.P, n_boot, seed)
    naive = naive_expectation(pr)
    S["matched"] = {}
    cells = {k: pr.cells(k) for k in ("headline", "coarse", "jaccard", "all3")}
    raw_cons = {}
    for k in cells:
        key = "consensus" if k == "headline" else f"consensus@{k}"
        raw_cons[k] = matched_ratio(pr.switch, pr.lag, cells[k], pr.proof, pr.P, W=W)
        S["matched"][key] = strip(raw_cons[k])
        log(f"{key}: within {S['matched'][key]['ratio_wp']:.3f} pooled {S['matched'][key]['ratio_pooled']:.3f} "
            f"z {S['matched'][key]['mh_z']:.1f}")
    save()

    # 1. Jaccard bins
    S["bins"] = []
    cj = cells["jaccard"]
    for b, name in enumerate(BIN_NAMES):
        keep = pr.jbin == b
        r = strip(matched_ratio(pr.switch, pr.lag, cj, pr.proof, pr.P, keep=keep, W=W, naive_expect=naive))
        S["bins"].append({"bin": name, **r})
        log(f"bin {name}: naive {r['naive_ratio']:.3f} matched {r['ratio_wp']:.3f} {r.get('ratio_wp_ci')}")
    save()

    # 3. stratified permutation null (Monte Carlo) for the headline and each bin
    S["permutation"] = {}
    nulls = {}
    for key, cl, keep in [("consensus", cells["headline"], None), ("consensus@all3", cells["all3"], None)] + \
            [(f"bin {BIN_NAMES[b]}", cj, pr.jbin == b) for b in range(5)]:
        adj = (pr.lag == 1) if keep is None else (pr.lag == 1) & keep
        far = (pr.lag >= FAR_MIN) if keep is None else (pr.lag >= FAR_MIN) & keep
        nn = permutation_null(pr.switch, pr.lag, cl, pr.proof, n_perm=n_perm, seed=seed, adj=adj, far=far, chunk_log=log)
        obs = S["matched"][key]["ratio_wp"] if key in S["matched"] else S["bins"][int(
            [i for i, n in enumerate(BIN_NAMES) if key.endswith(n)][0])]["ratio_wp"]
        p = float((1 + (nn <= obs).sum()) / (len(nn) + 1))
        S["permutation"][key] = {"n_perm": n_perm, "observed": obs, "null_mean": float(nn.mean()),
                                 "null_q": [float(np.quantile(nn, 0.025)), float(np.quantile(nn, 0.975))],
                                 "p_one_sided": p}
        if key.startswith("bin "):
            next(b for b in S["bins"] if key.endswith(b["bin"]))["perm_p"] = p
        nulls[key] = nn
        log(f"permutation {key}: null {nn.mean():.3f} obs {obs:.3f} p {p:.4f}")
    np.save(out / "permutation_null_consensus.npy", nulls["consensus"])
    np.save(out / "permutation_null_consensus_all3.npy", nulls["consensus@all3"])
    save()

    # 5. real moves
    for name, sub in (("structural", pr.structural), ("structural_core", pr.structural_core),
                      ("low_jaccard", pr.jbin == 0), ("structural_low_jaccard", pr.structural & (pr.jbin == 0)),
                      ("goal_count_change", pr.goals_change), ("not_structural", ~pr.structural)):
        r = strip(matched_ratio(pr.switch, pr.lag, cells["all3"], pr.proof, pr.P, adj=(pr.lag == 1) & sub, W=W))
        S["matched"][f"real_moves:{name}"] = r
        log(f"real moves {name}: {r['ratio_wp']:.3f} {r.get('ratio_wp_ci')} ({r['n_adjacent_matched']} adj)")
    save()

    # 6. robustness: judges, length, folders, leave one out
    for name in ("haiku", "sonnet"):
        pj = Pairs(st, st[name].to_numpy(object), M)
        Wj = proof_bootstrap(pj.P, n_boot, seed)
        S["matched"][name] = strip(matched_ratio(pj.switch, pj.lag, pj.cells("headline"), pj.proof, pj.P, W=Wj))
        S["matched"][f"{name}@all3"] = strip(matched_ratio(pj.switch, pj.lag, pj.cells("all3"), pj.proof, pj.P, W=Wj))
        log(f"{name}: {S['matched'][name]['ratio_wp']:.3f}")
    lens = pr.length[pr.proof]
    for lo, hi in ((2, 7), (8, 15), (16, 31), (32, 10 ** 6)):
        keep = (lens >= lo) & (lens <= hi)
        S["matched"][f"length {lo}-{hi if hi < 10 ** 6 else ''}".rstrip("-") + ("+" if hi >= 10 ** 6 else "")] = strip(
            matched_ratio(pr.switch, pr.lag, cells["headline"], pr.proof, pr.P, keep=keep, W=W))
    folders = pd.Series(pr.folder).groupby(pr.proof).first()
    big = folders.value_counts()
    big = big[big >= 100].index.tolist()
    fr = []
    for f in big:
        keep = pr.folder == f
        r = strip(matched_ratio(pr.switch, pr.lag, cells["headline"], pr.proof, pr.P, keep=keep, W=W))
        lo = strip(matched_ratio(pr.switch, pr.lag, cells["headline"], pr.proof, pr.P, keep=~keep, W=W[:500]))
        fr.append({"folder": f, **r, "lofo_ratio": lo["ratio_wp"], "lofo_ci": lo.get("ratio_wp_ci")})
    adjp = holm([r["mh_p_one_sided"] for r in fr]) if fr else []
    for r, h in zip(fr, adjp):
        r["holm"] = h
    S["folders"] = sorted(fr, key=lambda r: -r["n_proofs_matched"])
    S["folder_summary"] = {"n": len(fr), "ratio_below_1": sum(r["ratio_wp"] < 1 for r in fr),
                           "ci_below_1": sum((r.get("ratio_wp_ci") or [1, 1])[1] < 1 for r in fr),
                           "holm_below_05": sum(r["holm"] < 0.05 for r in fr),
                           "lofo_range": [min(r["lofo_ratio"] for r in fr), max(r["lofo_ratio"] for r in fr)] if fr else None}
    log(f"folders: {S['folder_summary']}")
    save()

    # 7. controls: tactic truth, classifier, premise labels
    tc = Pairs(st.iloc[pr.rows].reset_index(drop=True), M["tactic"][pr.rows], {
        "Xf": M["Xf"][pr.rows], "Xt": M["Xt"][pr.rows], "B": M["B"][pr.rows], "bsize": M["bsize"][pr.rows],
        "thash": M["thash"][pr.rows], "tactic": M["tactic"][pr.rows], "structural": M["structural"][pr.rows],
        "structural_core": M["structural_core"][pr.rows], "ngoals": M["ngoals"][pr.rows],
        "folder": M["folder"][pr.rows]})
    # the tactic control runs on exactly the consensus-labelled steps (same positions, same pairs)
    S["calibrated"] = {}
    for ck in ("headline", "all3"):
        rt = matched_ratio(tc.switch, tc.lag, tc.cells(ck), tc.proof, tc.P, W=W)
        S["matched"]["control:tactic" + ("" if ck == "headline" else "@all3")] = strip(rt)
        S["calibrated"][f"judge/tactic@{ck}"] = paired_ratio(raw_cons[ck], rt, W)
    log(f"tactic control: {S['matched']['control:tactic']['ratio_wp']:.3f}")
    if not skip_classifier:
        log("cross-fitting the context-free classifier (full state, judge consensus target)")
        texts = st.state_before.fillna("").astype(str).tolist()
        X = count_matrix(texts, full_tokens)
        codes, names = pd.factorize(st.consensus.fillna("").astype(str))
        y = np.where(st.consensus.notna().to_numpy(), codes, -1)
        fold = file_folds(st.file_path.fillna("").astype(str).to_numpy(), 5, seed)
        rows_c = np.flatnonzero(y >= 0)
        pred = np.full(len(y), -1)
        pred_c = crossfit(X[rows_c], y[rows_c], fold[rows_c], seed=seed)
        pred[rows_c] = pred_c
        acc = float((pred[rows_c] == y[rows_c]).mean())
        lab_c = np.full(len(y), None, dtype=object)
        lab_c[rows_c] = np.asarray(names, dtype=object)[pred[rows_c]]
        pc = Pairs(st, lab_c, M)
        assert pc.P == pr.P and len(pc.lag) == len(pr.lag), "classifier pairs must equal the consensus pairs"
        for ck in ("headline", "all3"):
            rc = matched_ratio(pc.switch, pc.lag, pc.cells(ck), pc.proof, pc.P, W=W)
            S["matched"]["control:classifier" + ("" if ck == "headline" else "@all3")] = strip(rc)
            S["calibrated"][f"judge/classifier@{ck}"] = paired_ratio(raw_cons[ck], rc, W)
        S["classifier_accuracy"] = acc
        log(f"classifier control: acc {acc:.3f} ratio {S['matched']['control:classifier']['ratio_wp']:.3f}")
    save()
    pp = Pairs(st, st.premise.to_numpy(object), M)
    S["matched"]["premise_pilot"] = strip(matched_ratio(pp.switch, pp.lag, pp.cells("headline"), pp.proof, pp.P,
                                                        W=proof_bootstrap(pp.P, n_boot, seed)))
    log(f"premise pilot: {S['matched']['premise_pilot']['ratio_wp']:.3f}")
    save()
    if leandojo and Path(leandojo).exists() and premise and Path(premise).exists():
        log("premise labels on all LeanDojo proofs")
        ld = load_leandojo_premise(premise, leandojo)
        M2 = build_matrices(ld, log)
        pl = Pairs(ld, ld.premise.to_numpy(object), M2)
        Wl = proof_bootstrap(pl.P, min(n_boot, 1000), seed)
        S["matched"]["premise_leandojo"] = strip(matched_ratio(pl.switch, pl.lag, pl.cells("headline"), pl.proof,
                                                               pl.P, W=Wl))
        S["matched"]["premise_leandojo@all3"] = strip(matched_ratio(pl.switch, pl.lag, pl.cells("all3"), pl.proof,
                                                                    pl.P, W=Wl))
        ln = naive_expectation(pl)
        S["premise_leandojo_bins"] = []
        cjl = pl.cells("jaccard")
        for b, name in enumerate(BIN_NAMES):
            r = strip(matched_ratio(pl.switch, pl.lag, cjl, pl.proof, pl.P, keep=pl.jbin == b, W=Wl[:500],
                                    naive_expect=ln))
            S["premise_leandojo_bins"].append({"bin": name, **r})
        S["premise_leandojo_info"] = {"steps": int(len(ld)), "proofs_with_2plus_labels": int(pl.P),
                                      "pairs": int(len(pl.lag))}
        log(f"premise LeanDojo: {S['matched']['premise_leandojo']['ratio_wp']:.3f} on {pl.P} proofs")
        del M2, ld, pl
    save()

    # 4. regression (slowest; last)
    if not skip_regression:
        log("regression")
        S["regression"] = regression(pr, n_boot=n_boot_reg, seed=seed, log=log)
        save()

    pd.DataFrame(S["bins"]).to_csv(out / "bins.csv", index=False)
    pd.DataFrame([{"set": k, **{kk: vv for kk, vv in v.items() if not isinstance(vv, list)},
                   "ratio_wp_lo": (v.get("ratio_wp_ci") or [None, None])[0],
                   "ratio_wp_hi": (v.get("ratio_wp_ci") or [None, None])[1]} for k, v in S["matched"].items()]).to_csv(
        out / "matched.csv", index=False)
    if "regression" in S:
        pd.DataFrame([{"term": n, **{k: v for k, v in c.items() if k != "ci"}, "lo": (c["ci"] or [None])[0],
                       "hi": (c["ci"] or [None, None])[1]} for n, c in S["regression"]["coef"].items()]).to_csv(
            out / "regression.csv", index=False)
    try:
        write_figure(S, nulls.get("consensus"), out, Path(figures) if figures else None)
    except Exception as e:  # pragma: no cover - figure problems must not lose the numbers
        S["notes"].append(f"figure failed: {e!r}")
    save()
    log(f"done in {time.time() - t0:.0f}s")
    return S


def finish_regression(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, premise=DEFAULT_PREMISE, out=DEFAULT_OUT,
                      figures=DEFAULT_FIGURES, *, n_boot_reg: int = 100, seed: int = 0, log=print) -> dict:
    """Add the regression stage to a finished run's ``summary.json`` (e.g. after an interrupted run),
    then rewrite the CSVs, the report and the figure."""
    t0 = time.time()
    out = Path(out)
    S = json.loads((out / "summary.json").read_text())
    D = load_pilot(labels, steps, premise)
    st = D["steps"]
    M = build_matrices(st, log)
    pr = Pairs(st, st.consensus.to_numpy(object), M)
    log("regression")
    S["regression"] = regression(pr, n_boot=n_boot_reg, seed=seed, log=log)
    S["seconds"] = S.get("seconds", 0) + time.time() - t0
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    pd.DataFrame(S["bins"]).to_csv(out / "bins.csv", index=False)
    pd.DataFrame([{"set": k, **{kk: vv for kk, vv in v.items() if not isinstance(vv, list)},
                   "ratio_wp_lo": (v.get("ratio_wp_ci") or [None, None])[0],
                   "ratio_wp_hi": (v.get("ratio_wp_ci") or [None, None])[1]} for k, v in S["matched"].items()]).to_csv(
        out / "matched.csv", index=False)
    pd.DataFrame([{"term": n, **{k: v for k, v in c.items() if k != "ci"}, "lo": (c["ci"] or [None])[0],
                   "hi": (c["ci"] or [None, None])[1]} for n, c in S["regression"]["coef"].items()]).to_csv(
        out / "regression.csv", index=False)
    redraw(out, figures)
    log(f"done in {time.time() - t0:.0f}s")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--premise", default=DEFAULT_PREMISE)
    ap.add_argument("--leandojo", default=DEFAULT_LEANDOJO)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--n-perm", type=int, default=2000)
    ap.add_argument("--n-boot-reg", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skip-classifier", action="store_true")
    ap.add_argument("--skip-regression", action="store_true")
    ap.add_argument("--redraw", action="store_true", help="only redraw the figure from --out")
    ap.add_argument("--regression-only", action="store_true",
                    help="add the regression stage to a finished run in --out, then rewrite its outputs")
    a = ap.parse_args(argv)
    if a.redraw:
        redraw(a.out, a.figures or None)
        return 0
    if a.regression_only:
        finish_regression(a.labels, a.steps, a.premise, a.out, a.figures or None, n_boot_reg=a.n_boot_reg,
                          seed=a.seed, log=lambda m: print(m, flush=True))
        return 0
    run(a.labels, a.steps, a.premise, a.leandojo, a.out, a.figures, n_boot=a.n_boot, n_perm=a.n_perm,
        n_boot_reg=a.n_boot_reg, seed=a.seed, skip_classifier=a.skip_classifier, skip_regression=a.skip_regression,
        log=lambda m: print(m, flush=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())

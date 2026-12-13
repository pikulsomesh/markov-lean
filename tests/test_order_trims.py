"""Synthetic checks for the trims, the contributions and the breakdown bounds (markov_lean.order_trims)."""
from types import SimpleNamespace

import numpy as np

from markov_lean import confound as cf
from markov_lean import order_trims as ot


def _pairs(n_proofs=300, seed=0):
    rng = np.random.default_rng(seed)
    lengths = rng.integers(4, 16, n_proofs)
    start = np.r_[0, np.cumsum(lengths)[:-1]]
    I, J, lag, proof = [], [], [], []
    for p, (s, L) in enumerate(zip(start, lengths)):
        for i in range(L):
            for d in range(1, cf.MAX_LAG + 1):
                if i + d < L:
                    I.append(s + i), J.append(s + i + d), lag.append(d), proof.append(p)
    pr = SimpleNamespace(I=np.array(I), J=np.array(J), lag=np.array(lag), proof=np.array(proof), P=n_proofs,
                         pidx=np.repeat(np.arange(n_proofs), lengths))
    cell = rng.integers(0, 3, len(I))
    return pr, cell, int(lengths.sum())


def _sticky_labels(pr, n, K=5, stay=0.4, seed=1):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, K, n)
    for t in range(1, n):
        if pr.pidx[t] == pr.pidx[t - 1] and rng.random() < stay:
            y[t] = y[t - 1]
    return y


def test_fast_parts_match_matched_ratio():
    pr, cell, n = _pairs()
    y = _sticky_labels(pr, n)
    ST = ot.Strata(pr, cell)
    A, F = ST.parts(y)
    sw = (y[pr.I] != y[pr.J]).astype(np.int8)
    ref = cf.matched_ratio(sw, pr.lag, cell, pr.proof, pr.P)["ratio_wp"]
    assert abs(A.sum() / F.sum() - ref) < 1e-12
    # A - F is linear in the switches with the stored coefficients
    assert abs((ST.coef * sw).sum() - (A.sum() - F.sum())) < 1e-9


def test_trims_move_in_the_expected_direction():
    pr, cell, n = _pairs()
    y = _sticky_labels(pr, n)
    ST = ot.Strata(pr, cell)
    A, F = ST.parts(y)
    t = ot.trims(A, F, ST.N)
    r = t["none"]["ratio"]
    assert t["5% most coherent"]["ratio"] > r > t["5% least coherent"]["ratio"]
    c = ot.contributions(A, F, ST.N)
    assert abs(c["gap"] - (1 - r)) < 1e-9
    assert abs(c["top 10%"] + c["middle 80%"] + c["bottom 10%"] - c["gap"]) < 1e-9


def test_breakdown_greedy_reaches_the_target_and_brackets_the_lower_bound():
    pr, cell, n = _pairs(n_proofs=120)
    y = _sticky_labels(pr, n, stay=0.3)
    ST = ot.Strata(pr, cell)
    A, F = ST.parts(y)
    assert A.sum() / F.sum() < 1
    BD = ot.Breakdown(pr.I, pr.J, np.where(ST.coef > 0, ST.coef, 0.0), np.where(ST.coef < 0, ST.coef, 0.0), y, n)
    ub = BD.upper_bound(1.0)
    lb = BD.lower_bound(1.0)
    assert ub["reached"]
    assert lb["steps"] <= ub["steps"]
    y2 = y.copy()
    steps = ub["path"].step.to_numpy()[:ub["steps"]]
    y2[steps] = ub["y"][steps]
    A2, F2 = ST.parts(y2)
    assert A2.sum() / F2.sum() >= 1 - 1e-9
    assert len(np.unique(steps)) == len(steps)


def test_log_wald_and_bca_cover_the_estimate():
    rng = np.random.default_rng(4)
    A = rng.poisson(3, 500).astype(float)
    F = A / 0.9 + rng.normal(0, 0.5, 500)
    r = A.sum() / F.sum()
    lo, hi = ot.log_wald(A, F)
    assert lo < r < hi
    W = rng.multinomial(500, np.full(500, 1 / 500), size=500).astype(float)
    b = (W @ A) / (W @ F)
    lo, hi = ot.bca(r, b, ot.jackknife(A, F))
    assert lo < r < hi

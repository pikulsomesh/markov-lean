import numpy as np

from markov_lean.confound import jaccard_bin, matched_ratio, permutation_null


def _synthetic(stay: float, n_proofs: int = 400, L: int = 30, seed: int = 0):
    """Pairs of steps of synthetic proofs whose area follows a content variable c (a random walk) and,
    with probability ``stay``, simply repeats the previous area (order effect beyond content)."""
    rng = np.random.default_rng(seed)
    I, J, LAG, P, SW, CELL = [], [], [], [], [], []
    for p in range(n_proofs):
        c = np.cumsum(rng.normal(size=L))
        area = (c > np.median(c)).astype(int)
        flip = rng.random(L) < 0.3
        area = np.where(flip, 1 - area, area)                 # content-driven labels with noise
        for t in range(1, L):
            if rng.random() < stay:
                area[t] = area[t - 1]
        for d in range(1, 11):
            for i in range(L - d):
                j = i + d
                LAG.append(d); P.append(p); SW.append(int(area[i] != area[j]))
                CELL.append(min(int(abs(c[i] - c[j]) * 2), 9))
    return (np.array(SW), np.array(LAG), np.array(CELL), np.array(P), n_proofs)


def test_content_only_labeller_gives_ratio_near_one():
    sw, lag, cell, proof, P = _synthetic(stay=0.0)
    r = matched_ratio(sw, lag, cell, proof, P)
    assert 0.9 < r["ratio_wp"] < 1.1
    assert abs(r["mh_z"]) < 3.5


def test_sticky_labeller_gives_ratio_below_one_and_permutation_agrees():
    sw, lag, cell, proof, P = _synthetic(stay=0.4)
    r = matched_ratio(sw, lag, cell, proof, P)
    assert r["ratio_wp"] < 0.85
    assert r["mh_z"] < -4
    null = permutation_null(sw, lag, cell, proof, n_perm=50, seed=0)
    assert abs(null.mean() - 1.0) < 0.05
    assert (null > r["ratio_wp"]).all()


def test_jaccard_bins_follow_the_review_edges():
    jac = np.array([0.0, 0.24, 0.25, 0.6, 0.8, 1.0, 1.0])
    ident = np.array([False] * 6 + [True])
    assert jaccard_bin(jac, ident).tolist() == [0, 0, 1, 2, 3, 3, 4]

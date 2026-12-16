"""Synthetic checks of markov_lean.propensity_ratio (no data files, no API)."""

import numpy as np

from markov_lean import propensity_ratio as prp


def _pairs(seed=0, P=300):
    rng = np.random.default_rng(seed)
    proof, lag, cell = [], [], []
    for p in range(P):
        n = rng.integers(4, 12)
        for i in range(n):
            for j in range(i + 1, min(n, i + 11)):
                proof.append(p)
                lag.append(j - i)
                cell.append(rng.integers(0, 4))
    return rng, np.array(proof), np.array(lag), np.array(cell)


def test_unit_weights_in_matching_strata_reproduce_exact_matching():
    rng, proof, lag, cell = _pairs()
    sw = (rng.random(len(lag)) < 0.1 + 0.03 * cell).astype(np.int8)
    P = proof.max() + 1
    use = (lag == 1) | (lag >= 3)
    m = prp.matched_parts(sw, np.where(use, lag, 0), cell, proof, P)
    w = prp.weighted_parts(sw, lag == 1, lag >= 3, np.ones(len(lag)), proof, P, proof * 4 + cell)
    assert np.allclose(m["A"], w["A"]) and np.allclose(m["F"], w["F"])
    assert m["n_adjacent_kept"] == w["n_adjacent_kept"]


def test_weighting_removes_similarity_confounding_that_raw_comparison_shows():
    # switching depends only on similarity x; adjacent pairs have small x. No order effect: true ratio 1.
    rng, proof, lag, _ = _pairs(seed=1, P=600)
    adj, far = lag == 1, lag >= 3
    x = np.where(adj, rng.normal(0, 1, len(lag)), rng.normal(1, 1, len(lag)))
    sw = (rng.random(len(lag)) < 1 / (1 + np.exp(-(x - 1.5)))).astype(np.int8)
    P = proof.max() + 1
    raw = prp.weighted_parts(sw, adj, far, np.ones(len(lag)), proof, P)
    X = prp.design(x[adj | far], np.zeros((adj | far).sum()), np.zeros((adj | far).sum(), int))
    e_u, fit = prp.propensity(X, adj[adj | far])
    e = np.zeros(len(lag))
    e[adj | far] = e_u
    w = e / (1 - e)
    wt = prp.weighted_parts(sw, adj, far, w, proof, P)
    r_raw = raw["A"].sum() / raw["F"].sum()
    r_w = wt["A"].sum() / wt["F"].sum()
    assert r_raw < 0.8                       # the unadjusted comparison is confounded
    assert abs(r_w - 1) < abs(r_raw - 1) and abs(r_w - 1) < 0.15
    assert 0 < fit["mcfadden_r2"] < 1
    wn = prp.normalised_weights(w, proof, adj=adj, far=far)
    assert abs(prp.smd(x, adj, far, wn)) < 0.5 * abs(prp.smd(x, adj, far, np.ones(len(x))))


def test_normalised_weights_sum_to_adjacent_count_per_stratum():
    proof = np.array([0, 0, 0, 0, 1, 1, 1])
    adj = np.array([1, 1, 0, 0, 1, 0, 0], bool)
    far = ~adj
    w = np.array([0, 0, 1.0, 3.0, 0, 2.0, 2.0])
    wn = prp.normalised_weights(w, proof, adj=adj, far=far)
    assert np.allclose(wn, [1, 1, 0.5, 1.5, 1, 0.5, 0.5])
    # a stratum with adjacent pairs and no far pair drops its adjacent pairs
    wn2 = prp.normalised_weights(w, np.array([0, 0, 1, 1, 2, 2, 2]), adj=adj, far=far)
    assert wn2[0] == wn2[1] == 0 and wn2[4] == 1

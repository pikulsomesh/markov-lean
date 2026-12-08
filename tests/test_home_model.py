"""Synthetic checks for the home-and-excursion model (markov_lean.home_model)."""
import numpy as np
import pandas as pd

from markov_lean.home_model import Chain, HomeExcursion, curves, proof_counts, score


def _truth(k=5, D=6):
    m = HomeExcursion(k, D)
    m._init([np.arange(k), np.arange(k)[::-1]], ["F", "F"])
    m.lam = np.array([0.25, 0.15, 0.1, 0.08, 0.06, 0.05])
    m.ret = np.array([0.5, 0.35, 0.25, 0.15, 0.1, 0.05])
    m.hop = np.full(D, 0.05)
    rng = np.random.default_rng(1)
    Q = rng.dirichlet(np.ones(k) * 0.5, k)
    np.fill_diagonal(Q, 0)
    m.Q = Q / Q.sum(1, keepdims=True)
    H = np.ones((k, k))
    np.fill_diagonal(H, 0)
    m.H = H / H.sum(1, keepdims=True)
    m.phiH, m.phiE, m.pi = 0.2, 0.3, 0.9
    m.folders = {"A": np.array([0.6, 0.1, 0.1, 0.1, 0.1]), "B": np.array([0.1, 0.1, 0.1, 0.1, 0.6])}
    return m


def _sample(m, n, seed):
    rng = np.random.default_rng(seed)
    fol = list(rng.choice(["A", "B"], n))
    lengths = rng.integers(10, 30, n)
    # first area: draw a home from the folder prior and start there (or on an excursion from it)
    first = np.array([rng.choice(5, p=m.folders[f]) for f in fol])
    return m.simulate(first, lengths, fol, rng), fol


def test_predictive_distribution_is_normalised_and_matches_forward():
    m = _truth()
    seqs, fol = _sample(m, 40, 0)
    P = m.predict(seqs, fol)
    for p, s in zip(P, seqs):
        assert p.shape == (len(s) - 1, 5)
        assert np.allclose(p.sum(1), 1)
    ll = sum(np.log(p[np.arange(len(s) - 1), s[1:]]).sum() for p, s in zip(P, seqs))
    assert np.isclose(ll, m.loglik(seqs, fol).sum())
    pc = m.p_home_changes(seqs, fol)
    assert ((pc >= -1e-9) & (pc <= 1 + 1e-9)).all()


def test_em_recovers_parameters_and_beats_first_order_chain():
    m = _truth()
    seqs, fol = _sample(m, 1500, 2)
    tr, te = slice(0, 1200), slice(1200, None)
    fit = HomeExcursion(5, 6, max_iter=40).fit(seqs[tr], fol[tr])
    assert np.all(np.diff(fit.history) > -1e-6 * abs(fit.history[-1]))      # EM does not go downhill
    assert abs(fit.lam[:3] - m.lam[:3]).max() < 0.05
    assert abs(fit.ret[:3] - m.ret[:3]).max() < 0.1
    assert abs(fit.phiH - m.phiH) < 0.12
    assert fit.ret[0] > fit.ret[4]                                           # falling return hazard is found
    m0 = Chain(5, 1).fit(seqs[tr])
    df = pd.DataFrame({"seq": seqs[te]})
    res = score(df, {"M0": m0.predict(seqs[te]), "M2": fit.predict(seqs[te], fol[te])}, n_boot=50).set_index("model")
    assert res.loc["M2", "ll"] < res.loc["M0", "ll"]
    assert res.loc["M2", "ll_minus_M0_hi"] < 0


def test_constant_hazard_version_and_curves():
    m = _truth()
    seqs, fol = _sample(m, 300, 3)
    m3 = HomeExcursion(5, 1, max_iter=10).fit(seqs, fol)
    assert m3.lam.shape == (1,)
    c = curves(sum(proof_counts(s) for s in seqs))
    assert 0 < c["detour_share"][0] < 1 and c["ck_same_area"].shape == (8,)
    # a sequence that never switches has every lag in the same area
    one = curves(proof_counts(np.zeros(10, dtype=int)))
    assert np.allclose(one["ck_same_area"], 1) and one["detour_share"][0] == 0

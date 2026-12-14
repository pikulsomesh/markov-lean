"""Synthetic checks for the noise-matched comparison and the lag profile (markov_lean.noise_lag)."""
from types import SimpleNamespace

import numpy as np

from markov_lean import confound as cf
from markov_lean import noise_lag as nl
from markov_lean.context_free import proof_bootstrap


def _design(n_proofs=250, K=6, stay=0.5, seed=0, max_lag=10):
    """Proofs of 6 to 20 steps; labels that copy the previous step with probability ``stay`` (order coherence)."""
    rng = np.random.default_rng(seed)
    lengths = rng.integers(6, 21, n_proofs)
    pidx = np.repeat(np.arange(n_proofs), lengths)
    starts = np.r_[0, np.cumsum(lengths)[:-1]]
    I, J, lag = [], [], []
    for s, L in zip(starts, lengths):
        for i in range(L):
            for d in range(1, max_lag + 1):
                if i + d < L:
                    I.append(s + i), J.append(s + i + d), lag.append(d)
    I, J, lag = np.array(I), np.array(J), np.array(lag)
    home = rng.integers(0, K, n_proofs)
    y = np.empty(len(pidx), np.int64)
    for t in range(len(pidx)):
        if t > 0 and pidx[t] == pidx[t - 1] and rng.random() < stay:
            y[t] = y[t - 1]
        else:
            y[t] = home[pidx[t]] if rng.random() < 0.6 else rng.integers(0, K)
    cell = rng.integers(0, 3, len(I))
    return SimpleNamespace(I=I, J=J, lag=lag, proof=pidx[I], pidx=pidx, P=n_proofs, length=lengths, starts=starts,
                           cell=cell, codes={"clean": y}, areas=np.arange(K), n_common=len(pidx))


def test_matcher_equals_confound():
    d = _design()
    sw = nl.switches(d, d.codes["clean"])
    W = proof_bootstrap(d.P, 200, 0)
    m = nl.Matcher(d, d.lag == 1, d.lag >= cf.FAR_MIN)
    r = cf.matched_ratio(sw, d.lag, d.cell, d.proof, d.P, W=W)
    s = m.summary(sw, W)
    assert np.isclose(s["ratio"], r["ratio_wp"])
    assert np.allclose(s["ci"], r["ratio_wp_ci"])
    assert np.isclose(s["coverage"], r["coverage"])
    assert s["ratio"] < 0.9                         # sticky labels: neighbours agree more than far pairs


def test_expected_switch_matches_simulation():
    d = _design(seed=1)
    y = d.codes["clean"]
    for dist in ("marginal", "per_proof"):
        for target in ("adjacent", "far", "disagreement"):
            q = 0.3
            e = nl.expected_stat(d, y, dist, target, q)
            L = nl.noisy(d, y, q, dist, np.random.default_rng(2), 200)
            sim = np.mean([nl.observed_stat(d, x, target, y) for x in L])
            assert abs(e - sim) < 0.005, (dist, target, e, sim)


def test_calibrate_hits_target_and_flags_unreachable():
    d = _design(seed=3)
    y = d.codes["clean"]
    base = nl.observed_stat(d, y, "adjacent")
    q, ok = nl.calibrate(d, y, "marginal", "adjacent", base + 0.1)
    assert ok and 0 < q < 1
    assert np.isclose(nl.expected_stat(d, y, "marginal", "adjacent", q), base + 0.1, atol=1e-8)
    assert nl.calibrate(d, y, "marginal", "adjacent", base - 0.01) == (0.0, True)
    assert nl.calibrate(d, y, "marginal", "adjacent", 0.999) == (1.0, False)


def test_noise_pulls_ratio_to_one_and_share_is_bounded():
    d = _design(seed=4)
    rng = np.random.default_rng(5)
    y = d.codes["clean"]
    d.codes["noisy"] = nl.noisy(d, y, 0.5, "marginal", rng, 1)[0]
    W = proof_bootstrap(d.P, 200, 0)
    r = nl.noise_config(d, "clean", "noisy", W, "marginal", "far", reps=40, seed=0)
    assert r["reached"]
    assert r["rho_clean"] < r["rho_noised_mean"] <= 1.05
    # noise matched to a labelling that is itself the clean one plus marginal noise closes most of the gap
    assert 0.6 < r["share"] < 1.4
    assert r["share_full_noise"] >= r["share"] - 0.2


def test_denoise_moment_correction_recovers_clean_ratio():
    d = _design(n_proofs=600, seed=6)
    rng = np.random.default_rng(7)
    y = d.codes["clean"]
    W = proof_bootstrap(d.P, 200, 0)
    clean = nl.Matcher(d, d.lag == 1, (d.lag >= 3) & (d.lag <= 10)).ratio(nl.switches(d, y))
    d.codes["one"] = nl.noisy(d, y, 0.3, "marginal", rng, 1)[0]
    d.codes["two"] = nl.noisy(d, y, 0.3, "marginal", rng, 1)[0]
    d.codes["base"] = y
    out = nl.denoise(d, W, one="one", second="two", clean="base")
    assert out["rho_one"] > clean + 0.03             # noise moved it toward 1
    assert abs(out["rho_denoised"] - clean) < 0.04   # the correction brings it back


def test_lag_masks_exclude_k_from_reference():
    d = _design(seed=8)
    near, far = nl.lag_masks(d, 4)
    assert not (near & far).any()
    assert set(np.unique(d.lag[far])) == {3, 5, 6, 7, 8, 9, 10}
    near, far = nl.lag_masks(d, 1)
    assert set(np.unique(d.lag[far])) == set(range(3, 11))
    rows = nl.lag_profile(d, proof_bootstrap(d.P, 50, 0), ["clean"], lags=(1, 2, 5))
    assert [r["lag"] for r in rows] == [1, 2, 5]
    assert rows[0]["ratio"] < rows[-1]["ratio"]      # coherence fades with lag

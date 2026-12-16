"""Synthetic checks for the Haiku noise-matched comparison (markov_lean.haiku_noise) and the target override of
noise_lag.noise_config that it uses."""
from types import SimpleNamespace

import numpy as np

from markov_lean import haiku_noise as hn
from markov_lean import noise_lag as nl
from markov_lean.context_free import proof_bootstrap


def _design(n_proofs=200, K=6, stay=0.5, seed=0, max_lag=10, flip=0.2):
    """Sticky "whole" labels; "B" = whole with a share ``flip`` replaced at random; "B_r2" = B re-noised lightly
    on half of the steps (-1 elsewhere, as a repeat call with gaps)."""
    rng = np.random.default_rng(seed)
    lengths = rng.integers(6, 21, n_proofs)
    pidx = np.repeat(np.arange(n_proofs), lengths)
    starts = np.r_[0, np.cumsum(lengths)[:-1]]
    first, second, lag = [], [], []
    for s, L in zip(starts, lengths):
        for i in range(L):
            for d in range(1, max_lag + 1):
                if i + d < L:
                    first.append(s + i), second.append(s + i + d), lag.append(d)
    first, second, lag = np.array(first), np.array(second), np.array(lag)
    n = len(pidx)
    y = np.empty(n, np.int64)
    for t in range(n):
        y[t] = y[t - 1] if t > 0 and pidx[t] == pidx[t - 1] and rng.random() < stay else rng.integers(0, K)
    b = np.where(rng.random(n) < flip, rng.integers(0, K, n), y)
    r2 = np.where(rng.random(n) < 0.05, rng.integers(0, K, n), b)
    r2[rng.random(n) < 0.5] = -1
    return SimpleNamespace(I=first, J=second, lag=lag, proof=pidx[first], pidx=pidx, P=n_proofs,
                           length=lengths, starts=starts, cell=rng.integers(0, 3, len(first)),
                           codes={"whole": y, "B": b, "B_r2": r2},
                           areas=np.arange(K), n_common=n, rows=np.arange(n))


def test_base_stats_gap_is_difference_of_ratios():
    d = _design()
    W = proof_bootstrap(d.P, 200, 0)
    b = hn.base_stats(d, W, "whole", "B", extra=("B_r2",))
    m = nl.Matcher(d, d.lag == 1, (d.lag >= nl.FAR[0]) & (d.lag <= nl.FAR[1]))
    assert np.isclose(b["rho_clean"], m.ratio(nl.switches(d, d.codes["whole"])))
    assert np.isclose(b["rho_ref"], m.ratio(nl.switches(d, d.codes["B"])))
    assert np.isclose(b["gap"], b["rho_ref"] - b["rho_clean"])
    assert b["rho_clean"] < b["rho_ref"]                 # noise pulls the one-goal ratio towards 1
    assert b["gap_ci"][0] <= b["gap"] <= b["gap_ci"][1]
    assert 0 < b["B_r2_steps"] < d.n_common


def test_noise_config_value_override():
    d = _design(seed=1)
    W = proof_bootstrap(d.P, 100, 0)
    default = nl.noise_config(d, "whole", "B", W, "marginal", "disagreement", reps=40, seed=0)
    same = nl.noise_config(d, "whole", "B", W, "marginal", "disagreement", reps=40, seed=0,
                           value=default["target_value"])
    assert np.isclose(same["q"], default["q"])
    low = nl.noise_config(d, "whole", "B", W, "marginal", "disagreement", reps=200, seed=0, value=0.05)
    assert np.isclose(low["target_value"], 0.05)
    assert abs(low["achieved"]["disagreement"] - 0.05) < 0.005
    assert low["q"] < default["q"]
    assert 0 < low["share"] < default["share"]           # less noise closes less of the gap


def test_report_renders():
    d = _design(seed=2)
    W = proof_bootstrap(d.P, 100, 0)
    dn = nl.denoise(d, W, one="B", second="B_r2", clean="whole")
    assert 0 < dn["disagreement_two_calls"] < 0.1
    configs = []
    for target, dist, value in (("far", "marginal", None), ("disagreement", "marginal", dn["disagreement_two_calls"])):
        r = nl.noise_config(d, "whole", "B", W, dist, target, reps=20, seed=0, value=value)
        r["kind"] = hn.REPEAT if value is not None else target
        configs.append(r)
    S = {"inputs": "synthetic", "reps": 20, "n_boot": 100, "seconds": 0.0,
         "noise": {c: {"base": hn.base_stats(d, W, "whole", "B"), "configs": configs} for c in hn.CONTEXTS},
         "denoise": {c: {**dn, "pairs_both_agree": {"whole": dn["pairs_both_agree"]["whole"],
                                                     c: dn["pairs_both_agree"]["B"],
                                                     "paired_clean_over_one": dn["pairs_both_agree"]
                                                     ["paired_clean_over_one"]}} for c in hn.CONTEXTS}}
    S = nl._jsonable(S)
    text = hn.report(S)
    assert "repeat-call disagreement" in text and "goal only" in text and "goal + statement" in text
